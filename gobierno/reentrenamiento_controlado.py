"""Compuerta auditable del PSet4: protege el champion y controla decisiones humanas.

Se apoya en los archivos que genera scripts/13_reentrenamiento_etiquetas.py,
reutiliza el model registry existente y NUNCA realiza promoción automática.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile

ROOT = Path('/workspace')
REGISTRO = 'PSet3_Churn_Telco-modelo'
CHAMPION_VERSION = '1'
CHAMPION_RUN_ID = '073176c1c6a14e12888e77500861ce73'
FECHA_PERMITIDA = '2027-02-08'
LOTE_PERMITIDO = 6
EXP_REGISTRO = ROOT / 'docs/gobierno/reentrenamiento_etiquetas_registro.json'
EXP_REPORTE = ROOT / 'docs/gobierno/reentrenamiento_etiquetas_lote06.json'
EJECUCIONES = ROOT / 'docs/gobierno/ejecuciones_reentrenamiento_kestra'


class Bloqueo(RuntimeError):
    """Precondición técnica o de autorización incumplida."""


def validar_solicitud(accion: str, datos: dict):
    if not isinstance(datos, dict):
        raise ValueError('El cuerpo debe ser objeto JSON')
    if accion == 'preparar':
        permitidas = {'ejecucion_id', 'modo', 'fecha_simulada', 'lote_evaluacion'}
        if set(datos) != permitidas or datos['modo'] not in ('revisar_v4', 'entrenar_nuevo'):
            raise ValueError('Solo revisar_v4 o entrenar_nuevo y campos definidos')
        if datos['fecha_simulada'] != FECHA_PERMITIDA or type(datos['lote_evaluacion']) is not int or datos['lote_evaluacion'] != LOTE_PERMITIDO:
            raise Bloqueo('Este ensayo solo admite fecha simulada 2027-02-08 y lote6')
    elif accion == 'decidir':
        permitidas = {'ejecucion_id', 'aprobar', 'revisor', 'motivo', 'permitir_promocion_real'}
        if set(datos) != permitidas or type(datos['aprobar']) is not bool or type(datos['permitir_promocion_real']) is not bool:
            raise ValueError('Campos de decisión incorrectos')
        for campo, maxlen in [('revisor', 120), ('motivo', 500)]:
            if not isinstance(datos[campo], str) or not 3 <= len(datos[campo].strip()) <= maxlen:
                raise ValueError(campo + ' requiere texto válido')
    else:
        raise ValueError('Acción no permitida')
    eid = datos.get('ejecucion_id')
    if not isinstance(eid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{10,100}', eid):
        raise ValueError('ejecucion_id inválido')
    return eid


def comprobar_reporte(reporte: dict, registro: dict, *, fecha=FECHA_PERMITIDA) -> dict:
    """Comprueba ventana, disparador y puerta. No lee datos individuales."""
    if (reporte.get('fecha_simulada') != fecha or
        reporte.get('lote_evaluacion') != 6 or
        reporte.get('lotes_liberados_train') != [1, 2, 3, 4, 5] or
        reporte.get('n_train_original') != 5634 or
        reporte.get('n_train_lotes_liberados') != 881 or
        reporte.get('n_train_total') != 6515 or
        reporte.get('n_eval_reservado') != 176 or
        reporte.get('n_etiquetas_futuras_usadas') != 0 or
        reporte.get('promocion_automatica') is not False):
        raise Bloqueo('El reporte no demuestra la ventana sin fuga de etiquetas')
    d = reporte.get('disparador', {})
    if (d.get('activado') is not True or d.get('lotes') != [5, 6] or
        not all(float(d['ap'][str(x)] if str(x) in d['ap'] else d['ap'][x]) < float(d['umbral_ap']) for x in [5, 6])):
        raise Bloqueo('No hay disparador confirmado de dos lotes etiquetados')
    puerta = reporte.get('puerta_promocion', {})
    if not all(k in puerta for k in ('cumple_puerta_tecnica', 'ap_minima_exigida', 'requiere_revisor_humano')):
        raise Bloqueo('Faltan métricas de la puerta técnica')
    if puerta['requiere_revisor_humano'] is not True or puerta.get('aprobacion_automatica') is not False:
        raise Bloqueo('No se permite aprobación automática')
    if str(registro.get('version_champion')) != '1' or str(registro.get('version_challenger', '')).strip() == '':
        raise Bloqueo('Registro MLflow incompleto')
    if registro.get('gate') is not bool(puerta['cumple_puerta_tecnica']):
        raise Bloqueo('El gate no coincide entre reporte y registro')
    return {'version_challenger': str(registro['version_challenger']),
            'run_id': str(registro['run_id']),
            'puerta_tecnica': bool(puerta['cumple_puerta_tecnica']),
            'delta_ap': float(reporte['comparacion_lote6']['delta_ap']),
            'ap_champion': float(reporte['comparacion_lote6']['champion_ap']),
            'ap_challenger': float(reporte['comparacion_lote6']['challenger_ap']),
            'motivo_disparador': 'AP baja en lotes etiquetados consecutivos 5 y 6',
            'no_usa_target_futuro': True}


def leer_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def guardar_json_atomico(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.temp_', suffix='.json', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def cargar_cliente():
    from mlflow import MlflowClient
    return MlflowClient(tracking_uri=os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000'))


def garantizar_champion(client):
    v = client.get_model_version_by_alias(REGISTRO, 'champion')
    if str(v.version) != str(CHAMPION_VERSION) or v.run_id != CHAMPION_RUN_ID:
        raise Bloqueo('Champion original cambió: intervención humana requerida')
    return v


def verificar_candidato(client, registro: dict):
    ch = client.get_model_version_by_alias(REGISTRO, 'challenger')
    if str(ch.version) != str(registro['version_challenger']) or ch.run_id != registro['run_id']:
        raise Bloqueo('Challenger cambió desde el registro; no tomar decisión')
    run = client.get_run(ch.run_id)
    if run.data.tags.get('fase') != 'reentrenamiento':
        raise Bloqueo('La corrida no tiene fase=reentrenamiento')
    if run.data.tags.get('sin_target_futuro') != 'true':
        raise Bloqueo('Falta evidencia de exclusión de targets futuros')
    return ch


def preparar(datos: dict, *, root: Path=ROOT, client=None) -> dict:
    eid = validar_solicitud('preparar', datos)
    ruta = root / 'docs/gobierno/ejecuciones_reentrenamiento_kestra' / (eid + '.json')
    if ruta.exists():
        anterior = leer_json(ruta)
        if anterior.get('estado') == 'READY':
            return {k: anterior[k] for k in ('estado', 'ejecucion_id', 'modo', 'version_challenger',
                'puerta_tecnica', 'ap_champion', 'ap_challenger', 'no_usa_target_futuro')}
        raise Bloqueo('Ejecución ya iniciada o fallida: no se repetirá el registro automáticamente')
    guardar_json_atomico(ruta, {'estado':'INICIADO', 'ejecucion_id':eid, 'modo':datos['modo']})
    try:
        client = client or cargar_cliente()
        garantizar_champion(client)
        if datos['modo'] == 'entrenar_nuevo':
            # Registrar otra versión SOLO si se pide de forma explícita en el input.
            proc = subprocess.run(['python', str(root/'scripts/13_reentrenamiento_etiquetas.py'),
                '--fecha-simulada', FECHA_PERMITIDA, '--lote-evaluacion', '6', '--registrar'],
                cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, errors='replace', timeout=1200)
            print('[entrenamiento] returncode=', proc.returncode, ' salida=', (proc.stdout or '')[-700:], flush=True)
            if proc.returncode:
                raise Bloqueo('El script13 no pudo reentrenar/registrar (ver logs del worker)')
        reporte = leer_json(root/'docs/gobierno/reentrenamiento_etiquetas_lote06.json')
        registro = leer_json(root/'docs/gobierno/reentrenamiento_etiquetas_registro.json')
        if datos['modo'] == 'revisar_v4' and str(registro.get('version_challenger')) != '4':
            raise Bloqueo('El modo revisar_v4 requiere registro de Challenger v4')
        info = comprobar_reporte(reporte, registro)
        verificar_candidato(client, registro)
        garantizar_champion(client)
        estado = {'estado':'READY', 'ejecucion_id':eid, 'modo':datos['modo'],
            'fecha_simulada': FECHA_PERMITIDA, 'lote_evaluacion': 6,
            **info, 'decision': None, 'creado_utc':datetime.now(timezone.utc).isoformat()}
        guardar_json_atomico(ruta, estado)
        return {k:estado[k] for k in ('estado','ejecucion_id','modo','version_challenger',
                'puerta_tecnica','ap_champion','ap_challenger','no_usa_target_futuro')}
    except Exception as exc:
        guardar_json_atomico(ruta, {'estado':'FAILED', 'ejecucion_id':eid,
            'tipo_error':type(exc).__name__, 'detalle':str(exc)[:300]})
        raise


def decidir(datos:dict, *, root: Path=ROOT, client=None) -> dict:
    eid = validar_solicitud('decidir', datos)
    ruta = root/'docs/gobierno/ejecuciones_reentrenamiento_kestra'/(eid+'.json')
    if not ruta.exists():
        raise Bloqueo('No hay preparación previa para esta ejecución')
    estado = leer_json(ruta)
    if estado.get('estado') == 'DECIDIDO':
        misma = (estado['decision']['aprobado'] is datos['aprobar'] and
                 estado['decision']['revisor'] == datos['revisor'].strip() and
                 estado['decision']['motivo'] == datos['motivo'].strip())
        if misma:
            return {'estado':'DECIDIDO', 'decision':estado['decision']['resultado'],
                    'version_challenger':estado['version_challenger']}
        raise Bloqueo('Ya existe una decisión distinta para esta ejecución')
    if estado.get('estado') != 'READY':
        raise Bloqueo('La ejecución no está lista para decidir')
    client = client or cargar_cliente()
    # Estado no puede quedar desactualizado durante los minutos en Pause.
    actual = leer_json(root/'docs/gobierno/reentrenamiento_etiquetas_registro.json')
    if str(actual.get('version_challenger')) != estado['version_challenger']:
        raise Bloqueo('El candidato del registro ha cambiado desde la pausa')
    reporte = leer_json(root/'docs/gobierno/reentrenamiento_etiquetas_lote06.json')
    info = comprobar_reporte(reporte, actual)
    if info['puerta_tecnica'] != estado['puerta_tecnica']:
        raise Bloqueo('La puerta técnica cambió desde la pausa')
    verificar_candidato(client, actual)
    garantizar_champion(client)
    if datos['aprobar']:
        if not estado['puerta_tecnica']:
            raise Bloqueo('Promoción BLOQUEADA: el Challenger no supera puerta técnica')
        if not datos['permitir_promocion_real']:
            raise Bloqueo('Se requiere permitir_promocion_real para cambiar champion')
        # Ruta disponible solo con puerta satisfactoria y autorización explícita.
        client.set_registered_model_alias(REGISTRO, 'champion', estado['version_challenger'])
        ver = client.get_model_version_by_alias(REGISTRO, 'champion')
        if str(ver.version) != estado['version_challenger']:
            raise Bloqueo('No fue posible confirmar promoción; revertir manualmente')
        resultado = 'PROMOVIDO'
    else:
        resultado = 'RECHAZADO'
    client.set_model_version_tag(REGISTRO, estado['version_challenger'], 'decision_humana', resultado)
    client.set_model_version_tag(REGISTRO, estado['version_challenger'], 'revision_kestra', eid)
    client.set_model_version_tag(REGISTRO, estado['version_challenger'], 'motivo_decision', datos['motivo'].strip())
    client.set_model_version_tag(REGISTRO, estado['version_challenger'], 'revisor_declarado', datos['revisor'].strip())
    if not datos['aprobar']:
        garantizar_champion(client)
    estado['estado'] = 'DECIDIDO'
    estado['decision'] = {'aprobado': datos['aprobar'], 'revisor':datos['revisor'].strip(),
        'motivo':datos['motivo'].strip(), 'resultado':resultado,
        'fecha_utc':datetime.now(timezone.utc).isoformat()}
    guardar_json_atomico(ruta, estado)
    return {'estado':'DECIDIDO','decision':resultado,'version_challenger':estado['version_challenger'],
            'champion_modificado':bool(datos['aprobar'])}
