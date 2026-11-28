"""Demostracion PSet4: reconstruir TRAIN PSet3, comparar CV, y opcionalmente
registrar un nuevo challenger. NUNCA lee el holdout para calcular metricas.

Ejemplo:
  python /workspace/scripts/09_entrenar_challenger.py
  python /workspace/scripts/09_entrenar_challenger.py --registrar
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import average_precision_score
from sklearn.model_selection import cross_val_score

from src.datos import hash_snapshot, leer_obt, variables_modelo
from src.gobierno_p4 import (
    CHAMPION_RUN_ID, CHAMPION_VERSION, REGISTRO, SEED,
    SNAPSHOT_ESPERADO, TEST_ESPERADO, TOTAL_ESPERADO, TRAIN_ESPERADO,
    crear_folds, evaluar_puerta, firma_ids_train, particion_original,
)
from src.seleccion import parsear_parametros
from src.tuning import definiciones_modelos

DOCS = Path("/workspace/docs")
SALIDA = DOCS / "gobierno"
ESPERADOS = {"Candidato_Logistica", "Candidato_HistGradientBoosting"}


def cargar_parametros():
    ruta = DOCS / "resultados_tuning.csv"
    if not ruta.exists():
        raise FileNotFoundError(
            "Falta docs/resultados_tuning.csv del PSet3: recuperarlo del repositorio "
            "original antes de entrenar. No usar parametros inventados."
        )
    tabla = pd.read_csv(ruta)
    if not {"nombre", "best_params_json"}.issubset(tabla.columns):
        raise ValueError("resultados_tuning.csv no contiene columnas esperadas")
    nombres = tabla[tabla["nombre"].isin(ESPERADOS)]
    if len(nombres) != 2 or nombres["nombre"].nunique() != 2:
        raise ValueError("Debe existir una fila de tuning por cada finalista")
    return {r.nombre: parsear_parametros(r.best_params_json)
            for r in nombres.itertuples(index=False)}


def confirmar_champion(cliente):
    v = cliente.get_model_version_by_alias(REGISTRO, "champion")
    if str(v.version) != CHAMPION_VERSION or str(v.run_id) != CHAMPION_RUN_ID:
        raise RuntimeError(
            f"Detenido: el Champion cambio de v1/run original a v{v.version}/{v.run_id}. "
            "Revisar el estado real antes de continuar."
        )
    return v


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registrar", action="store_true", help=(
        "Crear version nueva en MLflow y mover SOLO el alias challenger; "
        "no modifica champion."
    ))
    args = parser.parse_args()
    import mlflow
    import mlflow.sklearn
    from mlflow import MlflowClient
    from mlflow.models import infer_signature

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
    cliente = MlflowClient()
    champion = confirmar_champion(cliente)
    print(f"[PROTEGIDO] Champion v{champion.version} run_id={champion.run_id}")

    df = leer_obt()
    valor_hash = hash_snapshot(df)
    if valor_hash != SNAPSHOT_ESPERADO:
        raise RuntimeError(f"Snapshot diferente: {valor_hash}. Se esperaba {SNAPSHOT_ESPERADO}")
    if len(df) != TOTAL_ESPERADO:
        raise RuntimeError("No se encontraron los 7043 clientes del snapshot original")
    ordenado, idx_train, idx_test = particion_original(df)
    if len(idx_train) != TRAIN_ESPERADO or len(idx_test) != TEST_ESPERADO:
        raise RuntimeError("No coincide el 80/20 del notebook 03")
    if set(idx_train).intersection(idx_test):
        raise RuntimeError("Fuga de datos: indices superpuestos")

    X, y = variables_modelo(ordenado)
    X_train, y_train = X.iloc[idx_train].copy(), y.iloc[idx_train].copy()
    assert len(X_train) == TRAIN_ESPERADO
    assert set(["CUSTOMER_ID", "INGESTED_AT", "CHURN_FLAG"]).isdisjoint(X_train.columns)
    print(f"[SNAPSHOT] {valor_hash}; train={len(X_train)} holdout_excluido={len(idx_test)}")
    print(f"[TRAIN_IDS_SHA256] {firma_ids_train(ordenado, idx_train)} (sin exportar IDs)")

    parametros = cargar_parametros()
    catalogo = definiciones_modelos(SEED)
    folds = crear_folds(y_train)
    resumen = {}
    for nombre in ["Candidato_Logistica", "Candidato_HistGradientBoosting"]:
        estimator = clone(catalogo[nombre]["estimador"])
        estimator.set_params(**parametros[nombre])
        ap = cross_val_score(
            estimator, X_train, y_train, cv=folds, scoring="average_precision",
            n_jobs=1, error_score="raise"
        )
        resumen[nombre] = {
            "media": float(np.mean(ap)),
            "desviacion": float(np.std(ap, ddof=1)),
            "folds": [float(x) for x in ap],
        }
        print(f"[CV] {nombre}: AP={ap.mean():.6f} +/- {ap.std(ddof=1):.6f}")

    puerta = evaluar_puerta(resumen["Candidato_Logistica"],
                            resumen["Candidato_HistGradientBoosting"])
    SALIDA.mkdir(parents=True, exist_ok=True)
    evidencia = {
        "origen": "PSET2_CHURN.OBT.CUSTOMER_CHURN_OBT",
        "snapshot_sha256": valor_hash,
        "n_train": TRAIN_ESPERADO, "n_holdout_excluido": TEST_ESPERADO,
        "seed": SEED, "folds": "StratifiedKFold(5,shuffle=True,random_state=42)",
        "modelos": resumen, "puerta_comparativa": puerta,
        "champion_previo": {"version": str(champion.version), "run_id": champion.run_id},
        "alerta": "Se reutilizan los mismos folds y datos PSet3; no prueba mejora independiente.",
        "sin_uso_de_test": True,
        "promocion_automatica": False,
    }
    ruta = SALIDA / "comparacion_cv_challenger.json"
    ruta.write_text(json.dumps(evidencia, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DECISION]", "CUMPLE puerta exploratoria" if puerta["supera_variabilidad"]
          else "NO supera variabilidad de folds", "- sin aprobación automática")
    print("[GUARDADO]", ruta)

    if args.registrar:
        print("[REGISTRO] Ajustando HistGradientBoosting SOLO en train")
        modelo = clone(catalogo["Candidato_HistGradientBoosting"]["estimador"])
        modelo.set_params(**parametros["Candidato_HistGradientBoosting"])
        modelo.fit(X_train, y_train)
        muestra = X_train.head(5)
        firma = infer_signature(muestra, modelo.predict(muestra))
        mlflow.set_experiment("PSet4_Churn_Gobierno")
        with mlflow.start_run(run_name="PSet4_Reentrenamiento_Identico_Dataset") as corrida:
            mlflow.set_tags({
                "fase": "reentrenamiento_demostracion",
                "aprobacion": "PENDIENTE",
                "snapshot_sha256": valor_hash,
                "holdout_utilizado": "false",
                "version_champion_previa": str(champion.version),
                "nota": "No incorporar como mejora real: mismos datos originales del PSet3",
            })
            mlflow.log_params({"seed": SEED, "n_train": TRAIN_ESPERADO,
                               "algoritmo": "HistGradientBoostingClassifier",
                               "cv_folds": 5})
            mlflow.log_metrics({
                "cv_ap_champion_refit": resumen["Candidato_Logistica"]["media"],
                "cv_ap_challenger": resumen["Candidato_HistGradientBoosting"]["media"],
                "delta_cv_ap": puerta["delta_ap"],
                "supera_variabilidad": int(puerta["supera_variabilidad"]),
            })
            mlflow.log_dict(evidencia, "comparacion_cv_challenger.json")
            modelo_info = mlflow.sklearn.log_model(
                sk_model=modelo, name="pipeline_challenger",
                signature=firma, input_example=muestra,
                code_paths=["/workspace/src"], registered_model_name=REGISTRO
            )
            run_id = corrida.info.run_id
        version = getattr(modelo_info, "registered_model_version", None)
        if version is None:
            versiones = cliente.search_model_versions(f"name='{REGISTRO}'")
            opciones = [v for v in versiones if v.run_id == run_id]
            if not opciones:
                raise RuntimeError("Modelo registrado, pero no se hallo su version en el Registry")
            version = max(opciones, key=lambda v: int(v.version)).version
        confirmar_champion(cliente)
        cliente.set_registered_model_alias(REGISTRO, "challenger", str(version))
        confirmar_champion(cliente)
        detalle = {"version_challenger": str(version), "run_id": run_id,
                   "version_champion_protegida": str(champion.version),
                   "aprobacion": "PENDIENTE"}
        (SALIDA / "registro_challenger.json").write_text(
            json.dumps(detalle, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print("[MLFLOW] Challenger registrado:", detalle)
        print("[SEGURIDAD] El alias champion NO se modifico")
    else:
        print("[SOLO EVALUACION] No se registro modelo ni se cambio ningun alias")


if __name__ == "__main__":
    main()
