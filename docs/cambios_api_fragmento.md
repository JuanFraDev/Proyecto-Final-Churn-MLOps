## PSet #2 — Modelo dimensional (evidencia confirmada)
Observación: diagrama ausente y grano de tabla de hechos no explícito.
Corrección: modelo Gold de tres dimensiones y hechos, grano una fila por cliente en snapshot único. Consultas de unicidad, referencias y joins ejecutadas en Snowflake: claves nulas=0, referencias faltantes=0, 7.043 filas tras join, 7.043 clientes únicos, 1.869 abandonos y 11 cargos nulos.
Archivos: docs/modelo_dimensional.png, docs/modelo_dimensional.md, docs/sql/validar_star_schema.sql, docs/evidencias/.

## PSet #4 — API de inferencia (en implementación)
Corrección: API FastAPI para predecir churn con contrato Pydantic y carga del modelo MLflow por alias champion; decisión al umbral OOF 0,20; fallback con regla comercial; registro en Snowflake bajo el rol mínimo PSET4_API_ROLE.
Archivos: api/, docker-compose.api.yml, docs/sql/crear_predicciones.sql, tests/.
Estado: estructura y pruebas unitarias locales preparadas; pendientes ejecución en Docker del usuario y comprobación de escritura real en Snowflake.
