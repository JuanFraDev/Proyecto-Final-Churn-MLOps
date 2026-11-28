"""Inferencia batch sobre staging SIN CHURN_FLAG.

- Consulta únicamente OPERACION.ENTRADAS_LOTE_SIMULADO y LOTES_SIMULADOS.
- Cada inferencia se envía al POST /predecir de FastAPI (Champion MLflow).
- La API persiste su predicción en OPERACION.PREDICCIONES.
- Este proceso vincula la respuesta con su lote en PREDICCIONES_LOTE_SIMULADO.
- Se salta clientes ya vinculados; si falla, se detiene y puede reanudarse.

No carga etiquetas ni accede al dataset original con la variable objetivo.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

EXPECTED_SNAPSHOT = 'd394e39192c935f813db937647ea608341131d5b3021696fbbb186daff7043d3'
DB = 'PSET2_CHURN.OPERACION'
TABLE_INPUT = f'{DB}.ENTRADAS_LOTE_SIMULADO'
TABLE_MANIFEST = f'{DB}.LOTES_SIMULADOS'
TABLE_OUT = f'{DB}.PREDICCIONES_LOTE_SIMULADO'
API_URL = os.getenv('BATCH_API_URL', 'http://api:8000').rstrip('/')
VERSION_ESPERADA = os.getenv('BATCH_EXPECTED_CHAMPION_VERSION', '1').strip()


class BatchError(RuntimeError):
    pass


def extraer_datos(obj: Any) -> dict:
    """Valida que Snowflake VARIANT solo incluya predictores, nunca targets."""
    datos = json.loads(obj) if isinstance(obj, str) else obj
    if not isinstance(datos, dict) or len(datos) != 21:
        raise BatchError('Las entradas deben contener 21 features')
    prohibidos = {'CHURN_FLAG', 'CHURN', 'TARGET', 'LABEL', 'Y_TRUE', 'INGESTED_AT', 'CUSTOMER_ID'}
    if any(str(k).upper() in prohibidos for k in datos):
        raise BatchError('Se encontró una etiqueta o identificador en los predictores')
    if any(not isinstance(k, str) for k in datos):
        raise BatchError('Nombre de feature no válido')
    return datos


def conectar():
    from cryptography.hazmat.primitives import serialization
    import snowflake.connector

    def req(nombre):
        valor = os.getenv(nombre, '').strip()
        if not valor:
            raise BatchError(f'Falta configuración: {nombre}')
        return valor

    pem = base64.b64decode(req('SECRET_SNOWFLAKE_PRIVATE_KEY'), validate=True)
    password = base64.b64decode(req('SECRET_SNOWFLAKE_PRIVATE_KEY_PASSWORD'), validate=True)
    llave = serialization.load_pem_private_key(pem, password=password)
    der = llave.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
    return snowflake.connector.connect(
        account=req('SNOWFLAKE_ACCOUNT'),
        user=os.getenv('SNOWFLAKE_API_USER', 'PSET2_KESTRA_SVC'),
        private_key=der, role='PSET4_BATCH_ROLE',
        warehouse='PSET2_WH', database='PSET2_CHURN', schema='OPERACION',
        session_parameters={'QUERY_TAG': 'PSET4_SIMULACION_INFERENCIA_BATCH'})


def _http_json(path: str, payload: dict | None = None, *, timeout: int = 90) -> dict:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    req = urllib.request.Request(
        f'{API_URL}{path}', data=data,
        headers={'Content-Type': 'application/json'} if data is not None else {},
        method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.load(response)
        if not isinstance(result, dict):
            raise BatchError('Respuesta JSON no es un objeto')
        return result
    except urllib.error.HTTPError as exc:
        raise BatchError(f'API {path} devolvió HTTP {exc.code}') from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise BatchError(f'No se pudo contactar la API ({type(exc).__name__})') from exc


def _obtener_modelo():
    r = _http_json('/modelo', timeout=30)
    if not r.get('modelo_cargado') or r.get('modo') != 'champion' or r.get('alias') != 'champion':
        raise BatchError('API sin modelo Champion. No puntuar en modo respaldo')
    if str(r.get('version')) != VERSION_ESPERADA or not r.get('run_id'):
        raise BatchError(f'Versión Champion distinta a la esperada ({VERSION_ESPERADA})')
    return str(r['version']), str(r['run_id'])


def _verificar_respuesta(r: dict, *, cliente: str, version: str, run_id: str):
    if (r.get('customer_id') != cliente or r.get('persistido') is not True or
        r.get('respaldo') is not False or r.get('alias') != 'champion' or
        str(r.get('version_modelo')) != version or r.get('run_id') != run_id):
        raise BatchError('Respuesta no válida: registro, modelo o versión inconsistentes')
    prob = r.get('probabilidad')
    if not isinstance(prob, (float, int)) or isinstance(prob, bool) or not (0 <= prob <= 1):
        raise BatchError('Probabilidad inválida')
    if not r.get('id_prediccion') or not r.get('timestamp_utc'):
        raise BatchError('Respuesta sin identificador o timestamp')
    if r.get('prediccion') != int(prob >= .20) or r.get('umbral') != .20:
        raise BatchError('Umbral o decisión inconsistentes con PSet3')


def _resumen_manifest(cur, lote_id: int):
    cur.execute(f'''SELECT REGISTROS_ESPERADOS, ARCHIVO_SHA256, SNAPSHOT_SHA256,
                    PERIODO_SIMULADO FROM {TABLE_MANIFEST} WHERE LOTE_ID=%s''', (lote_id,))
    fila = cur.fetchone()
    if not fila:
        raise BatchError(f'Lote {lote_id} inexistente en Snowflake')
    esperados, archivo_sha, snapshot_sha, periodo = fila
    if snapshot_sha != EXPECTED_SNAPSHOT:
        raise BatchError('Snapshot incorrecto; se detiene la inferencia')
    if int(esperados) != (177 if lote_id == 1 else 176):
        raise BatchError('Conteo esperado distinto del manifiesto')
    return int(esperados), archivo_sha, snapshot_sha, str(periodo)


def _entradas(cur, lote_id: int, esperados: int, archivo_sha: str):
    cur.execute(f'''SELECT CUSTOMER_ID, DATOS, ARCHIVO_SHA256
                    FROM {TABLE_INPUT} WHERE LOTE_ID=%s ORDER BY CUSTOMER_ID''', (lote_id,))
    filas = cur.fetchall()
    if len(filas) != esperados or len({x[0] for x in filas}) != esperados:
        raise BatchError('Staging incompleto o con clientes duplicados')
    if any(x[2] != archivo_sha for x in filas):
        raise BatchError('Hash de archivo de un registro no coincide con el manifiesto')
    return [(str(cid), extraer_datos(data)) for cid, data, _ in filas]


def _existentes(cur, lote_id: int, clientes: set[str], version: str, run_id: str):
    cur.execute(f'''SELECT CUSTOMER_ID, ID_PREDICCION, VERSION_MODELO, RUN_ID, RESPALDO,
                    SNAPSHOT_SHA256 FROM {TABLE_OUT} WHERE LOTE_ID=%s''', (lote_id,))
    rows = cur.fetchall()
    vistos = set()
    ids_pred = set()
    for cid, pid, v, rid, respaldo, snap in rows:
        if cid in vistos or pid in ids_pred or cid not in clientes:
            raise BatchError('El historial del lote tiene duplicados o clientes inesperados')
        if str(v) != version or rid != run_id or respaldo is not False or snap != EXPECTED_SNAPSHOT:
            raise BatchError('El lote contiene predicciones de otro modelo o snapshot')
        vistos.add(cid)
        ids_pred.add(pid)
    return vistos


def procesar_lote(lote_id: int, *, dry_run: bool = False) -> dict:
    if not 1 <= lote_id <= 8:
        raise BatchError('LOTE_ID debe estar entre 1 y 8')
    conn = conectar()
    try:
        with conn.cursor() as cur:
            esperados, archivo_sha, snapshot_sha, periodo = _resumen_manifest(cur, lote_id)
            entradas = _entradas(cur, lote_id, esperados, archivo_sha)
            if dry_run:
                return {'lote_id': lote_id, 'registros_validados': len(entradas),
                        'dry_run': True, 'etiquetas_utilizadas': False}
            version, run_id = _obtener_modelo()
            ids = {cid for cid, _ in entradas}
            existentes = _existentes(cur, lote_id, ids, version, run_id)
            nuevos = 0
            t0 = time.monotonic()
            for cid, datos in entradas:
                if cid in existentes:
                    continue
                # Una solicitud por cliente, sin reintentos automáticos: evitar duplicados opacos.
                response = _http_json('/predecir', {'customer_id': cid, 'datos': datos})
                _verificar_respuesta(response, cliente=cid, version=version, run_id=run_id)
                cur.execute(f'''INSERT INTO {TABLE_OUT}
                    (LOTE_ID,CUSTOMER_ID,ID_PREDICCION,FECHA_UTC,PERIODO_SIMULADO,
                    PROBABILIDAD,PREDICCION,DECISION,UMBRAL,VERSION_MODELO,RUN_ID,RESPALDO,
                    LATENCIA_MS,SNAPSHOT_SHA256,ARCHIVO_SHA256)
                    SELECT %s,%s,%s,TO_TIMESTAMP_TZ(%s),TO_DATE(%s),
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,%s''',
                    (lote_id,cid,response['id_prediccion'],response['timestamp_utc'],periodo,
                     response['probabilidad'],response['prediccion'],response['decision'],
                     response['umbral'],version,run_id,False,response['latencia_ms'],
                     snapshot_sha,archivo_sha))
                conn.commit()
                nuevos += 1
            cur.execute(f'''SELECT COUNT(*), COUNT(DISTINCT CUSTOMER_ID), COUNT(DISTINCT ID_PREDICCION),
                        COALESCE(COUNT_IF(RESPALDO),0) FROM {TABLE_OUT} WHERE LOTE_ID=%s''', (lote_id,))
            total, distintos, ids_distintos, respaldos = cur.fetchone()
            if total != esperados or distintos != esperados or ids_distintos != esperados or respaldos != 0:
                raise BatchError('Conteo o integridad del registro batch incorrectos')
            result = {'lote_id': lote_id, 'total': int(total), 'nuevos': nuevos,
                      'reutilizados': len(existentes), 'champion_version': version,
                      'run_id': run_id, 'segundos': round(time.monotonic()-t0, 2),
                      'etiquetas_utilizadas': False, 'estado': 'SUCCESS'}
            print(json.dumps(result, ensure_ascii=False), flush=True)
            return result
    finally:
        conn.close()


def verificar_todos() -> dict:
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(f'''SELECT l.LOTE_ID,l.REGISTROS_ESPERADOS,
                    COUNT(p.CUSTOMER_ID) AS REGISTRADOS,
                    COUNT(DISTINCT p.CUSTOMER_ID) AS UNICOS,
                    COALESCE(COUNT_IF(p.RESPALDO),0) AS RESPALDOS
                FROM {TABLE_MANIFEST} l
                LEFT JOIN {TABLE_OUT} p ON p.LOTE_ID=l.LOTE_ID
                GROUP BY l.LOTE_ID,l.REGISTROS_ESPERADOS ORDER BY l.LOTE_ID''')
            rows = cur.fetchall()
            if len(rows) != 8 or any(int(expected) != int(total) or int(total) != int(distinct)
                                     or (respaldo or 0) != 0 for _, expected, total, distinct, respaldo in rows):
                raise BatchError('No están completos los 8 lotes o hay duplicados/respaldos')
            cur.execute(f'SELECT COUNT(*), COUNT(DISTINCT CUSTOMER_ID) FROM {TABLE_OUT}')
            total, unique = cur.fetchone()
            if total != 1409 or unique != 1409:
                raise BatchError('El consolidado no contiene 1409 clientes únicos')
            result = {'estado': 'SUCCESS', 'lotes': 8, 'clientes': 1409,
                      'sin_etiquetas': True, 'respaldo_utilizado': False}
            print(json.dumps(result, ensure_ascii=False), flush=True)
            return result
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--lote-id', type=int)
    g.add_argument('--verificar-todos', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    try:
        result = verificar_todos() if args.verificar_todos else procesar_lote(args.lote_id, dry_run=args.dry_run)
        if args.dry_run:
            print(json.dumps(result, ensure_ascii=False))
    except BatchError as exc:
        print(f'[ERROR BATCH] {exc}', file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        # No volcar las credenciales o trazas internas en logs.
        print(f'[ERROR BATCH] {type(exc).__name__}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
