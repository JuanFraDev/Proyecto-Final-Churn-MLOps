# Proyecto final — Fase 1 de integración (en construcción)

Este directorio reúne artefactos ya desarrollados en PSet #2 y PSet #3. **Todavía NO es reproducible extremo a extremo**: falta unificar el Docker Compose, exportar el flujo Kestra desde la UI, incorporar la API y automatizar dbt/Spark dentro de un único flujo.

## Estado documentado

- RAW: 7.043 filas y 7.043 IDs únicos después de la corrección de carga repetida.
- dbt: 6 modelos y 36 pruebas correctas en ejecución local previa.
- Gold: `DIM_CUSTOMER` (7.043), `DIM_CONTRACT` (24), `DIM_SERVICES` (322) y `FACT_CUSTOMER_CHURN` (7.043).
- OBT: 7.043 filas, 1.869 abandonos y 11 `TOTAL_CHARGES` nulos después de Spark.
- MLflow: modelo `PSet3_Churn_Telco-modelo@champion` reproducido en el hold-out (AP 0.661415, umbral 0.20).

Estas cifras son **evidencias previas**, no una nueva ejecución en `proyecto_final`. Para dar el entorno por reproducible deberán volverse a verificar allí.

## Próximos pasos verificables

1. Revisar los Compose originales y crear **un solo** `docker-compose.yml` en la raíz.
2. Exportar el flujo real `ingesta_telco_raw` a `kestra/ingesta.yml`.
3. Configurar roles de mínima autorización y secretos exclusivamente locales.
4. Ejecutar ingesta → RAW → dbt → Gold → Spark → OBT y guardar evidencia en `docs/evidencias/`.
5. Correr las consultas de `docs/calidad_datos.sql` y documentar hallazgo/evidencia/acción/justificación.
6. Añadir MLflow, API, monitoreo y reentrenamiento del PSet #4.

No subir `.env`, `.env.snowflake`, claves RSA ni las bases locales de MLflow al repositorio.
