# PSet 4 — Paso 15: disparador de reentrenamiento (demostración segura)

## Alcance probado

Se verifica la disponibilidad de etiquetas **según el reloj simulado** y la caída de
Average Precision en **dos lotes consecutivos**. No basta detectar deriva PSI.
Referencia: `docs/gobierno/comparacion_cv_challenger.json` (Champion v1 CV).
Umbral: media AP CV - 2*desviación CV = ~0,63115.
En fecha simulada 2027-02-07 falta el lote 6 -> NO disparar.
En fecha simulada 2027-02-08 ya hay etiquetas de lotes 1..6: AP lote5 ~0,62544;
AP lote6 ~0,59246 -> disparador VERDADERO.
El subflow invocado usa `modo: revisar_v4` por defecto: **NO entrena, NO crea v5**, pausa
para aprobación humana y conserva Champion v1.

## Seguridad

- Endpoints HTTP solo en red interna Docker; `PIPELINE_JOB_TOKEN` obligatorio.
- El worker lee desde Snowflake predicciones y manifiesto; lee etiquetas privadas
  montadas en `/workspace/artifacts/simulacion/etiquetas_reservadas.csv`.
- El cálculo de AP usa únicamente las etiquetas liberadas hasta la fecha simulada.
- La respuesta contiene solo agregados; no se publican IDs ni etiquetas individuales.
- El trigger Schedule está **deshabilitado** por defecto: activarlo tal como está
  haría comprobaciones repetidas con fecha SIMULADA fija y no corresponde a
  automatización de producción. Para funcionamiento periódico real, implementar un
  reloj de eventos/cola de liberaciones y una clave idempotente por ventana
  antes de habilitarlo. El ensayo manual sí encadena automáticamente la revisión.
- En modo `iniciar_revision=true`, Kestra invoca `reentrenamiento` en `revisar_v4`.
  Este modo es una **revisión orquestada del artefacto ya reentrenado**. El modo
  `entrenar_nuevo` del flujo previo ejecuta entrenamiento real, pero crea una nueva
  versión; no está conectado por defecto, para evitar registros accidentales.

## Ejecución

Agregar `docker-compose.disparador.yml` a `$COMPOSE`, construir `disparador_worker`,
confirmar `/health`, ejecutar las 10 pruebas del nuevo módulo y luego importar
`kestra/flows/disparador_reentrenamiento.yml` en Kestra.

1. Ejecutar `2027-02-07`, `iniciar_revision=false`: ESPERANDO_ETIQUETAS.
2. Ejecutar `2027-02-08`, `iniciar_revision=false`: gatillo verdadero, NO invoca subflow.
3. Ejecutar `2027-02-08`, `iniciar_revision=true`: invoca `reentrenamiento` con
   `modo: revisar_v4`; el hijo quedará pausado hasta rechazo humano. Puede tomar
   captura del padre en espera, del hijo pausado y del resultado SUCCESS del padre.
4. Verificar MLflow (Champion v1; Challenger v4; decisión RECHAZADO).

## Pendientes de rúbrica, no ocultar

- Fuente de liberación con evento real o reloj simulado dinámico y **exactamente una vez**.
- Reentrenamiento nuevo iniciado por el evento (no solo revisión v4) con idempotencia.
- GitHub Actions CD a GHCR y un solo Compose reproducible.
- Ética por subgrupos, criterios de retirada y switch fallback demostrado.
- Resultado de negocio por lote, README de principio a fin, informe, pitch y demo.
- Los datos son del holdout original PSet3 (simulación retrospectiva, no prospección).
