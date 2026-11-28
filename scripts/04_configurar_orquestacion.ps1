# Genera un token local para las APIs internas de ejecución; no imprime credenciales.
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $project '.env'
if (-not (Test-Path -LiteralPath $envFile)) { throw 'No se encuentra .env en proyecto_final.' }
$lines = Get-Content -LiteralPath $envFile
$existing = @{}
foreach ($line in $lines) {
  if ($line -match '^([A-Za-z_][A-Za-z0-9_]*)=') { $existing[$matches[1]] = $line.Substring($matches[1].Length + 1) }
}
if ($existing.ContainsKey('PIPELINE_JOB_TOKEN') -and $existing.ContainsKey('PIPELINE_JOB_TOKEN_B64')) {
  Write-Host '[OK] Token de orquestación ya configurado. No se cambió.'
  exit 0
}
if ($existing.ContainsKey('PIPELINE_JOB_TOKEN')) {
  $token = $existing['PIPELINE_JOB_TOKEN']
} else {
  $bytes = New-Object byte[] 32
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  $token = -join ($bytes | ForEach-Object { $_.ToString('x2') })
  [System.IO.File]::AppendAllText($envFile, "`nPIPELINE_JOB_TOKEN=$token`n", (New-Object System.Text.UTF8Encoding($false)))
}
if (-not $existing.ContainsKey('PIPELINE_JOB_TOKEN_B64')) {
  $b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($token))
  [System.IO.File]::AppendAllText($envFile, "PIPELINE_JOB_TOKEN_B64=$b64`n", (New-Object System.Text.UTF8Encoding($false)))
}
Write-Host '[OK] Token interno generado/configurado en .env (no visible).'
Write-Host '[ATENCION] .env y secrets/ NO deben versionarse en Git.'
