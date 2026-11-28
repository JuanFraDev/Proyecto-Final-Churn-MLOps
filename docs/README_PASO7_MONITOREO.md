# Paso 7 — Persistencia de monitoreo en Snowflake

## Alcance
Registra **métricas agregadas** en `PSET2_CHURN.MONITOREO`. No modifica el Champion de MLflow, reentrena, puntúa ni incorpora etiquetas en la inferencia. Se distingue `PERIODO_SIMULADO` de la fecha real de carga, y las métricas de desempeño solo se registran con `FECHA_EVALUACION_SIMULADA='2027-02-22'`.

1. Ejecutar `docs/sql/07_monitoreo_snowflake.sql` en Snowsight. Debe mostrar 8 filas en `METRICAS_INFERENCIA_LOTE`. Requiere que SYSADMIN pueda crear el esquema/objetos; si no, un administrador debe otorgar los privilegios apropiados. No usar ACCOUNTADMIN indiscriminadamente.
2. En el contenedor notebook, después de la evaluación con etiquetas retrasadas, ejecutar:
   `python -m monitoreo.generar_sql_desempeno`
3. Abrir `docs/sql/07_cargar_desempeno_generado.sql` en Snowsight y ejecutarlo **después** del paso 1. Importa 8 filas agregadas; no importa ni publica datos individuales.
4. Ejecutar `docs/sql/07_validar_monitoreo.sql` en Snowsight. Esperado: 8 lotes, 1409 clientes, 0 fallback y 0 pendientes.
5. Guardar capturas de las consultas en `docs/evidencias`. Incorporar los archivos al repositorio después de confirmar que no contienen secretos.

### Limitaciones
- Datos del holdout utilizados como simulación: no representan un período prospectivo real.
- PSI/chi-cuadrado/KS se encuentran en `docs/monitoreo/deriva_lotes.csv`, aún no se persisten en esta fase. El siguiente paso será añadir la tabla de alertas y automatizar la actualización mediante Kestra.
- La latencia corresponde a cálculo en FastAPI, no al tiempo total extremo a extremo.
- Crear tablas y hacer MERGE es idempotente a nivel de lote/fecha bajo ejecución secuencial, pero sin garantías de unicidad ante cargas simultáneas. No ejecutar múltiples cargas concurrentes.
- No mezclar fechas simuladas con timestamps reales ni utilizar etiquetas para reentrenar hasta aprobar un protocolo separado.
