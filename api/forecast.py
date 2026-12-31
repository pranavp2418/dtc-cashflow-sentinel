from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
try:
    from sentinel.engine import plan,run_evals
except ImportError:
    from sentinel.engine import plan,run_evals
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            p=parse_qs(urlparse(self.path).query)
            report=plan(p.get('scenario',['base'])[0],float(p.get('apy',[4.25])[0]),float(p.get('buffer',[5000])[0]))
            report['evaluations']=run_evals()
            self.send_response(200)
        except (ValueError,TypeError,OverflowError) as exc:
            self.send_response(400); report={"error":str(exc)}
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(json.dumps(report,allow_nan=False).encode())
