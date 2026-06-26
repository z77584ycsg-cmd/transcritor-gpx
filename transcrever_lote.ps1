param(
    [string]$Pasta = "."
)

$audios = Get-ChildItem -Path $Pasta -Filter *.m4a

$ok = 0
$falhas = @()

foreach ($audio in $audios) {
    $gpx = Join-Path $audio.DirectoryName ($audio.BaseName + ".gpx")

    if (-not (Test-Path $gpx)) {
        Write-Host "PULADO (sem GPX): $($audio.Name)" -ForegroundColor Yellow
        $falhas += $audio.Name
        continue
    }

    Write-Host "Transcrevendo: $($audio.Name)..." -ForegroundColor Cyan
    try {
        python transcritor.py --audio $audio.FullName --gpx $gpx --model medium
        if ($LASTEXITCODE -ne 0) {
            throw "transcritor saiu com codigo $LASTEXITCODE"
        }
        Write-Host "OK: $($audio.Name)" -ForegroundColor Green
        $ok++
    }
    catch {
        Write-Host "FALHOU: $($audio.Name) -> $_" -ForegroundColor Red
        $falhas += $audio.Name
    }
}

Write-Host "`n--- RESUMO ---"
Write-Host "Sucesso: $ok"
Write-Host "Falhas: $($falhas.Count)"
if ($falhas.Count -gt 0) {
    $falhas | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
}