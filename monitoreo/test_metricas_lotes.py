import numpy as np
from monitoreo.metricas_lotes import psi_categorico, deriva_contrato, ks_numerico


def test_psi_misma_distribucion():
    r = ['Month-to-month']*50+['One year']*30+['Two year']*20
    assert abs(psi_categorico(r,r)) < 1e-12


def test_psi_contrato_deriva_inducida():
    ref = ['Month-to-month']*550+['One year']*260+['Two year']*190
    obs = ['Month-to-month']*173+['One year']*2+['Two year']*1
    res = deriva_contrato(ref, obs)
    assert res['psi_contrato'] > .2
    assert res['chi2_p'] < .01
    assert res['alerta_contrato'] is True


def test_contrato_estable_sin_alerta():
    ref = ['Month-to-month']*500+['One year']*300+['Two year']*200
    obs = ['Month-to-month']*100+['One year']*60+['Two year']*40
    assert deriva_contrato(ref,obs)['alerta_contrato'] is False


def test_ks_distribucion_igual():
    v = list(range(80))
    assert ks_numerico(v,v)['ks_d'] == 0


def test_ks_distribucion_desplazada():
    base=list(np.linspace(0,20,250))
    desplazada=list(np.linspace(40,60,120))
    assert ks_numerico(base,desplazada)['alerta_ks'] is True
