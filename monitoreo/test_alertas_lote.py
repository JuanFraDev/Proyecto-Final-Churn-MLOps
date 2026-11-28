import numpy as np
import pytest
from monitoreo.alertas_lote import psi_counts, evaluar_contrato, evaluar_numerico


def test_psi_igual_cero():
    assert psi_counts(np.array([50,25,25]),np.array([50,25,25]))==0


def test_contrato_alterado_activa_alerta():
    ref=['Month-to-month']*560+['One year']*160+['Two year']*160
    obs=['Month-to-month']*173+['One year']*2+['Two year']*1
    out=evaluar_contrato(ref,obs)
    assert out['alerta'] and out['psi']>.20 and out['p']<.01


def test_contrato_similar_no_activa():
    ref=['Month-to-month']*560+['One year']*160+['Two year']*160
    obs=['Month-to-month']*112+['One year']*32+['Two year']*32
    assert not evaluar_contrato(ref,obs)['alerta']


def test_numerico_misma_distribucion_no_alerta():
    ref=np.linspace(0,72,800).tolist()
    obs=np.linspace(0,72,180).tolist()
    assert not evaluar_numerico(ref,obs)['alerta']


def test_rechazar_categoria_desconocida():
    with pytest.raises(ValueError):
        evaluar_contrato(['Unknown'],['Month-to-month'])
