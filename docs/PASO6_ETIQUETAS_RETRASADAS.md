# Paso 6 — Etiquetas retrasadas (simulación)

## Qué se corrigió en el tablero

El dashboard anterior mostraba una advertencia sobre lotes sin resultados de deriva. Los lotes 1–5 son la **referencia** y solo se evalúa la deriva para 6–8. Se actualizó `tablero/app.py` para explicitarlo y advertir solo si faltan resultados entre 6–8.

## Alcance de la evaluación

- Las 1409 predicciones **ya existen** y quedan congeladas con Champion v1 / `run_id` original.
- `artifacts/simulacion/etiquetas_reservadas.csv` se creó con el notebook 06 y sigue fuera de Git. Se abre solo en el módulo offline, **nunca** por FastAPI o durante el scoring.
- `--fecha-simulada` simula el reloj de disponibilidad. **NO se libera ninguna etiqueta por la fecha real del sistema**. Las fechas son ficticias; el dataset IBM es transversal y no hay seguimiento histórico real.
- Un target del lote aparece 28 días después de su período ficticio. La evaluación no construye un entrenamiento nuevo ni mueve alias.
- **Cuidado metodológico:** el mismo conjunto de prueba se consultó una vez en PSet3 para reportar la evaluación del modelo; su reutilización aquí sirve para una demostración del flujo de monitoreo, no una prueba independiente prospectiva.

## Instrucciones

1. Extraer ZIP fusionando con `proyecto_final`. Se reemplaza `tablero/app.py` solo para aclarar el aviso. No modificar .env ni secrets.
2. Rebuild del dashboard (porque el código está dentro de la imagen):

   ```powershell
   docker compose @COMPOSE up -d --build dashboard
   ```

3. En Jupyter / notebook, verificar archivo privado (no abrir ni publicar su contenido):

   ```powershell
   docker compose @COMPOSE exec notebook python -c "from pathlib import Path; p=Path('/workspace/artifacts/simulacion/etiquetas_reservadas.csv'); print('Etiquetas reservadas presentes:',p.exists())"
   ```

4. Ejecutar el reloj simulado al llegar el target del lote 1:

   ```powershell
   docker compose @COMPOSE exec notebook python -m simulacion.evaluar_etiquetas_retrasadas --fecha-simulada 2027-01-04
   ```

   Debe liberar **solo lote 1**, 177 clientes; el resto permanece reservado.

5. Para demostrar la evaluación de los ocho períodos ficticios, ejecutar:

   ```powershell
   docker compose @COMPOSE exec notebook python -m simulacion.evaluar_etiquetas_retrasadas --fecha-simulada 2027-02-22
   ```

   Debe liberar los lotes 1 a 8, sin crear predicciones nuevas. Guarda solo agregados `docs/monitoreo/desempeno_hasta_YYYY-MM-DD.csv` y un JSON sin IDs de cliente.

6. Guardar captura de ambos casos. En Git incluir **solo script, pruebas y CSV agregados**; no subir `artifacts/simulacion/etiquetas_reservadas.csv` ni ningún archivo individual por cliente.

## Métricas

Por lote: AP, ROC-AUC, precisión, recall, F1, TP, FP, FN, TN, tasa real de abandono y simulación económica frente a no contactar. La simulación reutiliza supuestos explícitos del PSet #3: USD 5/contacto, USD 120 por abandono y 20% de eficacia hipotética de retención. No demuestra efecto causal ni valor económico observado.

## Lo que falta según PSet 4

- Registrar métricas en la tabla MONITOREO de Snowflake y lanzar un `monitoreo.yml` posterior a cada lote.
- Comparar desempeño técnico por lotes con media y desviación estándar CV del PSet3.
- Completar referencia de deriva contra **entrenamiento real**, además del proxy actual de lotes 1–5.
- Instrumentar p50 y errores HTTP 4xx/5xx; hoy la API solo conserva predicciones exitosamente persistidas.
- Reentrenamiento con aprobación humana, rollback, switch fallback, GitHub CD y documentación.
