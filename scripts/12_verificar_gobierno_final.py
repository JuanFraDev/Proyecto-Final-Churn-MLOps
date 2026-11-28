"""Verificacion de solo lectura: alias MLflow, tags de decision y API real.

No cambia aliases, no entrena, no lee etiquetas y no escribe en Snowflake.
Uso: python /workspace/scripts/12_verificar_gobierno_final.py
"""
import os
import json
from urllib.request import urlopen
from mlflow import MlflowClient

NOMBRE = 'PSet3_Churn_Telco-modelo'
client = MlflowClient(tracking_uri=os.getenv('MLFLOW_TRACKING_URI','http://mlflow:5000'))
a = client.get_model_version_by_alias(NOMBRE,'champion')
b = client.get_model_version_by_alias(NOMBRE,'challenger')
r = client.get_model_version_by_alias(NOMBRE,'rollback_demo_pset4')
assert str(a.version) == '1', f'Champion inesperado: v{a.version}'
assert str(b.version) == '3', f'Challenger inesperado: v{b.version}'
assert str(r.version) == '1', f'Rollback demo inesperado: v{r.version}'
tags = client.get_model_version(NOMBRE, str(b.version)).tags
assert tags.get('decision_humana') == 'RECHAZADO', f'Rechazo humano no registrado: {tags}'
with urlopen(os.getenv('API_MODEL_URL','http://api:8000/modelo'), timeout=20) as resp:
    api = json.load(resp)
assert str(api.get('version')) == '1' and api.get('alias') == 'champion', f'API modelo inesperado: {api}'
print('[OK] Registro champion v1 y challenger v3, rechazo humano registrado.')
print('[OK] Alias rollback_demo_pset4 en v1.')
print('[OK] API principal sirve champion v1.')
print('[ALCANCE] Verificacion de solo lectura; no constituye reentrenamiento con nuevos targets.')
