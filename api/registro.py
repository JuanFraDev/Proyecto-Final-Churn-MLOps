"""Inserta cada predicción de forma auditable en Snowflake.
Si falla la inserción se devuelve 503, no un éxito ficticio.
"""
import base64, json, os
from cryptography.hazmat.primitives import serialization
import snowflake.connector

TABLA = 'PSET2_CHURN.OPERACION.PREDICCIONES'

def _env(nombre):
    valor = os.getenv(nombre, '').strip()
    if not valor:
        raise RuntimeError(f'Variable de entorno requerida: {nombre}')
    return valor

def conectar():
    key = base64.b64decode(_env('SECRET_SNOWFLAKE_PRIVATE_KEY'), validate=True)
    password = base64.b64decode(_env('SECRET_SNOWFLAKE_PRIVATE_KEY_PASSWORD'), validate=True)
    priv = serialization.load_pem_private_key(key, password=password)
    der = priv.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())
    return snowflake.connector.connect(
        account=_env('SNOWFLAKE_ACCOUNT'), user=os.getenv('SNOWFLAKE_API_USER','PSET2_KESTRA_SVC'),
        private_key=der, role=os.getenv('SNOWFLAKE_API_ROLE', 'PSET4_API_ROLE'),
        warehouse='PSET2_WH', database='PSET2_CHURN', schema='OPERACION',
        session_parameters={'QUERY_TAG':'PSET4_API_PREDICCION'},
    )

def registrar_prediccion(r, entradas):
    conexion = conectar()
    try:
        with conexion.cursor() as cur:
            cur.execute('''INSERT INTO PSET2_CHURN.OPERACION.PREDICCIONES
                (ID_PREDICCION, FECHA_UTC, CUSTOMER_ID, ENTRADAS, PROBABILIDAD,
                 PREDICCION, DECISION, UMBRAL, ALIAS, VERSION_MODELO, RUN_ID,
                 DATASET_SHA256, RESPALDO, LATENCIA_MS)
                SELECT %s, TO_TIMESTAMP_TZ(%s), %s, PARSE_JSON(%s), %s,
                       %s, %s, %s, %s, %s, %s, %s, %s, %s''',
                (r.id_prediccion, r.timestamp_utc, r.customer_id,
                 json.dumps(entradas, allow_nan=False, ensure_ascii=False),
                 r.probabilidad, r.prediccion, r.decision, r.umbral,
                 r.alias, r.version_modelo, r.run_id, r.dataset_sha256, r.respaldo, r.latencia_ms))
        conexion.commit()
    finally:
        conexion.close()
