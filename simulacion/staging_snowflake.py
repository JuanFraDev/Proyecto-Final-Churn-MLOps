"""Staging idempotente de lotes sintéticos SIN ETIQUETAS para Snowflake.

Ejecutar dentro del contenedor notebook (que ya tiene las variables de entorno).
No hace predicciones, no lee etiquetas y no accede al modelo ni a MLflow.

Uso:
 python -m simulacion.staging_snowflake --root /workspace --dry-run
 python -m simulacion.staging_snowflake --root /workspace
"""
from __future__ import annotations

import argparse
import base64
from datetime import date, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import pandas as pd

from simulacion.preparar_lotes import FEATURES, HASH_PSET3

TABLA_LOTES = 'PSET2_CHURN.OPERACION.LOTES_SIMULADOS'
TABLA_ENTRADAS = 'PSET2_CHURN.OPERACION.ENTRADAS_LOTE_SIMULADO'

# Usar SQL constante, nunca interpolar valores suministrados por usuarios.
SQL_INS_ENTRADAS = f"""
MERGE INTO {TABLA_ENTRADAS} AS dst
USING (
 SELECT %s::NUMBER(2,0) AS LOTE_ID,
        f.value:customer_id::VARCHAR AS CUSTOMER_ID,
        f.value:datos AS DATOS,
        %s::DATE AS PERIODO_SIMULADO,
        %s::VARCHAR AS ARCHIVO_SHA256
 FROM TABLE(FLATTEN(INPUT => PARSE_JSON(%s))) AS f
) AS src
ON dst.LOTE_ID = src.LOTE_ID AND dst.CUSTOMER_ID = src.CUSTOMER_ID
WHEN NOT MATCHED THEN INSERT
 (LOTE_ID,CUSTOMER_ID,DATOS,PERIODO_SIMULADO,ARCHIVO_SHA256)
 VALUES
 (src.LOTE_ID,src.CUSTOMER_ID,src.DATOS,src.PERIODO_SIMULADO,src.ARCHIVO_SHA256)
"""
SQL_INS_LOTES = f"""
MERGE INTO {TABLA_LOTES} AS dst
USING (SELECT %s::NUMBER(2,0) AS LOTE_ID,
              %s::DATE AS PERIODO_SIMULADO,
              %s::DATE AS FECHA_ETIQUETA_DISPONIBLE_SIMULADA,
              %s::NUMBER(5,0) AS REGISTROS_ESPERADOS,
              %s::BOOLEAN AS DERIVA_INDUCIDA,
              %s::VARCHAR AS VARIABLE_ALTERADA,
              %s::NUMBER(5,0) AS REGISTROS_CONTRACT_MODIFICADOS,
              %s::VARCHAR AS ARCHIVO_SHA256,
              %s::VARCHAR AS SNAPSHOT_SHA256) AS src
ON dst.LOTE_ID = src.LOTE_ID
WHEN NOT MATCHED THEN INSERT
 (LOTE_ID, PERIODO_SIMULADO, FECHA_ETIQUETA_DISPONIBLE_SIMULADA,
  REGISTROS_ESPERADOS, DERIVA_INDUCIDA, VARIABLE_ALTERADA,
  REGISTROS_CONTRACT_MODIFICADOS, ARCHIVO_SHA256, SNAPSHOT_SHA256)
 VALUES
 (src.LOTE_ID, src.PERIODO_SIMULADO, src.FECHA_ETIQUETA_DISPONIBLE_SIMULADA,
  src.REGISTROS_ESPERADOS, src.DERIVA_INDUCIDA, src.VARIABLE_ALTERADA,
  src.REGISTROS_CONTRACT_MODIFICADOS, src.ARCHIVO_SHA256, src.SNAPSHOT_SHA256)
"""


def validar_entradas(raiz: Path):
    resumen_path = raiz / 'docs/simulacion/lotes_resumen.csv'
    meta_path = raiz / 'docs/simulacion/preparacion_resumen.json'
    if not resumen_path.is_file() or not meta_path.is_file():
        raise FileNotFoundError('Ejecuta primero notebooks/06_simulacion_produccion.ipynb')
    resumen = pd.read_csv(resumen_path).sort_values('lote_id')
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    if meta.get('snapshot_sha256') != HASH_PSET3:
        raise ValueError('HASH del snapshot distinto al del PSet3: detener staging')
    if list(resumen['lote_id'].astype(int)) != list(range(1, 9)):
        raise ValueError('Se requieren exactamente lotes del 1 al 8')
    if len(resumen) != 8 or int(resumen['registros'].sum()) != 1409:
        raise ValueError('Se esperan 8 lotes que sumen 1409 clientes')
    todos = set()
    preparados = []
    for _, r in resumen.iterrows():
        n = int(r['lote_id'])
        archivo = raiz / 'artifacts/simulacion/lotes' / f'lote_{n:02}.jsonl'
        if not archivo.is_file():
            raise FileNotFoundError(f'No existe {archivo}; ejecuta el notebook 06')
        contenido = archivo.read_bytes()
        hash_archivo = sha256(contenido).hexdigest()
        filas = []
        for linea in contenido.decode('utf-8').splitlines():
            x = json.loads(linea)
            if set(x) != {'customer_id', 'datos'}:
                raise ValueError(f'La entrada del lote {n} tiene campos indebidos (posible target)')
            if set(x['datos']) != set(FEATURES):
                raise ValueError(f'Features inesperadas/faltantes en lote {n}')
            if x['customer_id'] in todos:
                raise ValueError('CUSTOMER_ID duplicado entre lotes')
            if not isinstance(x['customer_id'], str) or not x['customer_id']:
                raise ValueError('CUSTOMER_ID inválido')
            todos.add(x['customer_id'])
            filas.append(x)
        if len(filas) != int(r['registros']):
            raise ValueError(f'Lote {n}: número de entradas no coincide con resumen')
        periodo = date.fromisoformat(str(r['periodo_simulado']))
        liberacion = date.fromisoformat(str(r['fecha_etiqueta_disponible_simulada']))
        if liberacion - periodo != timedelta(days=28):
            raise ValueError(f'Lote {n}: el horizonte simulado debe ser 28 días')
        es_deriva = str(r['drift_inducido']).strip().lower() in ('true', '1')
        if es_deriva != (n == 6):
            raise ValueError('La deriva controlada debe estar únicamente en lote 6')
        modificados = int(r['registros_contract_modificados'])
        if n == 6 and modificados != 77:
            raise ValueError('El lote 6 debe conservar los 77 cambios registrados en EDA')
        if n != 6 and modificados != 0:
            raise ValueError('No se esperaba manipulación de otros lotes')
        preparados.append({
            'lote_id':n,'periodo':periodo.isoformat(),
            'liberacion':liberacion.isoformat(), 'registros':len(filas),
            'deriva':es_deriva, 'variable':'CONTRACT' if es_deriva else '',
            'modificados':modificados,'sha256':hash_archivo,
            'filas':filas,
        })
    if len(todos) != 1409:
        raise AssertionError('Se esperaba 1409 IDs únicos')
    return preparados


def conectar_batch():
    # Se reutiliza la misma autenticación RSA del entorno, pero un rol SOLO para staging.
    import snowflake.connector
    from cryptography.hazmat.primitives import serialization
    def requerido(k):
        s = os.environ.get(k,'').strip()
        if not s:
            raise RuntimeError(f'Falta variable {k}')
        return s
    key_pem = base64.b64decode(requerido('SECRET_SNOWFLAKE_PRIVATE_KEY'),validate=True)
    passwd = base64.b64decode(requerido('SECRET_SNOWFLAKE_PRIVATE_KEY_PASSWORD'),validate=True)
    llave = serialization.load_pem_private_key(key_pem, password=passwd)
    der = llave.private_bytes(serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
    return snowflake.connector.connect(
        account=requerido('SNOWFLAKE_ACCOUNT'),
        user=os.getenv('SNOWFLAKE_API_USER','PSET2_KESTRA_SVC'),
        private_key=der,
        role='PSET4_BATCH_ROLE',
        warehouse='PSET2_WH',database='PSET2_CHURN',schema='OPERACION',
        session_parameters={'QUERY_TAG':'PSET4_STAGING_LOTES_SIMULADOS'})


def cargar(raiz: Path, dry_run: bool=False):
    preparados = validar_entradas(raiz)
    print('[VALIDADO] 8 lotes / 1409 entradas únicas / 1 lote de deriva / SIN targets')
    for p in preparados:
        print(f"[LOTE {p['lote_id']:02d}] {p['registros']} entradas, "
              f"deriva={p['deriva']}, archivo_sha256={p['sha256'][:12]}...")
    if dry_run:
        print('[DRY-RUN] No se abrió conexión con Snowflake ni se cambió ningún dato.')
        return
    conexion = conectar_batch()
    try:
        with conexion.cursor() as cur:
            for p in preparados:
                n = p['lote_id']
                cur.execute(f'SELECT COUNT(*), COUNT(DISTINCT CUSTOMER_ID), '
                            f'COUNT_IF(ARCHIVO_SHA256 <> %s) FROM {TABLA_ENTRADAS} WHERE LOTE_ID = %s',
                            (p['sha256'],n))
                ndb,distintos,hash_err = cur.fetchone()
                if ndb > 0 and (ndb != p['registros'] or distintos != p['registros'] or hash_err):
                    raise ValueError(f'Lote {n} ya cargado, pero difiere de archivo local: revisar antes de repetir')
                cur.execute(f'SELECT REGISTROS_ESPERADOS, ARCHIVO_SHA256 FROM {TABLA_LOTES} WHERE LOTE_ID = %s',(n,))
                prev = cur.fetchone()
                if prev is not None and (int(prev[0]) != p['registros'] or prev[1] != p['sha256']):
                    raise ValueError(f'Lote {n}: manifiesto en Snowflake distinto al local')
                if ndb == 0:
                    cur.execute(SQL_INS_ENTRADAS,(n,p['periodo'],p['sha256'],
                        json.dumps(p['filas'],ensure_ascii=False,allow_nan=False,separators=(',',':'))))
                cur.execute(SQL_INS_LOTES, (n,p['periodo'],p['liberacion'],p['registros'],
                                            p['deriva'],p['variable'],p['modificados'],
                                            p['sha256'],HASH_PSET3))
                cur.execute(f'SELECT COUNT(*), COUNT(DISTINCT CUSTOMER_ID) FROM {TABLA_ENTRADAS} WHERE LOTE_ID=%s',(n,))
                recibidos,ids_unicos = cur.fetchone()
                if recibidos != p['registros'] or ids_unicos != p['registros']:
                    raise RuntimeError(f'Integridad fallida en lote {n}')
                conexion.commit()
                print(f'[OK] Lote {n:02d} staged: {recibidos} entradas sin etiquetas')
            cur.execute(f'SELECT COUNT(*), COUNT(DISTINCT CUSTOMER_ID) FROM {TABLA_ENTRADAS}')
            filas,unicos = cur.fetchone()
            if filas != 1409 or unicos != 1409:
                raise RuntimeError(f'Total incorrecto en Snowflake: {filas}, únicos={unicos}')
            cur.execute(f'SELECT COUNT(*) FROM {TABLA_LOTES}')
            lotes = cur.fetchone()[0]
            if lotes != 8:
                raise RuntimeError(f'Número de lotes incorrecto en Snowflake: {lotes}')
            print('[SUCCESS] Snowflake staging: 8 lotes, 1409 entradas, 1409 IDs únicos. NO se han puntuado.')
    finally:
        conexion.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('/workspace'))
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args(argv)
    cargar(args.root,args.dry_run)

if __name__ == '__main__':
    main()
