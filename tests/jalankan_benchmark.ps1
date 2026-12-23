# Menjalankan stress test penuh untuk 1 sampai 4 replika, masing-masing 3 kali (sekitar 27 menit).
# Jalankan: powershell -ExecutionPolicy Bypass -File tests\jalankan_benchmark.ps1
# Tutup browser dan aplikasi berat lain dulu supaya angkanya tidak terganggu.
param(
    [int[]]$Replika = @(1, 2, 3, 4),
    [int]$Ulang = 3
)

Set-Location (Split-Path $PSScriptRoot -Parent)

foreach ($n in $Replika) {
    docker compose up -d --wait --scale backend=$n
    Start-Sleep -Seconds 5

    foreach ($ke in 1..$Ulang) {
        $label = "${n}replika_run$ke"
        "=== $label  $(Get-Date -Format 'HH:mm:ss')"
        $argumen = "compose run --rm -e LABEL=$label k6 run -q /scripts/stress_test.js"
        $k6 = Start-Process docker -ArgumentList $argumen -NoNewWindow -PassThru -RedirectStandardOutput "tests\hasil\$label.txt"

        # catat pemakaian CPU saat beban sedang di puncak
        Start-Sleep -Seconds 85
        docker stats --no-stream --format "{{.Name}}  cpu={{.CPUPerc}}  mem={{.MemUsage}}" |
            Sort-Object | Set-Content "tests\hasil\${label}_cpu.txt" -Encoding utf8

        $k6.WaitForExit()
        Get-Content "tests\hasil\$label.txt"
        Start-Sleep -Seconds 10
    }
}

python tests\rekap_k6.py
