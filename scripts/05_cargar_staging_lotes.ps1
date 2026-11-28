# Ejecutar desde la raíz de proyecto_final.
# No guarda claves ni imprime variables de entorno.
$ErrorActionPreference = 'Stop'
$COMPOSE = @('-f','docker-compose.yml','-f','docker-compose.reutilizar.yml','-f','docker-compose.orquestacion.yml','-f','docker-compose.api.yml')
Write-Host '[1/2] Validando JSONL local (sin conexión a Snowflake)...'
docker compose @COMPOSE exec notebook python -m simulacion.staging_snowflake --root /workspace --dry-run
if ($LASTEXITCODE -ne 0) { throw 'Dry-run falló. No se realizará carga.' }
Write-Host '[2/2] Cargando staging en Snowflake (sin CHURN_FLAG)...'
docker compose @COMPOSE exec notebook python -m simulacion.staging_snowflake --root /workspace
if ($LASTEXITCODE -ne 0) { throw 'Carga falló. Conserva el mensaje para diagnóstico.' }
Write-Host '[OK] Revisa con los SELECT del archivo docs/simulacion/PASO2_STAGING_SNOWFLAKE.md'
