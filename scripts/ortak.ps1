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

function Get-Ayar($desen) {
    # Önce arkadaşın kendi ayarı (veri\config.yaml), sonra varsayılan config.yaml.
    foreach ($dosya in @((Join-Path $Kok 'veri\config.yaml'), (Join-Path $Kok 'config.yaml'))) {
        if (-not (Test-Path $dosya)) { continue }
        $satir = Select-String -Path $dosya -Pattern $desen -Encoding UTF8 | Select-Object -First 1
        if ($satir) { return $satir.Matches[0].Groups[1].Value }
    }
    return $null
}

function Get-Port {
    $deger = Get-Ayar '^port:\s*(\d+)'
    if ($deger) { return [int]$deger }
    return 8790
}

function Get-RaporSaatleri {
    $deger = Get-Ayar '^rapor_saatleri:\s*\[(.*)\]'
    if ($deger) { return ($deger -replace '"', '') }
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
