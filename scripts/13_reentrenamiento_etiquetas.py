"""Ensayo de reentrenamiento PSet4 con etiquetas liberadas (sin lookahead).

Uso seguro, SIN registrar modelo ni tocar alias:
    python /workspace/scripts/13_reentrenamiento_etiquetas.py --fecha-simulada 2027-02-08 --lote-evaluacion 6

La partición original del PSet3 se preserva. Train = 5634 originales + lotes
1..5 YA etiquetados; el lote 6 queda solo para evaluación. El script NO usa
lotes 7..8 ni sus etiquetas; solo consulta staging sin target para los lotes <=6.

--registrar opcional (NO ejecutar sin revisar primero la evidencia): registra
modelo como nueva version @challenger y NUNCA modifica @champion.
"""
from __future__ import annotations
import argparse
from datetime import date
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import average_precision_score, roc_auc_score, precision_score, recall_score, f1_score
from sklearn.model_selection import cross_val_score

from src.datos import leer_obt, hash_snapshot, variables_modelo
from src.gobierno_p4 import (REGISTRO, CHAMPION_VERSION, CHAMPION_RUN_ID,
                             SNAPSHOT_ESPERADO, particion_original, crear_folds, firma_ids_train)
from src.seleccion import parsear_parametros, puntaje_costo
from src.tuning import definiciones_modelos
from src.reentrenamiento_p4 import (
    ventana_etiquetada, verificar_particiones, umbral_disparador,
    comprobar_disparador, bootstrap_delta_ap, puerta_promocion,
)

TRAIN_IDS_SHA256_ESPERADO = '24cb5c103489771a4cdf7cdea0549c7a803a96cd23d3e6fddf12964132f748d2'

ROOT = Path('/workspace')
UMBRAL_CLASE = 0.20  # Umbral congelado del PSet3, nunca ajustarlo con lote6


def tofloat(x):
    return float(x) if x is not None else None


def conectarse_y_leer_staging(ultimo_lote):
    from simulacion.puntuar_lotes import conectar, extraer_datos
    conn = conectar()
    try:
        with conn.cursor() as c:
            c.execute('''SELECT LOTE_ID,CUSTOMER_ID,DATOS
                FROM PSET2_CHURN.OPERACION.ENTRADAS_LOTE_SIMULADO
                WHERE LOTE_ID <= %s ORDER BY LOTE_ID,CUSTOMER_ID''',(ultimo_lote,))
            filas = c.fetchall()
    finally:
        conn.close()
    return pd.DataFrame([
       {'lote_id':int(l),'customer_id':str(cid), **extraer_datos(datos)}
       for l,cid,datos in filas
    ])


def cargar_referencias(root):
    import mlflow
    from mlflow import MlflowClient
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI','http://mlflow:5000'))
    client=MlflowClient()
    champion=client.get_model_version_by_alias(REGISTRO,'champion')
    if str(champion.version)!=CHAMPION_VERSION or champion.run_id!=CHAMPION_RUN_ID:
        raise RuntimeError('El alias champion v1 fue cambiado: se detiene por seguridad')
    info=json.loads((root/'docs/gobierno/comparacion_cv_challenger.json').read_text(encoding='utf-8'))
    ref=info['modelos']['Candidato_Logistica']
    if str(info['snapshot_sha256'])!=SNAPSHOT_ESPERADO:
        raise RuntimeError('El reporte CV original no coincide con snapshot')
    return client,ref,champion


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument('--fecha-simulada',required=True)
    pa.add_argument('--lote-evaluacion',type=int,default=6)
    pa.add_argument('--registrar',action='store_true',help='Registra una nueva version @challenger; NO modifica champion')
    args=pa.parse_args()
    fecha=date.fromisoformat(args.fecha_simulada)
    if args.lote_evaluacion!=6:
        raise ValueError('En este ensayo se reserva exclusivamente el lote 6 de la simulación')
    # Mismos controles de PSet4 Paso6, sin imprimir etiquetas ni IDs
    from simulacion.evaluar_etiquetas_retrasadas import (leer_base, validar_etiquetas,
                                                         validar_predicciones)
    path=ROOT/'artifacts/simulacion/etiquetas_reservadas.csv'
    if not path.is_file(): raise FileNotFoundError('Falta archivo privado; ejecutar notebook 06')
    etiquetas=pd.read_csv(path,dtype={'customer_id':'string'})
    etiquetas['lote_id']=etiquetas['lote_id'].astype(int)
    manifiesto,pred=leer_base()
    pred['lote_id']=pred['lote_id'].astype(int)
    pred['probabilidad']=pred['probabilidad'].astype(float)
    pred['prediccion']=pred['prediccion'].astype(int)
    validar_etiquetas(etiquetas,manifiesto)
    validar_predicciones(pred,manifiesto,etiquetas)
    lotes_train,lote_eval=ventana_etiquetada(manifiesto,fecha,lote_eval=args.lote_evaluacion)
    if lotes_train!=[1,2,3,4,5]:
        raise RuntimeError('Para el ensayo de lote6 deben estar disponibles exactamente los lotes1-5')
    # Solo filtrar etiquetas liberadas ANTES de incorporar a cualquier ajuste.
    etiquetas_permitidas=etiquetas.loc[etiquetas.lote_id.isin(lotes_train+[lote_eval])].copy()
    if len(etiquetas_permitidas)!=1057:
        raise ValueError('Se esperaban 1057 etiquetas liberadas (lotes1-6)')

    client,ref_cv,champion= cargar_referencias(ROOT)
    import mlflow
    import mlflow.sklearn
    df=leer_obt()
    if len(df)!=7043 or hash_snapshot(df)!=SNAPSHOT_ESPERADO:
        raise RuntimeError('El snapshot original no coincide con PSet3')
    ordenado, i_train, i_test=particion_original(df)
    if len(i_train)!=5634 or len(i_test)!=1409:
        raise RuntimeError('Split original incorrecto')
    if set(ordenado.iloc[i_test].CUSTOMER_ID.astype(str))!=set(etiquetas.customer_id.astype(str)):
        raise RuntimeError('Los 1409 IDs reservados no son los mismos del holdout original')
    firma_train = firma_ids_train(ordenado, i_train)
    if len(firma_train) != 64 or firma_train != TRAIN_IDS_SHA256_ESPERADO:
        raise RuntimeError(
            'La firma TRAIN no coincide con la referencia validada en Paso 9. '
            f'Calculada={firma_train}; esperada={TRAIN_IDS_SHA256_ESPERADO}. '
            'No entrenar hasta revisar el split.')
    print('[SPLIT TRAIN] Firma SHA256 verificada; coinciden los 5634 IDs del Paso 9')
    auditoria=verificar_particiones(ordenado.iloc[i_train].CUSTOMER_ID.astype(str).tolist(),
                                   etiquetas_permitidas,lotes_train,lote_eval)
    # Acceder a las etiquetas de la OBT solo para los 5634 casos del TRAIN original.
    X_orig,y_orig=variables_modelo(ordenado.iloc[i_train].copy())
    X_orig=X_orig.reset_index(drop=True)
    y_orig=y_orig.reset_index(drop=True)

    staging=conectarse_y_leer_staging(lote_eval)
    esperado=manifiesto.loc[manifiesto.lote_id.le(lote_eval),'esperados'].astype(int).sum()
    if len(staging)!=int(esperado) or staging[['lote_id','customer_id']].duplicated().any():
        raise ValueError('Staging incompleto o duplicado')
    if not set(staging.customer_id)==set(etiquetas_permitidas.customer_id):
        raise ValueError('Staging y etiquetas disponibles no corresponden')
    merged=staging.merge(etiquetas_permitidas[['lote_id','customer_id','CHURN_FLAG']],
                         on=['lote_id','customer_id'],how='inner',validate='one_to_one')
    if len(merged)!=len(staging):
        raise ValueError('Error de cruce entre entradas y etiquetas')
    lotes_anteriores=merged.loc[merged.lote_id.isin(lotes_train)].copy()
    lote6=merged.loc[merged.lote_id.eq(lote_eval)].copy()
    if len(lotes_anteriores)!=881 or len(lote6)!=176:
        raise ValueError('Ventana de entrenamiento o lote evaluación incompletos')
    # Validar que el disparador corresponde a desempeño REALMENTE evaluado luego del retraso.
    ap_por_lote={}
    for n in [lote_eval-1,lote_eval]:
        x=pred.loc[pred.lote_id.eq(n), ['lote_id','customer_id','probabilidad']].merge(
            etiquetas_permitidas.loc[etiquetas_permitidas.lote_id.eq(n), ['lote_id','customer_id','CHURN_FLAG']],
            on=['lote_id','customer_id'],validate='one_to_one')
        if len(x)!=176:
            raise ValueError('Faltan predicciones para verificar disparador')
        ap_por_lote[n]=float(average_precision_score(x.CHURN_FLAG.astype(int),x.probabilidad.astype(float)))
    threshold=umbral_disparador(float(ref_cv['media']),float(ref_cv['desviacion']))
    gatillo=comprobar_disparador(ap_por_lote,lote_eval,threshold)
    if not gatillo['activado']:
        raise RuntimeError('NO hay disparador por desempeño: prohibido reentrenar solo por deriva')

    columnas=X_orig.columns.tolist()
    if set(columnas) != set(staging.columns)-{'lote_id','customer_id','CHURN_FLAG'}:
        raise ValueError('Las columnas de staging no coinciden con features originales')
    # Los JSONL mantienen valores numéricos; al reconstruir DataFrames pueden
    # mezclar booleanos y nulos. Normalizar dtypes sin ajustar transformadores.
    from src.pipeline import NUMERICAS
    numericas_staging=[c for c in NUMERICAS if c in columnas]
    if 'NEW_CUSTOMER_WITHOUT_CHARGES' in columnas:
        numericas_staging.append('NEW_CUSTOMER_WITHOUT_CHARGES')
    for nombre in numericas_staging:
        staging[nombre]=pd.to_numeric(staging[nombre],errors='coerce').astype(float)
    # Rehacer vistas DESPUÉS de normalizar tipos, sin exponer futuros targets.
    lotes_anteriores=staging.loc[staging.lote_id.isin(lotes_train)].merge(
        etiquetas_permitidas[['lote_id','customer_id','CHURN_FLAG']],
        on=['lote_id','customer_id'],validate='one_to_one')
    lote6=staging.loc[staging.lote_id.eq(lote_eval)].merge(
        etiquetas_permitidas[['lote_id','customer_id','CHURN_FLAG']],
        on=['lote_id','customer_id'],validate='one_to_one')
    X_previa=lotes_anteriores[columnas].copy()
    y_previa=lotes_anteriores.CHURN_FLAG.astype(int)
    X_train=pd.concat([X_orig, X_previa],ignore_index=True)
    y_train=pd.concat([y_orig.reset_index(drop=True),y_previa.reset_index(drop=True)],ignore_index=True)
    X_eval=lote6[columnas].copy().reset_index(drop=True)
    y_eval=lote6.CHURN_FLAG.astype(int).to_numpy()
    if len(X_train)!=6515 or len(X_eval)!=176 or set(y_eval)!={0,1}:
        raise ValueError('Particiones no esperadas')
    if any(col in X_train.columns for col in ('CUSTOMER_ID','CHURN_FLAG','INGESTED_AT')):
        raise RuntimeError('Fuga: identificador, fecha técnica o target entre features')
    paramfile=ROOT/'docs/resultados_tuning.csv'
    t=pd.read_csv(paramfile)
    row=t.loc[t.nombre.eq('Candidato_Logistica')]
    if len(row)!=1:raise RuntimeError('No se encontró parámetro congelado del Champion')
    params=parsear_parametros(row.iloc[0]['best_params_json'])
    nuevo=clone(definiciones_modelos()['Candidato_Logistica']['estimador']).set_params(**params)
    cv=cross_val_score(nuevo,X_train,y_train,cv=crear_folds(y_train),scoring='average_precision',
                       n_jobs=1,error_score='raise')
    nuevo.fit(X_train,y_train)
    actual=mlflow.sklearn.load_model(f'models:/{REGISTRO}@champion')
    p0=np.asarray(actual.predict_proba(X_eval)[:,1],dtype=float)
    p1=np.asarray(nuevo.predict_proba(X_eval)[:,1],dtype=float)
    y=y_eval
    ap0=float(average_precision_score(y,p0)); ap1=float(average_precision_score(y,p1))
    ci=bootstrap_delta_ap(y,p0,p1)
    coste0=puntaje_costo(y,p0,UMBRAL_CLASE)
    coste1=puntaje_costo(y,p1,UMBRAL_CLASE)
    sd_cv_nueva=float(np.std(cv,ddof=1))
    puerta=puerta_promocion(ap1-ap0,float(ref_cv['desviacion']),sd_cv_nueva,
                           coste0['cost_per100'],coste1['cost_per100'],ci)
    reporte={
      'experimento':'PSet4_reentrenamiento_etiquetas_liberadas',
      'advertencia':'Lotes sintéticos derivados del holdout PSet3, NO eventos nuevos reales ni evaluación prospectiva independiente',
      'fecha_simulada':fecha.isoformat(),'lote_evaluacion':lote_eval,
      'lotes_liberados_train':lotes_train,
      'snapshot_sha256':SNAPSHOT_ESPERADO,
      'n_train_original':auditoria['n_train_original'],
      'n_train_lotes_liberados':auditoria['n_historico'],
      'n_train_total':len(X_train),'n_eval_reservado':auditoria['n_evaluacion'],
      'n_etiquetas_futuras_usadas':0,'version_champion_previa':str(champion.version),
      'run_champion_previo':str(champion.run_id),
      'disparador':gatillo,
      'entrenamiento':{'modelo':'LogisticRegression','mismo_pipeline_pset3':True,
                       'hiperparametros_fijos':True,'cv_ap_media':float(np.mean(cv)),
                       'cv_ap_std':sd_cv_nueva},
      'comparacion_lote6':{
        'champion_ap':ap0,'challenger_ap':ap1,'delta_ap':ap1-ap0,
        'champion_roc_auc':float(roc_auc_score(y,p0)),
        'challenger_roc_auc':float(roc_auc_score(y,p1)),
        'champion_recall':float(recall_score(y,(p0>=UMBRAL_CLASE).astype(int))),
        'challenger_recall':float(recall_score(y,(p1>=UMBRAL_CLASE).astype(int))),
        'champion_precision':float(precision_score(y,(p0>=UMBRAL_CLASE).astype(int)),),
        'challenger_precision':float(precision_score(y,(p1>=UMBRAL_CLASE).astype(int))),
        'champion_f1':float(f1_score(y,(p0>=UMBRAL_CLASE).astype(int))),
        'challenger_f1':float(f1_score(y,(p1>=UMBRAL_CLASE).astype(int))),
        'champion_coste_por100_usd':coste0['cost_per100'],
        'challenger_coste_por100_usd':coste1['cost_per100'],
        'delta_ap_bootstrap_ci95_exploratorio':ci,
      },
      'puerta_promocion':puerta,'promocion_automatica':False,
    }
    ruta=ROOT/'docs/gobierno/reentrenamiento_etiquetas_lote06.json'
    ruta.parent.mkdir(parents=True,exist_ok=True)
    ruta.write_text(json.dumps(reporte,ensure_ascii=False,indent=2),encoding='utf-8')
    print('[RELOJ SIMULADO]', fecha, 'lote de evaluación reservado:',lote_eval)
    print('[DISPARADOR]',gatillo)
    print('[DATOS] 5634 originales + 881 de lotes liberados 1-5; EVAL solo lote6=176')
    print(f'[CV] Logistica refit sin tuning AP={np.mean(cv):.6f} std={sd_cv_nueva:.6f}')
    print(f'[EVAL L6] Champion AP={ap0:.6f} vs nuevo Challenger AP={ap1:.6f} delta={ap1-ap0:+.6f}')
    print(f'[COSTOS HIPOTETICOS] Champion={coste0["cost_per100"]:.2f} vs Challenger={coste1["cost_per100"]:.2f} USD por 100')
    print('[PUERTA]',puerta,'[SIN PROMOCION AUTOMATICA]')
    print('[GUARDADO]',ruta)
    if args.registrar:
        # Solo registrar tras haber evaluado la comparación. No cambiar champion.
        from mlflow.models import infer_signature
        mlflow.set_experiment('PSet4_Churn_Reentrenamiento')
        with mlflow.start_run(run_name='Reentrenamiento_lotes1a5_evaluar6') as run:
            mlflow.set_tags({'fase':'reentrenamiento','motivo':'AP_baja_dos_lotes',
                 'ventana':'train_original+etiquetas_lotes_1a5','lote_evaluacion':'6',
                 'fecha_simulada':fecha.isoformat(),'sin_target_futuro':'true',
                 'aprobacion':'PENDIENTE','no_promocion_automatica':'true',
                 'advertencia':'Holdout simulado reutilizado: no validacion independiente'})
            mlflow.log_params({'n_train_original':5634,'n_train_lotes':881,
                'n_eval':176,'umbral_fijo':UMBRAL_CLASE,'cv_folds':5,'tuning_repetido':False})
            mlflow.log_metrics({'cv_ap_retrain':float(np.mean(cv)),
                'eval_ap_champion':ap0,'eval_ap_challenger':ap1,
                'delta_ap':ap1-ap0,'gating_cumple':int(puerta['cumple_puerta_tecnica']),
                'eval_costo_champion':float(coste0['cost_per100']),
                'eval_costo_challenger':float(coste1['cost_per100'])})
            mlflow.log_dict(reporte,'reporte_reentrenamiento_sintetico.json')
            ejemplo=X_train.head(5).copy()
            firma=infer_signature(ejemplo,nuevo.predict(ejemplo))
            result=mlflow.sklearn.log_model(sk_model=nuevo,name='pipeline_reentrenado',
                signature=firma,input_example=ejemplo,
                code_paths=['/workspace/src'],registered_model_name=REGISTRO)
            rid=run.info.run_id
        new_ver=getattr(result,'registered_model_version',None)
        if not new_ver:
            versiones=[x for x in client.search_model_versions(f"name='{REGISTRO}'") if x.run_id==rid]
            if not versiones: raise RuntimeError('Corrida MLflow sin versión registrada')
            new_ver=max(versiones,key=lambda x:int(x.version)).version
        # Confirmar alias original inmutable antes y después de cambiar SOLO challenger.
        def comprobar_champ():
            v=client.get_model_version_by_alias(REGISTRO,'champion')
            if str(v.version)!=CHAMPION_VERSION or v.run_id!=CHAMPION_RUN_ID:
                raise RuntimeError('CAMBIO NO AUTORIZADO DE CHAMPION: detener y revisar')
        comprobar_champ()
        client.set_registered_model_alias(REGISTRO,'challenger',str(new_ver))
        comprobar_champ()
        extra={'version_challenger':str(new_ver),'run_id':rid,
               'version_champion':CHAMPION_VERSION,'aprobacion':'PENDIENTE',
               'gate':bool(puerta['cumple_puerta_tecnica'])}
        registro=ROOT/'docs/gobierno/reentrenamiento_etiquetas_registro.json'
        registro.write_text(json.dumps(extra,indent=2),encoding='utf-8')
        print('[MLFLOW] Nuevo Challenger registrado:',extra)
        print('[SEGURIDAD] Alias champion permanece en v1')
    else:
        print('[MODO SEGURO] No se registraron nuevas versiones ni se modificaron aliases')

if __name__=='__main__':
    main()
