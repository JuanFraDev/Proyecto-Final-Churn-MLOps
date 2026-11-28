# Completa dependencias del Compose unificado utilizando archivos LOCALES ya probados.
# No imprime valores secretos y no elimina proyectos/volúmenes anteriores.
$ErrorActionPreference = "Stop"
$base = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$dest = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$p2 = Join-Path $base "PSet2_churn_inicio\pset_2"
$p3 = Join-Path $base "pset_3"
if (-not (Test-Path $p2)) { throw "No existe carpeta PSet2: $p2" }
if (-not (Test-Path $p3)) { throw "No existe carpeta PSet3: $p3" }

function Copia-Local($source,$target) {
  if (-not (Test-Path $source)) { Write-Warning "Falta archivo origen: $source"; return }
  if (Test-Path $target) { Write-Host "Ya existe: $target (no se reemplaza)"; return }
  Copy-Item -LiteralPath $source -Destination $target -Force
  Write-Host "Copiado: $target"
}
# Reutilizar exactamente los Dockerfile que funcionaron en los PSets anteriores.
Copia-Local (Join-Path $p3 'Dockerfile.mlflow') (Join-Path $dest 'Dockerfile.mlflow')
Copia-Local (Join-Path $p3 'Dockerfile.notebook') (Join-Path $dest 'Dockerfile.notebook')
Copia-Local (Join-Path $p3 'requirements.txt') (Join-Path $dest 'requirements.txt')

# Configuración sensible: solo dentro del equipo; proyecto_final/.gitignore debe excluirlos.
Copia-Local (Join-Path $p2 '.env.snowflake') (Join-Path $dest '.env.snowflake')
Copia-Local (Join-Path $p2 '.env.dbt') (Join-Path $dest '.env.dbt')

# Archivo de clave para dbt/Spark. Nunca incluirlo en Git.
$keySrc = Join-Path $p2 'secrets\snowflake_private_key.pem'
$keyDestFolder = Join-Path $dest 'secrets'
New-Item -ItemType Directory -Force -Path $keyDestFolder | Out-Null
Copia-Local $keySrc (Join-Path $keyDestFolder 'snowflake_private_key.pem')

# Crear .env combinando las variables de ambos proyectos; no mostrar valores.
$envDest = Join-Path $dest '.env'
if (-not (Test-Path $envDest)) {
  $envSources = @( (Join-Path $p2 '.env'), (Join-Path $p3 '.env') )
  $lines = New-Object System.Collections.Generic.List[string]
  $names = @{}
  foreach ($file in $envSources) {
    if (-not (Test-Path $file)) { Write-Warning "Falta $file"; continue }
    foreach ($line in (Get-Content -LiteralPath $file)) {
      if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=') {
        $name = $matches[1]
        if (-not $names.ContainsKey($name)) { $names[$name]=$true; $lines.Add($line) }
        else { Write-Host "Variable duplicada revisable: $name (conservada la primera)" }
      }
    }
  }
  if ($lines.Count -gt 0) {
    [System.IO.File]::WriteAllLines($envDest,$lines,[System.Text.UTF8Encoding]::new($false))
    Write-Host 'Creado archivo local .env (valores no mostrados)'
  } else { Write-Warning 'No se pudo componer .env; revisar .env.example.' }
} else { Write-Host '.env existente; no se reemplaza' }

# Preflight sin exponer secreto alguno
Write-Host "`nArchivos indispensables:"
$required = @('Dockerfile.mlflow','Dockerfile.notebook','requirements.txt','.env','.env.snowflake','.env.dbt','dbt\Dockerfile','spark\Dockerfile','secrets\snowflake_private_key.pem','kestra\flows\ingesta.yml')
foreach ($r in $required) {
  if (Test-Path (Join-Path $dest $r)) { Write-Host "[OK] $r" }
  else { Write-Warning "[FALTA] $r" }
}
Write-Host "`nATENCION: antes de iniciar un Compose que reutiliza volúmenes antiguos, detener ambos stacks originales SIN -v."
Write-Host 'Ejecuta desde proyecto_final: docker compose config -q'
Write-Host 'No ejecutes docker compose down -v.'
