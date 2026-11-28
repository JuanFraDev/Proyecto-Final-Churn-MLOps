from fastapi.testclient import TestClient
from api import main
from api.main import app
from tests.utils import payload_valido

class GestorFallido:
    error='Sin acceso MLflow (simulado)'
    def obtener(self,**kwargs):return None

def test_respaldo_devuelve_regla_y_etiqueta(monkeypatch):
    monkeypatch.setattr(main,'obtener_gestor',lambda:GestorFallido())
    monkeypatch.setattr(main,'registrar_prediccion',lambda r,d:None)
    r=TestClient(app).post('/predecir',json=payload_valido())
    assert r.status_code==200
    j=r.json()
    assert j['respaldo'] and j['version_modelo']=='baseline_regla_pset3'
    assert j['probabilidad'] is None and j['prediccion']==1
