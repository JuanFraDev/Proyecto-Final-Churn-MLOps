"""Contrato de entrada que corresponde a los 21 predictores CRUDOS del PSet 3.
Las dos features derivadas se generan DENTRO del pipeline guardado en MLflow.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

SiNo = Literal['Yes', 'No']
ServicioInternet = Literal['Yes', 'No', 'No internet service']

class Predictores(BaseModel):
    model_config = ConfigDict(extra='forbid')
    GENDER: Literal['Male', 'Female']
    SENIOR_CITIZEN: Literal[0, 1]
    PARTNER: SiNo
    DEPENDENTS: SiNo
    CONTRACT: Literal['Month-to-month', 'One year', 'Two year']
    PAPERLESS_BILLING: SiNo
    PAYMENT_METHOD: Literal['Electronic check', 'Mailed check', 'Bank transfer (automatic)', 'Credit card (automatic)']
    PHONE_SERVICE: SiNo
    MULTIPLE_LINES: Literal['Yes', 'No', 'No phone service']
    INTERNET_SERVICE: Literal['DSL', 'Fiber optic', 'No']
    ONLINE_SECURITY: ServicioInternet
    ONLINE_BACKUP: ServicioInternet
    DEVICE_PROTECTION: ServicioInternet
    TECH_SUPPORT: ServicioInternet
    STREAMING_TV: ServicioInternet
    STREAMING_MOVIES: ServicioInternet
    TENURE_MONTHS: int = Field(strict=True, ge=0, le=72)
    MONTHLY_CHARGES: float = Field(ge=0, le=150)
    TOTAL_CHARGES: float | None = Field(ge=0, le=100000)
    TOTAL_CHARGES_MISSING: bool = Field(strict=True)
    NEW_CUSTOMER_WITHOUT_CHARGES: bool = Field(strict=True)

    @model_validator(mode='after')
    def validar_consistencia(self):
        # Dataset original: dos flags redundantes; hay que mantenerlos en la
        # entrada para coincidir con la firma MLflow registrada en PSet #3.
        ausente = self.TOTAL_CHARGES is None
        if self.TOTAL_CHARGES_MISSING != ausente:
            raise ValueError('TOTAL_CHARGES_MISSING debe coincidir con TOTAL_CHARGES nulo')
        if self.NEW_CUSTOMER_WITHOUT_CHARGES != (ausente and self.TENURE_MONTHS == 0):
            raise ValueError('NEW_CUSTOMER_WITHOUT_CHARGES debe indicar TOTAL_CHARGES ausente y TENURE_MONTHS=0')
        if self.PHONE_SERVICE == 'No' and self.MULTIPLE_LINES != 'No phone service':
            raise ValueError('MULTIPLE_LINES debe ser No phone service cuando PHONE_SERVICE=No')
        if self.PHONE_SERVICE == 'Yes' and self.MULTIPLE_LINES == 'No phone service':
            raise ValueError('MULTIPLE_LINES incompatible con PHONE_SERVICE=Yes')
        internet_deps = [self.ONLINE_SECURITY, self.ONLINE_BACKUP,
            self.DEVICE_PROTECTION, self.TECH_SUPPORT, self.STREAMING_TV, self.STREAMING_MOVIES]
        if self.INTERNET_SERVICE == 'No' and any(s != 'No internet service' for s in internet_deps):
            raise ValueError('Sin INTERNET_SERVICE las categorías dependientes deben ser No internet service')
        if self.INTERNET_SERVICE != 'No' and any(s == 'No internet service' for s in internet_deps):
            raise ValueError('No internet service solo es válido si INTERNET_SERVICE=No')
        return self

class Solicitud(BaseModel):
    model_config = ConfigDict(extra='forbid')
    customer_id: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    datos: Predictores

class Respuesta(BaseModel):
    id_prediccion: str
    timestamp_utc: str
    customer_id: str
    probabilidad: float | None
    decision: Literal['contactar_para_evaluacion', 'no_contactar']
    prediccion: Literal[0, 1]
    umbral: float
    version_modelo: str
    alias: str
    run_id: str | None
    dataset_sha256: str | None
    respaldo: bool
    latencia_ms: float
    persistido: bool
