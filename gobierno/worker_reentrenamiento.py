"""API interna únicamente para Kestra: sin exposición de puertos al host."""
from __future__ import annotations

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
from gobierno.reentrenamiento_controlado import preparar, decidir, Bloqueo

TOKEN = os.environ.get('PIPELINE_JOB_TOKEN', '')
LOCK = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def responder(self, code, payload):
        b=json.dumps(payload,ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path != '/health': return self.responder(404,{'error':'not_found'})
        return self.responder(200,{'status':'ready','worker':'gobierno'})

    def do_POST(self):
        if self.path not in ('/preparar','/decidir'):
            return self.responder(404,{'error':'not_found'})
        if not hmac.compare_digest(TOKEN, self.headers.get('X-Pipeline-Token','')):
            return self.responder(403,{'error':'forbidden'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 2 <= n <= 4096: return self.responder(400,{'error':'invalid_size'})
            payload=json.loads(self.rfile.read(n))
        except (TypeError,ValueError,OverflowError):
            return self.responder(400,{'error':'bad_json'})
        if not LOCK.acquire(blocking=False):
            return self.responder(409,{'error':'worker_busy'})
        try:
            try:
                out=preparar(payload) if self.path == '/preparar' else decidir(payload)
                return self.responder(200,out)
            except (ValueError,KeyError,TypeError) as exc:
                return self.responder(400,{'error':type(exc).__name__,'detalle':str(exc)[:200]})
            except Bloqueo as exc:
                return self.responder(409,{'error':'blocked','detalle':str(exc)[:240]})
            except Exception as exc:
                print('[gobierno] error',type(exc).__name__,str(exc)[:300],flush=True)
                return self.responder(500,{'error':type(exc).__name__})
        finally:
            LOCK.release()

    def log_message(self, fmt,*args):
        print('[gobierno-worker] '+fmt%args,flush=True)

if __name__=='__main__':
    if not 16 <= len(TOKEN) <= 256:
        raise SystemExit('PIPELINE_JOB_TOKEN no configurado; no se inicia servidor')
    print('Worker de gobierno en red interna Docker',flush=True)
    ThreadingHTTPServer(('0.0.0.0',8765),Handler).serve_forever()
