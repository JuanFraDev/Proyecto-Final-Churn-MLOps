from unittest.mock import Mock
from fastapi.testclient import TestClient
from api.main import app
from api.modelo import ModeloActivo
from api import main
from tests.utils import payload_valido

class FakeModel:
    def predict_proba(self, X):
        import numpy as np
        return np.array([[0.19,0.81]])

class FakeManager:
    error=None
    def obtener(self,**kwargs):
        return ModeloActivo(FakeModel(),'1','abc123')

def test_valido_200(monkeypatch):
    monkeypatch.setattr(main,'obtener_gestor',lambda:FakeManager())
    monkeypatch.setattr(main,'registrar_prediccion', lambda r, d:None)
    r=TestClient(app).post('/predecir',json=payload_valido())
    assert r.status_code==200, r.text
    j=r.json()
    assert j['prediccion']==1 and j['version_modelo']=='1'
    assert j['persistido'] and j['run_id']=='abc123' and not j['respaldo']

def test_faltante_422(monkeypatch):
    p=payload_valido(); del p['datos']['CONTRACT']
    assert TestClient(app).post('/predecir',json=p).status_code==422

def test_tipo_incorrecto_422():
    p=payload_valido(); p['datos']['TENURE_MONTHS']='veinte'
    assert TestClient(app).post('/predecir',json=p).status_code==422

def test_categoria_desconocida_422():
    p=payload_valido(); p['datos']['CONTRACT']='Infinite'
    assert TestClient(app).post('/predecir',json=p).status_code==422

def test_no_afirmar_persistencia_si_falla_snowflake(monkeypatch):
    monkeypatch.setattr(main,'obtener_gestor',lambda:FakeManager())
    def fallar(r,d):raise RuntimeError('error simulado')
    monkeypatch.setattr(main,'registrar_prediccion',fallar)
    assert TestClient(app).post('/predecir',json=payload_valido()).status_code==503
