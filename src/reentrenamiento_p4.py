"""Funciones puras del ensayo de reentrenamiento con etiquetas liberadas.

Nunca utiliza ni exporta IDs o targets futuros. Requiere una fecha de reloj
simulado y reserva el lote más reciente como evaluación fuera de entrenamiento.
"""
from __future__ import annotations
from datetime import date
import numpy as np
from sklearn.metrics import average_precision_score

EXPECTED_LOTS = set(range(1, 9))

def ventana_etiquetada(manifiesto, fecha_simulada: date, *, lote_eval: int = 6):
    """Retorna (lotes entrenamiento adicionales, lote evaluación) solo si ya liberados.

    El lote de evaluación debe ser el más reciente disponible. Los anteriores
    integran la ventana de entrenamiento junto a los 5634 originales.
    """
    req = {'lote_id', 'periodo', 'fecha_disponible', 'esperados'}
    if not req.issubset(manifiesto.columns):
        raise ValueError('Manifiesto sin columnas necesarias')
    if set(map(int, manifiesto.lote_id)) != EXPECTED_LOTS or manifiesto.lote_id.duplicated().any():
        raise ValueError('Manifiesto incompleto o duplicado')
    fechas = {int(r.lote_id): date.fromisoformat(str(r.fecha_disponible)[:10])
              for r in manifiesto.itertuples(index=False)}
    liberados = sorted(k for k, f in fechas.items() if f <= fecha_simulada)
    if not liberados or lote_eval != liberados[-1]:
        raise ValueError('El lote de evaluación debe ser el último con etiqueta ya liberada')
    anteriores = [k for k in liberados if k < lote_eval]
    if not anteriores:
        raise ValueError('No hay historial etiquetado anterior al lote reservado')
    return anteriores, lote_eval


def verificar_particiones(train_original_ids, etiquetas_por_lote, lotes_train, lote_eval):
    """Comprueba ausencia de superposición de train original, histórico y eval."""
    base = set(map(str, train_original_ids))
    historicos = set(map(str, etiquetas_por_lote.loc[
        etiquetas_por_lote.lote_id.isin(lotes_train), 'customer_id']))
    evaluacion = set(map(str, etiquetas_por_lote.loc[
        etiquetas_por_lote.lote_id.eq(lote_eval), 'customer_id']))
    if len(base) != len(train_original_ids):
        raise ValueError('Duplicados de train original')
    if not historicos or not evaluacion or (base & historicos) or (base & evaluacion) or (historicos & evaluacion):
        raise ValueError('Solapamiento, vacío o fuga entre entrenamiento y evaluación')
    return {'n_train_original':len(base), 'n_historico':len(historicos), 'n_evaluacion':len(evaluacion)}


def umbral_disparador(cv_ap, cv_std, *, multiplicador=2.):
    if not (0 < cv_ap < 1 and 0 < cv_std < 1):
        raise ValueError('CV base inválida')
    return float(cv_ap - multiplicador*cv_std)


def comprobar_disparador(ap_por_lote, ultimo_lote: int, umbral: float, *, n_consecutivos=2):
    """Performance sin lookahead: exige N lotes CONSECUTIVOS etiquetados."""
    if n_consecutivos < 2:
        raise ValueError('Se requieren al menos dos lotes')
    nums = list(range(ultimo_lote - n_consecutivos + 1, ultimo_lote + 1))
    if min(nums) < 1 or not all(i in ap_por_lote for i in nums):
        raise ValueError('Faltan métricas liberadas para evaluar disparador')
    vals = [float(ap_por_lote[i]) for i in nums]
    if not all(np.isfinite(v) and 0 <= v <= 1 for v in vals):
        raise ValueError('AP inválida')
    return {'lotes':nums, 'ap':dict(zip(nums, vals)), 'umbral_ap':float(umbral),
            'activado':all(x < umbral for x in vals),
            'razon':'AP por debajo de CV-2SD durante 2 lotes consecutivos'}


def bootstrap_delta_ap(y, champion_scores, challenger_scores, *, repeticiones=400, semilla=42):
    """Intervalo exploratorio del cambio de AP; no prueba prospectiva ni causal."""
    yy = np.asarray(y, dtype=int)
    pc = np.asarray(champion_scores, dtype=float)
    pn = np.asarray(challenger_scores, dtype=float)
    if len(yy) != len(pc) or len(yy) != len(pn) or not len(yy):
        raise ValueError('Longitudes inconsistentes')
    if set(np.unique(yy)) != {0,1}:
        raise ValueError('Lote requiere ambas clases')
    if not np.isfinite(pc).all() or not np.isfinite(pn).all() or np.any(pc<0) or np.any(pc>1) or np.any(pn<0) or np.any(pn>1):
        raise ValueError('Puntajes fuera de 0-1')
    rng = np.random.default_rng(semilla)
    ix0 = np.flatnonzero(yy==0)
    ix1 = np.flatnonzero(yy==1)
    diferencias = np.empty(repeticiones, dtype=float)
    for i in range(repeticiones):
        indices = np.concatenate([rng.choice(ix0,len(ix0),replace=True),rng.choice(ix1,len(ix1),replace=True)])
        diferencias[i] = (average_precision_score(yy[indices],pn[indices]) -
                           average_precision_score(yy[indices],pc[indices]))
    return [float(x) for x in np.quantile(diferencias,[0.025,0.975])]


def puerta_promocion(delta_ap, std_cv_champ, std_cv_ret, coste_champ, coste_ret, ci_delta):
    """Regla conservadora; nunca aprueba automáticamente, aun si cumple."""
    delta_min = max(float(std_cv_champ),float(std_cv_ret))
    cumple = bool(float(delta_ap)>delta_min and ci_delta[0]>0 and coste_ret<=coste_champ)
    return {'ap_minima_exigida':delta_min,
            'supera_variabilidad':bool(float(delta_ap)>delta_min),
            'intervalo_delta_ap_positivo':bool(ci_delta[0]>0),
            'costo_no_empeora':bool(coste_ret<=coste_champ),
            'cumple_puerta_tecnica':cumple,
            'aprobacion_automatica':False,
            'requiere_revisor_humano':True}
