"""Tablero de monitoreo agregado de simulacion PSet #4, sin etiquetas ni datos personales."""
from pathlib import Path
import os

import pandas as pd
import streamlit as st

DATA_DIR = Path(os.environ.get('MONITOR_DATA_DIR', '/app/data'))
INDICATORS = DATA_DIR / 'indicadores_lotes.csv'
DRIFT = DATA_DIR / 'deriva_lotes.csv'

st.set_page_config(page_title='Churn MLOps | Monitoreo', page_icon='📊', layout='wide')

@st.cache_data(ttl=30)
def load_tables():
    indicators = pd.read_csv(INDICATORS)
    drift = pd.read_csv(DRIFT)
    for df in [indicators, drift]:
        df.columns = [str(c).strip().lower() for c in df.columns]
        if 'lote_id' not in df:
            raise ValueError('Una tabla carece de la columna lote_id')
        df['lote_id'] = pd.to_numeric(df['lote_id'], errors='raise').astype(int)
        if df['lote_id'].duplicated().any():
            raise ValueError('Se detectaron lotes duplicados en el CSV')
        df.sort_values('lote_id', inplace=True)
    required_ind = {'clientes', 'prob_media', 'pct_contactar', 'latencia_media_ms',
                    'latencia_p95_ms', 'fallback', 'modelo_version'}
    required_drift = {'psi_contrato', 'chi2_contrato', 'chi2_p', 'pct_mensual_ref',
                      'pct_mensual_lote', 'alerta_contrato', 'alerta_cualquier_deriva'}
    for name, data, required in [('indicadores_lotes.csv', indicators, required_ind),
                                 ('deriva_lotes.csv', drift, required_drift)]:
        missing = required - set(data.columns)
        if missing:
            raise ValueError(f'{name}: faltan columnas {sorted(missing)}')
    for c in ['clientes','prob_media','pct_contactar','latencia_media_ms','latencia_p95_ms','fallback']:
        indicators[c] = pd.to_numeric(indicators[c], errors='coerce')
    for c in ['psi_contrato','chi2_contrato','chi2_p','pct_mensual_ref','pct_mensual_lote']:
        drift[c] = pd.to_numeric(drift[c], errors='coerce')
    for c in ['alerta_contrato','alerta_cualquier_deriva','alerta_tenure','alerta_charges']:
        if c in drift:
            drift[c] = drift[c].astype(str).str.strip().str.lower().isin(['true','1','yes','si','sí'])
    return indicators, drift

st.title('Monitoreo de producción simulada — Churn Telco')
st.caption('Ocho lotes sintéticos derivados del holdout del PSet #3 · Solo indicadores agregados · Sin etiquetas de abandono para puntuar')

if st.button('Actualizar archivos'):
    load_tables.clear()
    st.rerun()

try:
    ind, drv = load_tables()
except FileNotFoundError:
    st.error('No se encontraron los CSV. Ejecuta `python -m monitoreo.metricas_lotes` y monta docs/monitoreo en /app/data.')
    st.stop()
except Exception as exc:
    st.error(f'No se pudo leer el monitoreo: {exc}')
    st.stop()

# La referencia (lotes 1–5) no se compara contra sí misma.
# Solo los lotes 6–8 deben tener una fila en deriva_lotes.csv.
ref_ids = {1, 2, 3, 4, 5}
eval_ids = {6, 7, 8}
operativos = set(ind['lote_id'].astype(int))
evaluados = set(drv['lote_id'].astype(int))
if not eval_ids.issubset(evaluados) or not evaluados.issubset(eval_ids):
    st.warning('Faltan o sobran resultados en los lotes de evaluación de deriva (6–8).')
elif not ref_ids.issubset(operativos):
    st.warning('No se encontraron todos los lotes base (1–5) en los indicadores.')
else:
    st.caption('Referencia estadística: lotes 1–5 · Deriva evaluada: lotes 6–8.')

n_lotes = len(ind)
n_clientes = int(ind['clientes'].sum())
num_fallback = int(ind['fallback'].sum())
n_alertas = int(drv['alerta_cualquier_deriva'].sum())

c1,c2,c3,c4 = st.columns(4)
c1.metric('Lotes puntuados', f'{n_lotes}')
c2.metric('Predicciones vinculadas', f'{n_clientes:,}'.replace(',','.'))
c3.metric('Fallback registrados', f'{num_fallback}')
c4.metric('Lotes con alerta', f'{n_alertas}')

if n_alertas:
    ids = drv.loc[drv['alerta_cualquier_deriva'], 'lote_id'].tolist()
    st.warning('Alerta de deriva: ' + ', '.join(f'lote {i}' for i in ids))
else:
    st.info('No hay alertas de deriva activas en los resultados cargados.')

tab1, tab2, tab3, tab4 = st.tabs(['Operación', 'Deriva estadística', 'Datos y trazabilidad', 'Limitaciones'])
with tab1:
    st.subheader('Predicción y contacto por lote')
    a,b=st.columns(2)
    with a:
        st.caption('Probabilidad media estimada (0–1)')
        st.line_chart(ind.set_index('lote_id')[['prob_media']])
    with b:
        st.caption('Porcentaje de clientes recomendados para contacto (%)')
        st.bar_chart(ind.set_index('lote_id')[['pct_contactar']])
    st.subheader('Latencia de inferencia')
    st.caption('Medición dentro de FastAPI. No incluye viaje HTTP, cola ni escritura en Snowflake.')
    st.line_chart(ind.set_index('lote_id')[['latencia_media_ms','latencia_p95_ms']])
    with st.expander('Valores operativos completos'):
        st.dataframe(ind, use_container_width=True, hide_index=True)
with tab2:
    st.subheader('Distribución de contrato mensual')
    base = float(drv['pct_mensual_ref'].dropna().iloc[0]) if drv['pct_mensual_ref'].notna().any() else None
    if base is not None:
        st.caption(f'Referencia: lotes 1–5 · {base:.2f}% de contratos mensuales')
    plot = drv[['lote_id','pct_mensual_lote']].set_index('lote_id')
    st.bar_chart(plot)
    st.subheader('PSI de CONTRACT por lote')
    st.bar_chart(drv.set_index('lote_id')[['psi_contrato']])
    subset = [c for c in ['lote_id','psi_contrato','chi2_contrato','chi2_p',
              'pct_mensual_ref','pct_mensual_lote','alerta_contrato','alerta_cualquier_deriva'] if c in drv]
    st.dataframe(drv[subset], use_container_width=True, hide_index=True)
    st.caption('Los p-valores de la tabla pueden estar redondeados; 0.000000 no representa probabilidad exactamente cero.')
    ks_cols=[c for c in ['lote_id','ks_tenure_d','ks_tenure_p','alerta_tenure',
                        'ks_charges_d','ks_charges_p','alerta_charges'] if c in drv]
    if len(ks_cols)>1:
        st.subheader('KS para variables numéricas')
        st.dataframe(drv[ks_cols], use_container_width=True, hide_index=True)
with tab3:
    st.subheader('Estado resumido por lote')
    cols=[c for c in ['lote_id','periodo_simulado','clientes','fallback','modelo_version'] if c in ind]
    st.dataframe(ind[cols], use_container_width=True, hide_index=True)
    st.success('Los resultados se cargaron desde archivos agregados; no se exponen customer_id ni etiquetas.')
    st.markdown('**Fuentes locales:** `docs/monitoreo/indicadores_lotes.csv` y `docs/monitoreo/deriva_lotes.csv`')
with tab4:
    st.markdown('''
    - **No es monitoreo prospectivo real.** Los ocho lotes se simulan a partir de un único holdout ya utilizado en PSet #3.
    - **Las etiquetas aún están reservadas.** No es válido mostrar accuracy, recall, precisión o F1 de producción hasta liberarlas según la fecha simulada.
    - **PSI, chi-cuadrado y KS miden diferencias de distribución, no causalidad ni pérdida de desempeño.**
    - **Fallback = 0** significa cero casos *registrados*; no prueba tasa HTTP de error cero.
    - **Latencia** describe inferencia interna en la API; falta instrumentar latencia extremo a extremo y errores de solicitudes.
    - **Alertas y umbrales** son didácticos y requieren calibración para un entorno real.
    ''')
