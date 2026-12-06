$SiteDir = $PSScriptRoot
$PythonExe = "C:\Users\Garrysan\AppData\Local\Programs\Python\Python313\python.exe"
$CloudflaredExe = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
$LogFile = Join-Path $SiteDir "tunnel.log"
$UrlFile = Join-Path $SiteDir "public_url.txt"

$Host.UI.RawUI.WindowTitle = "StopHap.tv — Сервер и публикация Cloudflare"
Set-Location $SiteDir

function Test-LocalServer {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8080/" -UseBasicParsing -TimeoutSec 2
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

Write-Host "=== StopHap.tv: запуск локального сервера ===" -ForegroundColor Cyan
if (-not (Test-LocalServer)) {
    Start-Process -FilePath $PythonExe -ArgumentList "server.py" -WorkingDirectory $SiteDir -WindowStyle Hidden
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        if (Test-LocalServer) { break }
    }
}

if (Test-LocalServer) {
    Write-Host "Локальный сайт работает: http://127.0.0.1:8080/" -ForegroundColor Green
    Write-Host "Админка:               http://127.0.0.1:8080/admin" -ForegroundColor Green
} else {
    Write-Host "Ошибка: не удалось запустить локальный сервер на порту 8080." -ForegroundColor Red
    pause
    exit 1
}

Write-Host ""
Write-Host "=== Публикация через Cloudflare Tunnel ===" -ForegroundColor Cyan

while ($true) {
    if (Test-Path $LogFile) { Remove-Item $LogFile -Force -ErrorAction SilentlyContinue }

    $proc = Start-Process -FilePath $CloudflaredExe `
        -ArgumentList "tunnel", "--protocol", "http2", "--edge-ip-version", "4", "--url", "http://127.0.0.1:8080", "--logfile", $LogFile `
        -WorkingDirectory $SiteDir -NoNewWindow -PassThru

    $foundUrl = $false
    while (-not $proc.HasExited) {
        if (-not $foundUrl -and (Test-Path $LogFile)) {
            $content = Get-Content $LogFile -Raw -ErrorAction SilentlyContinue
            if ($content -match 'https://[a-z0-9-]+\.trycloudflare\.com') {
                $url = $Matches[0]
                $foundUrl = $true
                @(
                    "StopHap.tv — активная публичная ссылка",
                    "Сайт:    $url/",
                    "Админка: $url/admin",
                    "Обновлено: $(Get-Date -Format 'dd.MM.yyyy HH:mm:ss')"
                ) | Set-Content -Path $UrlFile -Encoding UTF8

                Write-Host ""
                Write-Host "======================================================" -ForegroundColor Green
                Write-Host "  САЙТ ОПУБЛИКОВАН В ИНТЕРНЕТЕ:" -ForegroundColor Green
                Write-Host "  $url/" -ForegroundColor Yellow
                Write-Host "  Админка: $url/admin" -ForegroundColor Yellow
                Write-Host "  (Ссылка также сохранена в public_url.txt)" -ForegroundColor Gray
                Write-Host "======================================================" -ForegroundColor Green
            }
        }
        Start-Sleep -Seconds 2
    }

    Write-Host "Туннель остановлен (код $($proc.ExitCode)). Повтор через 10 сек..." -ForegroundColor DarkYellow
    Start-Sleep -Seconds 10
}
