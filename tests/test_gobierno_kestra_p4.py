from pathlib import Path
from types import SimpleNamespace
import json
import pytest

from gobierno.reentrenamiento_controlado import (
    Bloqueo, comprobar_reporte, validar_solicitud, preparar, decidir,
)

EID = 'ABC123DEF456GH'
RUN4 = 'run_challenger_version_4'


def datos():
    return {
        'fecha_simulada': '2027-02-08', 'lote_evaluacion': 6,
        'lotes_liberados_train': [1, 2, 3, 4, 5],
        'n_train_original': 5634, 'n_train_lotes_liberados': 881,
        'n_train_total': 6515, 'n_eval_reservado': 176,
        'n_etiquetas_futuras_usadas': 0, 'promocion_automatica': False,
        'disparador': {'activado': True, 'lotes':[5,6],
                       'ap': {'5':0.6254,'6':0.59246}, 'umbral_ap':0.63115},
        'puerta_promocion':{'cumple_puerta_tecnica':False, 'ap_minima_exigida':0.03127,
                            'requiere_revisor_humano':True, 'aprobacion_automatica':False},
        'comparacion_lote6': {'champion_ap':0.59246,'challenger_ap':0.594342,'delta_ap':0.001882}
    }


def registro():
    return {'version_champion':'1','version_challenger':'4','run_id':RUN4,'gate':False}


class FakeClient:
    def __init__(self):
        self.alias = {'champion':SimpleNamespace(version='1',run_id='073176c1c6a14e12888e77500861ce73'),
                      'challenger':SimpleNamespace(version='4',run_id=RUN4)}
        self.tags=[]
    def get_model_version_by_alias(self, name, alias):
        return self.alias[alias]
    def get_run(self, run_id):
        return SimpleNamespace(data=SimpleNamespace(tags={'fase':'reentrenamiento','sin_target_futuro':'true'}))
    def set_model_version_tag(self, name, version, key, value):
        self.tags.append((version,key,value))
    def set_registered_model_alias(self, name, alias, version):
        self.alias[alias]=SimpleNamespace(version=version, run_id=RUN4)


def armar(root:Path):
    p=root/'docs/gobierno'
    p.mkdir(parents=True)
    (p/'reentrenamiento_etiquetas_lote06.json').write_text(json.dumps(datos()),encoding='utf-8')
    (p/'reentrenamiento_etiquetas_registro.json').write_text(json.dumps(registro()),encoding='utf-8')


def solicitud():
    return {'ejecucion_id':EID, 'modo':'revisar_v4', 'fecha_simulada':'2027-02-08','lote_evaluacion':6}


def decision(aprobar=False):
    return {'ejecucion_id':EID, 'aprobar':aprobar, 'revisor':'Revisor PSet4',
            'motivo':'No supera AP; se conserva champion v1', 'permitir_promocion_real':False}


def test_reporte_valido_y_gate_cerrado():
    out=comprobar_reporte(datos(), registro())
    assert not out['puerta_tecnica'] and out['no_usa_target_futuro']


def test_prohibir_etiquetas_futuras():
    a=datos(); a['n_etiquetas_futuras_usadas']=1
    with pytest.raises(Bloqueo): comprobar_reporte(a,registro())


def test_no_disparo_solo_por_deriva():
    a=datos(); a['disparador']['activado']=False
    with pytest.raises(Bloqueo): comprobar_reporte(a,registro())


def test_no_aceptar_fecha_o_lote_futuro():
    a=solicitud(); a['fecha_simulada']='2027-02-01'
    with pytest.raises(Bloqueo): validar_solicitud('preparar',a)


def test_rechazar_ids_inseguros():
    a=solicitud(); a['ejecucion_id']='../../archivo'
    with pytest.raises(ValueError): validar_solicitud('preparar',a)


def test_preparacion_reutiliza_v4_sin_registrar_nueva(tmp_path):
    armar(tmp_path); cli=FakeClient()
    x=preparar(solicitud(),root=tmp_path,client=cli)
    assert x['version_challenger']=='4' and x['estado']=='READY'
    assert cli.alias['champion'].version=='1'
    assert preparar(solicitud(),root=tmp_path,client=cli)==x


def test_rechazo_humano_almacenado_sin_cambiar_champion(tmp_path):
    armar(tmp_path); cli=FakeClient()
    preparar(solicitud(),root=tmp_path,client=cli)
    a=decidir(decision(),root=tmp_path,client=cli)
    assert a['decision']=='RECHAZADO' and not a['champion_modificado']
    assert cli.alias['champion'].version=='1'
    assert any(t[1]=='decision_humana' and t[2]=='RECHAZADO' for t in cli.tags)


def test_aprobacion_bloqueada_gate_false(tmp_path):
    armar(tmp_path); cli=FakeClient()
    preparar(solicitud(),root=tmp_path,client=cli)
    with pytest.raises(Bloqueo,match='puerta técnica'):
        decidir(decision(True),root=tmp_path,client=cli)
    assert cli.alias['champion'].version=='1'


def test_no_revisar_version_cambiada_durante_pause(tmp_path):
    armar(tmp_path); cli=FakeClient()
    preparar(solicitud(),root=tmp_path,client=cli)
    cli.alias['challenger'].version='5'
    with pytest.raises(Bloqueo): decidir(decision(),root=tmp_path,client=cli)
    assert cli.alias['champion'].version=='1'


def test_rechazo_idempotente_y_conflicto_bloqueado(tmp_path):
    armar(tmp_path); cli=FakeClient()
    preparar(solicitud(),root=tmp_path,client=cli)
    a=decidir(decision(),root=tmp_path,client=cli)
    assert decidir(decision(),root=tmp_path,client=cli)['decision']==a['decision']
    b=decision(); b['motivo']='Nuevo motivo diferente'
    with pytest.raises(Bloqueo): decidir(b,root=tmp_path,client=cli)
