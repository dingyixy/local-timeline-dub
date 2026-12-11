# Installation / 安装配置

## 1. Prepare the runtimes / 准备运行环境

Use Windows x64 and an NVIDIA GPU with working CUDA and bfloat16 support. The development system uses Python 3.12, an RTX 4070 Laptop GPU and two separate Python runtimes. The simplest installation on the original workstation is to reuse the existing environments.

| Config key | What to supply / 填写内容 |
|---|---|
| asr_python | 带 Tk、NumPy、SoundFile、CUDA PyTorch、FunASR、Transformers（MarianMT）、SentencePiece 的 python.exe。识别环境实测 FunASR 1.3.1、Torch 2.8.0+cu128、Transformers 5.5.0。 |
| tts_python | 已能运行 faster-qwen3-tts 的 python.exe，含 CUDA Torch、NumPy、SoundFile、qwen-tts。开发机使用 qwen-tts 0.1.1、Transformers 4.57.3。 |
| asr_model | 完整的 iic/SenseVoiceSmall 本地目录。 |
| translation_model | Helsinki-NLP/opus-mt-zh-en 本地目录，包含 config.json、pytorch_model.bin、source.spm、target.spm、vocab.json。现有安装可复用 models/zh-en。 |
| tts_model | 完整的 Qwen3-TTS-12Hz-0.6B-CustomVoice 模型目录，含 speech_tokenizer。 |
| tts_source | faster-qwen3-tts 源码根目录，里面应有 faster_qwen3_tts 文件夹。 |
| ffmpeg | ffmpeg.exe 的完整路径；同目录应有 ffplay.exe。 |

For a new machine, install a CUDA-enabled PyTorch build compatible with your driver in each environment. Install FunASR, Transformers with MarianMT support, SentencePiece, NumPy and SoundFile in the recognition environment. Install faster-qwen3-tts and its dependencies following its upstream instructions in the synthesis environment. Obtain complete model snapshots from the upstream links in [THIRD_PARTY.md](THIRD_PARTY.md). Separate environments allow the two Transformers versions to coexist. The code expects GPU inference; actual memory use varies with the driver and other applications.

## 2. Configure / 配置

在解压后的软件根目录中运行：

~~~powershell
Copy-Item config.example.json config.json
notepad config.json
~~~

Replace all seven example paths. Absolute paths may use forward slashes (for example D:/Tools/ffmpeg/bin/ffmpeg.exe). Relative paths resolve from the software folder. Keep config.json local. 双击 Start.cmd。首次启动若提示缺少路径，按提示检查相应字段。

## 3. Smoke test / 首次验证

Choose a short Chinese recording you own. Confirm that the timeline has a Chinese line, an English draft and increasing timecodes. Preview a cue, change its English to a distinctive phrase, render and reopen the resulting English SRT. Confirm the phrase appears and the WAV starts at the correct offset. Reopen the saved project and check that your edit persists.

若试听无声，检查 ffplay.exe 和 Windows 输出设备。若生成失败，打开项目目录的运行日志.txt 查看报错；反馈问题时可截取报错末段并隐去个人路径及原文。
