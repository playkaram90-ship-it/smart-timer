# Alte VS-Code-Versionen und doppelten CapCut-Entwurf loeschen.
# Bleiben: aktuelle VS-Code-Version 10c8e557c8 und wartendes Update 8a7abeba6e.
$vorher = (Get-PSDrive C).Free
$vs = Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code'
$alt = '0958016b2a', '125df4672b', '4fe60c8b1c', '5264f2156c', '6928394f91', '8761a5560c', 'f6cfa2ea24'
foreach ($a in $alt) {
  $p = Join-Path $vs $a
  if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Recurse -Force -Confirm:$false; Write-Host "geloescht: VS Code $a" }
}
$cc = Join-Path $env:LOCALAPPDATA 'CapCut Drafts\20240428-02(1)'
if ((Test-Path -LiteralPath $cc) -and (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'CapCut Drafts\20240428-02'))) {
  Remove-Item -LiteralPath $cc -Recurse -Force -Confirm:$false; Write-Host 'geloescht: CapCut-Kopie 20240428-02(1)'
}
$nachher = (Get-PSDrive C).Free
Write-Host ("FERTIG. Frei geworden: {0:N1} GB  -  jetzt frei: {1:N1} GB" -f (($nachher - $vorher) / 1GB), ($nachher / 1GB))
