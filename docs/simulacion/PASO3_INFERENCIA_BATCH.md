# PSet4 — Paso 3: inferencia batch de ocho lotes

## Alcance

- Fuente **exclusiva**: `PSET2_CHURN.OPERACION.ENTRADAS_LOTE_SIMULADO` y su manifiesto `LOTES_SIMULADOS`.
- **Sin etiquetas**: el worker NO abre `etiquetas_reservadas.csv` ni lee `CHURN_FLAG` de la OBT.
- Un modelo **champion**, versión **1**, servido por la API; si entra en respaldo, se detiene.
- La API persiste una predicción por petición en `OPERACION.PREDICCIONES`; el worker agrega
  `LOTE_ID` y metadatos a `OPERACION.PREDICCIONES_LOTE_SIMULADO`.
- Fechas y deriva **artificiales**; los 1409 clientes provienen del test ya utilizado en PSet3.

## Antes de ejecutar

1. Mantener activos Docker, Kestra, API, MLflow, Snowflake, el `batch_worker` y los volúmenes previos.
2. Aplicar `docs/sql/crear_resultados_batch.sql` en Snowflake (primero con SYSADMIN, luego SECURITYADMIN).
3. Comprobar que el staging contiene ocho lotes / 1409 clientes distintos.
4. Asegurarse de que NO hay otra ejecución del pipeline batch ni un cambio de alias en MLflow.
5. El servicio HTTP interno de Kestra usa el `PIPELINE_JOB_TOKEN` configurado en la etapa anterior.

## Docker Compose y comprobaciones

PowerShell desde `proyecto_final`:

```powershell
$COMPOSE = @(
  '-f', 'docker-compose.yml',
  '-f', 'docker-compose.reutilizar.yml',
  '-f', 'docker-compose.orquestacion.yml',
  '-f', 'docker-compose.api.yml',
  '-f', 'docker-compose.batch.yml'
)
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build batch_worker

docker compose @COMPOSE exec notebook python -c "import urllib.request; print(urllib.request.urlopen('http://batch_worker:8765/health',timeout=5).read().decode())"
```

Esperado: `{"status":"ready","worker":"batch"}`.

## Prueba controlada: solo lote 1

```powershell
# Solo valida estructura en Snowflake; no realiza inferencia
# y no necesita el servicio de scoring:
docker compose @COMPOSE exec notebook python -m simulacion.puntuar_lotes --lote-id 1 --dry-run

# Realiza exactamente las 177 inferencias del primer lote.
docker compose @COMPOSE exec notebook python -m simulacion.puntuar_lotes --lote-id 1
```

Después ejecutar las consultas del archivo `docs/sql/verificar_predicciones_batch.sql`.

## Ejecutar los ocho lotes desde Kestra

Entrar en `Flows > pset2.churn > produccion_lotes > Execute`.
El YAML está en `kestra/flows/produccion_lotes.yml`. Si aún no aparece, crearlo manualmente
con su contenido y guardar. No activar un trigger automático durante esta prueba.

El lote 1 ya completado se **omite**; se procesan los otros siete.
Kestra marca `SUCCESS` únicamente cuando sus peticiones al worker devuelven 200.

Esperado al concluir:

- Ocho tareas de lotes y tarea `verificar_todos` en `SUCCESS`.
- 1409 predicciones vinculadas a lotes, 1409 IDs de cliente únicos.
- `RESPALDOS = 0`, una sola versión de Champion, datos de fuente sin etiquetas.
- Resultados de probabilidad / tiempo y trazabilidad de la tabla de predicciones de API.

## Evidencias y monitoreo

Guardar capturas de Gantt/Logs/Outputs y de las consultas de `verificar_predicciones_batch.sql`
en `docs/evidencias/`, más el resumen `docs/simulacion/lotes_resumen.csv`.
**No calcular todavía precisión, recall, F1, ni entrenar un challenger con etiquetas no liberadas.**
Después calcularemos deriva en las características/score sin etiquetas, y posteriormente simularemos la liberación de etiquetas.

## Alcance de la idempotencia

El worker omite clientes que YA están vinculados en la tabla de lotes y comprueba duplicados.
Sin embargo, las inserciones de la API y de la tabla de lote son dos transacciones distintas;
si hay una caída **después** de que la API guarde la predicción pero **antes** de que el worker la vincule,
una reejecución podría generar una predicción adicional en `OPERACION.PREDICCIONES`.
Para garantizar idempotencia fuerte antes de producción real se necesita un identificador de solicitud
estable y lógica atómica de deduplicación/conciliación. No usar este laboratorio como servicio real.

## Seguridad y costos

No publicar `.env`, `.env.snowflake`, `.env.dbt`, claves privadas, `PIPELINE_JOB_TOKEN`
ni archivos JSONL/etiquetas privadas de `artifacts/`.
La API no tiene autenticación de usuario externo: está limitada a localhost y la red local Docker.
1409 llamadas a la API producen escrituras en Snowflake y pueden consumir crédito; verificar gasto.

## Pruebas locales sin conectarse a Snowflake

```powershell
docker compose @COMPOSE exec notebook python -m unittest simulacion.test_puntuar_lotes -v
```
