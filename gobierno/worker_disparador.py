"""Worker HTTP interno de solo lectura; ninguna promoción ni entrenamiento aquí."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from gobierno.disparador_liberacion import evaluar_desde_snowflake
import hmac
import json
import os

TOKEN = os.environ.get('PIPELINE_JOB_TOKEN', '')

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, obj):
        raw = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != '/health':
            return self.reply(404, {'error': 'not_found'})
        return self.reply(200, {'status':'ready', 'worker':'disparador'})

    def do_POST(self):
        if self.path != '/evaluar':
            return self.reply(404, {'error': 'not_found'})
        if not TOKEN or not hmac.compare_digest(TOKEN, self.headers.get('X-Pipeline-Token','')):
            return self.reply(403, {'error':'forbidden'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if size <= 2 or size > 1024:
                return self.reply(400, {'error':'invalid_length'})
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or set(data) != {'fecha_simulada','lote_evaluacion'}:
                return self.reply(400, {'error':'bad_fields'})
            result = evaluar_desde_snowflake(data['fecha_simulada'], data['lote_evaluacion'])
            return self.reply(200, result)
        except (ValueError, KeyError, TypeError) as exc:
            return self.reply(400, {'error':type(exc).__name__, 'detalle':str(exc)[:180]})
        except Exception as exc:
            print('[disparador] ERROR', type(exc).__name__, str(exc)[:180], flush=True)
            return self.reply(500, {'error':type(exc).__name__})

    def log_message(self, fmt, *args):
        print('[disparador-worker] ' + fmt % args, flush=True)

if __name__ == '__main__':
    if not 16 <= len(TOKEN) <= 256:
        raise SystemExit('Falta PIPELINE_JOB_TOKEN seguro; worker detenido')
    ThreadingHTTPServer(('0.0.0.0', 8765), Handler).serve_forever()
