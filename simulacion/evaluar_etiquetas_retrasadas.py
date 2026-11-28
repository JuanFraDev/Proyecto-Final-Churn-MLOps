"""Evaluación RETROSPECTIVA con etiquetas retrasadas por fecha simulada.

Este módulo NO realiza scoring, NO modifica tablas de Snowflake ni cambia alias MLflow.
El archivo privado de etiquetas NO debe incorporarse al repositorio.

Uso:
    python -m simulacion.evaluar_etiquetas_retrasadas --fecha-simulada 2027-01-04
    python -m simulacion.evaluar_etiquetas_retrasadas --fecha-simulada 2027-02-22
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score, roc_auc_score, precision_score, recall_score,
    f1_score, confusion_matrix,
)

HASH_PSET3 = 'd394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3'
RUN_ID_PSET3 = '073176c1c6a14e12888e77500861ce73'
COSTO_CONTACTO = 5.0                 # USD supuesto PSet3
COSTO_ABANDONO = 120.0                # USD supuesto PSet3
EFICACIA_HIPOTETICA = .20            # supuesto; no causal ni observado
UMBRAL_FIJO = .20


def lotes_disponibles(manifiesto: pd.DataFrame, fecha_simulada: date) -> list[int]:
    """No libera etiquetas antes de la fecha ficticia (28 días por lote)."""
    m = manifiesto.copy()
    m['lote_id'] = m['lote_id'].astype(int)
    m['fecha_disponible'] = pd.to_datetime(m['fecha_disponible'], errors='raise').dt.date
    m['periodo'] = pd.to_datetime(m['periodo'], errors='raise').dt.date
    if m['lote_id'].duplicated().any() or set(m['lote_id']) != set(range(1,9)):
        raise ValueError('El manifiesto debe contener ocho lotes distintos 1–8')
    if any((r.fecha_disponible - r.periodo) != timedelta(days=28) for r in m.itertuples()):
        raise ValueError('Horizon de liberación diferente de 28 días')
    return sorted(m.loc[m['fecha_disponible'] <= fecha_simulada,'lote_id'].tolist())


def validar_etiquetas(etiquetas: pd.DataFrame, manifiesto: pd.DataFrame) -> None:
    columnas = {'lote_id','customer_id','CHURN_FLAG','fecha_etiqueta_disponible_simulada'}
    if set(etiquetas.columns) != columnas:
        raise ValueError(f'El archivo reservado debe contener exactamente {columnas}')
    if len(etiquetas) != 1409 or etiquetas['customer_id'].nunique() != 1409:
        raise ValueError('El archivo privado requiere 1409 clientes únicos')
    if etiquetas.duplicated(['lote_id','customer_id']).any():
        raise ValueError('Duplicados en etiquetas reservadas')
    if etiquetas.isna().any().any() or set(etiquetas['CHURN_FLAG'].astype(int)) - {0,1}:
        raise ValueError('Target ausente o inválido')
    for r in manifiesto.itertuples():
        grupo=etiquetas.loc[etiquetas['lote_id'].astype(int)==int(r.lote_id)]
        if len(grupo) != int(r.esperados):
            raise ValueError(f'Lote {r.lote_id}: etiquetas no coinciden con manifiesto')
        if (grupo['fecha_etiqueta_disponible_simulada'].astype(str) != str(r.fecha_disponible)).any():
            raise ValueError(f'Lote {r.lote_id}: fecha de liberación inconsistente')


def validar_predicciones(pred: pd.DataFrame, manifiesto: pd.DataFrame, etiquetas: pd.DataFrame) -> None:
    if len(pred) != 1409 or pred['customer_id'].nunique() != 1409:
        raise ValueError('Se necesitan las 1409 predicciones antes de liberar etiquetas')
    if pred[['lote_id','customer_id','probabilidad','prediccion','version_modelo','run_id','respaldo','snapshot']].isna().any().any():
        raise ValueError('Hay campos de predicción incompletos')
    if pred.duplicated(['lote_id','customer_id']).any():
        raise ValueError('Predicciones duplicadas por lote/cliente')
    if set(map(tuple,pred[['lote_id','customer_id']].itertuples(index=False,name=None))) != set(map(tuple,etiquetas[['lote_id','customer_id']].itertuples(index=False,name=None))):
        raise ValueError('Las etiquetas no corresponden exactamente a los clientes puntuados')
    if pred['version_modelo'].astype(str).ne('1').any() or pred['run_id'].astype(str).ne(RUN_ID_PSET3).any():
        raise ValueError('Se esperaba exclusivamente Champion v1 del PSet3')
    if pred['respaldo'].astype(bool).any() or pred['snapshot'].astype(str).ne(HASH_PSET3).any():
        raise ValueError('Predicciones mezcladas con fallback u otro snapshot')
    if (~pred['probabilidad'].between(0,1)).any() or (~pred['prediccion'].isin([0,1])).any():
        raise ValueError('Probabilidades o clases inválidas')
    if (pred['prediccion'].astype(int) != (pred['probabilidad'].astype(float)>=UMBRAL_FIJO).astype(int)).any():
        raise ValueError('Predicción no coincide con umbral congelado 0,20')
    for r in manifiesto.itertuples():
        if int((pred['lote_id']==r.lote_id).sum()) != int(r.esperados):
            raise ValueError(f'Lote {r.lote_id} incompleto')
    if manifiesto['snapshot'].astype(str).ne(HASH_PSET3).any():
        raise ValueError('Snapshot del manifiesto incompatible')


def metricas_lote(lote_id:int, puntajes: pd.DataFrame) -> dict:
    y=puntajes['CHURN_FLAG'].to_numpy(dtype=int)
    prob=puntajes['probabilidad'].to_numpy(dtype=float)
    pred=puntajes['prediccion'].to_numpy(dtype=int)
    tn,fp,fn,tp=map(int,confusion_matrix(y,pred,labels=[0,1]).ravel())
    ap=float(average_precision_score(y,prob)) if np.any(y==1) else None
    roc=float(roc_auc_score(y,prob)) if len(set(y))==2 else None
    costo = (tp+fp)*COSTO_CONTACTO + (fn+tp*(1-EFICACIA_HIPOTETICA))*COSTO_ABANDONO
    costo_nada = int(y.sum())*COSTO_ABANDONO
    n=len(y)
    return {'lote_id':int(lote_id),'clientes':n,'abandonos_reales':int(y.sum()),
        'tasa_abandono_real_pct':round(float(y.mean())*100,2),
        'ap':None if ap is None else round(ap,6),
        'roc_auc':None if roc is None else round(roc,6),
        'precision':round(float(precision_score(y,pred,zero_division=0)),6),
        'recall':round(float(recall_score(y,pred,zero_division=0)),6),
        'f1':round(float(f1_score(y,pred,zero_division=0)),6),
        'tn':tn,'fp':fp,'fn':fn,'tp':tp,'contactos':tp+fp,
        'costo_modelo_ilustrativo_por100_usd':round(100*costo/n,2),
        'costo_no_hacer_nada_por100_usd':round(100*costo_nada/n,2),
        'ahorro_modelo_ilustrativo_por100_usd':round(100*(costo_nada-costo)/n,2)}


def evaluar(manifiesto:pd.DataFrame, pred:pd.DataFrame, etiquetas:pd.DataFrame,
            fecha_simulada:date) -> pd.DataFrame:
    validar_etiquetas(etiquetas,manifiesto)
    validar_predicciones(pred,manifiesto,etiquetas)
    autorizados=lotes_disponibles(manifiesto,fecha_simulada)
    if not autorizados:
        raise ValueError('Ningún target debería estar disponible en esta fecha simulada')
    publicas=etiquetas.loc[etiquetas['lote_id'].isin(autorizados)].copy()
    merged=pred.loc[pred['lote_id'].isin(autorizados)].merge(
        publicas[['lote_id','customer_id','CHURN_FLAG']],
        on=['lote_id','customer_id'],how='inner',validate='one_to_one')
    if len(merged)!=len(publicas):
        raise ValueError('Cruce incompleto de predicciones y targets disponibles')
    return pd.DataFrame([metricas_lote(n,g) for n,g in merged.groupby('lote_id',sort=True)])


def leer_base():
    # Misma conexión limitada de batch; solo SELECT. No modificar los datos.
    from simulacion.puntuar_lotes import conectar
    conn=conectar()
    try:
        with conn.cursor() as c:
            c.execute("""SELECT LOTE_ID,PERIODO_SIMULADO,FECHA_ETIQUETA_DISPONIBLE_SIMULADA,
                               REGISTROS_ESPERADOS,SNAPSHOT_SHA256
                         FROM PSET2_CHURN.OPERACION.LOTES_SIMULADOS ORDER BY LOTE_ID""")
            m=pd.DataFrame(c.fetchall(),columns=['lote_id','periodo','fecha_disponible','esperados','snapshot'])
            c.execute("""SELECT LOTE_ID,CUSTOMER_ID,PROBABILIDAD,PREDICCION,
                                VERSION_MODELO,RUN_ID,RESPALDO,SNAPSHOT_SHA256
                         FROM PSET2_CHURN.OPERACION.PREDICCIONES_LOTE_SIMULADO
                         ORDER BY LOTE_ID,CUSTOMER_ID""")
            p=pd.DataFrame(c.fetchall(),columns=['lote_id','customer_id','probabilidad','prediccion',
                                    'version_modelo','run_id','respaldo','snapshot'])
    finally:
        conn.close()
    return m,p


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fecha-simulada',required=True,help='AAAA-MM-DD, reloj ficticio; NO usa la fecha real')
    parser.add_argument('--root',type=Path,default=Path('/workspace'))
    args=parser.parse_args(argv)
    fecha=date.fromisoformat(args.fecha_simulada)
    path=args.root/'artifacts/simulacion/etiquetas_reservadas.csv'
    if not path.is_file():
        raise FileNotFoundError('No existe archivo privado de etiquetas: revisa notebook 06 y montaje /workspace/artifacts')
    e=pd.read_csv(path,dtype={'customer_id':'string'})
    e['lote_id']=e['lote_id'].astype(int)
    m,p=leer_base()
    if len(m)!=8:
        raise ValueError('El manifiesto no contiene ocho lotes')
    p['lote_id']=p['lote_id'].astype(int)
    p['probabilidad']=p['probabilidad'].astype(float)
    p['prediccion']=p['prediccion'].astype(int)
    tabla=evaluar(m,p,e,fecha)
    out=args.root/'docs/monitoreo'
    out.mkdir(parents=True,exist_ok=True)
    archivo=out/f'desempeno_hasta_{fecha.isoformat()}.csv'
    tabla.to_csv(archivo,index=False)
    resumen={'fecha_simulada':fecha.isoformat(),'lotes_liberados':tabla['lote_id'].astype(int).tolist(),
        'clientes_con_target_disponible':int(tabla['clientes'].sum()),
        'modelo':'PSet3_Churn_Telco-modelo@champion','version_usada_en_scoring':'1',
        'metrica':'AP, ROC-AUC, precisión, recall, F1 y costos HIPOTÉTICOS',
        'notas':['Los periodos son artificiales, no fechas de eventos reales',
                 'El mismo holdout del PSet3 fue usado previamente para seleccionar el champion; no es una validación prospectiva independiente',
                 'Costos US$5/contacto, US$120/abandono y eficacia 20% son supuestos, no beneficio real',
                 'Ningún target futuro es incorporado al scoring o a un reentrenamiento']}
    (out/f'etiquetas_resumen_hasta_{fecha.isoformat()}.json').write_text(
      json.dumps(resumen,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'[RELOJ SIMULADO] {fecha}; targets disponibles únicamente en lotes {resumen["lotes_liberados"]}')
    print(tabla.to_string(index=False))
    print(f'[OK] {archivo} (solo agregados; sin customer_id ni etiquetas por fila)')
    print('[AVISO] Los costos son hipotéticos y el resultado no representa validación prospectiva.')


if __name__=='__main__':
    main()
