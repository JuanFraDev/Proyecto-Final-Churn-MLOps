"""API read-only para ensayar recarga del modelo por un alias aislado.

No expone POST /predecir, ni escribe en Snowflake y NO utiliza el alias real
'champion'. Reutiliza el mismo GestorModelo del servicio original.
"""
import os
from fastapi import FastAPI
from api.modelo import ALIAS, REGISTRO, GestorModelo

ALIAS_DEMO = 'rollback_demo_pset4'
if ALIAS != ALIAS_DEMO:
    raise RuntimeError(
        f'API rollback demo requiere API_MODEL_ALIAS={ALIAS_DEMO}; recibido {ALIAS!r}'
    )
if os.getenv('API_FORCE_FALLBACK', 'false').lower() == 'true':
    raise RuntimeError('El servicio demo no admite API_FORCE_FALLBACK=true')

app = FastAPI(
    title='PSet4 - Demostracion read-only de rollback',
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
_gestor = GestorModelo()


@app.get('/salud')
def salud():
    activo = _gestor.obtener()
    return {
        'servicio': 'activo',
        'modelo_cargado': activo is not None,
        'alias': ALIAS,
        'error_modelo': _gestor.error,
        'modo': 'demo_aislada',
    }


@app.get('/modelo')
def modelo():
    activo = _gestor.obtener()
    return {
        'nombre': REGISTRO,
        'alias': ALIAS,
        'version': activo.version if activo else None,
        'run_id': activo.run_id if activo else None,
        'modelo_cargado': activo is not None,
        'modo': 'demo_aislada',
    }
