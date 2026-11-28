import numpy as np
import pandas as pd
import pytest

from src.gobierno_p4 import crear_folds, evaluar_puerta, particion_original


def datos_simulados(n=100):
    return pd.DataFrame({
        "CUSTOMER_ID": [f"cliente-{i:03}" for i in range(n)],
        "CHURN_FLAG": np.array([0, 1] * (n // 2)),
        "CONTRACT": ["One year"] * n,
    }).sample(frac=1, random_state=11).reset_index(drop=True)


def test_mismo_split_que_notebook_con_semilla_fija():
    df = datos_simulados()
    a, train_a, test_a = particion_original(df)
    b, train_b, test_b = particion_original(df)
    assert a.equals(b)
    assert np.array_equal(train_a, train_b)
    assert np.array_equal(test_a, test_b)
    assert len(train_a) == 80 and len(test_a) == 20
    assert set(train_a).isdisjoint(test_b)


def test_split_estratificado():
    o, tr, ts = particion_original(datos_simulados())
    assert o.iloc[tr]["CHURN_FLAG"].mean() == 0.5
    assert o.iloc[ts]["CHURN_FLAG"].mean() == 0.5


def test_identificador_duplicado_se_rechaza():
    df = datos_simulados()
    df.loc[1, "CUSTOMER_ID"] = df.loc[0, "CUSTOMER_ID"]
    with pytest.raises(ValueError, match="duplicado"):
        particion_original(df)


def test_folds_no_superponen_validacion():
    y = datos_simulados().CHURN_FLAG.iloc[:80]
    folds = crear_folds(y)
    assert len(folds) == 5
    assert sorted(i for _, val in folds for i in val) == list(range(80))
    assert all(set(tr).isdisjoint(val) for tr, val in folds)


def test_nunca_hay_aprobacion_automatica():
    decision = evaluar_puerta({"media": .65, "desviacion": .02},
                               {"media": .68, "desviacion": .01})
    assert decision["supera_variabilidad"]
    assert decision["aprobacion_automatica"] is False
    assert decision["requiere_revision_humana"] is True


def test_sin_superar_variabilidad_no_hay_puerta():
    decision = evaluar_puerta({"media": .65, "desviacion": .02},
                               {"media": .66, "desviacion": .01})
    assert decision["supera_variabilidad"] is False
