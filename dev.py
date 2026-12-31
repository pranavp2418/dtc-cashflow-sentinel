"""Local HTTP server for the same UI and API; standard library only."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse,parse_qs
from pathlib import Path
from sentinel.engine import plan,run_evals
import json,os
PUBLIC=Path(__file__).parent/"public"
class DevHandler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(PUBLIC),**kwargs)
    def do_GET(self):
        url=urlparse(self.path)
        if url.path=="/api/forecast":
            try:
                q=parse_qs(url.query)
                data=plan(q.get("scenario",["base"])[0],float(q.get("apy",[4.25])[0]),float(q.get("buffer",[5000])[0]))
                data["evaluations"]=run_evals();code=200
            except (ValueError,TypeError,OverflowError) as e: data={"error":str(e)};code=400
            self.send_response(code);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(json.dumps(data).encode())
        else: super().do_GET()
if __name__=="__main__":
    port=int(os.environ.get("PORT","8000"))
    print(f"CashFlow Sentinel: http://127.0.0.1:{port}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),DevHandler).serve_forever()
