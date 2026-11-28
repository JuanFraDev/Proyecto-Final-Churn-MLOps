import pytest
from types import SimpleNamespace
from src.gobierno_registry_p4 import validar_versiones, validar_evidencias, condiciones_para_rechazar


def _version(v, run):
    return SimpleNamespace(version=v,run_id=run)


def _reg():
    return {"version_challenger":"3","run_id":"9725b5dda9434b13b6470dd033b2fd24",
            "version_champion_protegida":"1","aprobacion":"PENDIENTE"}


def _comparacion():
    return {"sin_uso_de_test":True,"promocion_automatica":False,"n_train":5634,
            "n_holdout_excluido":1409,
            "modelos":{"Candidato_Logistica":{"media":.653788,"desviacion":.011318,"folds":[.65]*5},
                       "Candidato_HistGradientBoosting":{"media":.669069,"desviacion":.017210,"folds":[.67]*5}},
            "puerta_comparativa":{"delta_ap":.015281,"supera_variabilidad":False,"aprobacion_automatica":False}}


def test_versiones_correctas():
    validar_versiones(_version("1","073176c1c6a14e12888e77500861ce73"),
                      _version("3","9725b5dda9434b13b6470dd033b2fd24"))


def test_se_detiene_si_champion_cambia():
    with pytest.raises(RuntimeError, match="Champion"):
        validar_versiones(_version("2","otra"),_version("3","9725b5dda9434b13b6470dd033b2fd24"))


def test_se_detiene_si_challenger_cambia():
    with pytest.raises(RuntimeError, match="Challenger"):
        validar_versiones(_version("1","073176c1c6a14e12888e77500861ce73"),_version("4","otra"))


def test_rechazo_de_puerta_cv_insuficiente():
    p=validar_evidencias(_comparacion(),_reg())
    assert p["supera_variabilidad"] is False
    assert condiciones_para_rechazar(p)


def test_no_se_acepta_referencia_con_holdout():
    x=_comparacion(); x["sin_uso_de_test"]=False
    with pytest.raises(ValueError,match="holdout"):
        validar_evidencias(x,_reg())


def test_no_se_acepta_version_que_no_es_v3():
    r=_reg();r["version_challenger"]="4"
    with pytest.raises(ValueError,match="challenger v3"):
        validar_evidencias(_comparacion(),r)


def test_no_se_acepta_delta_inconsistente():
    x=_comparacion();x["puerta_comparativa"]["delta_ap"]=-.5
    with pytest.raises(ValueError,match="Delta AP"):
        validar_evidencias(x,_reg())


def test_no_se_aprueba_automaticamente():
    x=_comparacion();x["puerta_comparativa"]["aprobacion_automatica"]=True
    with pytest.raises(ValueError,match="aprobacion humana"):
        validar_evidencias(x,_reg())
