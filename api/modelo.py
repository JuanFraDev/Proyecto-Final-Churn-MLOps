"""Consulta y carga desde MLflow Model Registry con actualización por alias.
La comprobación de alias ocurre por petición (modo demo) y no reconstruye Docker.
"""
from dataclasses import dataclass
from threading import RLock
import os
import time
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

REGISTRO = os.getenv('API_REGISTERED_MODEL', 'PSet3_Churn_Telco-modelo')
ALIAS = os.getenv('API_MODEL_ALIAS', 'champion')
TRACKING_URI = os.getenv('MLFLOW_TRACKING_URI', 'http://mlflow:5000')

@dataclass
class ModeloActivo:
    estimator: object
    version: str
    run_id: str
    dataset_hash: str | None = None

class GestorModelo:
    def __init__(self):
        mlflow.set_tracking_uri(TRACKING_URI)
        mlflow.set_registry_uri(TRACKING_URI)
        self.client = MlflowClient(tracking_uri=TRACKING_URI, registry_uri=TRACKING_URI)
        self.actual: ModeloActivo | None = None
        self.error: str | None = None
        self._lock = RLock()
        self._ultima_revision = 0.0

    def obtener(self, *, forzar=False) -> ModeloActivo | None:
        if os.getenv('API_FORCE_FALLBACK', 'false').lower() == 'true':
            self.error = 'Respaldo activado mediante API_FORCE_FALLBACK'
            return None
        # 0 = revisar el alias en todas las peticiones, facilita demostrar rollback.
        intervalo = max(0, float(os.getenv('API_MODEL_CHECK_SECONDS', '0')))
        with self._lock:
            if not forzar and self.actual is not None and time.monotonic()-self._ultima_revision < intervalo:
                return self.actual
            self._ultima_revision = time.monotonic()
            try:
                version = self.client.get_model_version_by_alias(REGISTRO, ALIAS)
                if self.actual is None or self.actual.version != str(version.version):
                    # Carga explícita por alias; cambiar el alias no requiere rebuild.
                    modelo = mlflow.sklearn.load_model(f'models:/{REGISTRO}@{ALIAS}')
                    if not hasattr(modelo, 'predict_proba'):
                        raise TypeError('El modelo registrado no expone predict_proba')
                    try:
                        run = self.client.get_run(str(version.run_id))
                        dataset_hash = run.data.tags.get('hash_dataset') or run.data.params.get('dataset_sha256')
                    except Exception:
                        dataset_hash = None
                    self.actual = ModeloActivo(modelo, str(version.version), str(version.run_id), dataset_hash)
                self.error = None
            except Exception as exc:
                # NO usar silenciosamente un champion obsoleto si el registry falla.
                self.actual = None
                self.error = f'{type(exc).__name__}: {str(exc)[:260]}'
            return self.actual
