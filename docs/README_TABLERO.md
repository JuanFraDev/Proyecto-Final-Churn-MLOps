# Tablero de monitoreo — PSet #4

## Objetivo
Visualizar indicadores operativos y alertas de deriva de los ocho lotes **simulados** de PSet #4. No lee información personal, no consulta etiquetas ni modifica modelos o bases de datos.

## Prerrequisito
Desde `proyecto_final`, ejecutar primero:

```powershell
docker compose @COMPOSE exec notebook python -m monitoreo.metricas_lotes
```

Se necesitan `docs/monitoreo/indicadores_lotes.csv` y `docs/monitoreo/deriva_lotes.csv`.

## Ejecución
En PowerShell, desde `proyecto_final`:

```powershell
$COMPOSE = @(
  '-f', 'docker-compose.yml',
  '-f', 'docker-compose.reutilizar.yml',
  '-f', 'docker-compose.orquestacion.yml',
  '-f', 'docker-compose.api.yml',
  '-f', 'docker-compose.batch.yml',
  '-f', 'docker-compose.dashboard.yml'
)
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build dashboard
docker compose @COMPOSE ps dashboard
```

Abrir `http://localhost:8501`. El puerto está enlazado solo a `127.0.0.1` y los CSV están montados de solo lectura.

## Evidencia
Capturar vista Operación (KPIs, tasa de contacto, latencias), Deriva estadística (alerta del lote 6) y Limitaciones. Guardar en `docs/evidencias/`.

## Notas metodológicas
- La referencia son los lotes 1–5; el lote 6 fue manipulado artificialmente en `CONTRACT`.
- Los lotes son períodos simulados, no seguimientos temporales reales.
- Alertas PSI y chi-cuadrado reflejan covariate drift, no menor exactitud predictiva.
- Los errores HTTP no se pueden deducir de las predicciones persistidas; faltaría instrumentación adicional.
- No se despliegan datos sensibles ni se consulta Snowflake desde el dashboard.

## Para subir el código
Revisar `git status` y los cambios. No subir secretos, claves RSA, ni archivos privados de etiquetas.
