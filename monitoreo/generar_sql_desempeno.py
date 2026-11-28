"""Exporta MERGE de desempeño agregado: no conecta con Snowflake ni exporta etiquetas individuales."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED = ["lote_id", "clientes", "ap", "roc_auc", "precision", "recall", "f1", "tn", "fp", "fn", "tp"]
NAMES = ["LOTE_ID", "FECHA_EVALUACION_SIMULADA", "CLIENTES", "AP", "ROC_AUC", "PRECISION", "RECALL", "F1", "TN", "FP", "FN", "TP"]
DEST = "PSET2_CHURN.MONITOREO.RENDIMIENTO_LOTES_SIMULADOS"


def parse(filename: Path):
    with filename.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = sorted(set(REQUIRED).difference(reader.fieldnames or []))
        if missing:
            raise ValueError(f"Faltan columnas en CSV: {missing}")
        rows = list(reader)
    if len(rows) != 8:
        raise ValueError(f"Se esperaban 8 lotes evaluados, hay {len(rows)}")
    if {int(r["lote_id"]) for r in rows} != set(range(1,9)):
        raise ValueError("Faltan lotes o hay lotes repetidos")
    if sum(int(r["clientes"]) for r in rows) != 1409:
        raise ValueError("El número total de clientes no es 1409")
    parsed = []
    for r in sorted(rows, key=lambda x:int(x["lote_id"])):
        try:
            nums = [Decimal(r[k]) for k in REQUIRED]
        except (InvalidOperation, TypeError) as e:
            raise ValueError(f"Valor numérico inválido en lote {r['lote_id']}") from e
        if any(not nums[i].is_finite() or not (0 <= nums[i] <= 1) for i in range(2,7)):
            raise ValueError(f"Una métrica está fuera de [0,1]: lote {r['lote_id']}")
        if any(nums[i] != int(nums[i]) or nums[i] < 0 for i in (0,1,7,8,9,10)):
            raise ValueError(f"Conteos inválidos: lote {r['lote_id']}")
        if sum(nums[7:11]) != nums[1]:
            raise ValueError(f"La matriz de confusión no suma clientes: lote {r['lote_id']}")
        parsed.append([str(n) for n in nums])
    return parsed


def generate(rows, simulated_date: str):
    # Solo permite ISO date; evita inyección SQL en texto libre
    from datetime import date
    date.fromisoformat(simulated_date)
    values = ",\n".join("  ("+ ", ".join([r[0], f"'{simulated_date}'", *r[1:]]) +")" for r in rows)
    cols = ", ".join(NAMES)
    source = ",\n  ".join(f"column{i+1} AS {name}" for i, name in enumerate(NAMES))
    updates = ",\n  ".join(f"t.{name}=s.{name}" for name in NAMES[2:])
    return f"""-- GENERADO desde CSV agregado de desempeño. No contiene información individual.
-- Solo usar con una fecha simulada en la que todas las etiquetas están disponibles.
USE ROLE SYSADMIN;
USE WAREHOUSE PSET2_WH;
MERGE INTO {DEST} t
USING (
  SELECT {source}
  FROM VALUES
{values}
) s
ON t.LOTE_ID=s.LOTE_ID AND t.FECHA_EVALUACION_SIMULADA=TO_DATE(s.FECHA_EVALUACION_SIMULADA)
WHEN MATCHED THEN UPDATE SET
  {updates},
  t.ACTUALIZADO_EN=CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT ({cols})
VALUES ({', '.join('s.'+n for n in NAMES)});
SELECT LOTE_ID, CLIENTES, AP, ROC_AUC, PRECISION, RECALL, F1
FROM {DEST}
WHERE FECHA_EVALUACION_SIMULADA = '{simulated_date}'
ORDER BY LOTE_ID;
"""


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--csv",default="/workspace/docs/monitoreo/desempeno_hasta_2027-02-22.csv")
    p.add_argument("--salida",default="/workspace/docs/sql/07_cargar_desempeno_generado.sql")
    p.add_argument("--fecha-simulada",default="2027-02-22")
    args=p.parse_args()
    rows=parse(Path(args.csv))
    out=Path(args.salida)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(generate(rows,args.fecha_simulada),encoding="utf-8")
    print(f"[OK] SQL listo: {out}; {len(rows)} lotes; 1409 clientes. No se enviaron secretos ni filas individuales.")

if __name__=='__main__':
    main()
