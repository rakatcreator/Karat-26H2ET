$ErrorActionPreference = "Stop"
$RepoZip = "https://github.com/KULLANICI_ADIN/karat/archive/refs/heads/main.zip"
$Hedef = "$env:USERPROFILE\.karat"
$BinDir = "$Hedef\bin"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3 bulunamadi. Once python.org adresinden Python kurun."
    exit 1
}

Write-Host "KARAT v10 Windows icin kuruluyor..."
if (Test-Path $Hedef) { Remove-Item -Recurse -Force $Hedef }
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

$ZipDosya = "$env:TEMP\karat-main.zip"
$AcilanKlasor = "$env:TEMP\karat-extract"
if (Test-Path $AcilanKlasor) { Remove-Item -Recurse -Force $AcilanKlasor }

Invoke-WebRequest -Uri $RepoZip -OutFile $ZipDosya
Expand-Archive -Path $ZipDosya -DestinationPath $AcilanKlasor -Force
$IcKlasor = Get-ChildItem -Path $AcilanKlasor | Select-Object -First 1
Copy-Item -Path "$($IcKlasor.FullName)\*" -Destination $Hedef -Recurse -Force

Set-Content -Path "$BinDir\karat.cmd" -Value "@echo off`r`npython `"%USERPROFILE%\.karat\karat.py`" %*"

$MevcutPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($MevcutPath -notlike "*$BinDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$MevcutPath;$BinDir", "User")
    $env:Path = "$env:Path;$BinDir"
}

Remove-Item -Force $ZipDosya -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $AcilanKlasor -ErrorAction SilentlyContinue
Write-Host "Kurulum tamamlandi! Terminale 'karat' yazarak baslatabilirsiniz."
