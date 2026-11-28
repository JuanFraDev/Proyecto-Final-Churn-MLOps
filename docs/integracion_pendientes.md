# Registro de integración — Estado inicial

- [x] Revisar Compose originales recibidos del PSet2/PSet3.
- [x] Incorporar `ingesta_telco_raw` al repositorio (7 tareas y trigger semanal).
- [x] Crear un único Compose que contenga Kestra, PostgreSQL, dbt, Spark, MLflow y Notebook.
- [ ] Comprobar `docker compose config -q` en Windows.
- [ ] Verificar que el stack integrado arranque y que el registro MLflow contenga champion.
- [ ] Ejecutar flujo Kestra con SUCCESS desde stack unificado.
- [ ] Ejecutar dbt run/test, guardar logs de 36 tests.
- [ ] Ejecutar Spark y guardar 7043 filas/7043 IDs/1869 churn/11 nulos.
- [ ] Orquestar ingesta → dbt → Spark desde Kestra y obtener ejecución verificable completa.
- [ ] Ejecutar diagnósticos completitud, precisión, consistencia y validez de RAW/OBT.
- [ ] Añadir API y tablero y completar requisitos PSet4.

**Advertencia:** las casillas anteriores son objetivos de verificación; la generación del ZIP no demuestra ejecución en el equipo del usuario.
