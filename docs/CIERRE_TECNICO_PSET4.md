# PSet #4 — Cierre técnico, resultados y matriz de evidencias

**Proyecto:** Churn Telco — Ciencia de Datos / MLOps  
**Fecha de consolidación:** 28 de noviembre de 2026  
**Repositorio:** <https://github.com/JuanFraDev/Proyecto-Final-Churn-MLOps>  
**Alcance:** prototipo académico local con ocho lotes y fechas **simuladas**, no un servicio de producción real.

> Este documento consolida resultados aportados en ejecuciones locales y componentes verificados en el repositorio. No representa una reinstalación desde cero, una auditoría de seguridad exhaustiva ni una validación prospectiva.

## 1. Resumen ejecutivo

Se integró un pipeline que comprende ingesta Kestra, almacenamiento Snowflake, transformaciones dbt Bronze/Silver/Gold, OBT Spark, entrenamiento y registro MLflow, inferencia FastAPI, scoring de lotes sintéticos, monitoreo de deriva y desempeño, reentrenamiento controlado por liberación de etiquetas, revisión humana y demostración aislada de rollback. La API conserva el alias `champion` para el modelo v1 y registra la decisión de rechazo del candidato reentrenado v4.

El ejercicio confirma el funcionamiento de los **mecanismos técnicos** en el entorno validado; no acredita beneficio comercial causal, reentrenamiento desatendido en producción ni reproducibilidad desde una instalación limpia sin configuración adicional de Snowflake y secretos.

## 2. Matriz de evidencias

| Componente | Evidencia observada | Resultado/estado | Dónde verificar |
|---|---|---|---|
| Ingesta y calidad | Snapshot de 7.043 clientes; 7.043 IDs únicos; 1.869 abandonos; 11 `TOTAL_CHARGES` nulos | Validado en entorno local | `docs/diagnostico_calidad_confirmado.md`; SQL de calidad |
| Transformaciones dbt | 6 modelos; 36 pruebas satisfactorias | Validado en pipeline local | `dbt/models/`; flujo `pipeline_completo` de Kestra |
| Modelo estrella y OBT | Gold: cliente 7.043, contrato 24, servicios 322, hechos 7.043; OBT 7.043 | Validado localmente | `docs/modelo_dimensional.png`; `docs/sql/validar_star_schema.sql` |
| Champion | Modelo `PSet3_Churn_Telco-modelo`, alias `champion`, versión 1; run `073176c1c6a14e12888e77500861ce73` | Confirmado en API `/modelo` | MLflow local / FastAPI local |
| Scoring sintético | 8 lotes; 1.409 predicciones de 1.409 clientes, sin duplicados y sin fallback en la simulación | Validado localmente | `docs/simulacion/`; `docs/monitoreo/` |
| Deriva de covariables | Lote 6 alterado deliberadamente en `CONTRACT`; PSI ≈ 1,475; alerta alta | Validado localmente | `docs/monitoreo/deriva_lotes.csv`; Kestra monitoreo |
| Etiquetas retardadas | Horizonte simulado de 28 días; las etiquetas no se usan durante scoring | Validado por diseño y pruebas | `simulacion/evaluar_etiquetas_retrasadas.py` |
| Reentrenamiento controlado | Train original 5.634 + lotes 1–5 etiquetados 881 = 6.515; lote 6 reservado para evaluación | Validado localmente | `docs/gobierno/reentrenamiento_etiquetas_lote06.json` |
| Promoción gobernada | Lote 6: AP Champion 0,592460 vs Challenger v4 0,594342; diferencia +0,001882; aprobación humana denegada | Champion v1 conservado; Challenger v4 rechazado | `docs/gobierno/`; Kestra y MLflow |
| Rollback | Cambio de alias en API aislada v3 → v1, sin cambiar Champion de la API principal | Demostración validada | `docs/gobierno/rollback_api_aislada.json` |
| Disparador | Comprueba liberación y dos caídas consecutivas de AP; llama al subflujo de revisión, pausado para decisión humana | Validado mediante ejecución manual de Kestra | `kestra/flows/disparador_reentrenamiento.yml` |
| Pruebas unitarias/contrato | 59 pruebas de la imagen API con montaje de `gobierno/` | `59 passed`, ejecución local reportada | `.github/workflows/ci-api.yml` |
| CI | GitHub Actions construye imagen y ejecuta suite de pruebas | `success` en el commit `811e9bd7` | <https://github.com/JuanFraDev/Proyecto-Final-Churn-MLOps/actions/runs/46131735649> |
| Publicación de imagen | Pipeline de GHCR ejecutado tras CI | Workflow `success`; la descarga anónima aún no fue comprobada | <https://github.com/JuanFraDev/Proyecto-Final-Churn-MLOps/actions/runs/46131889229> |
| Respaldo | 4 tests aprobados; API aislada `8002/salud` respondió `modo: respaldo`, `modelo_cargado: false`; API principal `8000/modelo` siguió Champion v1 | Validado localmente; contenedor temporal detenido | `tests/test_respaldo.py`, `tests/test_comportamiento.py` y salidas PowerShell |
| Análisis de negocio y subgrupos | Auditoría retrospectiva de los 1.409 casos con informes agregados, sin nueva inferencia | Ejecutada localmente; **pendiente publicar `docs/negocio/` en GitHub** | `docs/negocio/segmentos_hasta_2027-02-22.csv`, `resumen_segmentos_hasta_2027-02-22.json` |

## 3. Indicadores del análisis de negocio

| Indicador global de los 1.409 casos | Valor |
|---|---:|
| Abandonos | 374 |
| Contactos recomendados | 698 (49,54 %) |
| TP / FP / FN / TN | 320 / 378 / 54 / 657 |
| Average Precision | 0,660424 |
| Recall | 85,56 % |
| Precisión | 45,85 % |
| Tasa de falsos positivos | 36,52 % |
| Costo del modelo **hipotético**, por 100 clientes | USD 2.887,86 |
| Costo sin contactos **hipotético**, por 100 clientes | USD 3.185,24 |
| Ahorro **hipotético**, por 100 clientes | USD 297,37 |

El ahorro ilustrativo presupone USD 5 por contacto, USD 120 por abandono y una eficacia del contacto del 20 %. Es una estimación **condicionada a supuestos**, no un ahorro verificado con campañas reales.

### Brechas exploratorias (puntos porcentuales)

| Dimensión | Brecha de recall | Brecha de FPR |
|---|---:|---:|
| Género | 3,82 | 3,76 |
| Adulto mayor | 13,71 | 25,95 |
| Contrato | 92,51 | 65,22 |
| Antigüedad | 40,19 | 60,67 |

El recall por contrato es 92,51 % para mes a mes, 33,33 % para un año y 0 % para dos años. La heterogeneidad requiere investigar los tamaños efectivos y los positivos de cada grupo antes de concluir que existe un problema de equidad. El lote 6 incluye una perturbación artificial de `CONTRACT`.

## 4. Limitaciones que deben declararse en la presentación

1. **Fuente transversal:** los 8 lotes provienen del holdout de PSet #3; sus fechas son sintéticas y los resultados no son evaluación prospectiva independiente.
2. **No producción real:** Kestra automatiza el encadenamiento, pero el disparador se ejecutó manualmente; faltan scheduler robusto, reloj dinámico, idempotencia temporal y controles para despliegue permanente.
3. **Reproducibilidad:** el entorno local conserva volúmenes y roles configurados de Snowflake/MLflow; una clonación limpia no reproduce automáticamente todo el pipeline.
4. **Persistencia del respaldo:** en el Paso 19 se confirmó el modo respaldo en una API temporal y pruebas unitarias de su regla; no se ejecutó una nueva predicción de respaldo persistida en Snowflake.
5. **Calidad/fidelidad:** los controles RAW→OBT comprueban ID, conteos, abandono y antigüedad; no son reconciliación exhaustiva atributo por atributo del CSV original.
6. **Fairness:** las métricas son descriptivas; faltan intervalos de incertidumbre, análisis de grupos pequeños y evidencia causal.
7. **Seguridad:** `.gitignore` y CI evitan algunos patrones de secretos; no sustituyen un escáner exhaustivo, hardening de servidores ni revisión de seguridad externa.
8. **GHCR:** el workflow de publicación concluyó satisfactoriamente, pero la disponibilidad pública y un `docker pull` anónimo todavía no se han verificado en esta conversación.

## 5. Cierre documental inmediato

- [x] Código de gobierno, reentrenamiento, rollback y disparador publicado en `main`.
- [x] CI del código publicado con resultado `success`.
- [x] Publicación de imagen GHCR con workflow `success`.
- [x] Prueba de respaldo en API aislada y Champion intacto.
- [x] Auditoría agregada de negocio y subgrupos ejecutada localmente.
- [ ] Incorporar a GitHub los archivos agregados de `docs/negocio/` y este documento.
- [ ] Actualizar `docs/cambios.md` y `docs/checklist_evidencias.md`, que todavía presentan avances ya logrados como pendientes.
- [ ] Actualizar las secciones 11 y 12 de `README.md` para reflejar GHCR, 59 tests, análisis de segmentos y cierre del respaldo.
- [ ] Conservar capturas de Kestra (pipeline, monitoreo, pausa/rechazo), MLflow (aliases), API (Champion/respaldo), GitHub Actions y dashboard. Publicar solo evidencia sin credenciales ni datos individuales.
- [ ] Preparar memoria final y diapositivas con resultados, limitaciones y demostración.

## 6. Conclusión

El proyecto demuestra la integración y gobernanza de un ciclo MLOps académico, más allá del entrenamiento del modelo: trazabilidad, inferencia, alertas de deriva, liberación simulada de etiquetas, evaluación de candidatos, aprobación humana, rollback aislado, respaldo e integración continua. La decisión de **no promover** el Challenger v4 por beneficio técnico insuficiente forma parte del resultado positivo de gobernanza. Para la entrega es indispensable distinguir rigurosamente **éxito funcional en un entorno controlado** de **beneficios y confiabilidad de un sistema en producción real**.
