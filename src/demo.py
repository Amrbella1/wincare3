"""Local web demo:  python src/demo.py   then open http://127.0.0.1:8000

Listens on this machine only and loads nothing from the internet.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from agent import run

PORT = 8000
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
PAGE = """<!doctype html><html lang="it"><meta charset="utf-8"><title>WINCARE 3</title>
<style>
body{font:16px system-ui;max-width:720px;margin:40px auto;padding:0 16px}
input{font:inherit;width:100%;padding:10px;box-sizing:border-box}
button{font:inherit;margin:8px 8px 0 0;padding:8px 14px}
pre{white-space:pre-wrap;background:#8881;padding:12px;border-radius:8px}
small{color:#777}
</style>
<h1>Chiedi ai dati</h1>
<p><small>Tutto resta su questo computer. Solo risultati aggregati; gruppi sotto 10 nascosti.</small></p>
<form><input id="q" maxlength="300" placeholder="Quanti pazienti hanno il diabete?" required>
<button>Chiedi</button></form>
<p id="status"></p><pre id="out" hidden></pre><small id="meta"></small>
<script>
const $ = id => document.getElementById(id);
document.querySelector("form").onsubmit = async event => {
  event.preventDefault();
  const button = document.querySelector("button");
  button.disabled = true; $("out").hidden = true; $("meta").textContent = "";
  $("status").textContent = "Sto lavorando… (la ricerca nelle note richiede più tempo)";
  try {
    const reply = await (await fetch("/ask", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: $("q").value})})).json();
    if (reply.error) throw new Error(reply.error);
    $("out").textContent = (reply.sql ? reply.sql + "\\n\\n" : "") + reply.text; $("out").hidden = false;
    $("meta").textContent = "Percorso: " + reply.route + " · secondi: " + JSON.stringify(reply.seconds)
      + " · modelli: " + JSON.stringify(reply.models);
    $("status").textContent = "";
  } catch (e) { $("status").textContent = "Errore: " + e.message; }
  button.disabled = false;
};
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, body: str, kind: str = "application/json"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS or self.path != "/":
            return self.send(404, "{}")
        self.send(200, PAGE, "text/html")

    def do_POST(self):
        # Host and Content-Type checks stop other websites from querying this server
        if (self.headers.get("Host") not in HOSTS or self.path != "/ask"
                or self.headers.get("Content-Type") != "application/json"):
            return self.send(404, "{}")
        try:
            length = int(self.headers["Content-Length"])
            assert 0 < length <= 4000
            question = json.loads(self.rfile.read(length))["question"].strip()
            assert question
            self.send(200, json.dumps(run(question), ensure_ascii=False, default=str))
        except Exception as error:      # name only: a message could quote data
            self.send(500, json.dumps({"error": type(error).__name__}))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Demo: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
