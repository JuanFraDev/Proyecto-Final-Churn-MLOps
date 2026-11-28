"""PSet4 - verificar artifactos, registrar rechazo humano y ensayo aislado de rollback.

No cambia NUNCA el alias 'champion' ni el codigo API.
Uso:
  python /workspace/scripts/10_validar_gobierno_registry.py verificar
  python /workspace/scripts/10_validar_gobierno_registry.py rechazar --revisor MI_USUARIO --motivo "Regla CV insuficiente" --confirmo-rechazo
  python /workspace/scripts/10_validar_gobierno_registry.py rollback-demo --confirmo-ensayo
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import numpy as np

from src.gobierno_registry_p4 import (
    ALIAS_DEMO, CHAMPION_VERSION, CHALLENGER_VERSION,
    REGISTRO, condiciones_para_rechazar, validar_evidencias, validar_versiones,
)

RAIZ = Path("/workspace")
GOBIERNO = RAIZ / "docs" / "gobierno"


def auditoria_json(nombre: str, payload: dict):
    GOBIERNO.mkdir(parents=True, exist_ok=True)
    destino = GOBIERNO / nombre
    destino.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[EVIDENCIA]", destino)


def estado(cliente):
    a = cliente.get_model_version_by_alias(REGISTRO, "champion")
    b = cliente.get_model_version_by_alias(REGISTRO, "challenger")
    validar_versiones(a,b)
    return a,b


def politica_de_archivos():
    p = json.loads((GOBIERNO / "comparacion_cv_challenger.json").read_text(encoding="utf-8"))
    r = json.loads((GOBIERNO / "registro_challenger.json").read_text(encoding="utf-8"))
    return validar_evidencias(p,r)


def muestra_de_train():
    # Usa unicamente filas de train reconstruidas de la receta PSet3.
    from src.datos import leer_obt, hash_snapshot, variables_modelo
    from src.gobierno_p4 import particion_original, SNAPSHOT_ESPERADO, firma_ids_train
    df = leer_obt()
    if hash_snapshot(df) != SNAPSHOT_ESPERADO or len(df) != 7043:
        raise RuntimeError("Snapshot diferente al PSet3: se detiene la validacion")
    ordenado, tr, ts = particion_original(df)
    if len(tr) != 5634 or len(ts) != 1409 or np.intersect1d(tr,ts).size:
        raise RuntimeError("Train/test incorrecto o solapado")
    X, _ = variables_modelo(ordenado)
    if set(("CUSTOMER_ID", "INGESTED_AT", "CHURN_FLAG")) & set(X.columns):
        raise RuntimeError("Se detectan columnas prohibidas en las features")
    muestra = X.iloc[tr].sample(n=8, random_state=42)
    print("[TRAIN] firma:", firma_ids_train(ordenado,tr), "filas_muestra:", len(muestra), "holdout_no_usado: 1409")
    return muestra


def verificar(cliente):
    import mlflow
    import mlflow.sklearn
    a,b = estado(cliente)
    politica = politica_de_archivos()
    print("[MODELOS] champion v", a.version, "/ challenger v", b.version, sep="")
    print("[REGLA]", politica)
    X = muestra_de_train()
    for etiqueta, v in (("champion",a),("challenger",b)):
        modelo = mlflow.sklearn.load_model(f"models:/{REGISTRO}/{v.version}")
        if not hasattr(modelo, "predict_proba"):
            raise RuntimeError(f"{etiqueta}: modelo sin predict_proba")
        p = np.asarray(modelo.predict_proba(X))
        if p.shape != (len(X),2) or not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1):
            raise RuntimeError(f"{etiqueta}: probabilidades invalidas: {p.shape}")
        pred = np.asarray(modelo.predict(X))
        if pred.shape != (len(X),):
            raise RuntimeError(f"{etiqueta}: prediccion de dimensiones invalidas")
        print(f"[PREDICCION OK] {etiqueta}: {len(X)} registros de TRAIN, rango probabilidad churn = {p[:,1].min():.4f} - {p[:,1].max():.4f}")
    estado(cliente)
    auditoria_json("validacion_artefactos_registry.json", {
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "tipo": "smoke_test_train_sin_holdout", "filas":len(X),
        "champion_version":str(a.version), "challenger_version":str(b.version),
        "resultado":"APROBADO_TECNICAMENTE", "aprobacion_negocio":"NO_OTORGADA",
        "advertencia":"No se probo schema con nulos ni exactitud en holdout; no equivale a aprobacion para produccion.",
    })


def rechazar(cliente, args):
    a,b = estado(cliente)
    politica = politica_de_archivos()
    if not condiciones_para_rechazar(politica):
        raise RuntimeError("La regla no justifica rechazo automatico. Requiere revision independiente")
    if not args.confirmo_rechazo:
        raise RuntimeError("Debes especificar --confirmo-rechazo para registrar una decision humana")
    revisor=(args.revisor or "").strip()
    motivo=(args.motivo or "").strip()
    if not revisor or not motivo or len(motivo)>350 or len(revisor)>80:
        raise ValueError("Se requiere revisor no vacio y motivo de hasta 350 caracteres")
    # Solo metadatos del challenger. NUNCA cambia alias 'champion'.
    cliente.set_model_version_tag(REGISTRO,str(b.version),"decision_humana","RECHAZADO")
    cliente.set_model_version_tag(REGISTRO,str(b.version),"revisor",revisor)
    cliente.set_model_version_tag(REGISTRO,str(b.version),"motivo",motivo)
    cliente.set_model_version_tag(REGISTRO,str(b.version),"puerta_cv","NO_SUPERA_VARIABILIDAD")
    aa,bb=estado(cliente)
    auditoria_json("decision_humana_challenger.json", {
        "fecha_utc":datetime.now(timezone.utc).isoformat(),
        "revisor": revisor, "decision":"RECHAZADO", "motivo":motivo,
        "champion_version_antes_y_despues":str(aa.version),
        "challenger_version":str(bb.version), "regla":politica,
        "sin_promocion":True,
    })
    print("[RECHAZADO] Challenger v3. Champion v1 intacto. No se modificaron aliases")


def ensayo_rollback(cliente, args):
    if not args.confirmo_ensayo:
        raise RuntimeError("Falta --confirmo-ensayo")
    a,b=estado(cliente)
    # Solo creamos el alias si NO existe: nunca sobrescribir aliases desconocidos.
    try:
        encontrado=cliente.get_model_version_by_alias(REGISTRO,ALIAS_DEMO)
    except Exception as exc:
        mensaje=str(exc).lower()
        if not any(k in mensaje for k in ("not found","does not exist","not exist","resource_does_not_exist")):
            raise
        encontrado=None
    if encontrado is not None:
        raise RuntimeError(f"Alias de prueba {ALIAS_DEMO} ya existe; evitar sobrescritura")
    anterior=str(a.version)
    pasos=[]
    creado=False
    try:
        estado(cliente)
        cliente.set_registered_model_alias(REGISTRO,ALIAS_DEMO,str(b.version))
        creado=True
        v=cliente.get_model_version_by_alias(REGISTRO,ALIAS_DEMO)
        if str(v.version)!=str(b.version): raise RuntimeError("La asignacion del ensayo fallo")
        pasos.append({"paso":"ensayo_challenger", "version":str(v.version)})
        print("[ENSAYO]",ALIAS_DEMO,"-> challenger v",v.version)
        cliente.set_registered_model_alias(REGISTRO,ALIAS_DEMO,anterior)
        v=cliente.get_model_version_by_alias(REGISTRO,ALIAS_DEMO)
        if str(v.version)!=anterior: raise RuntimeError("La restauracion del ensayo fallo")
        pasos.append({"paso":"rollback_ensayo", "version":str(v.version)})
        estado(cliente)
        auditoria_json("rollback_alias_aislado.json", {
            "fecha_utc":datetime.now(timezone.utc).isoformat(),
            "alias_ensayo":ALIAS_DEMO, "pasos":pasos,
            "champion_produccion_no_modificado":True,
            "limitacion":"Ensayo aislado; NO demuestra cambio de /modelo. Falta demo real de despliegue y recarga de API.",
        })
        print("[OK] Rollback de alias aislado a v1. Champion v1 preservado")
    finally:
        if creado:
            # En caso de error, intentamos devolver el alias de ensayo a v1.
            v=cliente.get_model_version_by_alias(REGISTRO,ALIAS_DEMO)
            if str(v.version)!=anterior:
                cliente.set_registered_model_alias(REGISTRO,ALIAS_DEMO,anterior)
        estado(cliente)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="accion",required=True)
    sub.add_parser("verificar")
    rej=sub.add_parser("rechazar")
    rej.add_argument("--revisor",required=True)
    rej.add_argument("--motivo",required=True)
    rej.add_argument("--confirmo-rechazo",action="store_true")
    demo=sub.add_parser("rollback-demo")
    demo.add_argument("--confirmo-ensayo",action="store_true")
    args=parser.parse_args()
    import mlflow
    from mlflow import MlflowClient
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI","http://mlflow:5000"))
    cliente=MlflowClient()
    if args.accion=="verificar": verificar(cliente)
    elif args.accion=="rechazar": rechazar(cliente,args)
    elif args.accion=="rollback-demo": ensayo_rollback(cliente,args)

if __name__=="__main__":
    main()
