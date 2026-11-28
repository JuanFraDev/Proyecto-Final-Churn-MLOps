"""Politicas y guardas de MLflow para PSet4 (sin mutaciones al importarse)."""
from __future__ import annotations

import math

REGISTRO = "PSet3_Churn_Telco-modelo"
CHAMPION_VERSION = "1"
CHAMPION_RUN_ID = "073176c1c6a14e12888e77500861ce73"
CHALLENGER_VERSION = "3"
CHALLENGER_RUN_ID = "9725b5dda9434b13b6470dd033b2fd24"
ALIAS_DEMO = "rollback_demo_pset4"


def validar_versiones(champion, challenger) -> None:
    if str(champion.version) != CHAMPION_VERSION or str(champion.run_id) != CHAMPION_RUN_ID:
        raise RuntimeError("Champion no coincide con la version 1 protegida. Operacion cancelada")
    if str(challenger.version) != CHALLENGER_VERSION or str(challenger.run_id) != CHALLENGER_RUN_ID:
        raise RuntimeError("Challenger no coincide con la version 3 esperada. Operacion cancelada")


def validar_evidencias(comparacion: dict, registro: dict) -> dict:
    if comparacion.get("sin_uso_de_test") is not True or comparacion.get("promocion_automatica") is not False:
        raise ValueError("El comparativo no demuestra separacion del holdout")
    if comparacion.get("n_train") != 5634 or comparacion.get("n_holdout_excluido") != 1409:
        raise ValueError("Particion de datos inesperada")
    if str(registro.get("version_challenger")) != CHALLENGER_VERSION or registro.get("run_id") != CHALLENGER_RUN_ID:
        raise ValueError("El archivo de registro no corresponde a challenger v3")
    if str(registro.get("version_champion_protegida")) != CHAMPION_VERSION:
        raise ValueError("El registro no protege al Champion v1")
    modelos = comparacion.get("modelos", {})
    a = modelos.get("Candidato_Logistica", {})
    b = modelos.get("Candidato_HistGradientBoosting", {})
    for m in (a,b):
        if not all(math.isfinite(float(m[k])) for k in ("media", "desviacion")):
            raise ValueError("Metricas CV invalidas")
        if len(m.get("folds", [])) != 5:
            raise ValueError("Se requieren cinco folds")
    delta = float(b["media"]) - float(a["media"])
    desvio = max(float(a["desviacion"]), float(b["desviacion"]))
    p = comparacion.get("puerta_comparativa", {})
    if not math.isclose(float(p["delta_ap"]), delta, abs_tol=1e-9):
        raise ValueError("Delta AP inconsistente")
    if bool(p.get("supera_variabilidad")) != bool(delta > desvio):
        raise ValueError("Criterio de variabilidad inconsistente")
    if p.get("aprobacion_automatica") is not False:
        raise ValueError("Debe existir aprobacion humana")
    return {"delta_ap": delta, "desviacion_maxima": desvio,
            "supera_variabilidad": bool(delta > desvio),
            "aprobacion_automatica": False}


def condiciones_para_rechazar(politica: dict) -> bool:
    return politica.get("supera_variabilidad") is False and politica.get("aprobacion_automatica") is False
