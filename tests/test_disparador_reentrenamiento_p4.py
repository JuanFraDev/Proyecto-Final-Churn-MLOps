from datetime import date
import pytest
from gobierno.disparador_liberacion import evaluar_gatillo

CV = (0.6537875, 0.01131846)

def run(fecha='2027-02-08', liberados=(1,2,3,4,5,6), ap=None):
    if ap is None:
        ap = {5:0.625444, 6:0.592460}
    return evaluar_gatillo(date.fromisoformat(fecha), list(liberados), ap, *CV)

def test_dispara_en_lote6_con_dos_caidas():
    d=run(); assert d['activar'] and d['motivo']=='AP_BAJA_DOS_LOTES_ETIQUETADOS'

def test_no_dispara_sin_etiqueta_de_lote6():
    d=run('2027-02-07',(1,2,3,4,5),{})
    assert not d['activar'] and d['ap_lote_6'] is None

def test_no_dispara_por_sola_deriva():
    assert not run(ap={5:0.72,6:0.70})['activar']

def test_no_dispara_con_un_solo_lote_bajo():
    assert not run(ap={5:0.70,6:0.59})['activar']

def test_no_dispara_si_el_ultimo_recupera():
    assert not run(ap={5:0.60,6:0.70})['activar']

def test_fuera_de_ventana_posterior_no_puede_reentrenar():
    x=run('2027-02-22'); assert not x['activar']

def test_error_si_ap_falta_pese_a_etiquetas():
    with pytest.raises(ValueError,match='Falta AP'):
        run(ap={5:0.60})

def test_error_si_ap_invalida():
    with pytest.raises(ValueError,match='AP fuera'):
        run(ap={5:1.5,6:0.59})

def test_error_si_cv_mal_referenciada():
    with pytest.raises(ValueError,match='Métrica CV no finita'):
        evaluar_gatillo(date(2027,2,8),[5,6],{5:0.6,6:0.59}, 0.65,float('nan'))

def test_no_crea_version_ni_usa_futuras():
    x=run()
    assert x['registrar_modelo'] is False and x['sin_etiquetas_futuras'] is True
