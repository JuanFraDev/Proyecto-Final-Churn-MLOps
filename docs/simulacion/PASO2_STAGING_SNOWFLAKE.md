# PSet #4 — Paso 2: staging de ocho lotes en Snowflake

## Alcance exacto

- Fuente: `artifacts/simulacion/lotes/lote_01.jsonl` … `lote_08.jsonl`, generados por `06_simulacion_produccion.ipynb`.
- **1.409 clientes** en ocho lotes (177 + 7×176), orden artificial; fechas ficticias.
- Deriva inducida **solo** en lote 6 (`CONTRACT`; 77 modificaciones; proporción mensual 98,30%).
- **NO** se cargan `CHURN_FLAG` ni `etiquetas_reservadas.csv`, ni se hacen inferencias todavía.
- El holdout fue utilizado previamente en PSet #3; esto es simulación operativa, NO una nueva evaluación independiente.
- El código no cambia OBT, no toca MLflow ni el endpoint `/predecir`.

## A. Ejecutar DDL en Snowflake

1. En Snowflake (Worksheets), abre `docs/sql/crear_staging_lotes.sql`.
2. Ejecuta el bloque `SYSADMIN` para crear tablas en `PSET2_CHURN.OPERACION`.
3. Ejecuta el bloque `SECURITYADMIN` para crear y conceder permisos mínimos al rol `PSET4_BATCH_ROLE`.
4. Termina con los `SELECT COUNT(*)`. Antes de la primera carga se espera 0.

**No uses CREATE OR REPLACE**: perderías datos auditables.

## B. Comprobar los JSONL sin conectarse a Snowflake

En PowerShell, desde `proyecto_final`:

```powershell
$COMPOSE = @('-f','docker-compose.yml','-f','docker-compose.reutilizar.yml','-f','docker-compose.orquestacion.yml','-f','docker-compose.api.yml')
docker compose @COMPOSE exec notebook python -m simulacion.staging_snowflake --root /workspace --dry-run
```

Debe mostrar `8 lotes / 1409 entradas únicas / ... SIN targets`.

## C. Cargar al staging de Snowflake

```powershell
docker compose @COMPOSE exec notebook python -m simulacion.staging_snowflake --root /workspace
```

Resultado esperado: ocho mensajes `[OK] Lote XX staged`, seguidos de `[SUCCESS] Snowflake staging: 8 lotes, 1409 entradas, 1409 IDs únicos. NO se han puntuado.`

La carga usa `MERGE` por lote y compara el hash SHA256 del JSONL con lo que hay en la tabla. Si encuentra una carga parcial o discrepante, **falla deliberadamente** y no sobreescribe datos; conserva la salida del error para diagnóstico. Las PK declaradas en Snowflake estándar son informativas, no se confía en su imposición.

## D. Validación con SYSADMIN

```sql
USE ROLE SYSADMIN;
USE WAREHOUSE PSET2_WH;

SELECT m.LOTE_ID, m.PERIODO_SIMULADO, m.REGISTROS_ESPERADOS,
       COUNT(e.CUSTOMER_ID) AS ENTRADAS_CARGADAS,
       COUNT(DISTINCT e.CUSTOMER_ID) AS CLIENTES_UNICOS,
       ROUND(100.0 * COUNT_IF(e.DATOS:CONTRACT::VARCHAR = 'Month-to-month')
             / NULLIF(COUNT(e.CUSTOMER_ID), 0), 2) AS PCT_MENSUAL,
       m.DERIVA_INDUCIDA, m.REGISTROS_CONTRACT_MODIFICADOS
FROM PSET2_CHURN.OPERACION.LOTES_SIMULADOS m
LEFT JOIN PSET2_CHURN.OPERACION.ENTRADAS_LOTE_SIMULADO e
  ON m.LOTE_ID = e.LOTE_ID
GROUP BY m.LOTE_ID, m.PERIODO_SIMULADO, m.REGISTROS_ESPERADOS,
         m.DERIVA_INDUCIDA, m.REGISTROS_CONTRACT_MODIFICADOS
ORDER BY m.LOTE_ID;

SELECT COUNT(*) AS ENTRADAS,
       COUNT(DISTINCT CUSTOMER_ID) AS CLIENTES_UNICOS,
       COUNT_IF(DATOS:CHURN_FLAG IS NOT NULL) AS ETIQUETAS_FILTRADAS_INDEBIDAMENTE
FROM PSET2_CHURN.OPERACION.ENTRADAS_LOTE_SIMULADO;
```

Se esperan 8 filas, 1409 clientes únicos, `ETIQUETAS_FILTRADAS_INDEBIDAMENTE=0`, y lote 6 ~98.30 % mensual.

## E. Evidencias

Guardar captura de salida de PowerShell y ambos SELECT en `docs/evidencias/` (sin mostrar IDs reales). El programa *solo* stagea entradas; el **Paso 3** agregará el flujo `produccion_lotes.yml` para puntuar cada lote por FastAPI y auditar las respuestas.

**Seguridad:** nunca subas `.env`, archivos `*.pem`, `artifacts/`, ni exportaciones con IDs/etiquetas a GitHub. El staging contiene datos de clientes, aunque sean del dataset público; trátalos como datos operativos del laboratorio.
