"""Worker HTTP privado para Kestra: lista blanca de operaciones de scoring.

Solo acepta lote_id de 1 a 8 o verificar_todos. Reutiliza el token local
PIPELINE_JOB_TOKEN, no expone un puerto al host ni monta Docker socket.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
import threading
import time

TOKEN = os.getenv('PIPELINE_JOB_TOKEN', '')
PORT = int(os.getenv('BATCH_WORKER_PORT', '8765'))
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/health':
            return self.respond(404, {'error': 'not_found'})
        self.respond(200, {'status': 'ready', 'worker': 'batch'})

    def do_POST(self):
        if self.path != '/run':
            return self.respond(404, {'error': 'not_found'})
        if not hmac.compare_digest(self.headers.get('X-Pipeline-Token', ''), TOKEN):
            return self.respond(403, {'error': 'forbidden'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 2 <= length <= 1024:
                return self.respond(400, {'error': 'invalid_body_size'})
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict):
                return self.respond(400, {'error': 'invalid_body'})
            if request.get('job') == 'puntuar_lote' and type(request.get('lote_id')) is int and 1 <= request['lote_id'] <= 8:
                cmd = ['python', '-m', 'simulacion.puntuar_lotes', '--lote-id', str(request['lote_id'])]
            elif request == {'job': 'verificar_todos'}:
                cmd = ['python', '-m', 'simulacion.puntuar_lotes', '--verificar-todos']
            else:
                return self.respond(400, {'error': 'job_not_allowed'})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            return self.respond(400, {'error': 'bad_request'})
        if not LOCK.acquire(blocking=False):
            return self.respond(409, {'error': 'worker_busy'})
        start = time.monotonic()
        try:
            result = subprocess.run(cmd, cwd='/workspace', stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors='replace', timeout=1200)
            elapsed = round(time.monotonic() - start, 2)
            output = (result.stdout or '')[-3000:]
            print(f'[batch] job={cmd[-2:]} rc={result.returncode} secs={elapsed}', flush=True)
            self.respond(200 if result.returncode == 0 else 500,
                         {'estado': 'SUCCESS' if result.returncode == 0 else 'FAILED',
                          'duracion_segundos': elapsed, 'salida': output,
                          'finalizado_utc': datetime.now(timezone.utc).isoformat()})
        except subprocess.TimeoutExpired:
            self.respond(504, {'error': 'timeout_1200s'})
        except Exception as exc:
            self.respond(500, {'error': type(exc).__name__})
        finally:
            LOCK.release()

    def log_message(self, fmt, *args):
        # No registrar cabeceras que contienen el token.
        print('[http] '+(fmt % args),flush=True)


if __name__ == '__main__':
    if not 16 <= len(TOKEN) <= 256:
        raise SystemExit('Falta PIPELINE_JOB_TOKEN válido')
    print(f'Batch worker listening inside Docker on {PORT}',flush=True)
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()
