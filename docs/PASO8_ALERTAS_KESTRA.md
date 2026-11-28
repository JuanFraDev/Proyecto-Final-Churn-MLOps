# Paso 8 — Persistencia de alertas y monitoreo mediante Kestra

## Qué se demuestra

- Se verifica que cada lote haya terminado, sin duplicados ni fallback.
- Se actualiza `MONITOREO.METRICAS_INFERENCIA_LOTE` y se registra un estado de alerta en `MONITOREO.ALERTAS_DERIVA_LOTE` mediante operaciones `MERGE`.
- Los lotes 1–5 se marcan `REFERENCIA` y no se comparan consigo mismos.
- Se comparan los lotes 6–8 con la referencia 1–5, mediante PSI por cada variable inspeccionada (`CONTRACT`, `TENURE_MONTHS`, `MONTHLY_CHARGES`), chi-cuadrado para categorías y KS para numéricas.
- La alerta aparece en el `body` de la ejecución Kestra, y en los logs del subflujo. Ninguna acción cambia el Champion ni realiza reentrenamiento.

## Criterios (demostración / umbrales no calibrados para producción)

| Indicador | Umbral | Ventana | Severidad | Destinatario | Acción |
|---|---|---|---|---|---|
| CONTRACT | PSI >= 0.20 y chi-cuadrado p < .01 | Un lote vs 1–5 | Alta | Equipo de datos | Revisar distribución y validar datos; no promover por defecto |
| TENURE_MONTHS | PSI >= .25, KS D >= .20 y p < .01 | Un lote | Alta | Equipo de datos | Inspeccionar captura/ingesta; evaluar impacto al llegar etiquetas |
| MONTHLY_CHARGES | PSI >= .25, KS D >= .20 y p < .01 | Un lote | Alta | Equipo de datos | Inspeccionar anomalías de cargos |

Los lotes 1–5 son una **referencia sintética procedente del holdout**, NO el conjunto de entrenamiento original. Para ajustarse por completo al criterio del PSet #4 debe añadirse comparación contra el entrenamiento original, sin fuga de datos.

## Instalación local

1. Extraer el ZIP dentro de `CienciaDeDatos`, combinando `proyecto_final`.
2. En Snowsight ejecutar `docs/sql/08_alertas_deriva.sql` como roles indicados; `PSET4_BATCH_ROLE` recibirá privilegios de escritura únicamente en dos tablas agregadas.
3. En PowerShell conservar los Compose anteriores y agregar `docker-compose.monitoreo.yml`:

```powershell
$COMPOSE = @(
 '-f','docker-compose.yml',
 '-f','docker-compose.reutilizar.yml',
 '-f','docker-compose.orquestacion.yml',
 '-f','docker-compose.api.yml',
 '-f','docker-compose.batch.yml',
 '-f','docker-compose.dashboard.yml',
 '-f','docker-compose.monitoreo.yml'
)
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build monitor_worker
docker compose @COMPOSE exec notebook python -c "import urllib.request; print(urllib.request.urlopen('http://monitor_worker:8765/health',timeout=5).read().decode())"
```

4. Importar primero `kestra/flows/monitoreo.yml` como subflujo `pset2.churn.monitoreo`.
5. Ejecutar manualmente `monitoreo` con `lote_id=6` y después `lote_id=7`. Revisar `Logs` y `Outputs`.
6. Ejecutar `docs/sql/08_validar_alertas.sql` en Snowsight; para tener las ocho filas **crear una ejecución del monitoreo para cada lote**. Se puede usar el flujo padre `produccion_lotes_monitoreado.yml`, que reutiliza las predicciones existentes (comportamiento idempotente probado antes) y ejecuta monitoreo tras cada lote. Verifica que el lote 6 sea el único con alerta; si aparecen falsas alarmas, documentarlas y revisar umbrales.

**No ejecutar simultáneamente** `produccion_lotes` y `produccion_lotes_monitoreado`: podrían competir por los mismos trabajos. El segundo flujo depende de la idempotencia del scoring.

## Limitaciones y pendientes

- No medir tasas de HTTP 4xx/5xx utilizando únicamente predicciones persistidas; instrumentar acceso para todos los requests.
- El análisis y las etiquetas son simulados; no representan semanas verdaderas de producción.
- El worker expone solo trabajos predefinidos y requiere token local; no publica puertos al host.
- Las pruebas unitarias no equivalen a una ejecución en Snowflake real.
- En tablas estándar de Snowflake, `PRIMARY KEY` es informativa y no evita duplicados concurrentes. El worker serializa solicitudes dentro del proceso; para robustez multiinstancia, usar control de concurrencia global o carga transaccional.
- Reentrenamiento supervisado y reglas de aprobación/rollback quedan para el siguiente paso.
