# PSet #4 — Monitoreo técnico inicial (sin etiquetas)

## Alcance

Se comparan los lotes **6, 7 y 8** con una distribución de referencia construida
solamente con los lotes **1 al 5**. Los datos proceden de una partición artificial
del holdout de PSet #3, ya consultado durante ese PSet; **no** hay datos históricos
nuevos ni una evaluación prospectiva independiente.

El lote 6 tiene modificación controlada de `CONTRACT` en 77 registros. No se
usan etiquetas de abandono para detectar deriva.

## Ejecución desde `proyecto_final`

El script es de **solo lectura** en Snowflake. El rol de conexión es
`PSET4_BATCH_ROLE`, heredado de la etapa de staging e inferencia.

```powershell
$COMPOSE = @(
  '-f','docker-compose.yml',
  '-f','docker-compose.reutilizar.yml',
  '-f','docker-compose.orquestacion.yml',
  '-f','docker-compose.api.yml',
  '-f','docker-compose.batch.yml'
)
docker compose @COMPOSE exec notebook python -m monitoreo.metricas_lotes
```

El script exige 8 lotes, exactamente 1.409 IDs únicos, cero predicciones de
respaldo, Champion versión 1, un único `run_id`, hashes consistentes y todas las
probabilidades válidas. Si alguno falla, no genera indicadores de éxito.

Los resultados se guardan en:

- `docs/monitoreo/indicadores_lotes.csv`: ocho filas, volumen, tasa de contacto,
  latencia media y p95 del **cómputo de inferencia dentro de FastAPI**.
- `docs/monitoreo/deriva_lotes.csv`: tres filas (lotes 6–8), PSI y prueba de
  chi-cuadrado para `CONTRACT`, pruebas KS para `TENURE_MONTHS` y `MONTHLY_CHARGES`.
- `docs/monitoreo/resumen_monitoreo.json`: referencia, alertas e información del análisis.

No se exportan identificadores de clientes, datos individuales ni etiquetas.

## Estadística y umbrales **ilustrativos**, no calibrados

- PSI en categorías de contrato: `PSI = sum((p_lote - p_base) * ln(p_lote/p_base))`.
  El script suaviza con pseudo-conteo `0.5` por categoría para evitar probabilidades
  cero. Valores >= 0.10 se señalan para observación; >=0.20 y p<0.01 en
  chi-cuadrado producen alerta.
- Chi-cuadrado compara una tabla 2×3 de frecuencias entre referencia y lote actual.
  Reporta p-valor, no causalidad ni efecto empresarial.
- KS de dos muestras (two-sided) para antigüedad y cargo mensual. Alerta si
  `D>=0.20` **y** p<0.01. Los umbrales no han sido calibrados sobre datos reales.
- Se hacen varias pruebas exploratorias; sus p-valores no están ajustados por
  multiplicidad. Las alertas requieren análisis humano antes de cualquier acción.
- Los lotes 1–5 se usan para **establecer la referencia**; no se evalúa drift
  contra ellos mismos para evitar autocomparación engañosa.

## Límites críticos

1. La tabla de predicciones solo captura solicitudes **persistidas**. Su cobertura
   no permite calcular la tasa verdadera de errores HTTP, solicitudes rechazadas
   (422) o reintentos fallidos. Esas métricas requieren logs por petición.
2. `LATENCIA_MS` se mide en FastAPI antes de `registrar_prediccion`, por lo que **no**
   es tiempo total de respuesta ni tiempo total de lote. Documentar la diferencia.
3. El target permanece reservado hasta la liberación de etiquetas **simulada**.
   No calcular todavía recall, precisión predictiva o beneficio observado.
4. La deriva de `CONTRACT` es intencional y artificial: detectar el cambio
   demuestra el monitoreo de covariables, no deterioro causal ni generalización futura.
5. No actualizar/entrenar el Champion a partir de estas alertas sin evaluación,
   decisión humana y diseño de test temporalmente válido.

## Evidencia y Git

1. Ejecutar SQL `docs/sql/verificar_monitoreo.sql` y guardar capturas agregadas.
2. Ejecutar comando Python, capturar la salida de la tabla y las alertas.
3. Registrar en `docs/cambios.md` el monitoreo de ocho lotes y sus limitaciones.
4. Hacer `git add monitoreo/ monitoreo/test_metricas_lotes.py docs/sql/verificar_monitoreo.sql docs/monitoreo` y verificar con `git diff --cached --name-only`.
5. Nunca incluir `.env`, `secrets/`, ni `artifacts/simulacion/`.
