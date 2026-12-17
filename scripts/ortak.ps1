# Kurulum / güncelleme / kaldırma betiklerinin ortak parçaları.
$ErrorActionPreference = 'Stop'
$Kok = Split-Path -Parent $PSScriptRoot
$GorevAdi = 'MailRaporBotu'
$VenvPython = Join-Path $Kok '.venv\Scripts\python.exe'
$VenvPythonw = Join-Path $Kok '.venv\Scripts\pythonw.exe'
$BaslangicKisayolu = Join-Path ([Environment]::GetFolderPath('Startup')) 'Mail Rapor Botu.lnk'
$MasaustuKisayolu = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Mail Raporu.url'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

function Write-Baslik($metin) { Write-Host ''; Write-Host "== $metin ==" -ForegroundColor Cyan }
function Write-Tamam($metin) { Write-Host "  [OK] $metin" -ForegroundColor Green }
function Write-Uyari($metin) { Write-Host "  [!] $metin" -ForegroundColor Yellow }
function Write-Hata($metin) { Write-Host "  [X] $metin" -ForegroundColor Red }

function Get-Port {
    $satir = Select-String -Path (Join-Path $Kok 'config.yaml') -Pattern '^port:\s*(\d+)' | Select-Object -First 1
    if ($satir) { return [int]$satir.Matches[0].Groups[1].Value }
    return 8790
}

function Get-RaporSaatleri {
    $satir = Select-String -Path (Join-Path $Kok 'config.yaml') -Pattern '^rapor_saatleri:\s*\[(.*)\]' | Select-Object -First 1
    if ($satir) { return ($satir.Matches[0].Groups[1].Value -replace '"', '') }
    return '08:00, 23:00'
}

function Stop-Bot {
    try { Stop-ScheduledTask -TaskName $GorevAdi -ErrorAction Stop } catch {}
    $hedef = (Join-Path $Kok 'main.py').ToLower()
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.ToLower().Contains($hedef)
    } | ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate | Out-Null }
}

function Start-Bot {
    $gorev = Get-ScheduledTask -TaskName $GorevAdi -ErrorAction SilentlyContinue
    if ($gorev) { Start-ScheduledTask -TaskName $GorevAdi }
    else { Start-Process -FilePath $VenvPythonw -ArgumentList "`"$(Join-Path $Kok 'main.py')`"" -WorkingDirectory $Kok }
}
