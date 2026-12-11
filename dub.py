import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime

ROOT = Path(__file__).resolve().parent
with (ROOT / "config.json").open(encoding="utf-8-sig") as stream:
    paths = {key: str((ROOT / value).resolve()) for key, value in json.load(stream).items()}
FFMPEG = paths["ffmpeg"]
def clock(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def read_srt(path):
    out = []
    for block in re.split(r"\n\s*\n",Path(path).read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        def ms(t):
            h,m,s,n = map(int,re.split(r"[:,.]",t.strip()))
            return ((h*60+m)*60+s)*1000+n
        a,b = map(ms, lines[1].split("-->"))
        line=" ".join(lines[2:]).strip()
        if not line or b<=a or a<0 or (out and a<out[-1][1]):
            raise ValueError("字幕时间重叠、倒序或内容为空：" + block)
        out.append([a,b,line])
    return out

def recognize(wav):
    import numpy as np
    import soundfile as sf
    from funasr import AutoModel
    audio,sr=sf.read(wav,dtype="float32")
    model=AutoModel(model=paths["asr_model"],device="cuda:0",disable_update=True)
    # Select short pauses before inference; preserve absolute offsets including silent intros.
    energy=np.array([np.mean(abs(audio[i:i+320])) for i in range(0,len(audio),320)])
    rows=[]; start=0
    while start<len(energy):
        end=len(energy)
        if end-start>520:
            region=energy[start+200:start+500]
            end=start+204+int(np.argmin(np.convolve(region,np.ones(9)/9,"valid")))
        chunk=audio[start*320:end*320]
        r=model.generate(input=chunk,language="zh",use_itn=True,output_timestamp=True)[0]
        line=re.sub(r"<\|.*?\|>","",r["text"]).strip()
        times=r.get("timestamp",[])
        if times and re.search(r"[\w\u4e00-\u9fff]",line):
            lo=max(0,int(times[0][0]))
            if len(times)>1 and times[1][0]-lo>900: lo=int(times[1][0])-350
            hi=min(round(len(chunk)*1000/sr),int(times[-1][1]))
            if len(times)>1 and hi-times[-2][1]>1000: hi=min(hi,int(times[-2][1])+400)
            if hi>lo: rows.append([start*20+lo,start*20+hi,line])
        start=end
    if not rows: raise ValueError("未识别到解说，请尝试导入已校准的英文 SRT。")
    return rows

def translate(rows):
    from transformers import MarianMTModel, MarianTokenizer
    import torch
    path=paths["translation_model"]
    import sentencepiece as spm
    source=spm.SentencePieceProcessor(model_proto=(Path(path)/"source.spm").read_bytes())
    target=spm.SentencePieceProcessor(model_proto=(Path(path)/"target.spm").read_bytes())
    vocab=json.loads((Path(path)/"vocab.json").read_text(encoding="utf8"))
    inverse={v:k for k,v in vocab.items()}
    model=MarianMTModel.from_pretrained(path,local_files_only=True).eval()
    for row in rows:
        with torch.inference_mode():
            pieces=source.encode(row[2],out_type=str)
            inputs=torch.tensor([[vocab.get(w,vocab["<unk>"]) for w in pieces]+[vocab["</s>"]]])
            ids=model.generate(input_ids=inputs,attention_mask=torch.ones_like(inputs),num_beams=4,max_new_tokens=150)
        row[2]=target.decode([inverse[int(i)] for i in ids[0] if inverse[int(i)] not in ("<pad>","</s>","<s>")]).strip()
        print(row[2],flush=True)
    return rows

def render(rows,length,dest):
    import numpy as np
    import soundfile as sf
    import torch
    sys.path.insert(0,paths["tts_source"])
    from faster_qwen3_tts import FasterQwen3TTS
    print(f"DUB_PROGRESS 0 {len(rows)}",flush=True)
    model=FasterQwen3TTS.from_pretrained(paths["tts_model"],device="cuda",dtype=torch.bfloat16,attn_implementation="eager")
    rate=48000
    with sf.SoundFile(dest,"w",samplerate=rate,channels=1,subtype="PCM_24") as output:
        for i,(a,b,line) in enumerate(rows):
            print(f"[{i+1}/{len(rows)}] {line}",flush=True)
            if b>length+1: raise ValueError("字幕超出原音频时长。")
            voices,s=model.generate_custom_voice(text=line,language="English",speaker="Ryan",max_new_tokens=max(150,len(line)*3))
            v=np.asarray(voices[0],dtype="float32").flatten()
            ix=np.flatnonzero(abs(v)>.005)
            if not len(ix):raise ValueError(f"第 {i+1} 句未生成有效声音")
            v=v[max(0,ix[0]-int(.025*s)):ix[-1]+int(.06*s)+1]
            speed=max(1,len(v)/s/((b-a)/1000*.985))
            cmd=[FFMPEG,"-v","error","-f","f32le","-ar",str(s),"-ac","1","-i","pipe:0","-af",f"atempo={speed}","-ar",str(rate),"-f","f32le","pipe:1"]
            data=subprocess.run(cmd,input=v.tobytes(),stdout=subprocess.PIPE,check=True).stdout
            seg=np.frombuffer(data,dtype="<f4")[:(b-a)*48].copy()
            n=min(len(seg)//2,240)
            if n: seg[:n]*=np.linspace(0,1,n);seg[-n:]*=np.linspace(1,0,n)
            output.seek(a*48);output.write(np.clip(seg,-.98,.98))
            print(f"DUB_PROGRESS {i+1} {len(rows)}",flush=True)
        if output.tell()<length*48:
            output.seek(length*48-1);output.write([0.0])

def main():
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",NUMBA_CACHE_DIR=str(Path(tempfile.gettempdir())/"local-dub-numba"))
    if sys.argv[1]=="--render":
        cfg=json.loads(Path(sys.argv[2]).read_text(encoding="utf8"))
        render(cfg["rows"],cfg["ms"],cfg["dest"]);return
    parser=argparse.ArgumentParser()
    parser.add_argument("audio");parser.add_argument("folder");parser.add_argument("--srt")
    args=parser.parse_args()
    import soundfile as sf
    with tempfile.TemporaryDirectory() as tmp:
        wav=Path(tmp)/"input.wav"
        subprocess.run([FFMPEG,"-nostdin","-v","error","-i",args.audio,"-vn","-ac","1","-ar","16000",str(wav)],check=True)
        info=sf.info(wav);ms=round(info.frames/info.samplerate*1000)
        rows=read_srt(args.srt) if args.srt else translate(recognize(str(wav)))
        if not rows or rows[-1][1]>ms+1: raise ValueError("请检查字幕与音频是否匹配")
        name=Path(args.audio).stem+"-英文配音-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        dest=Path(args.folder)/name
        dest.mkdir(parents=True)
        config=Path(tmp)/"job.json"
        output=dest/"英文讲解.wav"
        config.write_text(json.dumps(dict(rows=rows,ms=ms,dest=str(dest/"生成中.wav"))),encoding="utf8")
        (dest/"英文字幕.srt").write_text("\n\n".join(f"{i+1}\n{clock(a)} --> {clock(b)}\n{line}" for i,(a,b,line) in enumerate(rows))+"\n",encoding="utf-8-sig")
        subprocess.run([paths["tts_python"],"-u",__file__,"--render",str(config)],check=True)
        (dest/"生成中.wav").replace(output)
        print("完成："+str(output),flush=True)

if __name__=="__main__":main()


