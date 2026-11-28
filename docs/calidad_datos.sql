-- PSet #4: diagnóstico reproducible de calidad para RAW.
-- Solo SELECT: NO modifica tablas. Ejecutar con un rol que tenga SELECT.
USE WAREHOUSE PSET2_WH;

-- 1. COMPLETITUD: todas las columnas originales (texto en RAW).
-- Mantener explícitamente los 11 TOTAL_CHARGES vacíos, sin inventar importes.
SELECT columna,
       COUNT(*) AS registros,
       COUNT_IF(valor IS NULL OR TRIM(valor) = '') AS nulos_o_vacios,
       ROUND(100.0 * COUNT_IF(valor IS NULL OR TRIM(valor) = '') / COUNT(*), 4) AS porcentaje
FROM PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN
UNPIVOT INCLUDE NULLS (valor FOR columna IN (
  CUSTOMER_ID, GENDER, SENIOR_CITIZEN, PARTNER, DEPENDENTS,
  TENURE, PHONE_SERVICE, MULTIPLE_LINES, INTERNET_SERVICE,
  ONLINE_SECURITY, ONLINE_BACKUP, DEVICE_PROTECTION,
  TECH_SUPPORT, STREAMING_TV, STREAMING_MOVIES,
  CONTRACT, PAPERLESS_BILLING, PAYMENT_METHOD,
  MONTHLY_CHARGES, TOTAL_CHARGES, CHURN
))
GROUP BY columna
ORDER BY nulos_o_vacios DESC, columna;

-- 2. UNICIDAD y consistencia entre ID, etiqueta y conteo.
SELECT COUNT(*) AS total_registros,
       COUNT(DISTINCT CUSTOMER_ID) AS clientes_unicos,
       COUNT(*) - COUNT(DISTINCT CUSTOMER_ID) AS filas_no_unicas,
       COUNT_IF(CHURN = 'Yes') AS abandonos,
       COUNT_IF(CHURN = 'No') AS permanencias
FROM PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN;

-- 3. VALIDEZ: categorías conocidas, conversiones y rangos plausibles.
SELECT
  COUNT_IF(CHURN IS NULL OR CHURN NOT IN ('Yes','No')) AS churn_fuera_catalogo,
  COUNT_IF(CONTRACT IS NULL OR CONTRACT NOT IN ('Month-to-month','One year','Two year')) AS contrato_fuera_catalogo,
  COUNT_IF(TRY_TO_NUMBER(TENURE) IS NULL OR TRY_TO_NUMBER(TENURE) < 0 OR TRY_TO_NUMBER(TENURE) > 120) AS tenure_fuera_rango,
  COUNT_IF(TRY_TO_DECIMAL(MONTHLY_CHARGES,18,2) IS NULL OR TRY_TO_DECIMAL(MONTHLY_CHARGES,18,2) < 0) AS cargo_mensual_invalido,
  COUNT_IF(NULLIF(TRIM(TOTAL_CHARGES),'') IS NOT NULL
       AND (TRY_TO_DECIMAL(TOTAL_CHARGES,18,2) IS NULL OR TRY_TO_DECIMAL(TOTAL_CHARGES,18,2) < 0)) AS cargo_total_invalido
FROM PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN;

-- 4. CONSISTENCIA: antigüedad cero y cargos acumulados en blanco.
SELECT
  COUNT_IF(TRY_TO_NUMBER(TENURE) = 0 AND NULLIF(TRIM(TOTAL_CHARGES),'') IS NULL) AS nuevos_sin_cargo_acumulado,
  COUNT_IF(TRY_TO_NUMBER(TENURE) > 0 AND NULLIF(TRIM(TOTAL_CHARGES),'') IS NULL) AS faltante_sin_explicacion_tenure,
  COUNT_IF(TRY_TO_NUMBER(TENURE) = 0 AND NULLIF(TRIM(TOTAL_CHARGES),'') IS NOT NULL) AS tenure_cero_con_total,
  COUNT_IF(TRY_TO_DECIMAL(MONTHLY_CHARGES,18,2) < 0) AS cargos_mensuales_negativos
FROM PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN;

-- 5. PRECISIÓN / FIDELIDAD ENTRE CAPAS: preservación observable (NO prueba verdad externa).
SELECT 'RAW' AS etapa, COUNT(*) AS filas, COUNT_IF(CHURN = 'Yes') AS abandonos
FROM PSET2_CHURN.RAW.TELCO_CUSTOMER_CHURN
UNION ALL
SELECT 'SILVER', COUNT(*), COUNT_IF(CHURN_FLAG = 1)
FROM PSET2_CHURN.SILVER.SLV_TELCO_CUSTOMERS
UNION ALL
SELECT 'GOLD', COUNT(*), COUNT_IF(CHURN_FLAG = 1)
FROM PSET2_CHURN.GOLD.FACT_CUSTOMER_CHURN
UNION ALL
SELECT 'OBT', COUNT(*), COUNT_IF(CHURN_FLAG = 1)
FROM PSET2_CHURN.OBT.CUSTOMER_CHURN_OBT;

-- La exactitud real de la fuente requiere cotejo contra el CSV original o registros
-- transaccionales. Coincidencia de conteos por sí sola no certifica exactitud individual.
