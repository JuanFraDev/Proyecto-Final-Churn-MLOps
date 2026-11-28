# Modelo dimensional Gold — Churn Telco

## Evidencia de diseño

Este modelo procede de los archivos reales `dbt/models/gold/dim_customer.sql`, `dim_contract.sql`, `dim_services.sql` y `fact_customer_churn.sql` del PSet #2. El diagrama `modelo_dimensional.png` muestra las columnas emitidas por esos modelos; `modelo_dimensional.dot` es la fuente editable.

**Grano de la tabla de hechos:** una fila por `CUSTOMER_ID` en el **único snapshot de negocio disponible**. `INGESTED_AT` es una marca técnica de ingesta y no representa fecha de abandono ni observaciones longitudinales. Por tanto, no se debe presentar como una serie temporal de churn. Las claves que relacionan la fact con las dimensiones son hashes MD5 derivados de combinaciones de atributos. Los archivos dbt expresan las relaciones lógicas; las pruebas de dbt y SQL verifican su integridad, no implican restricciones físicas `FOREIGN KEY` en Snowflake.

| Objeto | Grano | Clave lógica | Recuento comprobado |
|---|---|---|---:|
| `DIM_CUSTOMER` | Cliente único en el snapshot | `CUSTOMER_KEY = MD5(CUSTOMER_ID)` | 7.043 |
| `DIM_CONTRACT` | Combinación de contrato, facturación electrónica y método de pago | `CONTRACT_KEY` | 24 |
| `DIM_SERVICES` | Combinación de nueve opciones de servicios | `SERVICES_KEY` | 322 |
| `FACT_CUSTOMER_CHURN` | Cliente único en el snapshot | `CUSTOMER_ID`; vínculos por tres `*_KEY` | 7.043 |

**Medidas y objetivo en los hechos:** `TENURE_MONTHS`, `MONTHLY_CHARGES`, `TOTAL_CHARGES`, indicadores de cargos faltantes, `CHURN_FLAG`. `CUSTOMER_ID` se mantiene para trazabilidad; `INGESTED_AT` es una fecha técnica.

**Validaciones:** ejecutar `docs/sql/validar_star_schema.sql` con un rol que tenga lectura de todas las tablas Gold. Confirmar unicidad de claves en dimensiones, 7.043 IDs distintos en hechos, ausencia de claves huérfanas, un join sin multiplicación y 1.869 abandonos / 11 cargos faltantes conservados. Las observaciones de salida deben guardarse como capturas, no asumirlas a priori. El test dbt `test_gold_star_join_grain.sql` ya valida que el join no altere la cardinalidad.

**Limitaciones:** las relaciones no se extienden a fechas de observación; para medir deriva temporal real o producción histórica se necesitarían capturas sucesivas con `snapshot_at` o fecha de evento; no inferir esos períodos de `INGESTED_AT`.
