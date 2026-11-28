# PSet4 Paso 13 — ensayo de reentrenamiento con etiquetas liberadas

Este ensayo es **posterior** al Paso 12. No reemplaza los scripts ni el flujo existentes.

## Disparador no basado solo en deriva

Se usa un umbral exploratorio predefinido con el AP y la desviación de los cinco folds originales del Champion: `AP_CV - 2*SD_CV = ~0.63115`.
Si **dos lotes etiquetados consecutivos** están por debajo, se habilita el ensayo. En el registro observado, los lotes 5 y 6 cumplen, y el lote 6 también tuvo deriva de `CONTRACT`. Esta regla no fue calibrada prospectivamente y la evaluación por lote tiene poca muestra; documentar limitación.

## Reloj simulado y ventanas

Con `--fecha-simulada 2027-02-08` están liberadas las etiquetas de los lotes 1–6. **No** están liberadas las de 7–8. La ventana utilizada es todo el entrenamiento original PSet3 (5634) más **solo** lotes 1–5 de entrada real puntuada y target ya liberado (881), total 6515. El **lote 6 (176)** queda totalmente fuera de ajustes e hiperparámetros, y se usa exclusivamente para comparar Champion vs Challenger. Los lotes anteriores también proceden del holdout sintético reutilizado: no declarar validación prospectiva independiente ni datos de producción real.

Se reutiliza `src/pipeline.py` y los hiperparámetros congelados de **regresión logística** del PSet3 (`docs/resultados_tuning.csv`). No hay nuevo tuning ni búsqueda sobre lote6.

## Ejecución segura (NO cambia MLflow)

En PowerShell, carpeta `proyecto_final`:

```powershell
docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests/test_reentrenamiento_etiquetas_p4.py

docker compose @COMPOSE exec notebook python /workspace/scripts/13_reentrenamiento_etiquetas.py --fecha-simulada 2027-02-08 --lote-evaluacion 6
```

Evidencia **agregada**: `docs/gobierno/reentrenamiento_etiquetas_lote06.json`.

## Solo después de revisar los resultados

Opcional `--registrar` registra una nueva versión `challenger` con tag MLflow `fase=reentrenamiento`, **sin cambiar `champion`**. Una decisión de promoción requiere una compuerta y aprobación humana adicionales en Kestra, aún pendientes. No ejecutar `--registrar` por inercia.

## Prohibiciones y limitaciones

- No publicar `artifacts/simulacion/`, `.env`, `secrets/` ni etiquetas individuales.
- No hacer nueva selección de hiperparámetros en el lote 6.
- No declarar causalidad ni mejora en producción real.
- No usar la alerta de deriva como disparador suficiente: se exige caída en AP de dos lotes etiquetados.
- Esta prueba no implementa aún el flujo `reentrenamiento.yml` con pausa humana. Es el requisito siguiente.
