# PSet4 — Paso 14: Orquestación y rechazo seguro del Challenger reentrenado

## Estado comprobado antes de incorporar este paso

- MLflow: `PSet3_Churn_Telco-modelo@champion` = v1, run `073176c1c6a14e12888e77500861ce73`.
- `@challenger` = v4, con `fase=reentrenamiento` y `sin_target_futuro=true`.
- El script 13 entrenó solo con 5634 del TRAIN original y etiquetas liberadas de lotes 1-5 (881), reservó exclusivamente lote 6 (176) para comparación.
- AP lote 6: v1=0.592460, Challenger reentrenado=0.594342; mejora = +0.001882; regla técnica no superada; costos hipotéticos empeoran.
- Datos sintéticos derivados del holdout del PSet3, **no** validación prospectiva independiente ni mejora empresarial observada.

## Función de los dos modos

El flujo `kestra/flows/reentrenamiento.yml` tiene input `modo`:

- `revisar_v4` (**predeterminado, recomendado ahora**): no entrena ni registra otra versión, vuelve a validar el reporte, la separación de datos y los aliases; se detiene en pausa, registra un rechazo humano en MLflow y comprueba que champion v1 permanezca intacto. **Es la orquestación de revisión de un entrenamiento ya realizado**, no una ejecución de entrenamiento dentro de Kestra.
- `entrenar_nuevo` (**solo por decisión consciente**): Kestra llama al worker para ejecutar el script 13 con `--registrar`, creará **otra nueva versión** del candidato en MLflow (probablemente v5), y luego pausa para aprobación. Este modo demuestra el entrenamiento y registro desde Kestra, sin modificar `champion`. Evitar reejecutarlo por error.

**No hay trigger real automático por evento de desempeño o calendario en este complemento.** La activación de reentrenamiento ya se justificó con la AP de los lotes 5-6 liberados. La ejecución se inicia manualmente en Kestra; para una entrega estricta se debe conectar a un flujo de liberación de etiquetas o agregar un trigger calendarizado que verifique disponibilidad, evitando usar la alerta de solo deriva. Tampoco reemplaza un conjunto prospectivo nuevo.

## Instalar

Descomprime el ZIP dentro del directorio que CONTIENE `proyecto_final` (sin eliminar archivos existentes).

Desde PowerShell, ubicándote en `proyecto_final`, agrega el overlay:

```powershell
if (-not ($COMPOSE -contains 'docker-compose.gobierno.yml')) {
    $COMPOSE += @('-f', 'docker-compose.gobierno.yml')
}
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build gobierno_worker
docker compose @COMPOSE ps gobierno_worker
```

Comprueba el health desde la red interna Docker:

```powershell
docker compose @COMPOSE exec notebook python -c "import urllib.request; print(urllib.request.urlopen('http://gobierno_worker:8765/health',timeout=5).read().decode())"
```

Respuesta esperada: `{"status":"ready","worker":"gobierno"}`.

Pruebas:

```powershell
docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests/test_gobierno_kestra_p4.py
```

## Ejecutar el flujo de Kestra

1. En `http://localhost:8080`, importa `kestra/flows/reentrenamiento.yml`. Namespace `pset2.churn`.
2. Ejecuta **modo `revisar_v4`**, fecha simulada `2027-02-08`, lote evaluación `6` y `permitir_promocion_real=false`.
3. Espera `PAUSED` y captura la evidencia de la tarea `aprobacion_humana`.
4. Pulsa **Resume**; deja **aprobar** apagado (`false`), escribe revisor y motivo explicativo: `La mejora de AP de 0.001882 no supera la regla tecnica y el costo simulado empeora; conservar champion v1`.
5. Debe terminar `SUCCESS`. El worker guarda JSON por ID de ejecución en `docs/gobierno/ejecuciones_reentrenamiento_kestra/` y registra los tags `decision_humana=RECHAZADO`, `revision_kestra`, `motivo_decision` en la versión v4.
6. Si se marca `aprobar=true`, la decisión **debe fallar y NO modificar champion**, pues `gate=false`. Este rechazo técnico es correcto, no bug.

Comprobar:

```powershell
docker compose @COMPOSE exec notebook python -c "from mlflow import MlflowClient; c=MlflowClient(tracking_uri='http://mlflow:5000'); n='PSet3_Churn_Telco-modelo'; a=c.get_model_version_by_alias(n,'champion'); b=c.get_model_version_by_alias(n,'challenger'); print('Champion',a.version,'Challenger',b.version); print('Decision',c.get_model_version(n,b.version).tags.get('decision_humana'))"
```

Debe mostrar `Champion 1 Challenger 4 Decision RECHAZADO` (si no se ejecutó `entrenar_nuevo`).

### Seguros operativos

- Worker con token por header y red Docker interna, sin publicación de puerto a Windows.
- Lista blanca de acciones; no ejecuta comandos aportados por solicitudes.
- Idempotencia por `execution.id` de Kestra. Si falla la preparación, no repetir automáticamente el registro: crear nueva ejecución luego de investigar.
- Comprueba `fase=reentrenamiento`, `sin_target_futuro=true`, los tamaños del TRAIN, los lotes, la AP gatillo, la puerta técnica y la versión inmutable del champion.
- No usa ni divulga customer_ids ni etiquetas por fila en outputs.
- Si `aprobar=true`, se bloquea una puerta técnica falsa. Solo una puerta verdadera y un segundo input explícito permitirían promoción real; no usar ese input en la simulación vigente.
- **Kestra 1.3.x** usa el filtro Pebble `| json` para serializar campos humanos en el cuerpo HTTP. Si migras a Kestra 2.0, usa `| toJson`.
- Si la API no recarga el alias inmediatamente, verificar en `/modelo` como en el Paso 11.

## Evidencias para el informe

- Corrida MLflow `PSet4_Churn_Reentrenamiento`, fase de reentrenamiento, y modelo v4 registrado.
- JSON `docs/gobierno/reentrenamiento_etiquetas_lote06.json`.
- Kestra: Flow `reentrenamiento`, tareas preparar, pausa, rechazo y cierre.
- MLflow tags de rechazo del modelo v4.
- API `champion` v1 sin cambio.

**Pendientes para rubricar como ciclo productivo completo**: activar automáticamente por las métricas cuando llegan etiquetas (no por deriva sola), usar datos realmente nuevos no presentes en holdout, y conectar el dashboard de alertas y reentrenamientos. El Paso 14 automatiza revisión de versión v4 y ofrece el camino de entrenamiento desde Kestra, pero no convierte datos sintéticos en datos prospectivos.
