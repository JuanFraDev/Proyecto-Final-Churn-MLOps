# Evidencias verificables — cierre PSet #2 para PSet #4

- [ ] `kestra/ingesta.yml`: flujo **exportado desde Kestra UI**, versión definitiva.
- [ ] Captura/log de ejecución programada SUCCESS; backfill documentado aparte.
- [ ] Diagrama end-to-end y orden de tareas explícito.
- [ ] Diagnóstico con 4 dimensiones (completitud, precisión/fidelidad, consistencia, validez) y tabla **hallazgo → evidencia → acción → justificación**.
- [ ] `dbt run` 6/6 y `dbt test` 36/36 realizados desde proyecto_final o orquestación integrada.
- [ ] Modelo estrella: DIM_CUSTOMER, DIM_CONTRACT, DIM_SERVICES, FACT_CUSTOMER_CHURN. Grano: 1 fila por cliente para un snapshot.
- [ ] Logs Spark: ejecución sin `root`, escritura y verificación en Snowflake.
- [ ] Consulta OBT: 7.043 filas; 7.043 IDs únicos; 1.869 churn; 11 totales nulos.
- [ ] Compose único ejecuta Kestra, Spark, MLflow, API y tablero (además de dbt, si aplica).
- [ ] README comienza desde un entorno limpio y documenta secretos sin exponerlos.
- [ ] `docs/cambios.md` indica archivos, commits y evidencia de cada observación.
- [ ] Escanear archivos antes del push: ninguna credencial o clave privada en staging.
