# PSet 4 — Paso 10: validación, decisión y rollback **aislado** de modelos

## Estado constatado en MLflow

- Registry: `PSet3_Churn_Telco-modelo`.
- Champion: v1, run `073176c1c6a14e12888e77500861ce73`.
- Challenger: v3, run `9725b5dda9434b13b6470dd033b2fd24`.
- Comparación CV sobre el mismo TRAIN: AP 0,653788 frente a 0,669069. Diferencia 0,015281 < desviación máxima 0,017210. No hay aprobación automática.
- Holdout de 1.409 registros excluido. No usarlo para seleccionar hiperparámetros ni dar una falsa evaluación independiente.
- Advertencia del registro: MLflow infirió campos enteros; validar el comportamiento ante nulos y firma. Una prueba positiva sobre datos completos no valida automáticamente nulos en todas las columnas.

## Instalación

Extraer el ZIP en la carpeta *CienciaDeDatos* para combinarse con `proyecto_final`. No sustituye código anterior. Desde PowerShell en proyecto_final, con `$COMPOSE` definido:

```powershell
docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests/test_gobierno_registry_p4.py
```

## A. Verificación técnica de ambos modelos (sin cambios)

```powershell
docker compose @COMPOSE exec notebook python /workspace/scripts/10_validar_gobierno_registry.py verificar
```

Revisa `docs/gobierno/validacion_artefactos_registry.json`. Verifica integridad de snapshot y split; carga ambas versiones desde MLflow, corre 8 predicciones de una muestra de TRAIN y comprueba que las probabilidades sean finitas y estén entre cero y uno. No usa holdout, no cambia alias.

## B. Registro de rechazo humano (requiere decisión consciente del usuario)

La regla de variabilidad **NO** se superó. Si decides formalizar el rechazo, ejecuta:

```powershell
docker compose @COMPOSE exec notebook python /workspace/scripts/10_validar_gobierno_registry.py rechazar --revisor "TU_IDENTIFICADOR" --motivo "La mejora de AP no supera la variabilidad entre folds" --confirmo-rechazo
```

Crea `docs/gobierno/decision_humana_challenger.json` y tags en la versión **3**, pero conserva ambas versiones y ambos alias. No otorga una aprobación automática. Conserva evidencia del motivo y revisor real.

## C. Ensayo aislado de rollback (no afecta /modelo)

```powershell
docker compose @COMPOSE exec notebook python /workspace/scripts/10_validar_gobierno_registry.py rollback-demo --confirmo-ensayo
```

Solo mueve el alias de prueba `rollback_demo_pset4`: v3 → v1, y verifica que `champion` siga en v1. Se negará a sobrescribir ese alias si ya existía. Genera `docs/gobierno/rollback_alias_aislado.json`. **Esto NO satisface por sí solo la rúbrica que pide mover el alias real `champion` y ver el cambio en `/modelo`.** Para esa prueba se necesita validar primero la recarga dinámica de FastAPI y acordar una ventana controlada, con restauración v1.

## Limitaciones que NO deben ocultarse

1. Este paso demuestra gobernanza del Model Registry, no un reentrenamiento con información nueva. La rúbrica de PSet 4 exige un pipeline Kestra con pausa de aprobación y una ventana de lotes cuyo target ya llegó; luego comparar en un lote etiquetado no visto.
2. La alerta del lote 6 no demuestra por sí sola una disminución causal ni implica reentrenamiento automático. Se alteró `CONTRACT` artificialmente sin modificar el target.
3. La API puede conservar un modelo cargado en memoria: mover un alias no garantiza que `GET /modelo` cambie inmediatamente. Debe existir un mecanismo probado de recarga sin reconstruir imagen.
4. Al registrar el Challenger MLflow advirtió que su firma tiene campos enteros: antes de cualquier aprobación real revisar nulos, columnas y rangos, y probar entradas representativas.

## Evidencia de la etapa

- Ejecución de pruebas de Python.
- Comparación CV y decisión de revisión humana.
- Smoke test de modelo cargado desde MLflow.
- Tags de decisión de la versión 3, si se decide rechazarla.
- Alias de ensayo: v3 → v1, manteniendo `champion` en v1.
