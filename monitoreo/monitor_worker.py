"""Worker aislado Kestra -> monitoreo. Lista blanca; no ejecuta comandos arbitrarios."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
import threading
import time

TOKEN = os.environ.get('PIPELINE_JOB_TOKEN','')
LOCK = threading.Lock()
PORT = int(os.environ.get('MONITOR_WORKER_PORT','8765'))

class Handler(BaseHTTPRequestHandler):
    def respond(self,status,obj):
        raw=json.dumps(obj,ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        return self.respond(200,{'status':'ready','worker':'monitoreo'}) if self.path=='/health' else self.respond(404,{'error':'not_found'})

    def do_POST(self):
        if self.path!='/run': return self.respond(404,{'error':'not_found'})
        if not hmac.compare_digest(TOKEN,self.headers.get('X-Pipeline-Token','')):
            return self.respond(403,{'error':'forbidden'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 2<=length<=1024: return self.respond(400,{'error':'invalid_size'})
            req=json.loads(self.rfile.read(length))
            if not isinstance(req,dict) or set(req)!={'job','lote_id'} or req.get('job')!='monitorear_lote' or type(req.get('lote_id')) is not int or not 1<=req['lote_id']<=8:
                return self.respond(400,{'error':'invalid_job'})
        except (TypeError,ValueError,KeyError,json.JSONDecodeError):
            return self.respond(400,{'error':'bad_json'})
        if not LOCK.acquire(blocking=False): return self.respond(409,{'error':'busy'})
        try:
            t=time.monotonic()
            proc=subprocess.run(['python','-m','monitoreo.alertas_lote','--lote-id',str(req['lote_id'])],
                                cwd='/workspace',stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                text=True,errors='replace',timeout=600)
            output=(proc.stdout or '')[-1800:]
            print(f'[monitor] lote={req["lote_id"]} rc={proc.returncode} duration={time.monotonic()-t:.1f}s',flush=True)
            self.respond(200 if proc.returncode==0 else 500,
                         {'estado':'SUCCESS' if proc.returncode==0 else 'FAILED',
                          'lote_id':req['lote_id'],'duracion_segundos':round(time.monotonic()-t,2),
                          'salida':output})
        except subprocess.TimeoutExpired:
            self.respond(504,{'error':'timeout_600_seconds'})
        except Exception as exc:
            self.respond(500,{'error':type(exc).__name__})
        finally:
            LOCK.release()

    def log_message(self,fmt,*args):
        print('[http] '+fmt%args,flush=True)

if __name__=='__main__':
    if not 16<=len(TOKEN)<=256: raise SystemExit('Falta token PIPELINE_JOB_TOKEN')
    print('Monitor worker disponible dentro de Docker',flush=True)
    ThreadingHTTPServer(('0.0.0.0',PORT),Handler).serve_forever()
