# PSet 4 · Simulación de producción · Paso 1

La fuente IBM Telco es **transversal**; `INGESTED_AT` es la carga técnica, no una fecha de evento. Por ello se reconstruye exactamente el *holdout* estratificado del PSet #3 (80/20, seed 42, orden previo por `CUSTOMER_ID`) y se asigna a 8 semanas **artificiales** mediante un hash determinista del ID. Las fechas son etiquetas de simulación, **no fechas reales de abandono**.

Se generan 1.409 entradas repartidas en ocho lotes (uno de 177 y siete de 176). Para el **lote 6** se cambia intencionalmente `CONTRACT` a `Month-to-month` en al menos el 95 % de sus entradas. La manipulación solo afecta a la copia que se puntuará; no se modifica la OBT ni la etiqueta. Esta deriva covariable **no demuestra cambio causal ni deriva conceptual**.

Para simular un horizonte de cuatro semanas, los targets se separan en `artifacts/simulacion/etiquetas_reservadas.csv` y llevan la fecha de disponibilidad simulada, cuatro semanas después de cada fecha de lote. **No leer ni unir esas etiquetas durante el scoring.** Para evaluar posteriormente, solo liberar filas cuyo timestamp simulado haya vencido.

`artifacts/` se ignora con `artifacts/.gitignore`; no subir datos de clientes ni etiquetas a GitHub. Solo versionar el código y los agregados de `docs/simulacion/`.

## Instrucciones

1. Combinar el ZIP con `proyecto_final` sin reemplazar nada existente.
2. En JupyterLab (http://localhost:8888/lab), ejecutar `notebooks/06_simulacion_produccion.ipynb` con Restart & Run All.
3. Comprobar que el hash es `d394e391...7043d3`, el holdout es 1409 y hay ocho filas en `docs/simulacion/lotes_resumen.csv`.
4. Guardar captura de resultados sin abrir `artifacts/simulacion/etiquetas_reservadas.csv`.

**Paso 2 pendiente:** crear una tabla staging de lotes en Snowflake y un flujo `produccion_lotes.yml` de Kestra que los lea y puntúe por lote (batch), registre las predicciones y libere etiquetas según el horizonte. Nada de eso se declara completado aquí.

**Restricción:** El test fue usado previamente en PSet #3 para evaluar al Champion. Esta simulación usa sus registros para DEMOSTRAR operación y no produce una segunda evaluación independiente del modelo.
