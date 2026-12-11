# Local Timeline Dub

[中文说明](README.md) · [Setup](SETUP.md) · [Release notes](RELEASE.md)

Create an English voice-over for a video narrated in Chinese. Listen to a line of the original, edit its English script, and render a young male voice into the same time window. Speech recognition, translation and synthesis run locally.

1. Follow the Windows setup guide and launch Start.cmd.
2. Choose **选择音视频并识别** to select the source and a project folder. The timeline shows each cue’s start, end, Chinese transcript and draft translation.
3. Select a row and click **试听所选句原声** to hear that portion of the original. Edit the English directly, or correct the Chinese and click **更新译文** to update stale translations.
4. Click **生成英文配音** to render. Progress is reported in completed cues. **打开导出目录** opens the results.
5. Reopen 配音项目.json to revise a saved project. Keep the source media at its original path for preview. Use **已有英文 SRT 配音** if you already have a timed English script.

The bilingual workflow exports Chinese and English SRT files and a 48 kHz, 24-bit mono voice track matching the source duration. Each cue starts at its original offset. Short lines leave silence; longer lines are sped up to fit. Tight cues may sound rushed, so shorten the English copy when needed. Place the WAV at the start of the original media and mix music and effects on separate tracks.

This Windows source release uses local models and an NVIDIA CUDA GPU. The interface is in Chinese. Model weights, Python environments and FFmpeg are installed separately.
