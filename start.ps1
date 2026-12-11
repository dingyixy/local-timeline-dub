$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path config.json)) { throw "Copy config.example.json to config.json and configure the local paths first." }
$cfg=Get-Content config.json -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($key in "asr_python","tts_python","asr_model","translation_model","tts_model","tts_source","ffmpeg") {
 if (!$cfg.$key -or !(Test-Path -LiteralPath $cfg.$key)) { throw "Missing path in config.json: $key" }
}
if (!(Test-Path (Join-Path (Split-Path $cfg.ffmpeg) ffplay.exe))) { throw "Place ffplay.exe beside ffmpeg.exe for audio preview." }
$env:PYTHONUTF8="1"
& $cfg.asr_python -u editor.py
exit $LASTEXITCODE
