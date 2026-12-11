from pathlib import Path
import re, json, os, subprocess, sys, tempfile, uuid
from datetime import datetime
import tkinter as tk
from tkinter import filedialog as fd, messagebox as mb, ttk
import dub

HERE=Path(__file__).resolve().parent
os.environ.update(PYTHONUTF8="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",NUMBA_CACHE_DIR=str(Path(tempfile.gettempdir())/"local-dub-numba"))

def save(path,data):
    temp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    temp.replace(path)

def worker(mode,path):
    data=json.loads(path.read_text(encoding="utf8"))
    if mode=="recognize":
        import soundfile as sf
        with tempfile.TemporaryDirectory() as tmp:
            wav=Path(tmp)/"input.wav"
            subprocess.run([dub.FFMPEG,"-nostdin","-v","error","-i",data["audio"],"-vn","-ac","1","-ar","16000",str(wav)],check=True)
            info=sf.info(wav)
            data["ms"]=round(info.frames/info.samplerate*1000)
            rows=dub.recognize(str(wav))
        data["rows"]=[[a,b,z,"",""] for a,b,z in rows]
    rows=data["rows"]
    changed=[r for r in rows if r[2]!=r[4] or not r[3].strip()]
    if changed:
        translations=dub.translate([[r[0],r[1],r[2]] for r in changed])
        for r,t in zip(changed,translations):r[3:]=[t[2],r[2]]
    if mode=="generate":
        version=path.parent/("配音-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        version.mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/"job.json"
            audio=version/"英文讲解.wav"
            save(job,{"ms":data["ms"],"dest":str(audio.with_suffix(".part.wav")),"rows":[[a,b,e] for a,b,z,e,_ in rows]})
            subprocess.run([dub.paths["tts_python"],"-u",dub.__file__,"--render",str(job)],check=True)
            audio.with_suffix(".part.wav").replace(audio)
        for index,name in [(2,"中文"),(3,"英文")]:
            (version/(name+".srt")).write_text("\n\n".join(f"{i+1}\n{dub.clock(r[0])} --> {dub.clock(r[1])}\n{r[index]}" for i,r in enumerate(rows))+"\n",encoding="utf-8-sig")
        data["output"]=str(version)
    save(path,data)

class Editor:
    def __init__(self,root):
        self.root=root
        root.title("本地英文配音 · 双语时间线")
        root.geometry("1080x610")
        self.data={};self.path=None;self.index=None;self.proc=None
        self.status=tk.StringVar(value="选择音视频开始识别，或打开已保存的配音项目。")
        bar=ttk.Frame(root,padding=8);bar.pack(fill="x")
        self.buttons=[];self.player=None
        for text,cmd in [("选择音视频并识别",self.new),("打开项目",self.open),("保存修改",self.persist),("更新译文",self.update_translation),("生成英文配音",self.generate),("打开导出目录",self.folder),("已有英文 SRT 配音",self.legacy)]:
            b=ttk.Button(bar,text=text,command=cmd);b.pack(side="left",padx=3);self.buttons.append(b)
        panel=ttk.Frame(root);panel.pack(fill="both",expand=True,padx=10)
        self.table=ttk.Treeview(panel,columns=("start","end","zh","en"),show="headings",selectmode="browse")
        for key,label,width in zip(self.table["columns"],["原声起点","原声终点","识别中文（可修改）","英文配音文本"],[105,105,360,430]):
            self.table.heading(key,text=label);self.table.column(key,width=width,stretch=key in ("zh","en"))
        scroll=ttk.Scrollbar(panel,orient="vertical",command=self.table.yview)
        scroll.pack(side="right",fill="y");self.table.configure(yscrollcommand=scroll.set);self.table.pack(fill="both",expand=True)
        self.table.bind("<<TreeviewSelect>>",self.select)
        tools=ttk.Frame(root);tools.pack(fill="x",padx=10,pady=4)
        ttk.Button(tools,text="试听所选句原声",command=self.listen).pack(side="left")
        ttk.Button(tools,text="停止试听",command=self.stop_audio).pack(side="left",padx=4)
        self.zh=tk.StringVar();self.english=tk.StringVar()
        for label,var in [("中文原文",self.zh),("英文配音稿",self.english)]:
            line=ttk.Frame(root);line.pack(fill="x",padx=10,pady=2)
            ttk.Label(line,text=label,width=11).pack(side="left")
            box=ttk.Entry(line,textvariable=var,font=("Microsoft YaHei UI",12))
            box.pack(side="left",fill="x",expand=True)
            if var is self.zh:self.entry=box
            else:self.en_entry=box
        self.zh.trace_add("write",self.edit)
        self.english.trace_add("write",self.edit_english)
        self.progress=ttk.Progressbar(root,maximum=100);self.progress.pack(fill="x",padx=10,pady=5)
        ttk.Label(root,textvariable=self.status).pack(anchor="w",padx=12,pady=8)
        root.protocol("WM_DELETE_WINDOW",self.close)
    def persist(self):
        if self.path and self.data:save(self.path,self.data);self.status.set("已保存到 "+str(self.path))
    def close(self):
        if self.proc:mb.showinfo("处理中","请等待当前任务完成。");return
        self.stop_audio();self.persist();self.root.destroy()
    def new(self):
        audio=fd.askopenfilename(title="选择原始音频或视频")
        if not audio:return
        directory=fd.askdirectory(title="选择配音项目保存位置")
        if not directory:return
        self.stop_audio();self.persist()
        folder=Path(directory)/(Path(audio).stem+"-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"));folder.mkdir()
        self.path=folder/"配音项目.json";self.data={"audio":audio,"rows":[]};self.refresh();self.start("recognize")
    def open(self):
        chosen=fd.askopenfilename(filetypes=[("配音项目","*.json")])
        if not chosen:return
        self.persist()
        try:
            data=json.loads(Path(chosen).read_text(encoding="utf8"))
            assert "ms" in data and all(len(r)==5 for r in data["rows"])
        except Exception:mb.showerror("无法打开","请选择本工具生成的配音项目.json。");return
        self.stop_audio();self.path=Path(chosen);self.data=data;self.refresh();self.status.set(str(self.path))
        if any(not r[3] for r in data["rows"]):self.update_translation()
    def refresh(self):
        self.index=None;self.english.set("");self.zh.set("");self.table.delete(*self.table.get_children())
        for i,r in enumerate(self.data["rows"]):
            self.table.insert("","end",iid=str(i),values=(dub.clock(r[0]),dub.clock(r[1]),r[2],r[3] if r[4]==r[2] else "待翻译"))
        if self.data["rows"]:self.table.selection_set("0")
    def select(self,event):
        selected=self.table.selection()
        if selected:
            self.index=None
            i=int(selected[0]);r=self.data["rows"][i]
            self.zh.set(r[2]);self.english.set(r[3]);self.index=i
    def edit(self,*args):
        if self.index is None:return
        r=self.data["rows"][self.index];r[2]=self.zh.get()
        self.table.set(str(self.index),"zh",r[2])
        self.table.set(str(self.index),"en",r[3] if r[2]==r[4] else "待更新 · "+r[3])
    def edit_english(self,*args):
        if self.index is None:return
        r=self.data["rows"][self.index];r[3]=self.english.get();r[4]=r[2]
        self.table.set(str(self.index),"en",r[3])
    def update_translation(self):
        if self.data.get("rows") and all(r[2].strip() for r in self.data["rows"]):
            self.start("translate")
    def stop_audio(self):
        if self.player and self.player.poll() is None:self.player.terminate()
        self.player=None
    def listen(self):
        if self.index is None:return
        self.stop_audio()
        source=self.data["audio"]
        if not Path(source).is_file():
            mb.showerror("无法试听","找不到原始音视频："+source);return
        a,b=self.data["rows"][self.index][:2]
        self.player=subprocess.Popen([str(Path(dub.FFMPEG).with_name("ffplay.exe")),
            "-v","error","-nodisp","-vn","-autoexit","-ss",str(a/1000),
            "-t",str((b-a)/1000),source],creationflags=subprocess.CREATE_NO_WINDOW)
        self.status.set("原声试听  "+dub.clock(a)+" — "+dub.clock(b))
    def generate(self):
        if not self.data.get("rows"):mb.showinfo("提示","请先识别音视频或打开已有项目。");return
        if any(not r[2].strip() for r in self.data["rows"]):mb.showerror("中文为空","请填入每句的中文内容。");return
        self.start("generate")
    def start(self,mode):
        self.stop_audio();self.persist();self.mode=mode;self.offset=0
        self.status.set({"recognize":"正在识别中文并生成英文草稿…","translate":"正在更新译文…","generate":"正在准备英文配音…"}[mode])
        self.progress.configure(value=0,mode="indeterminate");self.progress.start(12)
        for b in self.buttons:b.state(["disabled"])
        self.entry.state(["disabled"]);self.en_entry.state(["disabled"])
        self.log=(self.path.parent/"运行日志.txt").open("w",encoding="utf8")
        self.proc=subprocess.Popen([sys.executable,"-u",__file__,mode,str(self.path)],stdout=self.log,stderr=subprocess.STDOUT)
        self.root.after(400,self.poll)
    def poll(self):
        logpath=self.path.parent/"运行日志.txt"
        with logpath.open("rb") as log:
            log.seek(self.offset)
            for line in log:
                if not line.endswith(b"\n"):break
                self.offset+=len(line)
                m=re.match(rb"^DUB_PROGRESS (\d+) (\d+)",line)
                if m:
                    done,total=map(int,m.groups())
                    self.progress.stop();self.progress.configure(mode="determinate",value=100*done/total)
                    self.status.set(f"合成英文配音：已完成 {done} / {total} 句")
        if self.proc.poll() is None:self.root.after(400,self.poll);return
        code=self.proc.returncode;self.proc=None;self.log.close()
        for b in self.buttons:b.state(["!disabled"])
        self.progress.stop();self.progress.configure(mode="determinate",value=0 if code else 100)
        self.entry.state(["!disabled"]);self.en_entry.state(["!disabled"])
        if code:
            self.status.set("处理失败，已保存中文修改。");mb.showerror("处理失败",(self.path.parent/"运行日志.txt").read_text(encoding="utf8",errors="replace")[-900:]);return
        self.data=json.loads(self.path.read_text(encoding="utf8"));self.refresh();self.status.set("已完成："+self.data.get("output",str(self.path)))
    def folder(self):
        if self.path:os.startfile(self.data.get("output",str(self.path.parent)))
    def legacy(self):
        subprocess.Popen(["powershell.exe","-NoProfile","-STA","-ExecutionPolicy","Bypass","-File",str(HERE/"launcher.ps1")])

if __name__=="__main__":
    if len(sys.argv)>1:worker(sys.argv[1],Path(sys.argv[2]))
    else:
        root=tk.Tk();Editor(root);root.mainloop()


