Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='本地英文配音'; $form.ClientSize=New-Object Drawing.Size(640,295);$form.StartPosition='CenterScreen';$form.FormBorderStyle='FixedDialog';$form.MaximizeBox=$false
$form.Font=New-Object Drawing.Font('Microsoft YaHei UI',10)
function field($label,$y,$mode){
 $lbl=New-Object Windows.Forms.Label;$lbl.Text=$label;$lbl.Location=New-Object Drawing.Point(20,$y);$lbl.AutoSize=$true;$form.Controls.Add($lbl)
 $box=New-Object Windows.Forms.TextBox;$box.Location=New-Object Drawing.Point(20,($y+24));$box.Width=506;$form.Controls.Add($box)
 $button=New-Object Windows.Forms.Button;$button.Text='浏览…';$button.Bounds=New-Object Drawing.Rectangle(535,($y+22),85,30);$form.Controls.Add($button)
 $button.Add_Click({if($mode -eq 'folder'){$dialog=New-Object Windows.Forms.FolderBrowserDialog;if($dialog.ShowDialog() -eq 'OK'){$box.Text=$dialog.SelectedPath}}else{$dialog=New-Object Windows.Forms.OpenFileDialog;$dialog.Filter=$mode;if($dialog.ShowDialog() -eq 'OK'){$box.Text=$dialog.FileName}}}.GetNewClosure())
 return $box
}
$source=field '中文音频或视频' 12 '音视频|*.mp3;*.wav;*.m4a;*.aac;*.flac;*.mp4;*.mkv;*.mov|所有文件|*.*'
$sub=field '英文 SRT（可选；留空时自动识别并翻译）' 80 '英文字幕|*.srt'
$dest=field '导出文件夹' 148 'folder'
$dest.Text=[Environment]::GetFolderPath('MyMusic')
$run=New-Object Windows.Forms.Button;$run.Text='生成时间线对齐配音';$run.Bounds=New-Object Drawing.Rectangle(20,226,220,44);$form.Controls.Add($run)
$run.Add_Click({
 if(!(Test-Path -LiteralPath $source.Text -PathType Leaf) -or !(Test-Path -LiteralPath $dest.Text -PathType Container) -or ($sub.Text -and !(Test-Path -LiteralPath $sub.Text -PathType Leaf))){[Windows.Forms.MessageBox]::Show('请检查输入文件和导出文件夹。');return}
 $form.DialogResult='OK';$form.Close()
})
if($form.ShowDialog() -eq 'OK'){
 $env:PYTHONUTF8='1';$argv=@('-u',"$PSScriptRoot/dub.py",$source.Text,$dest.Text)
 if($sub.Text){$argv+=@('--srt',$sub.Text)}
 $cfg=Get-Content -Raw -Encoding UTF8 "$PSScriptRoot/config.json" | ConvertFrom-Json
 Push-Location $PSScriptRoot
 try { & $cfg.asr_python @argv } finally { Pop-Location }
 if($LASTEXITCODE -ne 0){[Windows.Forms.MessageBox]::Show('生成失败，请查看进度窗口里的错误信息。');Read-Host '按回车关闭'}else{[Windows.Forms.MessageBox]::Show("已导出到 "+$dest.Text)}
}

