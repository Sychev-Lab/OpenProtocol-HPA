#!/usr/bin/env python3
"""Editor local de manifests Open-HPA."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit

from validation import validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

SCHEMA = ROOT / "schema/manifest.schema.json"
BODY_LIMIT = 256 * 1024
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/i18n.js": ("i18n.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
CATALOGS = {path.stem: path for path in (HERE / "locales").glob("*.json")}
STATIC.update({
    f"/locales/{path.name}": (path.relative_to(HERE), "application/json; charset=utf-8")
    for path in CATALOGS.values()
})
EXAMPLES = {
    "hatblat": ROOT / "devices/hatBlat/manifest.json",
    "thermalshield": ROOT / "devices/ThermalShield-Cyclope/manifest.json",
    "lcd": ROOT / "examples/universal-lcd.manifest.json",
}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, data):
        self.respond(status, "application/json; charset=utf-8", json.dumps(data).encode())

    def local_host(self):
        return self.headers.get("Host") in {
            f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}",
        }

    def do_GET(self):
        if not self.local_host():
            self.send_error(403)
            return
        route = urlsplit(self.path).path
        if route in STATIC:
            filename, content_type = STATIC[route]
            self.respond(200, content_type, (HERE / filename).read_bytes())
            return
        path = SCHEMA if route == "/api/schema" else EXAMPLES.get(route.removeprefix("/api/example/"))
        if path and path.is_file():
            self.respond(200, "application/json; charset=utf-8", path.read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.local_host() or self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
            self.send_error(403)
            return
        if self.path != "/api/validate":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400)
            return
        locale = self.headers.get("Accept-Language")
        catalog = CATALOGS.get(locale, CATALOGS["es"])
        messages = json.loads(catalog.read_text(encoding="utf-8"))
        if not 0 < length <= BODY_LIMIT:
            self.json(413, {"ok": False, "diagnostics": messages["invalidDocument"]})
            return
        self.json(200, validate(self.rfile.read(length), messages))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not SCHEMA.is_file():
        parser.error("Falta schema/manifest.schema.json en el repositorio")
    try:
        import jsonschema
    except ImportError:
        parser.error("Instala la dependencia con python3 -m pip install jsonschema")
    # The linter captures diagnostics using process-wide stdout/stderr redirection.
    try:
        server = HTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        parser.exit(1, f"No se pudo iniciar OPH Builder en 127.0.0.1:{args.port}: {error}\n")
    with server:
        print(f"OPH Builder en http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
