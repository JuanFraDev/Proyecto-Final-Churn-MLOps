## PSet #4 — Integración continua de la API (pendiente de comprobación remota)

- **Evidencia local:** `POST /predecir` devolvió HTTP 422 con `CONTRACT` inválido; `pytest` aprobó 9/9 pruebas con un aviso de deprecación.
- **Corrección incorporada:** `.github/workflows/ci-api.yml` construye la imagen del servicio y ejecuta las mismas pruebas en GitHub Actions, sin claves reales.
- **Evidencia por adjuntar:** captura de la primera ejecución remota exitosa y artefacto JUnit.
- **Alcance:** CI, no CD. Pruebas unitarias simuladas, no pruebas de extremo a extremo contra Snowflake.
