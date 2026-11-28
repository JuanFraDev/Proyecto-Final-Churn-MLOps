"""API de churn: umbral fijado con OOF train de PSet #3, SIN recalibrar con test."""
import math, time, uuid
from datetime import datetime, timezone
import pandas as pd
from fastapi import FastAPI, HTTPException
from api.esquemas import Solicitud, Respuesta
from api.modelo import GestorModelo, REGISTRO, ALIAS
from api.registro import registrar_prediccion

UMBRAL = 0.20
app = FastAPI(title='PSet4 | Churn API', version='0.1.0', description='Inferencia auditable y respaldo de negocio')
app.state.gestor = None

def obtener_gestor():
    if app.state.gestor is None:
        app.state.gestor = GestorModelo()
    return app.state.gestor

def decision_respaldo(datos):
    # EXACTAMENTE la baseline de PSet3: contrato mensual, antigüedad < 12.
    return int(datos.CONTRACT == 'Month-to-month' and datos.TENURE_MONTHS < 12)

@app.get('/salud')
def salud():
    g = obtener_gestor()
    activo = g.obtener()
    return {'servicio':'activo', 'modelo_cargado':activo is not None,
            'modo':'champion' if activo else 'respaldo', 'error_modelo':g.error}

@app.get('/modelo')
def modelo():
    activo = obtener_gestor().obtener()
    return {'nombre':REGISTRO, 'alias':ALIAS,
            'version':activo.version if activo else None,
            'run_id':activo.run_id if activo else None,
            'modelo_cargado':activo is not None,
            'modo':'champion' if activo else 'respaldo'}

@app.post('/predecir',response_model=Respuesta)
def predecir(solicitud: Solicitud):
    t0 = time.perf_counter()
    activo = obtener_gestor().obtener()
    probabilidad = None
    respaldo = activo is None
    version, run_id = ('baseline_regla_pset3', None) if respaldo else (activo.version, activo.run_id)
    dataset_sha256 = None if respaldo else getattr(activo, 'dataset_hash', None)
    datos = solicitud.datos.model_dump()
    if respaldo:
        pred = decision_respaldo(solicitud.datos)
    else:
        try:
            # El pipeline MLflow contiene FeaturesDerivadas y ColumnTransformer.
            score = float(activo.estimator.predict_proba(pd.DataFrame([datos]))[0,1])
            if not math.isfinite(score) or not (0 <= score <= 1):
                raise ValueError('Probabilidad fuera de rango')
            probabilidad, pred = score, int(score >= UMBRAL)
        except Exception as exc:
            # Respaldo ante fallo durante inferencia, no solo ante fallo al cargar.
            respaldo, probabilidad = True, None
            version, run_id, dataset_sha256 = 'baseline_regla_pset3', None, None
            pred = decision_respaldo(solicitud.datos)
    momento = datetime.now(timezone.utc).isoformat()
    r = Respuesta(id_prediccion=str(uuid.uuid4()), timestamp_utc=momento,
        customer_id=solicitud.customer_id, probabilidad=probabilidad,
        decision='contactar_para_evaluacion' if pred else 'no_contactar',
        prediccion=pred, umbral=UMBRAL, version_modelo=version, alias=ALIAS,
        run_id=run_id, dataset_sha256=dataset_sha256, respaldo=respaldo,
        latencia_ms=round((time.perf_counter()-t0)*1000,3), persistido=True)
    try:
        registrar_prediccion(r, datos)
    except Exception as exc:
        # Evitar revelar secretos o trazas internas de Snowflake en la respuesta.
        raise HTTPException(status_code=503, detail='No se pudo registrar la predicción en Snowflake') from exc
    return r
