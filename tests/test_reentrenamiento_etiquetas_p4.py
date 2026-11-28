from datetime import date
import numpy as np
import pandas as pd
import pytest
from src.reentrenamiento_p4 import (ventana_etiquetada, verificar_particiones,
    umbral_disparador, comprobar_disparador, bootstrap_delta_ap, puerta_promocion)

def manifiesto():
    return pd.DataFrame({'lote_id':range(1,9),
        'periodo':pd.date_range('2026-12-07',periods=8,freq='7D').strftime('%Y-%m-%d'),
        'fecha_disponible':pd.date_range('2027-01-04',periods=8,freq='7D').strftime('%Y-%m-%d'),
        'esperados':[177]+[176]*7})

def test_ventana_6_reserva_eval():
    assert ventana_etiquetada(manifiesto(),date(2027,2,8),lote_eval=6)==([1,2,3,4,5],6)

def test_prohibe_lote_no_liberado():
    with pytest.raises(ValueError): ventana_etiquetada(manifiesto(),date(2027,2,1),lote_eval=6)

def test_prohibe_eval_antiguo():
    with pytest.raises(ValueError): ventana_etiquetada(manifiesto(),date(2027,2,22),lote_eval=6)

def test_particiones_no_solapadas():
    lab=pd.DataFrame({'lote_id':[1,2,6], 'customer_id':['B','C','D']})
    assert verificar_particiones(['A'],lab,[1,2],6)=={'n_train_original':1,'n_historico':2,'n_evaluacion':1}

def test_particiones_detecta_fuga():
    lab=pd.DataFrame({'lote_id':[1,6], 'customer_id':['A','B']})
    with pytest.raises(ValueError): verificar_particiones(['A'],lab,[1],6)

def test_umbral_dos_lotes():
    t=umbral_disparador(.653788,.011318)
    assert .631<t<.632
    d=comprobar_disparador({5:.6254,6:.5925},6,t)
    assert d['activado'] and d['lotes']==[5,6]

def test_disparador_no_activa_por_un_solo_lote():
    d=comprobar_disparador({5:.70,6:.5925},6,.6312)
    assert not d['activado']

def test_no_aprueba_con_intervalo_negativo():
    d=puerta_promocion(.05,.011,.015,100.,95.,[-.01,.08])
    assert not d['cumple_puerta_tecnica'] and not d['aprobacion_automatica']

def test_bootstrap_estimacion_finita():
    y=[0,0,0,0,1,1]
    a=[.01,.1,.2,.3,.6,.7]
    b=[.01,.02,.1,.2,.9,.95]
    ci=bootstrap_delta_ap(y,a,b,repeticiones=70)
    assert len(ci)==2 and np.isfinite(ci).all() and ci[1]>=ci[0]
