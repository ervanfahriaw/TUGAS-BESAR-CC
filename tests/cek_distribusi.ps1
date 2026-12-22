# Mengirim beberapa request lalu menghitung kontainer mana yang menjawab.
# Jalankan: powershell -ExecutionPolicy Bypass -File tests\cek_distribusi.ps1
param(
    [int]$Jumlah = 30,
    [string]$Url = "http://localhost:8080/health"
)

$hitung = @{}
for ($i = 1; $i -le $Jumlah; $i++) {
    try {
        $respons = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        $id = $respons.Headers["X-Handled-By"]
    }
    catch {
        $id = "gagal"
    }
    "{0,3}. X-Handled-By: {1}" -f $i, $id
    $hitung[$id] = 1 + $hitung[$id]
}

""
"Pembagian $Jumlah request:"
$hitung.GetEnumerator() | Sort-Object Name | ForEach-Object { "  {0}  {1}x" -f $_.Name, $_.Value }
