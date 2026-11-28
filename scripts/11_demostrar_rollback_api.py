"""PSet4 - Ensayo de cambio de version en API read-only usando alias aislado.

REQUISITOS:
  - API real sigue sirviendo champion v1.
  - Challenger v3 registrado y rechazado por el revisor.
  - Alias rollback_demo_pset4 actualmente en v1.
  - api_rollback_demo levantado en Compose.

Solo modifica el alias rollback_demo_pset4. NO modifica champion ni hace POST.
Ejecutar dentro del contenedor notebook:
 python /workspace/scripts/11_demostrar_rollback_api.py --confirmo-ensayo
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import urlopen
import os
import time
from mlflow import MlflowClient
from src.rollback_demo_p4 import verificar_alias_registry, verificar_modelo_http

REGISTRO = 'PSet3_Churn_Telco-modelo'
DEMO_ALIAS = 'rollback_demo_pset4'
DESTINO = Path('/workspace/docs/gobierno/rollback_api_aislada.json')
URL_DEMO = 'http://api_rollback_demo:8000/modelo'
URL_PROD = 'http://api:8000/modelo'


def obtener_http(url):
    with urlopen(url, timeout=120) as resp:
        return json.loads(resp.read().decode('utf-8'))


def esperar_version(url, alias, v):
    errores = []
    for _ in range(5):
        try:
            d = obtener_http(url)
            verificar_modelo_http(d, alias=alias, version=str(v.version), run_id=str(v.run_id))
            return d
        except Exception as exc:
            errores.append(str(exc))
            time.sleep(1)
    raise RuntimeError(f'{url} no muestra v{v.version}. Ultimo detalle: {errores[-1]}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--confirmo-ensayo', action='store_true')
    args=p.parse_args()
    if not args.confirmo_ensayo:
        p.error('Se requiere --confirmo-ensayo; solo cambia el alias de demostracion')

    c=MlflowClient(tracking_uri=os.environ.get('MLFLOW_TRACKING_URI','http://mlflow:5000'))
    original=c.get_model_version_by_alias(REGISTRO,'champion')
    candidato=c.get_model_version_by_alias(REGISTRO,'challenger')
    demo=c.get_model_version_by_alias(REGISTRO,DEMO_ALIAS)
    verificar_alias_registry(original,candidato,demo)

    # No se toca ningun alias si las APIs no responden o el estado inicial difiere.
    prod_antes=esperar_version(URL_PROD, 'champion', original)
    demo_antes=esperar_version(URL_DEMO, DEMO_ALIAS, original)
    log=[{'etapa':'antes', 'demo_version':demo_antes['version'], 'produccion_version':prod_antes['version']}]
    problema=None
    restauracion=None
    cambio_iniciado=False
    try:
        c.set_registered_model_alias(REGISTRO, DEMO_ALIAS, str(candidato.version))
        cambio_iniciado=True
        actual=esperar_version(URL_DEMO, DEMO_ALIAS, candidato)
        sigue_prod=esperar_version(URL_PROD,'champion',original)
        log.append({'etapa':'demo_en_challenger', 'demo_version':actual['version'], 'produccion_version':sigue_prod['version']})
        print('[OK] /modelo demo muestra v3 SIN reconstruir imagen. API real sigue en v1.')
    except Exception as exc:
        problema=f'{type(exc).__name__}: {exc}'
    finally:
        if cambio_iniciado:
            try:
                c.set_registered_model_alias(REGISTRO, DEMO_ALIAS, str(original.version))
                demo_restaurado=esperar_version(URL_DEMO,DEMO_ALIAS,original)
                prod_restaurado=esperar_version(URL_PROD,'champion',original)
                log.append({'etapa':'rollback_demo_a_champion_original', 'demo_version':demo_restaurado['version'], 'produccion_version':prod_restaurado['version']})
                print('[OK] /modelo demo vuelve a v1, y API real permanece en v1.')
            except Exception as exc:
                restauracion=f'{type(exc).__name__}: {exc}'

    estado='SUCCESS' if not problema and not restauracion and len(log)==3 else 'FAILED'
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps({
      'fecha_utc':datetime.now(timezone.utc).isoformat(),
      'estado':estado,
      'tipo':'demostracion_api_aislada_sin_post_ni_escritura_snowflake',
      'registro':REGISTRO,
      'alias_demo':DEMO_ALIAS,
      'champion_real':str(original.version),
      'challenger_rechazado':str(candidato.version),
      'pasos':log,
      'error':problema,
      'error_restauracion':restauracion,
      'nota':'No prueba mutacion del alias real champion. El servicio real nunca fue promovido.',
    },indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('[EVIDENCIA]',DESTINO)
    if estado!='SUCCESS':
        raise RuntimeError(f'Ensayo no validado: error={problema}; restauracion={restauracion}')
    print('[SUCCESS] Cambio y rollback visibles en /modelo de API aislada sin rebuild.')

if __name__=='__main__':
    main()
