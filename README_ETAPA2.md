# PSet #4 — Integración de Compose basada en los archivos reales

## Qué contiene y qué NO hace

Este paquete toma **las configuraciones existentes** de `pset_2` y `pset_3`. Incluye Kestra, PostgreSQL, dbt, Spark, MLflow y JupyterLab. **Aún no** integra la API FastAPI, el dashboard, monitoreo ni reentrenamiento; esa será la etapa siguiente.

- `docker-compose.yml`: arranque limpio (volúmenes independientes del proyecto final).
- `docker-compose.reutilizar.yml`: **opcional** para reutilizar los volúmenes con los datos originales de `pset_2` y `pset_3`.
- `kestra/ingesta.yml` y `kestra/flows/ingesta.yml`: copia del flujo original exportado, con siete tareas.
- `scripts/02_completar_archivos_locales.ps1`: copia local de Dockerfiles, requirements, `.env*` y clave. No sobreescribe archivos existentes y no imprime credenciales.

## Instalación local, Windows/PowerShell

1. Extraer el ZIP **en** `C:\\Users\\Asus\\Desktop\\Maestria\\CienciaDeDatos`, mezclando `proyecto_final` con la carpeta ya creada.
2. Abrir PowerShell:

```powershell
cd 'C:\Users\Asus\Desktop\Maestria\CienciaDeDatos\proyecto_final'
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\02_completar_archivos_locales.ps1
.\scripts\03_comprobar_volumenes.ps1
```

Si Windows marca el script descargado de Internet, revisar el contenido y desbloquear **solo ese archivo** con `Unblock-File .\scripts\02_completar_archivos_locales.ps1`. No desactivar políticas de forma permanente.

3. Revisar que `.env` contenga `KESTRA_DB_PASSWORD`, `KESTRA_UI_USER`, `KESTRA_UI_PASSWORD`, `SNOWFLAKE_ACCOUNT`, `JUPYTER_TOKEN`; y que la versión funcional del Dockerfile de MLflow conserve la corrección de SQLAlchemy si ya la aplicaste.
4. Comprobar sintaxis sin mostrar secretos:

```powershell
docker compose config -q
```

5. Si vas a **reutilizar el historial y modelo champion**, verificar que EXISTAN los cuatro volúmenes y **detener** los proyectos viejos sin borrarlos:

```powershell
cd ..\PSet2_churn_inicio\pset_2
docker compose -f docker-compose.yml -f docker-compose.dbt.yml -f docker-compose.spark.yml down
cd ..\..\pset_3
docker compose down
cd ..\proyecto_final
```

`down` sin `-v` no borra los volúmenes nombrados. **No ejecutar los stacks viejos y el nuevo al mismo tiempo si comparten volúmenes.**

6. **Inicio con volúmenes anteriores (opción para continuar donde nos quedamos):**

```powershell
docker compose -f docker-compose.yml -f docker-compose.reutilizar.yml config -q
docker compose -f docker-compose.yml -f docker-compose.reutilizar.yml up -d --build postgres kestra mlflow notebook
docker compose -f docker-compose.yml -f docker-compose.reutilizar.yml ps
```

Si alguno de los volúmenes externos no existe, detente: no cambies nombres a ciegas y revisa `docker volume ls`. Los nombres del archivo opcional son los **esperados** a partir de los nombres de los proyectos, no están comprobados en tu equipo.

7. **Inicio limpio (pensado para reproducción desde cero, sin estado anterior):**

```powershell
docker compose up -d --build postgres kestra mlflow notebook
```

En arranque limpio MLflow no tiene `champion` hasta que ejecutes los notebooks de PSet3 para crear el experimento y registrar los modelos. Snowflake requiere los objetos, roles y grants del PSet2 ya preparados.

8. **Verificación por etapas**, con el mismo prefijo `-f ...` si utilizas volúmenes anteriores:

```powershell
docker compose run --rm dbt debug
docker compose run --rm dbt run
docker compose run --rm dbt test
docker compose run --rm spark
```

Usa `docker compose -f docker-compose.yml -f docker-compose.reutilizar.yml run --rm ...` en lugar del comando simple si elegiste continuar con los volúmenes viejos. **No ejecutes Spark/dbt hasta confirmar la ingesta y el estado RAW.**

La cuenta/roles Snowflake se mantienen según los archivos del PSet2. El flujo Kestra se pre-carga con `--flow-path /app/flows` al iniciarse, conforme a las opciones de CLI documentadas por Kestra. La pre-carga no sustituye la necesidad de validarlo en la UI y comprobar las credenciales.

## Riesgos y límites pendientes

- El flujo usa `TRUNCATE` antes de `COPY INTO`: puede dejar RAW temporalmente vacía si falla la carga. Mejorar posteriormente con staging transaccional y swap/merge.
- Kestra por ahora ejecuta **ingesta**; no dispara todavía las transformaciones dbt/Spark automáticamente. Añadir flujo orquestador en la siguiente etapa.
- La comparación de calidad con la fuente requiere pruebas a nivel de valores, no solamente `COUNT`.
- El almacenamiento histórico de MLflow local no debe versionarse en Git; para reproducción limpia deben ejecutarse los notebooks del PSet3.
- No publicar `.env`, `.env.snowflake`, `.env.dbt` ni `secrets/`.
