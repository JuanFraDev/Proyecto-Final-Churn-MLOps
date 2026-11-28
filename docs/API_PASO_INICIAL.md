# PSet4 — API de predicción (etapa inicial)

## Precondiciones
- Proyecto final integrado y `mlflow` recuperado con alias `champion`.
- `docker compose` con overlays base, reutilizar, orquestación y API.
- PSet3 guardó en el modelo el pipeline completo (features + preprocesador + estimador).
- **No copiar `.env`, `.env.snowflake`, PEM ni tokens a GitHub.**

## Instalar
1. Fusionar el ZIP en `CienciaDeDatos/`, sin borrar archivos anteriores.
2. Revisar `docs/sql/crear_predicciones.sql`, ejecutarlo en Snowflake por bloques con los roles indicados. Conceder a la cuenta de servicio solamente INSERT en la tabla de predicciones.
3. En PowerShell dentro de `proyecto_final`:

```powershell
$COMPOSE = @('-f','docker-compose.yml','-f','docker-compose.reutilizar.yml','-f','docker-compose.orquestacion.yml','-f','docker-compose.api.yml')
docker compose @COMPOSE config -q
docker compose @COMPOSE up -d --build api
docker compose @COMPOSE ps
```

4. Visitar `http://localhost:8000/salud`, `http://localhost:8000/modelo`, `http://localhost:8000/docs`.
5. Usar el ejemplo `docs/ejemplo_peticion.json` en Swagger `/docs` con `POST /predecir`.
6. Consultar en Snowflake:

```sql
USE ROLE SYSADMIN;
SELECT ID_PREDICCION, FECHA_UTC, CUSTOMER_ID, PROBABILIDAD,
       PREDICCION, DECISION, VERSION_MODELO, RUN_ID, RESPALDO, LATENCIA_MS
FROM PSET2_CHURN.OPERACION.PREDICCIONES
ORDER BY FECHA_UTC DESC LIMIT 10;
```

## Pruebas unitarias rápidas

```powershell
docker compose @COMPOSE exec api python -m pytest -q tests/
```

Estas son pruebas unitarias de contrato, fallback y reglas de negocio usando un modelo simulado. **Todavía no** constituyen la prueba de reproducción de métricas con el artefacto real ni la CI de GitHub; esas dos pruebas quedan para la siguiente etapa.

## Reglas
- El champion actual es regresión logística v1 y umbral 0,20 de OOF train.
- Cada nueva petición consulta el alias; un rollback se observa en `/modelo` sin reconstruir la imagen.
- El fallback reproduce exactamente `ReglaNegocio(meses_limite=12)` (<12 meses, contrato mensual). El campo `probabilidad` es `null` en respaldo porque la regla no produce probabilidad calibrada.
- No se devuelve 200 si la escritura en Snowflake falla; se devuelve 503.
- El CSV de Telco es transversal: una probabilidad no equivale a impacto causal de una campaña.
- No hay todavía fixture de modelo offline ni workflow CI/CD; se prepararán en la etapa siguiente.
