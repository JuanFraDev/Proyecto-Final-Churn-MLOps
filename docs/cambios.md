# Registro de observaciones y correcciones — PSet #1 a #3

**Regla:** una corrección no se marca como completada hasta que haya archivo modificado, comando reproducible y evidencia. Las notas iniciales reflejan la retroalimentación del profesor; todavía no acreditan una nueva ejecución.

|PSet|Observación del profesor|Cambio exigido|Archivo o ubicación prevista|Evidencia de cierre|Estado|
|-|-|-|-|-|-|
|1|Propuestas sin contexto operativo de una organización concreta|Precisar equipo de retención, proceso de contacto y decisión|`docs/formulacion\_negocio.md`|Flujo y responsable documentados|Pendiente|
|1|Comparación de ideas poco discriminante|Justificar diferencialmente acceso, acción, riesgo y valor|`docs/formulacion\_negocio.md`|Matriz con razones|Pendiente|
|1|Umbral del 60% sin costos explícitos|Fijar umbral final del PSet #3 (0.20) y supuestos económicos, documentando el cambio|`docs/formulacion\_negocio.md`|Simulación y justificación|Pendiente|
|1|Faltan contexto del proceso de retención y beneficio medible|Definir proceso, costos y comparación con línea base|`docs/resultado\_negocio.md`|Métrica por lote|Pendiente|
|1|Dataset sin seguimiento temporal; viabilidad y riesgos|Acotar a simulación de períodos no cronológicos|`docs/limitaciones.md`|Separación entre datos reales y fechas sintéticas|Pendiente|
|2|Kestra (0): flujo no entregado al cierre del 15/11|Exportar YAML real de ingesta y guardar evidencia de ejecución|`kestra/ingesta.yml`, `docs/evidencias/`|Archivo presente, corrida reproducida|Pendiente|
|2|Calidad (3): faltan completitud, precisión, consistencia y validez|Correr diagnóstico de 4 dimensiones; registrar acción y justificación por hallazgo|`docs/calidad\_datos.sql`, `docs/calidad.md`|Salidas, comparaciones y decisiones|Pendiente|
|2|dbt (7): falta ejecución integrada|Orquestar y demostrar RAW → Bronze → Silver → Gold y tests|`kestra/`, `dbt/`|Logs y 36 tests en verde|Pendiente|
|2|Star schema (6): faltan diagrama y grano|Declarar 1 fila por cliente/snapshot y claves de dimensiones|`docs/modelo\_dimensional.png`, `docs/arquitectura.md`|Diagrama y SQL de cardinalidad|Pendiente|
|2|Spark/OBT (6): falta evidencia del job y persistencia|Integrar Spark y conservar logs y conteos|`spark/`, `docs/evidencias/`|7043 filas, 7043 IDs, 1869 churn, 11 nulos|Pendiente|
|2|Infraestructura (3): no reproducible end-to-end|Unificar Compose, secretos, README y orden de arranque|`docker-compose.yml`, `README.md`|Instalación y ejecución desde cero|Pendiente|
|3|EDA/features (8.5): faltan vínculos explícitos hallazgo→feature|Mostrar evidencia y motivo de MONTHLY\_NEW\_CUSTOMER y SERVICE\_BUNDLE\_COUNT|`docs/modelado.md`|Tabla hallazgo→consecuencia|Pendiente|
|3|Candidatos (8.5): falta modelo fundacional; LLM usa entrenamiento|Declarar límite de evaluación exploratoria y discutir prueba válida futura|`docs/modelado.md`|Comparación justa o limitación transparente|Pendiente|
|3|Tuning (9.5): justificar rangos|Documentar espacios, escalas y 30 configuraciones × 3|`docs/modelado.md`, `src/tuning.py`|Espacios y criterio|Pendiente|
|3|Selección (9): cuantificar sacrificio por explicabilidad|AP: 0.661415 vs 0.668441 (dif. 0.007026); costo simulado por 100: USD 2886.66 vs 2868.91|`docs/modelado.md`|Cuantificación y trade-off|Pendiente|
|3|Reproducibilidad (9): instrucciones intermedias en docs/|Retirar documentos temporales, conservar evidencias finales|`docs/`|Inventario sin intermediarios|Pendiente|

## Historial de cambios ejecutados

|Fecha|Observación cerrada|Cambio real|Archivo/commit|Evidencia|
|-|-|-|-|-|
|Pendiente|—|—|—|—|



### PSet #2 — Modelo dimensional Gold

* **Observación:** «Agrega el diagrama dimensional y define explícitamente el grano de la tabla de hechos».
* **Cambio:** Documentamos `DIM\\\_CUSTOMER`, `DIM\\\_CONTRACT`, `DIM\\\_SERVICES` y `FACT\\\_CUSTOMER\\\_CHURN`, las claves hash que las vinculan y el grano real: una fila por cliente del único snapshot de negocio.
* **Archivos:** `docs/modelo\\\_dimensional.png`, `docs/modelo\\\_dimensional.svg`, `docs/modelo\\\_dimensional.dot`, `docs/modelo\\\_dimensional.md`, `docs/sql/validar\\\_star\\\_schema.sql`.
* **Evidencia:** Logs de `dbt run` (6 modelos), `dbt test` (36 pruebas) y Gantt de `pipeline\\\_completo`; **pendiente añadir** captura de las tres consultas de `validar\\\_star\\\_schema.sql` en Snowflake.
* **Estado:** Diagrama y documentación realizados; validación SQL adicional pendiente de ejecutar y adjuntar al repositorio.



