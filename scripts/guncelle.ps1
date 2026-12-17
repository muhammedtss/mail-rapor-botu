# Botu son sürüme günceller. Çift tıklamak için: guncelle.bat
. (Join-Path $PSScriptRoot 'ortak.ps1')
Set-Location $Kok
Write-Baslik 'Bot durduruluyor'
Stop-Bot
$hata = $null
try {
    Write-Baslik 'Son sürüm indiriliyor'
    git -C $Kok pull --ff-only
    if ($LASTEXITCODE -ne 0) { throw 'git pull başarısız (yerel değişiklik ya da internet sorunu olabilir)' }
    & $VenvPython -m pip install --disable-pip-version-check -q -r (Join-Path $Kok 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'paketler güncellenemedi' }
    Write-Tamam 'Güncellendi'
} catch { $hata = $_ }
Write-Baslik 'Bot başlatılıyor'
Start-Bot
Write-Tamam 'Bot çalışıyor'
if ($hata) { Write-Hata "Güncelleme tamamlanamadı: $hata. Bot eski sürümle çalışmaya devam ediyor."; exit 1 }
