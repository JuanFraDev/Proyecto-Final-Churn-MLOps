# PSet 4 — Ensayo aislado de recarga de modelos en una API

## Propósito
Demostrar que el **mismo `GestorModelo`** de la API de FastAPI reconsulta un alias de MLflow y actualiza `/modelo` sin reconstruir Docker. Se hace mediante una API *read-only* en el puerto 8001, para no incumplir el rechazo humano del Challenger v3.

## Límites
- No modifica el alias real `champion`; debe permanecer en v1.
- No escribe predicciones en Snowflake ni expone `POST /predecir`.
- No constituye prueba final de promoción de `champion` real exigida en sección 4 del PSet 4. Esa prueba requiere aprobación explícita y un período de mantenimiento controlado. Evitarla si se mantuvo la decisión de rechazar el Challenger.
- Mantener la política de entrenamiento/holdout; este ensayo no usa etiquetas.

## Instalación (desde `proyecto_final`)

```powershell
.\scripts\11_habilitar_alias_configurable.ps1
# Agregar docker-compose.rollback-demo.yml al array $COMPOSE existente.
$COMPOSE += @('-f','docker-compose.rollback-demo.yml')
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build api_rollback_demo
```

Comprobar `http://localhost:8001/modelo` (v1, alias `rollback_demo_pset4`); `http://localhost:8000/modelo` debe ser v1, alias `champion`.

```powershell
docker compose @COMPOSE exec notebook python -m pytest -q /workspace/tests/test_rollback_demo_p4.py
docker compose @COMPOSE exec notebook python /workspace/scripts/11_demostrar_rollback_api.py --confirmo-ensayo
Get-Content .\docs\gobierno\rollback_api_aislada.json
```

Resultado esperado: demo v1 → v3 → v1; API real siempre v1; artifact `rollback_api_aislada.json`.

**Si falla**: el script intenta restaurar el alias demo a v1 en `finally`. Verificar por separado MLflow y ambas URLs. El log indica si la restauración también falló. Si el alias demo no vuelve a v1, corregirlo antes de otros ensayos. No lanzar procesos batch mientras se inspeccionan estas versiones.

## Evidencia
Capturas antes, durante y después del GET `/modelo` del servicio aislado y JSON generado. Las comprobaciones se hacen desde notebook como cliente del registry; no se requiere rebuild tras cada cambio de alias. Para una prueba con cambios explícitos del alias real se debe planificar una parada controlada y aprobar formalmente el ejercicio, dado que el Challenger actual está rechazado.
