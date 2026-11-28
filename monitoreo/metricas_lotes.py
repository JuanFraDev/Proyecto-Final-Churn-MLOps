"""Monitoreo SOLO LECTURA de 8 lotes simulados (sin consultar etiquetas).

Ejecutar desde el contenedor notebook:
    python -m monitoreo.metricas_lotes

Calcula cobertura, versionado, tasa de contacto, latencias de inferencia,
PSI/chi-cuadrado en CONTRACT, y KS para TENURE_MONTHS y MONTHLY_CHARGES.
Toma lotes 1..5 como referencia y evalúa lote 6..8 (no evalúa retrospectivamente
el mismo baseline del que se aprende). No modifica Snowflake ni el Champion.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, ks_2samp

from simulacion.puntuar_lotes import conectar, EXPECTED_SNAPSHOT, extraer_datos

DB = 'PSET2_CHURN.OPERACION'
REF = (1, 2, 3, 4, 5)
EVAL = (6, 7, 8)
CONTRATOS = ('Month-to-month', 'One year', 'Two year')
ALPHA = 0.5


def psi_categorico(ref: list[str], obs: list[str], categorias=CONTRATOS, alpha=ALPHA) -> float:
    """PSI con suavizado Dirichlet para evitar ln(0); sin categorías aprendidas de test."""
    if len(ref) == 0 or len(obs) == 0:
        raise ValueError('PSI requiere distribuciones no vacías')
    desconocidas = (set(ref) | set(obs)) - set(categorias)
    if desconocidas:
        raise ValueError(f'Categorías imprevistas: {sorted(desconocidas)}')
    r, o = Counter(ref), Counter(obs)
    k = len(categorias)
    pref = np.array([(r.get(x, 0)+alpha)/(len(ref)+alpha*k) for x in categorias])
    pobs = np.array([(o.get(x, 0)+alpha)/(len(obs)+alpha*k) for x in categorias])
    return float(np.sum((pobs-pref)*np.log(pobs/pref)))


def chi_categorico(ref: list[str], obs: list[str], categorias=CONTRATOS) -> tuple[float, float]:
    r, o = Counter(ref), Counter(obs)
    tabla = np.array([[r.get(x, 0) for x in categorias], [o.get(x, 0) for x in categorias]])
    # Eliminar categorías globalmente vacías (evita error en chi2_contingency).
    tabla = tabla[:, tabla.sum(axis=0) > 0]
    if tabla.shape[1] < 2:
        return 0.0, 1.0
    estadistico, p, _, _ = chi2_contingency(tabla, correction=False)
    return float(estadistico), float(p)


def deriva_contrato(referencia: list[str], actual: list[str]) -> dict:
    psi = psi_categorico(referencia, actual)
    chi2, p = chi_categorico(referencia, actual)
    return {
        'psi_contrato': round(psi, 6),
        'chi2_contrato': round(chi2, 4),
        'chi2_p': round(p, 10),
        'pct_mensual_ref': round(100 * referencia.count('Month-to-month') / len(referencia), 2),
        'pct_mensual_lote': round(100 * actual.count('Month-to-month') / len(actual), 2),
        'alerta_contrato': bool(psi >= 0.20 and p < 0.01),
        'observacion_contrato': bool(psi >= 0.10),
    }


def ks_numerico(ref: list[float], obs: list[float]) -> dict:
    if not ref or not obs:
        raise ValueError('KS necesita ambas muestras')
    r = ks_2samp(np.asarray(ref, dtype=float), np.asarray(obs, dtype=float), alternative='two-sided')
    return {'ks_d': round(float(r.statistic), 6), 'ks_p': round(float(r.pvalue), 10),
            'alerta_ks': bool(r.statistic >= .20 and r.pvalue < .01)}


def obtener(conn) -> tuple[pd.DataFrame, pd.DataFrame]:
    with conn.cursor() as cur:
        cur.execute(f'''SELECT LOTE_ID, REGISTROS_ESPERADOS, PERIODO_SIMULADO,
                    DERIVA_INDUCIDA, SNAPSHOT_SHA256
                    FROM {DB}.LOTES_SIMULADOS ORDER BY LOTE_ID''')
        metas = cur.fetchall()
        cur.execute(f'''SELECT e.LOTE_ID, e.CUSTOMER_ID, e.DATOS,
                p.ID_PREDICCION, p.PROBABILIDAD, p.PREDICCION,
                p.LATENCIA_MS, p.VERSION_MODELO, p.RUN_ID, p.RESPALDO,
                p.SNAPSHOT_SHA256
                FROM {DB}.ENTRADAS_LOTE_SIMULADO e
                LEFT JOIN {DB}.PREDICCIONES_LOTE_SIMULADO p
                  ON e.LOTE_ID=p.LOTE_ID AND e.CUSTOMER_ID=p.CUSTOMER_ID
                ORDER BY e.LOTE_ID, e.CUSTOMER_ID''')
        filas = cur.fetchall()
    mm = pd.DataFrame(metas, columns=['lote_id','esperados','periodo','drift_planeado','snapshot'])
    registros = []
    for lote, cid, obj, idpred, prob, contacto, latencia, version, run, respaldo, snap in filas:
        data = extraer_datos(obj)  # Exige 21 campos sin etiquetas ni IDs en features.
        registros.append({'lote_id':int(lote), 'customer_id':str(cid),
                          'contract':data['CONTRACT'],
                          'tenure':float(data['TENURE_MONTHS']),
                          'charges':float(data['MONTHLY_CHARGES']),
                          'id_prediccion':idpred, 'probabilidad':prob,
                          'contacto':contacto, 'latencia_ms':latencia,
                          'version':version, 'run_id':run, 'respaldo':respaldo,
                          'snapshot':snap})
    return mm, pd.DataFrame(registros)


def verificar(m: pd.DataFrame, d: pd.DataFrame):
    if list(m['lote_id'].astype(int)) != list(range(1,9)):
        raise ValueError('Debe haber ocho lotes con IDs del 1 al 8')
    if not all(s == EXPECTED_SNAPSHOT for s in m['snapshot']):
        raise ValueError('Hash snapshot del manifiesto incorrecto')
    if len(d) != 1409 or d['customer_id'].nunique() != 1409:
        raise ValueError('No hay exactamente 1409 clientes únicos entre lotes')
    if d.duplicated(['lote_id','customer_id']).any():
        raise ValueError('Existen registros duplicados en staging/joins')
    if d['id_prediccion'].isna().any():
        raise ValueError('Predicciones incompletas: todavía no generar informe')
    if d['id_prediccion'].nunique() != len(d):
        raise ValueError('Existen identificadores de predicción reutilizados')
    for _, r in m.iterrows():
        if int((d['lote_id']==r.lote_id).sum()) != int(r.esperados):
            raise ValueError(f'Lote {r.lote_id} incompleto o excedido')
    if not set(d['version'].astype(str)) == {'1'} or d['run_id'].isna().any() or d['run_id'].nunique() != 1:
        raise ValueError('Se mezclaron versiones de Champion o run_id')
    if d['respaldo'].fillna(True).astype(bool).any():
        raise ValueError('No se pueden mezclar predicciones de respaldo con Champion')
    if d['snapshot'].ne(EXPECTED_SNAPSHOT).any():
        raise ValueError('Hash del modelo no coincide con snapshot esperado')
    if not d['probabilidad'].between(0,1).all() or not d['latencia_ms'].ge(0).all():
        raise ValueError('Predicciones o latencias inválidas')


def producir(m: pd.DataFrame, d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    verificar(m, d)
    operacion = []
    for lote, g in d.groupby('lote_id', sort=True):
        operacion.append({'lote_id':int(lote), 'clientes':len(g),
          'prob_media':round(float(g['probabilidad'].mean()),4),
          'pct_contactar':round(100*float(g['contacto'].mean()),2),
          'latencia_media_ms':round(float(g['latencia_ms'].mean()),2),
          'latencia_p95_ms':round(float(g['latencia_ms'].quantile(.95)),2),
          'fallback':int(g['respaldo'].sum()), 'modelo_version':str(g['version'].iloc[0]),
          'periodo_simulado':str(m.loc[m.lote_id==lote,'periodo'].iloc[0])})
    base = d[d.lote_id.isin(REF)]
    drift = []
    for lote in EVAL:
        actual = d[d.lote_id==lote]
        info = {'lote_id':lote, **deriva_contrato(base['contract'].tolist(), actual['contract'].tolist())}
        for src, col in [('tenure','tenure'),('charges','charges')]:
            k = ks_numerico(base[col].tolist(), actual[col].tolist())
            info.update({f'ks_{src}_d':k['ks_d'], f'ks_{src}_p':k['ks_p'],
                         f'alerta_{src}':k['alerta_ks']})
        info['alerta_cualquier_deriva'] = bool(info['alerta_contrato'] or info['alerta_tenure'] or info['alerta_charges'])
        drift.append(info)
    return pd.DataFrame(operacion), pd.DataFrame(drift)


def main():
    conn = conectar()  # Mismo rol PSET4_BATCH_ROLE, SELECT únicamente en esta ejecución.
    try:
        manifest, datos = obtener(conn)
    finally:
        conn.close()
    operacional, deriva = producir(manifest, datos)
    out = Path('/workspace/docs/monitoreo')
    out.mkdir(parents=True, exist_ok=True)
    operacional.to_csv(out/'indicadores_lotes.csv', index=False)
    deriva.to_csv(out/'deriva_lotes.csv', index=False)
    resumen = {'fecha_ejecucion_utc':datetime.now(timezone.utc).isoformat(),
       'referencia_lotes':list(REF),'evaluados_lotes':list(EVAL),
       'lotes_completos':8,'predicciones':int(operacional['clientes'].sum()),
       'sin_etiquetas':True,'version_champion':'1',
       'lotes_con_alerta':deriva.loc[deriva.alerta_cualquier_deriva,'lote_id'].astype(int).tolist(),
       'nota':'Deriva de covariables simulada. No evalúa rendimiento real ni incidencia de errores HTTP.'}
    (out/'resumen_monitoreo.json').write_text(json.dumps(resumen,indent=2,ensure_ascii=False),encoding='utf-8')
    print('\nINDICADORES OPERATIVOS (sin target):')
    print(operacional.to_string(index=False))
    print('\nDERIVA RESPECTO A LOTES 1-5:')
    print(deriva.to_string(index=False))
    print('\n[OK] Guardado en docs/monitoreo/, sin customer_id ni etiquetas.')
    print('[AVISO] Los errores HTTP y la latencia de extremo a extremo no se deducen de éxitos persistidos.')


if __name__ == '__main__':
    main()
