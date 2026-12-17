# Botu kaldırır. Mail hesabınızda hiçbir şey değişmez.
. (Join-Path $PSScriptRoot 'ortak.ps1')
Stop-Bot
try { Unregister-ScheduledTask -TaskName $GorevAdi -Confirm:$false -ErrorAction Stop; Write-Tamam 'Görev silindi' } catch {}
foreach ($k in @($BaslangicKisayolu, $MasaustuKisayolu)) { if (Test-Path $k) { Remove-Item $k; Write-Tamam "Silindi: $k" } }
$cevap = Read-Host 'Ayarlar, geçmiş raporlar ve loglar (veri klasörü) da silinsin mi? (E/H, varsayılan H)'
if ($cevap -match '^[eE]') { Remove-Item -Recurse -Force (Join-Path $Kok 'veri'); Write-Tamam 'veri klasörü silindi' }
else { Write-Tamam 'veri klasörü bırakıldı' }
Write-Tamam 'Bot kaldırıldı. Proje klasörünü artık silebilirsiniz.'
