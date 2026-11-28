"""Disparador de reentrenamiento que utiliza EXCLUSIVAMENTE métricas con target liberado.

Diseñado para simulación PSet4: evalúa evento de disponibilidad al 2027-02-08
sin reentrenar ni mover alias. La decisión de arrancar otro flujo la toma Kestra.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
import json
import math

ROOT = Path('/workspace')
FECHA_EVALUACION = date(2027, 2, 8)
HASH = 'd394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3'


def evaluar_gatillo(fecha: date, liberados: list[int], ap_por_lote: dict[int, float],
                    media_cv: float, std_cv: float, lote_evaluacion: int = 6) -> dict:
    """Decisión pura, sin datos individuales; detiene fechas futuras al alcance demostrado."""
    if not isinstance(fecha, date) or type(lote_evaluacion) is not int or lote_evaluacion != 6:
        raise ValueError('Fecha inválida o lote fuera de alcance (solo lote 6)')
    if not all(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 8 for v in liberados):
        raise ValueError('Lotes liberados inválidos')
    if len(set(liberados)) != len(liberados):
        raise ValueError('Hay lotes liberados duplicados')
    for v in (media_cv, std_cv):
        if not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ValueError('Métrica CV no finita')
    if not 0 < media_cv <= 1 or not 0 <= std_cv < 1:
        raise ValueError('Referencia CV inválida')
    umbral = float(media_cv - 2 * std_cv)
    if not 0 < umbral < 1:
        raise ValueError('Umbral CV inválido')
    out = {'fecha_simulada': fecha.isoformat(), 'lote_evaluacion': 6,
           'lotes_etiquetados': sorted(liberados), 'umbral_ap': round(umbral, 8),
           'activar': False, 'ap_lote_5': None, 'ap_lote_6': None,
           'sin_etiquetas_futuras': True, 'registrar_modelo': False}
    if fecha > FECHA_EVALUACION:
        out['motivo'] = 'FECHA_POSTERIOR_AL_ENSAYO: configurar otra ventana validada antes de automatizar'
        return out
    if not {5, 6}.issubset(set(liberados)):
        out['motivo'] = 'ESPERANDO_ETIQUETAS: se requieren lotes 5 y 6 liberados'
        return out
    for lote in (5, 6):
        if lote not in ap_por_lote:
            raise ValueError('Falta AP de un lote etiquetado')
        valor = float(ap_por_lote[lote])
        if not math.isfinite(valor) or not 0 <= valor <= 1:
            raise ValueError('AP fuera de rango')
        out[f'ap_lote_{lote}'] = round(valor, 8)
    out['activar'] = bool(ap_por_lote[5] < umbral and ap_por_lote[6] < umbral)
    out['motivo'] = ('AP_BAJA_DOS_LOTES_ETIQUETADOS' if out['activar'] else
                     'SIN_DETERIORO_CONSECUTIVO')
    return out


def evaluar_desde_snowflake(fecha_simulada: str, lote_evaluacion: int = 6,
                            root: Path = ROOT) -> dict:
    fecha = date.fromisoformat(fecha_simulada)
    if type(lote_evaluacion) is not int or lote_evaluacion != 6:
        raise ValueError('Solo se admite la evaluación reservada del lote 6')
    # Verificar fuente CV original antes de cualquier comprobación de etiquetas.
    ref_path = root / 'docs/gobierno/comparacion_cv_challenger.json'
    ref = json.loads(ref_path.read_text(encoding='utf-8'))
    if ref.get('snapshot_sha256') != HASH or ref.get('n_train') != 5634 or ref.get('n_holdout_excluido') != 1409:
        raise ValueError('Referencia CV no corresponde a snapshot/particiones verificadas')
    cv = ref['modelos']['Candidato_Logistica']
    # Fuera de la fecha ensayada no habilitamos otro entrenamiento. No consultar
    # ni fingir disponibilidad de etiquetas de fechas posteriores.
    if fecha > FECHA_EVALUACION:
        return evaluar_gatillo(fecha, [], {}, float(cv['media']), float(cv['desviacion']))
    from simulacion.evaluar_etiquetas_retrasadas import (
        leer_base, evaluar, validar_etiquetas, validar_predicciones, lotes_disponibles)
    import pandas as pd
    manifiesto, predicciones = leer_base()
    if len(manifiesto) != 8 or manifiesto['snapshot'].astype(str).ne(HASH).any():
        raise ValueError('Manifiesto Snowflake incompatible')
    liberados = lotes_disponibles(manifiesto, fecha)
    if not {5, 6}.issubset(liberados):
        return evaluar_gatillo(fecha, liberados, {}, float(cv['media']), float(cv['desviacion']))
    # El archivo privado contiene etiquetas futuras, PERO la función evaluar() filtra
    # estrictamente por la fecha de liberación y solo devuelve agregados autorizados.
    ruta_privada = root / 'artifacts/simulacion/etiquetas_reservadas.csv'
    if not ruta_privada.is_file():
        raise FileNotFoundError('No está montado el archivo de etiquetas privadas')
    etiquetas = pd.read_csv(ruta_privada, dtype={'customer_id': 'string'})
    etiquetas['lote_id'] = etiquetas['lote_id'].astype(int)
    predicciones['lote_id'] = predicciones['lote_id'].astype(int)
    predicciones['probabilidad'] = predicciones['probabilidad'].astype(float)
    predicciones['prediccion'] = predicciones['prediccion'].astype(int)
    validar_etiquetas(etiquetas, manifiesto)
    validar_predicciones(predicciones, manifiesto, etiquetas)
    tabla = evaluar(manifiesto, predicciones, etiquetas, fecha)
    ap = {int(row.lote_id): float(row.ap) for row in tabla.itertuples() if int(row.lote_id) in (5, 6)}
    return evaluar_gatillo(fecha, liberados, ap, float(cv['media']), float(cv['desviacion']))
