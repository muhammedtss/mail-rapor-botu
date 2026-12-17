# Mail Rapor Botu kurulumu. Çift tıklamak için: kur.bat
param([switch]$KuruCalisma)
. (Join-Path $PSScriptRoot 'ortak.ps1')

function Find-Python {
    foreach ($aday in @('py', 'python')) {
        $komut = Get-Command $aday -ErrorAction SilentlyContinue
        if (-not $komut) { continue }
        $argumanlar = @()
        if ($aday -eq 'py') { $argumanlar = @('-3') }
        try {
            $surum = & $komut.Source @argumanlar -c "import sys;print('%d.%d' % sys.version_info[:2])" 2>$null
        } catch { continue }
        if ($surum -and ([version]"$surum" -ge [version]'3.11')) { return @($komut.Source) + $argumanlar }
    }
    return $null
}

function Read-Secret($soru) {
    $guvenli = Read-Host -Prompt $soru -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($guvenli)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Save-Env($degerler) {
    $satirlar = foreach ($k in $degerler.Keys) { "$k=$($degerler[$k])" }
    $yol = Join-Path $Kok 'veri\.env'
    [IO.File]::WriteAllText($yol, (($satirlar -join "`n") + "`n"), (New-Object Text.UTF8Encoding $false))
}

function Test-Baglanti($ne) {
    # Çıktı ekrana gitsin, fonksiyonun dönüş değerine karışmasın (yoksa dizi döner ve hep "doğru" sayılır).
    & $VenvPython -m bot.kontrol $ne | Out-Host
    return [bool]($LASTEXITCODE -eq 0)
}

Write-Host 'Mail Rapor Botu kurulumu' -ForegroundColor Cyan
if ($KuruCalisma) { Write-Uyari 'KURU ÇALIŞMA: görev, kısayol ve başlatma adımları yalnızca yazdırılacak.' }
Set-Location $Kok

# 1) Python
Write-Baslik '1/8 Python'
$python = Find-Python
if (-not $python) {
    Write-Uyari 'Python 3.11 veya üstü bulunamadı.'
    $cevap = Read-Host 'Python 3.12 winget ile kurulsun mu? (E/H)'
    if ($cevap -notmatch '^[eE]') { Write-Hata 'Python olmadan devam edilemez. KURULUM.md 1. adıma bakın.'; exit 1 }
    if (-not $KuruCalisma) {
        winget install -e --id Python.Python.3.12 --accept-package-agreements
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    }
    $python = Find-Python
    if (-not $python) { Write-Hata 'Python kuruldu ama bulunamadı. Bilgisayarı yeniden başlatıp kur.bat''ı tekrar çalıştırın.'; exit 1 }
}
Write-Tamam "Python: $($python -join ' ')"

# 2) Claude Code
Write-Baslik '2/8 Claude Code'
$claude = Get-Command claude -ErrorAction SilentlyContinue
$yerelClaude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
$exeVar = (Test-Path $yerelClaude) -or ($claude -and $claude.Source.ToLower().EndsWith('.exe'))
if (-not $exeVar) {
    if ($claude) { Write-Hata "Claude Code npm ile kurulmuş ($($claude.Source)). Bot için resmi yükleyiciyle kurulmalı." }
    else { Write-Hata 'Claude Code bulunamadı.' }
    Write-Host '  PowerShell''de şunu çalıştırın, sonra bir kez "claude" yazıp Pro hesabınızla giriş yapın:'
    Write-Host '    irm https://claude.ai/install.ps1 | iex'
    exit 1
}
Write-Tamam 'Claude Code kurulu'

# 3) Sanal ortam ve paketler
Write-Baslik '3/8 Paketler'
if (-not (Test-Path $VenvPython)) {
    $pyExe = $python[0]
    $pyArg = @($python | Select-Object -Skip 1)
    & $pyExe @pyArg -m venv (Join-Path $Kok '.venv')
}
& $VenvPython -m pip install --disable-pip-version-check -q -r (Join-Path $Kok 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Write-Hata 'Paketler kurulamadı (internet bağlantısını kontrol edin).'; exit 1 }
Write-Tamam 'Paketler kuruldu'

New-Item -ItemType Directory -Force (Join-Path $Kok 'veri') | Out-Null
$ilgi = Join-Path $Kok 'veri\ilgi_alanlari.md'
if (-not (Test-Path $ilgi)) { Copy-Item (Join-Path $Kok 'ilgi_alanlari.ornek.md') $ilgi }
$ozelAyar = Join-Path $Kok 'veri\config.yaml'
if (-not (Test-Path $ozelAyar)) {
    $ornek = "# Kendi ayarların. Burada yazdığın her satır varsayılan config.yaml'daki değeri ezer`n" +
             "# ve güncellemede silinmez. Değiştirmek istediğin satırın başındaki # işaretini kaldır.`n" +
             "# rapor_saatleri: [`"08:00`", `"23:00`"]`n# telegram_min_puan: 6`n# model: sonnet`n# port: 8790`n"
    [IO.File]::WriteAllText($ozelAyar, $ornek, (New-Object Text.UTF8Encoding $false))
}

$ayar = [ordered]@{ GMAIL_ADRES = ''; GMAIL_UYGULAMA_SIFRESI = ''; TELEGRAM_TOKEN = '-'; TELEGRAM_CHAT_ID = '-' }
$envDosya = Join-Path $Kok 'veri\.env'
if (Test-Path $envDosya) {
    foreach ($satir in Get-Content $envDosya -Encoding UTF8) {
        if ($satir -match '^([A-Z_]+)=(.*)$' -and $ayar.Contains($Matches[1]) -and $Matches[2]) { $ayar[$Matches[1]] = $Matches[2] }
    }
}

# 4) Gmail
Write-Baslik '4/8 Gmail'
$gmailTamam = $false
if ($ayar.GMAIL_ADRES -and $ayar.GMAIL_UYGULAMA_SIFRESI) {
    Save-Env $ayar
    if (Test-Baglanti 'gmail') { $gmailTamam = $true; Write-Tamam "Kayıtlı Gmail hesabı çalışıyor: $($ayar.GMAIL_ADRES)" }
}
while (-not $gmailTamam) {
    $ayar.GMAIL_ADRES = (Read-Host 'Gmail adresiniz').Trim()
    $ayar.GMAIL_UYGULAMA_SIFRESI = ((Read-Secret 'Gmail uygulama şifresi (16 harf, ekranda görünmez)') -replace '\s', '')
    Save-Env $ayar
    if (Test-Baglanti 'gmail') { $gmailTamam = $true; Write-Tamam 'Gmail bağlantısı çalışıyor' }
    else { Write-Hata 'Gmail girişi olmadı. Adresi, uygulama şifresini ve IMAP''ın açık olduğunu kontrol edip tekrar deneyin.' }
}

# 5) Telegram
Write-Baslik '5/8 Telegram'
$tgTamam = $false
if ($ayar.TELEGRAM_TOKEN -ne '-' -and $ayar.TELEGRAM_CHAT_ID -ne '-') {
    if (Test-Baglanti 'telegram') { $tgTamam = $true; Write-Tamam 'Kayıtlı Telegram botu çalışıyor' }
}
while (-not $tgTamam) {
    $ayar.TELEGRAM_TOKEN = (Read-Secret 'BotFather''ın verdiği bot token''ı (ekranda görünmez)').Trim()
    Write-Host '  Şimdi Telegram''da botunuzu açıp /start yazın.'
    Read-Host '  Yazdıktan sonra Enter''a basın' | Out-Null
    $chat = & $VenvPython -m bot.reporters.telegram --chat-id $ayar.TELEGRAM_TOKEN
    if ($LASTEXITCODE -ne 0 -or -not $chat) {
        Write-Hata 'Botunuza gelen /start mesajı bulunamadı. Token''ı ve /start''ı kontrol edip tekrar deneyin.'
        continue
    }
    $ayar.TELEGRAM_CHAT_ID = "$chat".Trim()
    Save-Env $ayar
    if (Test-Baglanti 'telegram') { $tgTamam = $true; Write-Tamam 'Telegram çalışıyor (deneme mesajı gönderildi)' }
    else { Write-Hata 'Telegram mesajı gönderilemedi, tekrar deneyin.' }
}

# 6) Claude bağlantısı
Write-Baslik '6/8 Claude bağlantısı'
if (-not (Test-Baglanti 'claude')) {
    Write-Hata 'Claude Code yanıt vermedi. Bir kez "claude" yazıp giriş yaptığınızdan emin olun, sonra kur.bat''ı tekrar çalıştırın.'
    exit 1
}
Write-Tamam 'Claude çalışıyor'

# 7) Otomatik başlatma
Write-Baslik '7/8 Açılışta otomatik başlatma'
$port = Get-Port
if ($KuruCalisma) {
    Write-Host "  [kuru] Görev Zamanlayıcı: '$GorevAdi' oturum açılışında $VenvPythonw main.py"
    Write-Host "  [kuru] Masaüstü kısayolu: $MasaustuKisayolu -> http://127.0.0.1:$port/"
} else {
    Stop-Bot
    try {
        $kullanici = "$env:USERDOMAIN\$env:USERNAME"
        $eylem = New-ScheduledTaskAction -Execute $VenvPythonw -Argument "`"$(Join-Path $Kok 'main.py')`"" -WorkingDirectory $Kok
        $tetik = New-ScheduledTaskTrigger -AtLogOn -User $kullanici
        $gorevAyari = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
            -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
        $kim = New-ScheduledTaskPrincipal -UserId $kullanici -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $GorevAdi -Action $eylem -Trigger $tetik -Settings $gorevAyari -Principal $kim -Force | Out-Null
        if (Test-Path $BaslangicKisayolu) { Remove-Item $BaslangicKisayolu }
        Write-Tamam 'Görev Zamanlayıcı görevi oluşturuldu'
    } catch {
        Write-Uyari "Görev Zamanlayıcı kullanılamadı ($($_.Exception.Message)); Başlangıç klasörü kullanılıyor."
        $kabuk = New-Object -ComObject WScript.Shell
        $kisayol = $kabuk.CreateShortcut($BaslangicKisayolu)
        $kisayol.TargetPath = $VenvPythonw
        $kisayol.Arguments = "`"$(Join-Path $Kok 'main.py')`""
        $kisayol.WorkingDirectory = $Kok
        $kisayol.Save()
        Write-Tamam 'Başlangıç klasörüne kısayol eklendi'
    }
    [IO.File]::WriteAllText($MasaustuKisayolu, "[InternetShortcut]`r`nURL=http://127.0.0.1:$port/`r`n")
    Write-Tamam 'Masaüstüne "Mail Raporu" kısayolu eklendi'
}

# 8) Başlat
Write-Baslik '8/8 Başlatma'
if ($KuruCalisma) {
    Write-Host '  [kuru] Bot başlatılacak ve tarayıcıda açılacaktı.'
    Write-Tamam 'Kuru çalışma bitti.'
    exit 0
}
Start-Bot
Start-Sleep -Seconds 5
$adres = "http://127.0.0.1:$port/"
Start-Process $adres
$cevap = Read-Host 'İlk raporu şimdi üretmek ister misiniz? (E/H)'
if ($cevap -match '^[eE]') {
    try {
        Invoke-WebRequest -Uri "${adres}simdi-calistir" -Method Post -UseBasicParsing -MaximumRedirection 0 -ErrorAction SilentlyContinue | Out-Null
        Write-Tamam 'Rapor hazırlanıyor; birkaç dakika içinde Telegram''a gelecek.'
    } catch { Write-Uyari 'Rapor başlatılamadı; arayüzdeki "Şimdi rapor üret" düğmesini kullanın.' }
}
Write-Host ''
Write-Tamam "Kurulum tamamlandı. Raporlar her gün $(Get-RaporSaatleri) saatlerinde gelecek."
