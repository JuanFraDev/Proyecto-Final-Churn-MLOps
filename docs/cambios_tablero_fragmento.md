### PSet #4 — Tablero local de monitoreo (pendiente de verificación en Docker)

**Motivo:** Visualizar los indicadores agregados de los ocho lotes, el cambio de distribución en `CONTRACT` del lote 6 y los tiempos de inferencia.

**Implementación:** Tablero Streamlit de solo lectura alimentado por `docs/monitoreo/indicadores_lotes.csv` y `docs/monitoreo/deriva_lotes.csv`, con imagen Docker y Compose adicional. El tablero no accede a etiquetas ni datos identificables.

**Pendiente:** Comprobar `docker compose ... up -d --build dashboard`, abrir `http://localhost:8501` y guardar capturas en `docs/evidencias/`.

**Limitación:** En ausencia de instrumentación HTTP, no se infiere tasa de error real. Los lotes son sintéticos y el monitoreo de desempeño queda pendiente de revelar las etiquetas según disponibilidad simulada.
