# Diagnóstico de calidad — RAW → OBT (PSet #4)

Fuente: consulta a Snowflake ejecutada sobre `PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN` y `PSET2_CHURN.OBT.CUSTOMER_CHURN_OBT`, con capturas guardadas por el responsable del proyecto.

| Dimensión | Evidencia verificada | Acción y razón |
|---|---|---|
| Completitud | 7.043 filas; cero IDs vacíos; 11 `TOTAL_CHARGES` vacíos (0,156%) | Conservar clientes y mantener la falta como indicador; imputar, si hace falta, solo en el pipeline ML entrenado sobre train |
| Validez | 0 antigüedades inválidas, 0 cargos mensuales inválidos, 0 etiquetas churn inválidas | Mantener reglas de rangos y categorías y tests de dbt |
| Consistencia | 0 IDs duplicados; exactamente 11 clientes con `TENURE=0`, todos con `TOTAL_CHARGES` vacío y ninguno con cargo informado | El patrón es coherente con nuevos clientes aún sin facturación acumulada; no se afirma causa administrativa demostrada |
| Fidelidad RAW→OBT | 7.043 filas comparadas; 0 clientes sin OBT, 0 diferencias en Churn y 0 en antigüedad | Mantener tests de conservación, integridad y coincidencia; no equivale a auditoría de todas las columnas contra CSV original |

## Alcance y limitaciones

- El conteo de filas iguales en RAW, Bronze, Silver, Gold y OBT (7.043 cada una) comprueba conservación de tamaño, no igualdad absoluta de valores.
- Las 36 pruebas dbt aprobadas y la validación posterior de Spark aportan controles complementarios.
- Para una prueba completa de precisión respecto a la fuente se requiere conciliación atributo por atributo con el archivo original y revisión de reglas de negocio.
- No sustituir nulos por cero en la fuente RAW. Si se hace una imputación debe justificarse en el pipeline del modelo y controlarse la fuga de datos.
