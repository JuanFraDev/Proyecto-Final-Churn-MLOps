from types import SimpleNamespace
import pytest
from src.rollback_demo_p4 import verificar_alias_registry, verificar_modelo_http


def ver(v, **kw):
    return SimpleNamespace(version=v, run_id=f'id-{v}', tags=kw)


def test_registry_correcto():
    verificar_alias_registry(ver('1'), ver('3', decision_humana='RECHAZADO'), ver('1'))


def test_rechazo_es_obligatorio():
    with pytest.raises(ValueError, match='rechazo'):
        verificar_alias_registry(ver('1'), ver('3'), ver('1'))


def test_champion_no_puede_cambiar():
    with pytest.raises(ValueError, match='Champion'):
        verificar_alias_registry(ver('3'), ver('3', decision_humana='RECHAZADO'), ver('1'))


def test_alias_demo_debe_ser_v1_antes():
    with pytest.raises(ValueError, match='demo'):
        verificar_alias_registry(ver('1'), ver('3', decision_humana='RECHAZADO'), ver('3'))


def test_modelo_http_correcto():
    assert verificar_modelo_http({'modelo_cargado': True, 'alias':'rollback_demo_pset4', 'version':'3','run_id':'id-3'}, alias='rollback_demo_pset4',version='3',run_id='id-3')


def test_modelo_http_cambio_detectado():
    with pytest.raises(ValueError, match='Version'):
        verificar_modelo_http({'modelo_cargado': True, 'alias':'rollback_demo_pset4','version':'1','run_id':'id-1'}, alias='rollback_demo_pset4',version='3',run_id='id-3')


def test_modelo_http_rechaza_fallback():
    with pytest.raises(ValueError, match='cargado'):
        verificar_modelo_http({'modelo_cargado': False, 'alias':'rollback_demo_pset4','version':None}, alias='rollback_demo_pset4',version='3',run_id='id-3')
