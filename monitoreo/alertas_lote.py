"""Monitoreo por lote, SIN etiquetas: actualiza agregados y alerta en Snowflake.

Ejecutar como worker interno Kestra o desde notebook:
    python -m monitoreo.alertas_lote --lote-id 6

Referencia DIDÁCTICA: lotes 1-5 del holdout; NO equivale al train real.
No utiliza CHURN_FLAG, no reentrena ni modifica alias MLflow.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone

import numpy as np
from scipy.stats import chi2_contingency, ks_2samp


OPERACION = 'PSET2_CHURN.OPERACION'
MON = 'PSET2_CHURN.MONITOREO'
BASE = (1, 2, 3, 4, 5)
CATS = ('Month-to-month', 'One year', 'Two year')


def psi_counts(ref: np.ndarray, obs: np.ndarray, alpha: float = 0.5) -> float:
    """PSI a partir de histogramas con suavizado de Jeffreys."""
    ref, obs = np.asarray(ref, dtype=float), np.asarray(obs, dtype=float)
    if len(ref) == 0 or ref.shape != obs.shape or ref.sum() <= 0 or obs.sum() <= 0:
        raise ValueError('Histogramas no válidos')
    p = (ref + alpha) / (ref.sum() + alpha * len(ref))
    q = (obs + alpha) / (obs.sum() + alpha * len(obs))
    return float(np.sum((q - p) * np.log(q / p)))


def evaluar_contrato(ref: list[str], obs: list[str]) -> dict:
    if not ref or not obs or set(ref + obs).difference(CATS):
        raise ValueError('CONTRACT vacío o contiene categorías desconocidas')
    r = np.array([ref.count(x) for x in CATS])
    o = np.array([obs.count(x) for x in CATS])
    table = np.array([r, o])
    table = table[:, table.sum(axis=0) > 0]
    if table.shape[1] < 2:
        chi2, p = 0.0, 1.0
    else:
        chi2, p, _, _ = chi2_contingency(table, correction=False)
    psi = psi_counts(r, o)
    return {'psi': round(psi, 6), 'chi2': round(float(chi2), 5),
            'p': float(p), 'alerta': bool(psi >= 0.20 and p < 0.01),
            'pct_mensual': round(100 * obs.count('Month-to-month') / len(obs), 2)}


def evaluar_numerico(ref: list[float], obs: list[float], bins: int = 5) -> dict:
    """Cortes por cuantiles calculados SOLO sobre referencia, sin fuga del lote."""
    a, b = np.asarray(ref, dtype=float), np.asarray(obs, dtype=float)
    if not len(a) or not len(b) or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('Variable numérica vacía o inválida')
    edges = np.unique(np.quantile(a, np.linspace(0, 1, bins+1)))
    if len(edges) <= 1:
        psi = 0.0 if np.all(a == b[0]) and np.all(b == b[0]) else 100.0
    else:
        edges[0], edges[-1] = -np.inf, np.inf
        ar, _ = np.histogram(a, bins=edges)
        br, _ = np.histogram(b, bins=edges)
        psi = psi_counts(ar, br)
    ks = ks_2samp(a, b, alternative='two-sided')
    return {'psi': round(float(psi), 6), 'ks': round(float(ks.statistic), 6),
            'p': float(ks.pvalue),
            'alerta': bool(psi >= 0.25 and ks.statistic >= 0.20 and ks.pvalue < 0.01)}


def comprobar_lotes(cur, lote: int):
    solicitados = list(range(1, lote+1)) if lote <= 5 else list(BASE) + [lote]
    sql = f'''SELECT l.LOTE_ID, l.REGISTROS_ESPERADOS, COUNT(p.CUSTOMER_ID),
            COUNT(DISTINCT p.CUSTOMER_ID), COUNT(DISTINCT p.ID_PREDICCION),
            COALESCE(COUNT_IF(p.RESPALDO = TRUE),0)
        FROM {OPERACION}.LOTES_SIMULADOS l
        LEFT JOIN {OPERACION}.PREDICCIONES_LOTE_SIMULADO p
          ON l.LOTE_ID = p.LOTE_ID
        WHERE l.LOTE_ID IN ({','.join(['%s']*len(solicitados))})
        GROUP BY l.LOTE_ID, l.REGISTROS_ESPERADOS ORDER BY l.LOTE_ID'''
    cur.execute(sql, tuple(solicitados))
    resultados = cur.fetchall()
    if len(resultados) != len(solicitados):
        raise RuntimeError('No se encontraron todos los lotes requeridos')
    for lid, esperados, total, unicos, ids_pred, fallback in resultados:
        if int(esperados) != int(total) or total != unicos or total != ids_pred or int(fallback) != 0:
            raise RuntimeError(f'Lote {lid}: incompleto, duplicado o con fallback')


def leer_variables(cur, lote: int) -> tuple[list[tuple], list[tuple]]:
    ids = [lote] if lote <= 5 else list(BASE) + [lote]
    cur.execute(f'''SELECT LOTE_ID,
                    DATOS:CONTRACT::VARCHAR,
                    TRY_TO_DOUBLE(DATOS:TENURE_MONTHS::VARCHAR),
                    TRY_TO_DOUBLE(DATOS:MONTHLY_CHARGES::VARCHAR)
                 FROM {OPERACION}.ENTRADAS_LOTE_SIMULADO
                 WHERE LOTE_ID IN ({','.join(['%s']*len(ids))})''', tuple(ids))
    rows = cur.fetchall()
    if lote <= 5:
        return [], rows
    r = [row for row in rows if row[0] in BASE]
    o = [row for row in rows if row[0] == lote]
    if len(r) != 881 or len(o) != 176:
        raise RuntimeError('No coincide tamaño de referencia (881) o lote (176)')
    return r, o


def actualizar_operacion(cur, lote: int):
    cur.execute(f'''MERGE INTO {MON}.METRICAS_INFERENCIA_LOTE t USING (
       SELECT l.LOTE_ID,l.PERIODO_SIMULADO,l.REGISTROS_ESPERADOS,
              COUNT(p.CUSTOMER_ID) PREDICCIONES,
              COUNT(DISTINCT p.CUSTOMER_ID) CLIENTES_UNICOS,
              ROUND(AVG(p.PROBABILIDAD),6) PROB_MEDIA,
              ROUND(100.0*COALESCE(COUNT_IF(p.PREDICCION=1),0)/NULLIF(COUNT(p.CUSTOMER_ID),0),2) PCT_CONTACTAR,
              ROUND(AVG(p.LATENCIA_MS),2) LATENCIA_MEDIA_MS,
              ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY p.LATENCIA_MS),2) LATENCIA_P95_MS,
              COALESCE(COUNT_IF(p.RESPALDO=TRUE),0) FALLBACK,
              COUNT(DISTINCT p.VERSION_MODELO) VERSIONES_MODELO
       FROM {OPERACION}.LOTES_SIMULADOS l
       LEFT JOIN {OPERACION}.PREDICCIONES_LOTE_SIMULADO p ON l.LOTE_ID=p.LOTE_ID
       WHERE l.LOTE_ID=%s
       GROUP BY l.LOTE_ID,l.PERIODO_SIMULADO,l.REGISTROS_ESPERADOS
    ) s ON t.LOTE_ID=s.LOTE_ID
    WHEN MATCHED THEN UPDATE SET
      t.PERIODO_SIMULADO=s.PERIODO_SIMULADO,
      t.REGISTROS_ESPERADOS=s.REGISTROS_ESPERADOS,
      t.PREDICCIONES=s.PREDICCIONES,
      t.CLIENTES_UNICOS=s.CLIENTES_UNICOS,
      t.PROB_MEDIA=s.PROB_MEDIA,
      t.PCT_CONTACTAR=s.PCT_CONTACTAR,
      t.LATENCIA_MEDIA_MS=s.LATENCIA_MEDIA_MS,
      t.LATENCIA_P95_MS=s.LATENCIA_P95_MS,
      t.FALLBACK=s.FALLBACK,
      t.VERSIONES_MODELO=s.VERSIONES_MODELO,
      t.ACTUALIZADO_EN=CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
      LOTE_ID,PERIODO_SIMULADO,REGISTROS_ESPERADOS,PREDICCIONES,CLIENTES_UNICOS,
      PROB_MEDIA,PCT_CONTACTAR,LATENCIA_MEDIA_MS,LATENCIA_P95_MS,FALLBACK,VERSIONES_MODELO
    ) VALUES (s.LOTE_ID,s.PERIODO_SIMULADO,s.REGISTROS_ESPERADOS,s.PREDICCIONES,s.CLIENTES_UNICOS,
      s.PROB_MEDIA,s.PCT_CONTACTAR,s.LATENCIA_MEDIA_MS,s.LATENCIA_P95_MS,s.FALLBACK,s.VERSIONES_MODELO)''', (lote,))


def guardar_alerta(cur, lote: int, info: dict):
    keys = ['psi_contrato','chi2_contrato','p_chi2','psi_tenure','ks_tenure','p_ks_tenure',
            'psi_charges','ks_charges','p_ks_charges']
    source = ','.join(['%s'] * (2 + len(keys) + 3))
    # Fuente parametrizada; valores calculados NO incluyen datos individuales.
    params = [lote, info['estado']] + [info.get(k) for k in keys] + [info['alerta'],info['severidad'],info['mensaje']]
    cur.execute(f'''MERGE INTO {MON}.ALERTAS_DERIVA_LOTE t USING (
        SELECT column1 LOTE_ID, column2 ESTADO,
               column3 PSI_CONTRATO, column4 CHI2_CONTRATO, column5 P_CHI2,
               column6 PSI_TENURE, column7 KS_TENURE, column8 P_KS_TENURE,
               column9 PSI_CHARGES, column10 KS_CHARGES, column11 P_KS_CHARGES,
               column12 ALERTA, column13 SEVERIDAD, column14 MENSAJE
        FROM VALUES ({source})
    ) s ON t.LOTE_ID=s.LOTE_ID
    WHEN MATCHED THEN UPDATE SET
       t.ESTADO=s.ESTADO, t.PSI_CONTRATO=s.PSI_CONTRATO,
       t.CHI2_CONTRATO=s.CHI2_CONTRATO, t.P_CHI2=s.P_CHI2,
       t.PSI_TENURE=s.PSI_TENURE, t.KS_TENURE=s.KS_TENURE, t.P_KS_TENURE=s.P_KS_TENURE,
       t.PSI_CHARGES=s.PSI_CHARGES, t.KS_CHARGES=s.KS_CHARGES,
       t.P_KS_CHARGES=s.P_KS_CHARGES, t.ALERTA=s.ALERTA,
       t.SEVERIDAD=s.SEVERIDAD, t.MENSAJE=s.MENSAJE, t.ACTUALIZADO_EN=CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
       LOTE_ID,ESTADO,PSI_CONTRATO,CHI2_CONTRATO,P_CHI2,PSI_TENURE,KS_TENURE,P_KS_TENURE,
       PSI_CHARGES,KS_CHARGES,P_KS_CHARGES,ALERTA,SEVERIDAD,MENSAJE
    ) VALUES (s.LOTE_ID,s.ESTADO,s.PSI_CONTRATO,s.CHI2_CONTRATO,s.P_CHI2,
       s.PSI_TENURE,s.KS_TENURE,s.P_KS_TENURE,
       s.PSI_CHARGES,s.KS_CHARGES,s.P_KS_CHARGES,s.ALERTA,s.SEVERIDAD,s.MENSAJE)''', tuple(params))


def monitorear(lote: int) -> dict:
    if lote not in range(1, 9):
        raise ValueError('lote_id debe estar entre 1 y 8')
    from simulacion.puntuar_lotes import conectar
    conn = conectar()  # credencial existente; rol PSET4_BATCH_ROLE
    try:
        with conn.cursor() as cur:
            comprobar_lotes(cur, lote)
            ref, obs = leer_variables(cur, lote)
            if lote <= 5:
                info = {'estado':'REFERENCIA','alerta':False,'severidad':'NINGUNA',
                        'mensaje':'Lote de referencia: no se calcula deriva contra sí mismo.'}
            else:
                if any(row[1] is None or row[2] is None or row[3] is None for row in ref+obs):
                    raise RuntimeError('Variable de entrada faltante en datos de monitoreo')
                contract = evaluar_contrato([x[1] for x in ref], [x[1] for x in obs])
                tenure = evaluar_numerico([x[2] for x in ref], [x[2] for x in obs])
                charges = evaluar_numerico([x[3] for x in ref], [x[3] for x in obs])
                alerta = bool(contract['alerta'] or tenure['alerta'] or charges['alerta'])
                fuentes = [n for n, t in [('CONTRACT',contract),('TENURE_MONTHS',tenure),
                                          ('MONTHLY_CHARGES',charges)] if t['alerta']]
                info = {'estado':'EVALUADO','alerta':alerta,
                        'severidad':'ALTA' if alerta else 'NINGUNA',
                        'mensaje': 'Deriva detectada en: ' + ', '.join(fuentes) if alerta else 'Sin alerta de deriva',
                        'psi_contrato':contract['psi'], 'chi2_contrato':contract['chi2'],
                        'p_chi2':contract['p'], 'psi_tenure':tenure['psi'],
                        'ks_tenure':tenure['ks'], 'p_ks_tenure':tenure['p'],
                        'psi_charges':charges['psi'], 'ks_charges':charges['ks'], 'p_ks_charges':charges['p']}
            actualizar_operacion(cur,lote)
            guardar_alerta(cur,lote,info)
        conn.commit()
        r = {'lote_id':lote,'estado':info['estado'],'alerta':bool(info['alerta']),
             'severidad':info['severidad'],'detalle':info['mensaje'],
             'fecha_utc':datetime.now(timezone.utc).isoformat(),
             'etiquetas_utilizadas':False, 'modelo_modificado':False}
        if lote > 5:
            r.update({'psi_contrato':info['psi_contrato'],'p_chi2':info['p_chi2'],
                      'psi_tenure':info['psi_tenure'],'psi_charges':info['psi_charges']})
        print(('[ALERTA DE DERIVA]' if info['alerta'] else '[MONITOREO]')+' '+json.dumps(r,ensure_ascii=False),flush=True)
        return r
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lote-id',type=int,required=True)
    args=parser.parse_args()
    try:
        monitorear(args.lote_id)
    except Exception as exc:
        print(f'[ERROR MONITOREO] {type(exc).__name__}: {str(exc)[:250]}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
