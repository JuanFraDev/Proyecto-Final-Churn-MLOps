"""Preparación reproducible de ocho lotes sintéticos a partir del test del PSet3.

No entrena modelos, no puntúa, no modifica Snowflake y no libera etiquetas.
Las etiquetas del dataset transversal IBM se mantienen separadas por una fecha
ficticia de disponibilidad; no son observaciones longitudinales reales.
"""
from __future__ import annotations

from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from src.datos import hash_snapshot

HASH_PSET3 = "d394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3"
SEED = 42
LOTE_DERIVA = 6
N_LOTES = 8
FEATURES = [
    'GENDER', 'SENIOR_CITIZEN', 'PARTNER', 'DEPENDENTS', 'CONTRACT',
    'PAPERLESS_BILLING', 'PAYMENT_METHOD', 'PHONE_SERVICE', 'MULTIPLE_LINES',
    'INTERNET_SERVICE', 'ONLINE_SECURITY', 'ONLINE_BACKUP', 'DEVICE_PROTECTION',
    'TECH_SUPPORT', 'STREAMING_TV', 'STREAMING_MOVIES',
    'TENURE_MONTHS', 'MONTHLY_CHARGES', 'TOTAL_CHARGES',
    'TOTAL_CHARGES_MISSING', 'NEW_CUSTOMER_WITHOUT_CHARGES',
]


def _valor(x, nombre):
    if pd.isna(x):
        return None
    if nombre in ('TOTAL_CHARGES_MISSING', 'NEW_CUSTOMER_WITHOUT_CHARGES'):
        return bool(int(x))
    if nombre in ('TENURE_MONTHS', 'SENIOR_CITIZEN'):
        return int(x)
    if nombre in ('MONTHLY_CHARGES', 'TOTAL_CHARGES'):
        return float(x)
    return str(x)


def construir_particion(df: pd.DataFrame, *, hash_esperado=HASH_PSET3,
                        manifiesto: Path | None = None) -> pd.DataFrame:
    """Reconstruye exactamente split PSet3 (ID ordenado + seed 42 estratificado)."""
    faltan = set(FEATURES + ['CUSTOMER_ID', 'CHURN_FLAG']) - set(df.columns)
    if faltan:
        raise ValueError(f'Faltan columnas en OBT: {sorted(faltan)}')
    if df['CUSTOMER_ID'].duplicated().any() or df['CUSTOMER_ID'].isna().any():
        raise ValueError('Se requieren IDs de cliente únicos y no nulos')
    d = df.sort_values('CUSTOMER_ID', kind='stable').reset_index(drop=True).copy()
    valor_hash = hash_snapshot(d)
    if hash_esperado is not None and valor_hash != hash_esperado:
        raise ValueError('El hash de OBT difiere del snapshot PSet3; no reutilices este split a ciegas. '
                         f'Actual={valor_hash}; esperado={hash_esperado}')
    y = d['CHURN_FLAG'].astype(int)
    if not set(y.unique()).issubset({0, 1}):
        raise ValueError('CHURN_FLAG debe ser binario 0/1')
    idx_train, idx_test = train_test_split(np.arange(len(d)), test_size=0.20,
                                           random_state=SEED, stratify=y)
    test = d.iloc[np.sort(idx_test)].copy()
    if manifiesto is not None and Path(manifiesto).exists():
        m = pd.read_csv(manifiesto, dtype={'CUSTOMER_ID':'string'})
        ids_manifest = set(m.loc[m['split'].astype(str).str.lower() == 'test', 'CUSTOMER_ID'])
        if ids_manifest != set(test['CUSTOMER_ID']):
            raise ValueError('El test reconstruido difiere de docs/split_train_test.csv')
    if len(d) == 7043 and (len(idx_train) != 5634 or len(test) != 1409):
        raise AssertionError('Conteos distintos de PSet3')
    return test


def preparar_lotes(df: pd.DataFrame, *, raiz: Path,
                   fecha_inicio: str='2026-12-07', horizonte_dias: int=28,
                   hash_esperado: str | None=HASH_PSET3,
                   lote_deriva: int=LOTE_DERIVA) -> pd.DataFrame:
    """Produce archivos de entradas SIN target y etiqueta separada SIN liberarla.

    artefactos/ fuera de git: lotes JSONL + etiquetas. Documentación sin IDs en docs/.
    """
    raiz = Path(raiz)
    salida = raiz/'artifacts'/'simulacion'
    lotes_dir = salida/'lotes'
    lotes_dir.mkdir(parents=True, exist_ok=True)
    (raiz/'artifacts').mkdir(exist_ok=True)
    (raiz/'artifacts'/'.gitignore').write_text('*\n!.gitignore\n',encoding='utf-8')
    docs = raiz/'docs'/'simulacion'
    docs.mkdir(parents=True, exist_ok=True)
    manifest = raiz/'docs'/'split_train_test.csv'
    test = construir_particion(df, hash_esperado=hash_esperado,
                              manifiesto=manifest if manifest.exists() else None)
    # El orden no es cronológico: hash determinista usado solo como orden artificial.
    test['_orden_simulado'] = test['CUSTOMER_ID'].astype(str).map(
        lambda s: sha256(('pset4-v1-'+s).encode('utf-8')).hexdigest())
    test = test.sort_values('_orden_simulado',kind='stable').reset_index(drop=True)
    fecha0 = date.fromisoformat(fecha_inicio)
    periodos = np.array_split(np.arange(len(test)), N_LOTES)
    etiquetas = []
    res = []
    for numero, indices in enumerate(periodos, 1):
        lote = test.iloc[indices].copy()
        f = fecha0 + timedelta(days=(numero-1)*7)
        liberacion = f + timedelta(days=horizonte_dias)
        cambios = 0
        # Deriva de covariables intencional, SOLO en la copia de entrada del lote 6.
        # No tocamos CHURN_FLAG ni el dataset en Snowflake.
        if numero == lote_deriva:
            n_cambiar = int(np.ceil(0.95*len(lote)))
            antes = lote['CONTRACT'].copy()
            lote.iloc[:n_cambiar, lote.columns.get_loc('CONTRACT')] = 'Month-to-month'
            cambios = int((lote['CONTRACT'] != antes).sum())
        archivo = lotes_dir/f'lote_{numero:02d}.jsonl'
        with archivo.open('w',encoding='utf-8') as out:
            for _, row in lote.iterrows():
                datos = {c:_valor(row[c], c) for c in FEATURES}
                payload={'customer_id':str(row['CUSTOMER_ID']), 'datos':datos}
                out.write(json.dumps(payload,ensure_ascii=False,allow_nan=False)+'\n')
                etiquetas.append({'lote_id':numero, 'customer_id':str(row['CUSTOMER_ID']),
                    'CHURN_FLAG':int(row['CHURN_FLAG']),
                    'fecha_etiqueta_disponible_simulada':liberacion.isoformat()})
        res.append({'lote_id':numero,'periodo_simulado':f.isoformat(),
            'fecha_etiqueta_disponible_simulada':liberacion.isoformat(),
            'registros':len(lote),'drift_inducido':numero == lote_deriva,
            'variable_alterada':'CONTRACT' if numero == lote_deriva else '',
            'registros_contract_modificados':cambios,
            'proporcion_contrato_mensual':round(float(lote['CONTRACT'].eq('Month-to-month').mean()),4),
            'archivo_entradas':archivo.name})
    # Labels se guardan FUERA del repositorio y no participan en predicciones.
    pd.DataFrame(etiquetas).to_csv(salida/'etiquetas_reservadas.csv', index=False)
    resumen = pd.DataFrame(res)
    resumen.to_csv(docs/'lotes_resumen.csv',index=False)
    meta={'fuente':'PSET2_CHURN.OBT.CUSTOMER_CHURN_OBT',
      'snapshot_sha256':hash_snapshot(df),
      'n_train_pset3':len(df)-len(test), 'n_test_reutilizado':len(test),
      'n_lotes':N_LOTES,'seed_split':SEED,'horizonte_dias_simulado':horizonte_dias,
      'primer_periodo_simulado':fecha_inicio,'lote_deriva':lote_deriva,
      'nota':'Fechas NO historicas. Orden artificial por hash de ID. Target de snapshot conocido ex post; no hay seguimiento real.',
      'alcance':'Solo prepara entradas y etiquetas separadas; NO ejecuta inferencia ni registra resultados en Snowflake.'}
    (docs/'preparacion_resumen.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    return resumen
