"""Puente interno de jobs dbt/Spark para laboratorio local PSet4.

NO expone Docker socket ni ejecuta comandos arbitrarios recibidos por HTTP.
El endpoint /run acepta un nombre de tarea fijo, autenticado por token.
"""
import hmac
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

JOB_TYPE = os.environ.get("PIPELINE_JOB_TYPE", "")
TOKEN = os.environ.get("PIPELINE_JOB_TOKEN", "")
PORT = int(os.environ.get("PIPELINE_WORKER_PORT", "8765"))
LOCK = threading.Lock()

JOBS = {
    "dbt": {
        "dbt_run": ["/usr/local/bin/dbt-entrypoint", "run"],
        "dbt_test": ["/usr/local/bin/dbt-entrypoint", "test"],
    },
    "spark": {
        "spark_obt": [
            "/opt/spark/bin/spark-submit", "--master", "local[2]",
            "--conf", "spark.jars.ivy=/tmp/.ivy2",
            "--conf", "spark.sql.shuffle.partitions=4",
            "--packages", "net.snowflake:snowflake-jdbc:4.4.1,net.snowflake:spark-snowflake_2.13:3.2.3-spark_4.0",
            "/opt/spark/work-dir/project/jobs/build_obt.py",
        ],
    },
}


def clean_log(s):
    for key, value in os.environ.items():
        if len(value) >= 10 and any(x in key.upper() for x in ("PASSWORD", "TOKEN", "SECRET", "PASSPHRASE")):
            s = s.replace(value, "[REDACTED]")
    return s[-14000:]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/health":
            return self.send_json(404, {"error": "not_found"})
        self.send_json(200, {"status": "ready", "worker": JOB_TYPE})

    def do_POST(self):
        if self.path != "/run":
            return self.send_json(404, {"error": "not_found"})
        supplied = self.headers.get("X-Pipeline-Token", "")
        if not hmac.compare_digest(supplied, TOKEN):
            return self.send_json(403, {"error": "forbidden"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 4096:
                return self.send_json(400, {"error": "invalid_body_size"})
            req = json.loads(self.rfile.read(length))
            job = req.get("job")
            if not isinstance(job, str) or job not in JOBS[JOB_TYPE]:
                return self.send_json(400, {"error": "job_not_allowed"})
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            return self.send_json(400, {"error": "invalid_json_or_job"})
        if not LOCK.acquire(blocking=False):
            return self.send_json(409, {"error": "worker_busy"})
        start = time.monotonic()
        try:
            result = subprocess.run(
                JOBS[JOB_TYPE][job],
                cwd="/usr/app" if JOB_TYPE == "dbt" else "/opt/spark/work-dir",
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                timeout=1200,
                check=False,
            )
            elapsed = round(time.monotonic() - start, 2)
            output = clean_log(result.stdout or "")
            data = {
                "job": job,
                "exit_code": result.returncode,
                "duration_seconds": elapsed,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "output_tail": output,
            }
            print(f"[{job}] rc={result.returncode} elapsed={elapsed}s\n{output}", flush=True)
            self.send_json(200 if result.returncode == 0 else 500, data)
        except subprocess.TimeoutExpired:
            self.send_json(504, {"job": job, "error": "job_timeout_1200_seconds"})
        except Exception as e:
            self.send_json(500, {"job": job, "error": type(e).__name__})
        finally:
            LOCK.release()

    def log_message(self, fmt, *args):
        # Never print request headers or token.
        print("[http] " + (fmt % args), flush=True)


if __name__ == "__main__":
    if not TOKEN or JOB_TYPE not in JOBS or not (16 <= len(TOKEN) <= 256):
        raise SystemExit("Configuración inválida: PIPELINE_JOB_TYPE o PIPELINE_JOB_TOKEN")
    print(f"Worker {JOB_TYPE} listening on internal port {PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
