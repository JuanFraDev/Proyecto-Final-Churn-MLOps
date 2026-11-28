"""Pruebas puras de contrato de inferencia batch; no requieren Snowflake/API."""
import json
import unittest
from simulacion.puntuar_lotes import BatchError, extraer_datos, _verificar_respuesta


def datos_ok():
    return {f'FEATURE_{i}': i for i in range(21)}


class TestContratoBatch(unittest.TestCase):
    def test_21_features_sin_etiquetas(self):
        self.assertEqual(len(extraer_datos(json.dumps(datos_ok()))), 21)

    def test_rechaza_churn_flag(self):
        d = datos_ok(); d['CHURN_FLAG'] = d.pop('FEATURE_3')
        with self.assertRaises(BatchError):
            extraer_datos(d)

    def test_rechaza_campo_extra(self):
        d = datos_ok(); d['ETIQUETA'] = 1
        with self.assertRaises(BatchError):
            extraer_datos(d)

    def test_rechaza_respaldo(self):
        r = respuesta_ok(); r['respaldo'] = True
        with self.assertRaises(BatchError):
            _verificar_respuesta(r, cliente='C1', version='1', run_id='run1')

    def test_rechaza_version_distinta(self):
        r = respuesta_ok(); r['version_modelo'] = '2'
        with self.assertRaises(BatchError):
            _verificar_respuesta(r, cliente='C1', version='1', run_id='run1')

    def test_respuesta_champion_correcta(self):
        _verificar_respuesta(respuesta_ok(), cliente='C1', version='1', run_id='run1')


def respuesta_ok():
    return {'customer_id':'C1', 'persistido':True,'respaldo':False,
            'alias':'champion','version_modelo':'1', 'run_id':'run1',
            'probabilidad':0.72, 'umbral':0.2,'prediccion':1,
            'id_prediccion':'pred1','timestamp_utc':'2026-11-28T05:00:00+00:00'}

if __name__ == '__main__':
    unittest.main()
