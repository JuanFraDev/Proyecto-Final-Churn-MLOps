"""Utilidades comprobables para demostrar reentrenamiento sin tocar el holdout."""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

SEED = 42
TOTAL_ESPERADO = 7043
TRAIN_ESPERADO = 5634
TEST_ESPERADO = 1409
SNAPSHOT_ESPERADO = "d394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3"
REGISTRO = "PSet3_Churn_Telco-modelo"
CHAMPION_VERSION = "1"
CHAMPION_RUN_ID = "073176c1c6a14e12888e77500861ce73"


def particion_original(df: pd.DataFrame, *, seed: int = SEED):
    """Misma receta del notebook 03: orden por ID, split estratificado y semilla 42.

    Regresa posiciones SOLO del train y test para verificar la separación;
    nunca usa el holdout para entrenar ni elegir un modelo.
    """
    if "CUSTOMER_ID" not in df or "CHURN_FLAG" not in df:
        raise ValueError("Falta CUSTOMER_ID o CHURN_FLAG")
    if df["CUSTOMER_ID"].isna().any() or not df["CUSTOMER_ID"].is_unique:
        raise ValueError("CUSTOMER_ID nulo o duplicado")
    if df["CHURN_FLAG"].isna().any() or not set(df["CHURN_FLAG"].unique()).issubset({0, 1}):
        raise ValueError("CHURN_FLAG nulo o no binario")
    ordenado = df.sort_values("CUSTOMER_ID", kind="stable").reset_index(drop=True)
    idx_train, idx_test = train_test_split(
        np.arange(len(ordenado)), test_size=0.20, random_state=seed,
        stratify=ordenado["CHURN_FLAG"],
    )
    return ordenado, np.sort(idx_train), np.sort(idx_test)


def firma_ids_train(df_ordenado: pd.DataFrame, idx_train):
    ids = df_ordenado.iloc[idx_train]["CUSTOMER_ID"].astype(str)
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def crear_folds(y_train):
    return list(StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(
        np.zeros(len(y_train)), y_train
    ))


def evaluar_puerta(metricas_champion: dict, metricas_challenger: dict):
    """Criterio prudente: nueva AP debe superar la variabilidad de ambos modelos.

    Reutiliza los folds del PSet3: NO constituye evaluación externa ni
    prueba de mejora independiente. La aprobación humana sigue siendo obligatoria.
    """
    delta = float(metricas_challenger["media"]) - float(metricas_champion["media"])
    desviacion_maxima = max(float(metricas_champion["desviacion"]),
                            float(metricas_challenger["desviacion"]))
    return {
        "delta_ap": delta,
        "desviacion_maxima": desviacion_maxima,
        "supera_variabilidad": bool(delta > desviacion_maxima),
        "aprobacion_automatica": False,
        "requiere_revision_humana": True,
    }
