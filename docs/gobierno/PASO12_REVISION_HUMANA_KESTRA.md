# Paso 12: compuerta humana en Kestra (rechazo supervisado)

## Qué demuestra

- Kestra se detiene en `PAUSED` y solicita una decisión humana con motivo.
- Con los resultados reales del PSet #3 (AP CV 0.653788 frente a 0.669069; variabilidad máxima 0.017210), la promoción no cumple la regla: el camino justificable es **rechazar**.
- Elegir `aprobar=true` da error deliberadamente y **no toca** el alias `champion`.
- Registra en logs quién reanudó la ejecución y qué razón declaró.
- Es una revisión de un Challenger **ya entrenado y rechazado**; no equivale al reentrenamiento real con etiquetas de lotes liberados exigido por la sección 7.2 de la rúbrica.

## Cómo ejecutarlo

1. En la consola de Kestra (`http://localhost:8080`), importar `kestra/flows/revision_challenger_p4.yml`.
2. Ejecutar con `lote_alerta=6` y `fecha_simulada=2027-02-22`.
3. Guardar captura de la ejecución en estado `PAUSED`.
4. En `Overview`, seleccionar `Resume`, elegir `aprobar=false`, escribir motivo de rechazo.
5. Verificar en Logs las tareas `registrar_rechazo` y `nota_de_alcance`. Guardar captura del estado final `SUCCESS`.
6. Verificar los alias y el rechazo en MLflow desde PowerShell:

```powershell
docker compose @COMPOSE exec notebook python /workspace/scripts/12_verificar_gobierno_final.py
```

> El rechazo en MLflow ya se registró en el Paso 10 mediante `10_validar_gobierno_registry.py rechazar`; este flujo **no vuelve a escribir** en MLflow.

## Evidencia previa necesaria

- `docs/gobierno/comparacion_cv_challenger.json`
- `docs/gobierno/registro_challenger.json`
- `docs/gobierno/decision_humana_challenger.json`
- `docs/gobierno/rollback_api_aislada.json`
- Pantalla de Kestra `PAUSED`, pantalla reanudada y salida de comprobación de alias.

## Pendientes que NO se dan por resueltos

La sección 7.2 de la rúbrica exige un `reentrenamiento.yml` real: disparador (deriva más caída de desempeño o calendario), sólo etiquetas ya liberadas, ventana histórica/reciente explícita, misma preparación, entrenamiento sin repetir tuning, registro de corrida `fase=reentrenamiento`, comparación en lote etiquetado no visto por los dos modelos y compuerta de aprobación. La prueba actual es una **primera etapa de gobierno**, no su sustituto. Mantener esa distinción en la memoria técnica.
