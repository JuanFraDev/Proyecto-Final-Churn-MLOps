from datetime import date
import pandas as pd
import pytest
from simulacion.evaluar_etiquetas_retrasadas import lotes_disponibles, metricas_lote, evaluar, HASH_PSET3, RUN_ID_PSET3


def test_horizonte_28_dias():
    m=pd.DataFrame({'lote_id':list(range(1,9)), 'periodo':pd.date_range('2026-12-07',periods=8,freq='7D'),
       'fecha_disponible':pd.date_range('2027-01-04',periods=8,freq='7D')})
    assert lotes_disponibles(m,date(2026,12,31)) == []
    assert lotes_disponibles(m,date(2027,1,4)) == [1]
    assert lotes_disponibles(m,date(2027,2,22)) == list(range(1,9))


def test_metricas_y_costos_hipoteticos():
    x=pd.DataFrame({'CHURN_FLAG':[0,1,0,1], 'probabilidad':[.1,.8,.7,.4], 'prediccion':[0,1,1,1]})
    r=metricas_lote(1,x)
    assert (r['tp'],r['fp'],r['fn'],r['tn'])==(2,1,0,1)
    assert r['contactos']==3
    assert r['ap']>0


def test_invalidar_horizonte():
    m=pd.DataFrame({'lote_id':list(range(1,9)), 'periodo':pd.date_range('2026-12-07',periods=8,freq='7D'),
       'fecha_disponible':pd.date_range('2027-01-03',periods=8,freq='7D')})
    with pytest.raises(ValueError,match='Horizon'):
        lotes_disponibles(m,date(2027,2,22))


def test_validacion_requiere_1409_predicciones():
    m=pd.DataFrame({'lote_id':list(range(1,9)), 'periodo':pd.date_range('2026-12-07',periods=8,freq='7D'),
       'fecha_disponible':pd.date_range('2027-01-04',periods=8,freq='7D'), 'esperados':[177]+[176]*7,
       'snapshot':[HASH_PSET3]*8})
    e=pd.DataFrame({'lote_id':[1], 'customer_id':['uno'], 'CHURN_FLAG':[1],
       'fecha_etiqueta_disponible_simulada':['2027-01-04']})
    with pytest.raises(ValueError,match='1409'):
        evaluar(m,pd.DataFrame(),e,date(2027,1,4))
