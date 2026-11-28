# PSet #4 — Pipeline completo desde una ejecución de Kestra

## Qué agrega este paquete

- `docker-compose.orquestacion.yml`: dos servicios internos `dbt_worker` y `spark_worker` que reutilizan los Dockerfile, archivos y variables originales. **No** publican nuevos puertos al host.
- `orquestacion/worker.py`: HTTP interno autenticado, lista cerrada de tres trabajos (`dbt_run`, `dbt_test`, `spark_obt`). **Sin Docker socket** en los workers, **sin comandos arbitrarios**.
- `kestra/flows/pipeline_completo.yml`: llama a `ingesta_telco_raw` como subflow y espera su resultado; luego ejecuta las transformaciones, tests y Spark, y consulta la OBT.
- `scripts/04_configurar_orquestacion.ps1`: agrega las variables `PIPELINE_JOB_TOKEN` y `PIPELINE_JOB_TOKEN_B64` al `.env` local sin imprimirlas.
- `docs/diagnostico_calidad_confirmado.md`: matriz de calidad basada en los resultados observados.

**No reemplaza** `docker-compose.yml`, `.env`, `.env.snowflake`, ni `ingesta_telco_raw` existente. Es un complemento para desarrollo local. Debe probarse en Docker Desktop antes de darse por operativo. No usar como diseño listo para internet/producción.

## Uso en Windows PowerShell

Desde `C:\Users\Asus\Desktop\Maestria\CienciaDeDatos\proyecto_final`:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\04_configurar_orquestacion.ps1

# Validación sin volcar credenciales
$COMPOSE = @('-f','docker-compose.yml','-f','docker-compose.reutilizar.yml','-f','docker-compose.orquestacion.yml')
docker compose @COMPOSE config -q

# Iniciar nuevos workers y actualizar Kestra con el secreto base64
# No usar down -v, no detener MLflow/PostgreSQL.
docker compose @COMPOSE up -d --build dbt_worker spark_worker kestra

docker compose @COMPOSE ps
```

Comprobar salud (retornos esperados: `{"status":"ready","worker":"dbt"}` y similar para Spark):

```powershell
docker compose @COMPOSE exec kestra python3 -c "import urllib.request;print(urllib.request.urlopen('http://dbt_worker:8765/health',timeout=5).read().decode())"
```

**Nota:** La imagen de Kestra puede no incluir Python. Si falla la prueba anterior por falta de `python3`, verifica conectividad desde notebook (que sí tiene Python):

```powershell
docker compose @COMPOSE exec notebook python -c "import urllib.request;print(urllib.request.urlopen('http://dbt_worker:8765/health',timeout=5).read().decode())"
docker compose @COMPOSE exec notebook python -c "import urllib.request;print(urllib.request.urlopen('http://spark_worker:8765/health',timeout=5).read().decode())"
```

## En Kestra

1. Abre `http://localhost:8080` → **Flows** → namespace `pset2.churn`.
2. Si no aparece `pipeline_completo`, abre **Create Flow** y pega el contenido de `kestra/flows/pipeline_completo.yml`. Guarda el flow. El servidor normalmente carga el flujo desde `--flow-path` al reiniciarse.
3. No debe haber otra ejecución activa de `ingesta_telco_raw` (usa `TRUNCATE RAW`).
4. Ejecuta **pipeline_completo** manualmente.
5. Comprueba `SUCCESS` en `ingesta_raw`, `dbt_run`, `dbt_test`, `spark_obt`, `verificar_obt`.
6. Conserva capturas de Gantt, Logs, `Outputs` de `verificar_obt`, y resultados SQL Snowflake.

## Diagnóstico si falla

```powershell
docker compose @COMPOSE logs --tail=100 dbt_worker
docker compose @COMPOSE logs --tail=100 spark_worker
docker compose @COMPOSE logs --tail=100 kestra
```

Un 403 indica que el token del worker y el secreto de Kestra no coinciden; revisa `.env` de manera privada. Un 409 indica una ejecución concurrente del mismo worker. Un HTTP 500 significa que el comando dbt/Spark falló y **Kestra debe marcar el paso fallido**.

## Advertencias operativas

- La ingesta original **trunca RAW** antes de copiar: si falla la copia, RAW podría quedar temporalmente vacía. Evita ejecuciones concurrentes, y planifica carga atómica como mejora.
- No agregues un trigger automático a `pipeline_completo` hasta validar el flujo, ni dejes activo un trigger independiente que pueda solaparse. El flujo original tiene un trigger semanal.
- La tarea final usa `PSET2_SPARK_ROLE`, dueño previsto de la tabla OBT. Si la consulta falla por permisos, comprueba que el servicio `PSET2_KESTRA_SVC` tiene asignado ese rol y que conserva USAGE/SELECT sobre la OBT; otorga únicamente los privilegios mínimos si fuese necesario.
- La identidad del modelo `champion` de MLflow no cambia durante esta etapa.
- El sistema aplica un mecanismo interno de autorización mediante token; no exponer endpoints de los workers al host ni a internet. Para producción usar un runner aislado y un almacén de secretos real.
- El flujo orquesta realmente los jobs desde Kestra pero dbt/Spark corren en contenedores persistentes preparados, no como tareas efímeras nuevas por ejecución.
