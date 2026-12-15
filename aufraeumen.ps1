# PC aufraeumen: nur Datenmuell loeschen und Autostart abschalten.
# Chrome-Daten (dein Chat), LM Studio und eigene Dateien werden NICHT angefasst.
$ErrorActionPreference = 'SilentlyContinue'
$vorher = (Get-PSDrive C).Free

function Clear-Folder($path, [string[]]$keep = @()) {
  if (Test-Path -LiteralPath $path) {
    Get-ChildItem -LiteralPath $path -Force | Where-Object { $keep -notcontains $_.Name } |
      Remove-Item -Recurse -Force -Confirm:$false -ErrorAction SilentlyContinue
  }
}

Write-Host '1) Datenmuell loeschen ...'
Clear-Folder $env:TEMP @('claude')                       # Temp (Claude-Arbeitsordner bleibt)
Clear-Folder "$env:LOCALAPPDATA\CrashDumps"              # Absturzberichte
Clear-Folder "$env:LOCALAPPDATA\npm-cache"               # Programmierer-Zwischenspeicher
Clear-Folder "$env:LOCALAPPDATA\pip\cache"
Clear-Folder "$env:LOCALAPPDATA\lm-studio-updater"       # Installations-Reste
Clear-Folder "$env:LOCALAPPDATA\canva-updater"
Clear-Folder "$env:LOCALAPPDATA\binance-updater"
Clear-Folder 'C:\Windows\SoftwareDistribution\Download'  # alte Update-Downloads (braucht evtl. Admin)

Write-Host '2) Autostart abschalten ...'
# Edge-Hintergrundstart (wie im Task-Manager "Deaktivieren")
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$appr = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
if (-not (Test-Path $appr)) { New-Item -Path $appr -Force | Out-Null }
(Get-ItemProperty $run).PSObject.Properties | Where-Object { $_.Name -like 'MicrosoftEdgeAutoLaunch*' } | ForEach-Object {
  Set-ItemProperty -Path $appr -Name $_.Name -Value ([byte[]](3,0,0,0,0,0,0,0,0,0,0,0)) -Type Binary
  Write-Host "   aus: Edge im Hintergrund"
}
# Store-Apps im Autostart
$apps = @(
  'Microsoft.PowerAutomateDesktop', '28017CharlesMilette.TranslucentTB', 'Microsoft.StartExperiencesApp',
  'AppUp.IntelArcSoftware', 'AppUp.IntelConnectivityPerformanceSuite', 'AppUp.IntelGraphicsExperience',
  'SAMSUNGELECTRONICSCO.LTD.SmartThingsWindows', 'SAMSUNGELECTRONICSCoLtd.SamsungContinuityService', 'SAMSUNGELECTRONICSCoLtd.SamsungNotes',
  'Microsoft.YourPhone', 'MicrosoftWindows.CrossDevice', '5319275A.WhatsAppDesktop'
)
$base = 'HKCU:\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData'
Get-ChildItem $base | Where-Object { $apps -contains ($_.PSChildName -split '_')[0] } | ForEach-Object {
  Get-ChildItem $_.PSPath | Where-Object { (Get-ItemProperty $_.PSPath).State -eq 2 } | ForEach-Object {
    Set-ItemProperty -Path $_.PSPath -Name State -Value 1 -Type DWord
  }
  Write-Host ("   aus: " + ($_.PSChildName -split '_')[0])
}

$nachher = (Get-PSDrive C).Free
Write-Host ''
Write-Host ("FERTIG. Neu frei geworden: {0:N1} GB  -  jetzt frei: {1:N1} GB" -f (($nachher - $vorher) / 1GB), ($nachher / 1GB))
Write-Host 'Die Autostart-Aenderungen wirken ab dem naechsten Neustart.'
