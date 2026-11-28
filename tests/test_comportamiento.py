from api.main import decision_respaldo
from api.esquemas import Predictores
from tests.utils import payload_valido

def test_regla_respaldo_cliente_nuevo_mensual_contactar():
    p=Predictores.model_validate(payload_valido()['datos'])
    assert decision_respaldo(p)==1

def test_regla_respaldo_cliente_antiguo_no_contactar():
    raw=payload_valido()['datos']; raw['TENURE_MONTHS']=24
    p=Predictores.model_validate(raw)
    assert decision_respaldo(p)==0

def test_regla_respaldo_contrato_largo_no_contactar():
    raw=payload_valido()['datos']; raw['CONTRACT']='Two year'
    p=Predictores.model_validate(raw)
    assert decision_respaldo(p)==0
