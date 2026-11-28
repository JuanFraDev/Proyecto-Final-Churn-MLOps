# PSet #4 — Paso 9: comparación y reentrenamiento demostrativo

## Evidencia revisada

- `03_baseline_candidatos.ipynb` generó `docs/split_train_test.csv` pero no está en el proyecto final.
- La partición se reconstruye exactamente desde la receta documentada del notebook 03: ordenar por `CUSTOMER_ID`, `train_test_split(..., test_size=0.20, stratify=y, random_state=42)`, ordenar índices, y cinco folds con `StratifiedKFold(shuffle=True, random_state=42)`.
- El hash original esperado es `d394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3`.
- `resultados_tuning.csv` contiene los hiperparámetros seleccionados **en train** del PSet #3.
- El script **no** calcula ninguna métrica sobre el holdout ni utiliza `docs/resultados_holdout.csv` para seleccionar modelos.

## Uso desde PowerShell (ya existe `$COMPOSE`)

1. Extraer y combinar el ZIP en `proyecto_final`.
2. Confirmar `Test-Path .\docs\resultados_tuning.csv` = `True`.
3. Ejecutar `docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests/test_gobierno_p4.py`.
4. Ejecutar **sin registrar modelos**:
   `docker compose @COMPOSE exec notebook python /workspace/scripts/09_entrenar_challenger.py`
5. Revisar `docs/gobierno/comparacion_cv_challenger.json` y confirmar que `champion` sigue en v1.
6. **Solo después de revisar el resultado**, si se desea registrar un nuevo challenger:
   `docker compose @COMPOSE exec notebook python /workspace/scripts/09_entrenar_challenger.py --registrar`

`--registrar` crea una **nueva versión** en el mismo registro MLflow y apunta el alias `challenger` hacia ella. NO toca el alias `champion`. Antes de registrarla se comparan ambos modelos con CV usando train; la prueba **no es independiente** porque estos algoritmos e hiperparámetros ya fueron seleccionados sobre los mismos folds en PSet #3.

## Límites y siguiente paso

- Los 1.409 registros reservados se excluyen del entrenamiento. Aunque se reconstruye la partición a partir de un snapshot etiquetado, los resultados del holdout **no** se usan para comparar o elegir candidatos.
- No hay datos genuinamente nuevos: este es un **ejercicio reproducible de gobierno/reentrenamiento**, no evidencia de que se haya corregido la deriva ni mejorado el desempeño en producción.
- Los datos y fechas de la simulación no deben mezclarse con observaciones reales.
- Antes de cualquier promoción: definir criterio de aprobación con dueño, registrar revisión humana, prueba de carga del nuevo artefacto en entorno aislado y procedimiento de rollback reversible.
- La API actualmente tiene un Champion cargado en memoria; modificar el alias no prueba por sí solo que FastAPI haya recargado el nuevo modelo. Nunca cambiar `champion` sin validar compatibilidad y ciclo de recarga.
