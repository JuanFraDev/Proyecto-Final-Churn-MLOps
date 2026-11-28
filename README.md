# Churn Telco — Proyecto Final MLOps (PSet #4)

Sistema **académico y local** para predecir abandono de clientes de telecomunicaciones y demostrar un ciclo MLOps: **ingesta → calidad y transformación → entrenamiento y registro → inferencia → monitoreo → reentrenamiento controlado y aprobación humana**.

> **Alcance:** se trabaja con el conjunto Telco Churn de 7.043 clientes y con **ocho lotes y fechas sintéticas** derivados del holdout original. Esto permite ensayar procesos operativos, pero **no constituye producción real**, datos longitudinales observados ni evidencia de beneficio económico real. Las etiquetas de abandono se mantienen separadas de los datos enviados a inferencia por lotes.

## 1. Objetivo de negocio

Identificar clientes con mayor probabilidad de abandono para **priorizar una evaluación de contacto** por parte del equipo de retención. El modelo produce una probabilidad, la versión utilizada y una decisión sugerida; **no ejecuta acciones comerciales automáticamente**. Los costos y ahorros incluidos en el proyecto son **hipotéticos**, no resultados de campañas reales.

## 2. Arquitectura

```mermaid
flowchart TD
    CSV[Telco Churn / CSV] --> K[Kestra: ingesta]
    K --> R[Snowflake RAW]
    R --> B[dbt Bronze]
    B --> S[dbt Silver]
    S --> G[dbt Gold / Star Schema]
    G --> SP[Spark]
    SP --> O[Snowflake OBT]
    O --> N[Jupyter / scikit-learn]
    N --> M[MLflow Tracking + Registry]
    M --> A[FastAPI: champion y respaldo]
    A --> P[Snowflake: predicciones y lotes]
    P --> MON[Monitoreo: operación y deriva]
    MON --> ET[Etiquetas simuladas liberadas]
    ET --> DIS[Kestra: disparador]
    DIS --> RE[Reentrenamiento controlado]
    RE --> HUM[Pausa / revisión humana]
    HUM --> M
```

**Tecnologías:** Docker Compose, Kestra, Snowflake, dbt, Apache Spark, Python/scikit-learn, MLflow, FastAPI, pytest y GitHub Actions. El tablero de monitoreo utiliza una aplicación local en `tablero/`.

## 3. Evidencias verificadas en el entorno del proyecto

| Aspecto | Resultado observado |
|---|---|
| Snapshot | 7.043 clientes; 1.869 abandonos (26,54 %) |
| Calidad | 11 `TOTAL_CHARGES` faltantes; 0 IDs duplicados; 0 discrepancias observadas de abandono y antigüedad RAW vs OBT |
| dbt | 6 modelos y 36 pruebas exitosas en la ejecución integrada |
| Gold | `DIM_CUSTOMER`: 7.043; `DIM_CONTRACT`: 24; `DIM_SERVICES`: 322; hechos: 7.043 |
| Spark/OBT | 7.043 registros, 7.043 IDs únicos, 1.869 abandonos, 11 cargos faltantes |
| Holdout PSet #3 | 1.409 clientes reservados; AP Champion v1 ≈ 0,661415 |
| Simulación | 8 lotes, 1.409 predicciones vinculadas, sin duplicados ni pendientes en la comprobación final |
| Monitoreo | Deriva de `CONTRACT` en lote 6; comparación de 8 lotes y métricas con etiquetas liberadas |
| Reentrenamiento | 5.634 filas originales de train + 881 filas etiquetadas de lotes 1–5; evaluación exclusiva en lote 6 (176) |
| Comparación en lote 6 | AP Champion v1 = 0,592460; AP Challenger reentrenado v4 = 0,594342; ΔAP = +0,001882 |
| Gobierno del modelo | **Champion v1 preservado; Challenger v4 rechazado** tras revisión humana en Kestra y registro en MLflow |
| CI publicado | Workflow de construcción y pruebas de contrato de FastAPI ejecutado exitosamente; no equivale a CI integral de Snowflake/Kestra |

Las observaciones proceden de ejecuciones documentadas del proyecto, **no de una reproducción recién realizada desde un clon limpio**. Las versiones y resultados del Registry pueden variar en instalaciones nuevas.

## 4. Modelo dimensional y calidad de datos

- **Grano:** una fila de hechos por cliente del **único snapshot** de negocio disponible. `INGESTED_AT` es fecha técnica, no fecha de abandono.
- `GOLD.DIM_CUSTOMER`: clave de cliente.
- `GOLD.DIM_CONTRACT`: combinaciones de contrato, facturación y pago.
- `GOLD.DIM_SERVICES`: combinaciones de servicios contratados.
- `GOLD.FACT_CUSTOMER_CHURN`: una fila por cliente, enlazada con las tres dimensiones.

Consulta el [diagrama dimensional](docs/modelo_dimensional.png), su [explicación del grano](docs/modelo_dimensional.md), el [diagnóstico de calidad](docs/diagnostico_calidad_confirmado.md), los [tests dbt](dbt/models/) y las [comprobaciones SQL](docs/sql/validar_star_schema.sql).

## 5. Machine Learning y gobierno del modelo

Las etapas `notebooks/01_eda.ipynb` a `05_seleccion.ipynb` documentan EDA, ingeniería de variables, baselines, candidatos, tuning y selección. Las transformaciones de features se incorporan al pipeline de entrenamiento para evitar ajustar imputaciones y codificaciones sobre el holdout. Se añaden indicadores como `MONTHLY_NEW_CUSTOMER` y `SERVICE_BUNDLE_COUNT`; `CUSTOMER_ID`, `INGESTED_AT` y `CHURN_FLAG` no forman parte de los predictores.

La regresión logística fue seleccionada como Champion por interpretabilidad y desempeño cercano a HistGradientBoosting bajo la regla del proyecto. El modelo de prueba con LLM sobre 20 ejemplos es **exploratorio** y no comparable como estimación de generalización.

**MLOps y promoción:** MLflow almacena experimentos, métricas, artefactos y versiones. El alias `champion` alimenta FastAPI; `challenger` es un candidato sujeto a revisión. El PSet #4 incluye controles para impedir promociones automáticas si no se supera la puerta técnica, una demostración de rollback aislado sin reconstrucción de Docker y una compuerta de aprobación/rechazo humano en Kestra.

En el ensayo documentado, el reentrenamiento con los lotes 1–5 etiquetados mejoró la AP del lote 6 en **0,001882**, insuficiente para la puerta técnica, y elevó ligeramente el costo hipotético. Se registró como **Challenger v4 rechazado**; el **Champion v1** continuó atendiendo la API principal. El cambio de alias de la demostración se hizo únicamente en la API aislada.

Documentación extendida: `docs/gobierno/` (pasos 10–15) y `docs/PASO9_REENTRENAMIENTO_CONTROLADO.md`.

## 6. Organización del repositorio

```text
.github/workflows/  CI de FastAPI
api/                API, esquemas, registro en Snowflake y respaldo
artifacts/          artefactos locales ignorados por Git
dbt/                Bronze, Silver, Gold y tests
docs/               SQL, métricas agregadas, diagramas y evidencias
gobierno/           worker y lógica de reentrenamiento / disparador
kestra/flows/       flujos de ingesta, producción, monitoreo y revisión
monitoreo/          métricas, alertas y worker
notebooks/          EDA, features, entrenamiento y simulación
orquestacion/       workers internos para dbt y Spark
scripts/            configuración y ensayos reproducibles
simulacion/         lotes y scoring batch
spark/              construcción de la OBT
src/                pipelines ML y gobierno
tablero/            panel local de monitoreo
tests/              pruebas unitarias, contrato y gobierno
```

## 7. Requisitos y preparación local

1. **Docker Desktop** (con Compose y recursos suficientes), **Git** y **PowerShell** en Windows.
2. Acceso a una cuenta de **Snowflake** con base, warehouse, roles y grants del proyecto. Los scripts existentes dependen de esa infraestructura externa; un clon limpio **no** crea automáticamente todas las autorizaciones y objetos de Snowflake.
3. Variables de entorno locales en `.env`, `.env.snowflake`, `.env.dbt` y, cuando aplique, clave privada bajo `secrets/`. **Nunca publicar su contenido**. Partir de [.env.example](.env.example) y consultar [README_ETAPA2.md](README_ETAPA2.md) para los preparativos históricos.
4. Para **reutilizar** el Registry y datos previos, confirmar la existencia de los volúmenes Docker originales. **No usar `docker compose down -v`**: eliminaría el estado persistente.

> Las instrucciones que siguen están verificadas para el entorno del proyecto con los volúmenes y credenciales ya preparados. **No** afirman reproducibilidad automática desde cero sin Snowflake ni un Registry previamente poblado.

### 7.1. Compose base y extensiones

Los archivos Compose están separados por responsabilidad. En PowerShell, desde la raíz del proyecto:

```powershell
$COMPOSE = @(
  '-f', 'docker-compose.yml',
  '-f', 'docker-compose.reutilizar.yml',
  '-f', 'docker-compose.orquestacion.yml',
  '-f', 'docker-compose.api.yml',
  '-f', 'docker-compose.batch.yml',
  '-f', 'docker-compose.monitoreo.yml',
  '-f', 'docker-compose.dashboard.yml',
  '-f', 'docker-compose.gobierno.yml',
  '-f', 'docker-compose.disparador.yml',
  '-f', 'docker-compose.rollback-demo.yml'
)
docker compose @COMPOSE config -q
```

**Importante:** `docker-compose.reutilizar.yml` es opcional y solo debe incluirse si existen los volúmenes previos. Si se requiere un entorno limpio, retirar esa pareja `-f` y seguir la configuración inicial de Snowflake y el registro del modelo antes de arrancar los servicios dependientes. Los Compose de gobierno, disparador y rollback corresponden a los componentes incorporados durante los pasos finales del proyecto.

### 7.2. Inicio por etapas

Antes de arrancar todos los servicios, preparar los tokens locales sin imprimirlos:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\04_configurar_orquestacion.ps1
# Validar Compose; si falta alguna variable, completar su archivo local sin subirlo a Git
docker compose @COMPOSE config -q

# Base de datos de Kestra, orquestador, registro y Jupyter
docker compose @COMPOSE up -d --build postgres kestra mlflow notebook

# Workers internos y API, según configuración ya validada
docker compose @COMPOSE up -d --build dbt_worker spark_worker api

docker compose @COMPOSE ps
```

Para los componentes de producción simulada y revisión, consultar los archivos `docs/simulacion/`, `docs/monitoreo/` y `docs/gobierno/`; requieren tokens y componentes auxiliares propios. El arranque de la API presupone que el alias `champion` existe en MLflow; de lo contrario, la API aplica la regla de respaldo descrita en `api/main.py`.

### 7.3. Interfaces locales

| Servicio | Dirección de desarrollo |
|---|---|
| Kestra | `http://localhost:8080` |
| MLflow | `http://localhost:5000` |
| JupyterLab | `http://localhost:8888` |
| FastAPI / OpenAPI | `http://localhost:8000/docs` |
| Salud de API | `http://localhost:8000/salud` |
| Versión activa | `http://localhost:8000/modelo` |
| API de rollback **aislada** (opcional) | `http://localhost:8001/modelo` |

Se usan puertos de **desarrollo local**; no exponer estos servicios directamente a Internet.

## 8. Ejecutar y verificar el pipeline

En Kestra, namespace `pset2.churn`:

1. Ejecutar `pipeline_completo` para **ingesta RAW → dbt run → dbt test → Spark OBT → validación**. Confirmar los cinco pasos en `SUCCESS`. **No ejecutar cargas concurrentes** que reinicien RAW.
2. Verificar en Snowflake conservación de filas y el grano del esquema estrella mediante `docs/sql/validar_star_schema.sql`.
3. Ejecutar la inferencia de ocho lotes sintéticos con `produccion_lotes_monitoreado`; confirmar que no existan duplicados ni predicciones pendientes.
4. Evaluar métricas operativas y deriva con los flujos y scripts de `monitoreo/`, sin introducir etiquetas a la etapa de scoring.
5. Cuando correspondan las etiquetas liberadas por el **reloj simulado**, ejecutar `disparador_reentrenamiento`. La prueba documentada distingue el caso sin etiquetas (no activa) del caso con dos AP consecutivas bajo el umbral (convoca revisión). La rama controlada llama a `reentrenamiento`, que se pausa para revisión humana.

El disparador se **invocó manualmente** en el proyecto y el subflujo llegó a `SUCCESS` después del rechazo humano. No se debe presentar como un scheduler periódico de producción; para ello faltaría un reloj/control dinámico, idempotencia temporal y prevención de ventanas duplicadas.

### 8.1. Comprobaciones rápidas

```powershell
# Pruebas locales en la imagen notebook (requiere el stack levantado)
docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests

# API de producción (modelo v1 si se reutiliza el Registry verificado)
Invoke-RestMethod -Uri 'http://localhost:8000/salud'
Invoke-RestMethod -Uri 'http://localhost:8000/modelo'

# Versiones en MLflow; solo lectura
docker compose @COMPOSE exec notebook python -c "from mlflow import MlflowClient; c=MlflowClient(tracking_uri='http://mlflow:5000'); n='PSet3_Churn_Telco-modelo'; print('Champion:', c.get_model_version_by_alias(n,'champion').version); print('Challenger:', c.get_model_version_by_alias(n,'challenger').version)"
```

**CI en GitHub:** `.github/workflows/ci-api.yml` construye la imagen de FastAPI, comprueba nombres de archivos sensibles y ejecuta pruebas de contrato y respaldo. **No ejecuta la integración real de Snowflake, Kestra y MLflow** ni publica todavía una imagen en GHCR.

## 9. Seguridad y ética

- No se versionan `.env`, `secrets/`, claves privadas ni bases locales de MLflow (`.gitignore`). `.env.example` contiene solo valores de ejemplo.
- La API valida entradas y registra predicciones en Snowflake. Ante indisponibilidad del modelo, aplica una **regla de respaldo**: contrato mensual y antigüedad inferior a 12 meses; no envía automáticamente comunicaciones.
- Se documenta trazabilidad de `run_id`, versión, alias, umbral y dataset de referencia. Las etiquetas reservadas permanecen fuera del scoring.
- La derivación de clientes de riesgo no acredita causalidad. Deben analizarse sesgo, equidad por subgrupos, supervisión humana y efectos de contacto antes de un uso real.
- Las pruebas de detección de secretos y de archivos sensibles son **controles parciales**, no una auditoría completa de seguridad.

## 10. Limitaciones científicas y operativas

1. **Snapshot único:** no hay fechas reales de evento, observación longitudinal ni segmentación temporal original.
2. **Lotes simulados:** derivan del holdout original del PSet #3. Las métricas por lote permiten mostrar operación, pero no equivalen a validación externa o prospectiva.
3. **Selección y reentrenamiento:** los 176 registros del lote 6 se mantuvieron fuera del ajuste del nuevo candidato; aun así, todo proviene del mismo corpus histórico usado en el proyecto y no constituye nuevos clientes del mundo real.
4. **Beneficio económico:** costos y ahorros son estimaciones ilustrativas con supuestos, no impactos observados.
5. **Promoción:** el Challenger v4 fue **rechazado**; una mejora puntual de AP no superó la puerta técnica ni justificó cambiar el Champion.
6. **Reproducibilidad:** la ejecución local validó el pipeline con infraestructura y volúmenes existentes, pero reproducirlo desde cero exige aprovisionamiento de Snowflake, configuración de secretos y entrenamiento/registro inicial.
7. **Automatización:** el ciclo de disparador y revisión humana está validado bajo ejecución de demostración; no existe un schedule de producción autónomo con idempotencia persistente por ventanas.

## 11. Evidencias y documentación

- [Diagnóstico de calidad](docs/diagnostico_calidad_confirmado.md) y [diagrama dimensional](docs/modelo_dimensional.png).
- [Orquestación RAW → OBT](docs/ORQUESTACION_PASOS.md).
- [Simulación y staging](docs/simulacion/) y [monitoreo](docs/monitoreo/).
- [API](docs/API_PASO_INICIAL.md) y [CI](docs/CI_GitHub_Actions.md).
- [Gobierno/reentrenamiento](docs/gobierno/) (tras publicar los archivos locales de los pasos 10–15).
- [Historial de observaciones del profesor](docs/cambios.md), que requiere actualización para reflejar los cierres efectivamente verificados.

## 12. Estado de entrega

**Validado en el entorno del autor:** ingesta y transformación integradas, validaciones de calidad, entrenamiento y registro de MLflow, FastAPI con respaldo, ocho lotes simulados, monitoreo de deriva, reentrenamiento con etiquetas liberadas, decisión humana de rechazo, rollback aislado y encadenamiento en Kestra. La prueba final confirmó **Champion v1 / Challenger v4 (RECHAZADO)**.

**Por cerrar/documentar:** publicación de los archivos locales recientes, actualización de CI para nuevas pruebas, revisión integral de seguridad, eventual publicación de imagen en GHCR si es requisito de la rúbrica, evaluación ética por subgrupos e informe/presentación final. No afirmar que estos puntos están terminados sin evidencia.

---

*Proyecto académico de Ciencia de Datos. La simulación no representa un servicio comercial desplegado en producción.*
