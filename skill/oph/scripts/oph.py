#!/usr/bin/env python3
"""OPH toolkit — genera, valida, empaqueta y comprueba manifests OpenProtocol-HPA en firmwares.

Subcomandos (todos con --help):
  scan     <proyecto>                         Informe del firmware: entornos, librerías, rutas, comandos, FS, OPH
  draft    <proyecto> --id --name --category  Borrador de manifest desde el código (hay que completarlo)
  generate --catalog device.json --out dir    Manifest desde el catálogo de HPA Commander
  validate <manifest.json>                    Schema + límites + coherencia + TODOs pendientes
  assets   <dir-equipo> --project <proy> --mode header|littlefs|both
                                              oph_assets.h y/o data/oph/* para LittleFS
  check    <proyecto> --device <dir-equipo>   Conformidad estática del firmware con su manifest
  probe    --host 192.168.1.1 [--device dir]  Prueba en vivo por WiFi (info, manifest, hash, 304, icono)
  probe-ble --name Open-HPA- [--device dir]   Prueba en vivo por BLE (requiere `pip install bleak`)

Solo usa la librería estándar (bleak es opcional para probe-ble).
"""
import argparse
import base64
import configparser
import gzip
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

SKILL = pathlib.Path(__file__).resolve().parent.parent
REPO = SKILL.parent.parent                      # OpenProtocol-HPA/
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))
from oph_resources import decode_resource, LIMIT
SRC_EXT = {".c", ".cpp", ".h", ".hpp", ".ino"}
OPH_ROUTES = ["/oph/info", "/oph/manifest.json", "/oph/icon.png"]
OPH_CMDS = ["oph.info", "oph.get"]

OK, WARN, FAIL = "✔", "⚠", "✗"


# ───────────────────────── utilidades ─────────────────────────

def compact(m):
    return json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()


def short_hash(raw):
    return hashlib.sha256(raw).hexdigest()[:16]


def load_manifest(device_dir):
    p = pathlib.Path(device_dir)
    p = p / "manifest.json" if p.is_dir() else p
    return json.loads(p.read_text()), p


def run_tool(name, *args):
    return subprocess.run([sys.executable, str(TOOLS / name), *map(str, args)], text=True)


class Project:
    """Proyecto PlatformIO (o Arduino suelto)."""

    def __init__(self, root):
        self.root = pathlib.Path(root).resolve()
        self.ini = None
        self.envs = {}
        src, data = "src", "data"
        ini = self.root / "platformio.ini"
        if ini.exists():
            cp = configparser.ConfigParser(strict=False, interpolation=None)
            cp.read(ini)
            self.ini = cp
            if cp.has_section("platformio"):
                src = cp.get("platformio", "src_dir", fallback=src).strip()
                data = cp.get("platformio", "data_dir", fallback=data).strip()
            for s in cp.sections():
                if s.startswith("env:"):
                    self.envs[s[4:]] = {k: v.strip() for k, v in cp.items(s)}
        self.src = self.root / src
        if not self.src.exists():
            self.src = self.root
        self.data = self.root / data
        self.files = sorted(p for p in self.src.rglob("*") if p.suffix in SRC_EXT and ".pio" not in p.parts)
        self._text = {p: p.read_text(errors="ignore") for p in self.files}

    def text(self):
        return "\n".join(self._text.values())

    def grep(self, pattern):
        rx = re.compile(pattern)
        out = []
        for p, t in self._text.items():
            for i, line in enumerate(t.splitlines(), 1):
                if rx.search(line):
                    out.append((p.relative_to(self.root), i, line.strip()))
        return out

    def libs(self):
        deps = " ".join(v.get("lib_deps", "") for v in self.envs.values())
        if self.ini and self.ini.has_option("env", "lib_deps"):
            deps += self.ini.get("env", "lib_deps")
        for s in self.ini.sections() if self.ini else []:
            deps += " " + self.ini.get(s, "lib_deps", fallback="")
        t = self.text()
        return {
            "asyncWebServer": "ESPAsyncWebServer" in deps or "ESPAsyncWebServer.h" in t,
            "syncWebServer": "<WebServer.h>" in t or "WebServer.h\"" in t,
            "nimble": "NimBLE" in deps or "NimBLEDevice.h" in t,
            "bluedroid": "BLEDevice.h" in t and "NimBLE" not in t,
            "arduinoJson": "ArduinoJson" in deps or "ArduinoJson.h" in t,
            "webSockets": "WebSockets" in deps or "AsyncWebSocket" in t,
            "littlefs": "LittleFS" in t,
            "spiffs": "SPIFFS" in t,
        }

    def routes(self):
        return sorted({m for _, _, l in self.grep(r'(\.|->)on\(\s*"/') for m in re.findall(r'(?:\.|->)on\(\s*"(/[^"]*)"', l)})

    def commands(self):
        names = set()
        for _, _, l in self.grep(r'strcmp\(\s*cmd|cmd\s*==\s*"|case\s+hash|"cmd"\]\s*==\s*"'):
            names.update(re.findall(r'"([A-Za-z][A-Za-z0-9_.]*)"', l))
        names.discard("cmd")
        return sorted(names)

    def json_keys(self):
        keys = set()
        for _, _, l in self.grep(r'(doc|d|out|obj|j)\["[A-Za-z0-9_]+"\]\s*='):
            keys.update(re.findall(r'\["([A-Za-z0-9_]+)"\]\s*=', l))
        return sorted(keys)


# ───────────────────────── scan ─────────────────────────

def cmd_scan(a):
    p = Project(a.project)
    libs = p.libs()
    routes = p.routes()
    cmds = p.commands()
    report = {
        "project": str(p.root),
        "srcDir": str(p.src.relative_to(p.root)) if p.src != p.root else ".",
        "dataDir": str(p.data.relative_to(p.root)),
        "dataDirExists": p.data.exists(),
        "envs": {k: {kk: v.get(kk) for kk in ("board", "board_build.filesystem", "board_build.partitions") if v.get(kk)}
                 for k, v in p.envs.items()},
        "libs": libs,
        "routes": routes,
        "commands": cmds,
        "statusKeys": p.json_keys(),
        "oph": {
            "routes": {r: r in routes for r in OPH_ROUTES},
            "bleCommands": {c: c in cmds or f'"{c}"' in p.text() for c in OPH_CMDS},
            "assetsHeader": [str(f.relative_to(p.root)) for f in p.files if f.name == "oph_assets.h"],
            "littlefsAssets": [str(f.relative_to(p.root)) for f in (p.data / "oph").glob("*")] if (p.data / "oph").exists() else [],
        },
    }
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"Proyecto  {report['project']}")
    print(f"src       {report['srcDir']}   data {report['dataDir']} ({'existe' if report['dataDirExists'] else 'no existe'})")
    for k, v in report["envs"].items():
        print(f"env       {k}: {v}")
    print("librerías " + ", ".join(k for k, v in libs.items() if v) or "—")
    server = "ESPAsyncWebServer" if libs["asyncWebServer"] else "WebServer (síncrono)" if libs["syncWebServer"] else "ninguno"
    print(f"servidor  {server} · BLE {'NimBLE' if libs['nimble'] else 'Bluedroid' if libs['bluedroid'] else 'no'}")
    print(f"rutas     {', '.join(routes) or '—'}")
    print(f"comandos  {len(cmds)}: {', '.join(cmds[:40])}{' …' if len(cmds) > 40 else ''}")
    print(f"claves    {len(report['statusKeys'])} claves JSON escritas en el código")
    o = report["oph"]
    print("OPH       rutas " + " ".join(f"{OK if v else FAIL}{r}" for r, v in o["routes"].items()))
    print("          BLE   " + " ".join(f"{OK if v else FAIL}{c}" for c, v in o["bleCommands"].items()))
    print(f"          header {o['assetsHeader'] or '—'} · LittleFS {o['littlefsAssets'] or '—'}")
    return 0


# ───────────────────────── draft ─────────────────────────

def cmd_draft(a):
    p = Project(a.project)
    cmds = [c for c in p.commands() if not c.startswith("oph.")]
    readonly = [c for c in cmds if c in ("ping", "status", "info", "diagnose", "getConfig", "auth", "log")]
    settings, actions = [], []
    for c in cmds:
        if c in readonly:
            continue
        if re.match(r"^set[A-Z]", c):
            key = c[3].lower() + c[4:]
            settings.append({"key": key, "group": "main", "type": "int", "label": key,
                             "status": key, "cmd": {"cmd": c, "args": {"value": "$value"}},
                             "min": 0, "max": 0, "_todo": f"tipo, rango, unidad y clave de estado: leer el handler de «{c}»"})
        else:
            actions.append({"key": c, "label": c, "cmd": {"cmd": c},
                            "_todo": f"etiqueta y danger (none/caution/liveFire/destructive): leer el handler de «{c}»"})
    m = {
        "oph": 1, "id": a.id, "rev": 1, "name": a.name, "vendor": a.vendor, "category": a.category,
        "langs": a.langs.split(","),
        "auth": {"cmd": "auth", "args": {"pass": "$password"}, "ok": "authOk",
                 "readOnly": sorted(set(readonly) | set(OPH_CMDS))},
        "status": {"cmd": "status", "fields": [{"key": k, "type": "int", "label": k} for k in p.json_keys()[:12]],
                   "_todo": "dejar solo los campos que se muestran; poner type, unit, role y label"},
        "groups": [{"key": "main", "label": "Ajustes"}],
        "settings": settings,
        "actions": actions,
    }
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    print(f"{out/'manifest.json'}: {len(settings)} ajustes y {len(actions)} acciones en borrador · "
          f"{sum('_todo' in x for x in settings + actions) + 1} campos _todo por completar")
    return 0


# ───────────────────────── generate ─────────────────────────

def cmd_generate(a):
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    args = [a.catalog, "--pretty", "-o", out / "manifest.json", "--langs", a.langs]
    if a.fw:
        args += ["--fw", a.fw]
    icon = pathlib.Path(a.icon) if a.icon else out / "icon.png"
    if a.icon and pathlib.Path(a.icon).resolve() != (out / "icon.png").resolve():
        make_icon(pathlib.Path(a.icon), out / "icon.png")
        icon = out / "icon.png"
    if icon.exists():
        args += ["--icon", icon]
    return run_tool("catalog_to_manifest.py", *args).returncode


def make_icon(src, dst, px=96, limit=8192):
    """Redimensiona a px y cuantiza si pasa de 8 KB (necesita Pillow; si no, sips en macOS)."""
    try:
        from PIL import Image
        im = Image.open(src).convert("RGBA").resize((px, px), Image.LANCZOS)
        im.save(dst, optimize=True)
        colors = 256
        while dst.stat().st_size > limit and colors >= 16:
            im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE).save(dst, optimize=True)
            colors //= 2
    except ImportError:
        subprocess.run(["sips", "-Z", str(px), str(src), "--out", str(dst)], check=True, capture_output=True)
    size = dst.stat().st_size
    print(f"{dst}: {px} px · {size} B {OK if size <= limit else FAIL + ' > 8 KB'}")


# ───────────────────────── validate ─────────────────────────

def cmd_validate(a):
    paths = []
    for x in a.manifests:
        p = pathlib.Path(x)
        paths.append(p / "manifest.json" if p.is_dir() else p)
    rc = run_tool("validate_manifest.py", *paths).returncode
    todos = 0
    for p in paths:
        t = p.read_text()
        n = t.count('"_todo"')
        if n:
            todos += n
            print(f"  {FAIL} {p}: {n} campos _todo sin completar")
        m = json.loads(t)
        unlabeled = [s["key"] for s in m.get("settings", []) + m.get("actions", []) if s.get("label") == s["key"]]
        if unlabeled:
            print(f"  {WARN} {p}: etiqueta igual a la clave en {', '.join(unlabeled[:8])}")
        if not (p.parent / "icon.png").exists():
            print(f"  {WARN} {p.parent}: sin icon.png")
        elif "icon" in m and hashlib.sha256((p.parent / "icon.png").read_bytes()).hexdigest() != m["icon"]["sha256"]:
            print(f"  {FAIL} {p.parent}: icon.sha256 no coincide con icon.png (regenera el manifest)")
            rc = 1
    return 1 if (rc or todos) else 0


# ───────────────────────── assets ─────────────────────────

def cmd_assets(a):
    d = pathlib.Path(a.device)
    p = Project(a.project) if a.project else None
    if run_tool("validate_manifest.py", d / "manifest.json").returncode:
        return 1
    m, _ = load_manifest(d)
    raw = compact(m)
    (d / "manifest.min.json").write_bytes(raw)
    gz = gzip.compress(raw, 9, mtime=0)
    h = short_hash(raw)
    if a.mode in ("header", "both"):
        out = pathlib.Path(a.header) if a.header else (p.src / "oph_assets.h" if p else d / "oph_assets.h")
        if run_tool("embed_header.py", d, "-o", out).returncode:
            return 1
    if a.mode in ("littlefs", "both"):
        if not p:
            sys.exit("--project es obligatorio con --mode littlefs")
        fs = p.data / "oph"
        fs.mkdir(parents=True, exist_ok=True)
        (fs / "manifest.json.gz").write_bytes(gz)
        (fs / "info.json").write_text(json.dumps({"oph": 1, "id": m["id"], "rev": m["rev"], "hash": h, "sha256": hashlib.sha256(raw).hexdigest()},
                                                 separators=(",", ":")))
        if (d / "icon.png").exists():
            (fs / "icon.png").write_bytes((d / "icon.png").read_bytes())
        print(f"{fs}: manifest.json.gz ({len(gz)} B) · info.json · "
              f"{'icon.png' if (d / 'icon.png').exists() else 'sin icono'} → sube con `pio run -t uploadfs`")
    print(f"hash {h}")
    return 0


# ───────────────────────── check ─────────────────────────

def cmd_check(a):
    p = Project(a.project)
    m, mp = load_manifest(a.device)
    d = mp.parent
    raw = compact(m)
    h = short_hash(raw)
    text = p.text()
    libs = p.libs()
    results = []

    def res(level, msg):
        results.append((level, msg))

    # transporte WiFi
    if libs["asyncWebServer"] or libs["syncWebServer"]:
        routes = p.routes()
        for r in OPH_ROUTES:
            if r in routes:
                res(OK, f"ruta {r}")
            elif r == "/oph/icon.png" and "icon" not in m:
                res(WARN, f"ruta {r} (el manifest no declara icono)")
            elif f'"{r}"' in text or (r.startswith("/oph/") and 'serveStatic("/oph' in text):
                res(OK, f"ruta {r} (serveStatic / literal)")
            else:
                res(FAIL, f"falta la ruta {r}")
        if "If-None-Match" not in text:
            res(WARN, "sin soporte de If-None-Match → 304 (recomendado)")
        if "Content-Encoding" not in text and "gzip" not in text:
            res(WARN, "no se ve Content-Encoding: gzip en el servidor")
    else:
        res(WARN, "no se detecta servidor web: sin transporte WiFi")

    # transporte BLE
    if libs["nimble"] or libs["bluedroid"]:
        for c in OPH_CMDS:
            res(OK if f'"{c}"' in text else FAIL, f"comando BLE {c}" if f'"{c}"' in text else f"falta el comando BLE {c}")
        if "base64" not in text.lower():
            res(WARN, "no se ve codificación base64 para oph.get")
    else:
        res(WARN, "no se detecta BLE")

    # assets y hash
    headers = [f for f in p.files if f.name == "oph_assets.h"]
    fsdir = p.data / "oph"
    if headers:
        ht = headers[0].read_text()
        got = re.search(r'#define OPH_HASH "([0-9a-f]+)"', ht)
        if got and got.group(1) == h:
            res(OK, f"{headers[0].relative_to(p.root)} al día (hash {h})")
        else:
            res(FAIL, f"{headers[0].relative_to(p.root)} desfasado: {got.group(1) if got else '?'} ≠ {h} → `oph.py assets`")
        if not any('#include "oph_assets.h"' in t for t in p._text.values()):
            res(FAIL, "oph_assets.h existe pero nadie lo incluye")
    if fsdir.exists():
        info = fsdir / "info.json"
        try:
            fh = json.loads(info.read_text())["hash"]
            res(OK if fh == h else FAIL, f"LittleFS {fsdir.relative_to(p.root)} " + ("al día" if fh == h else f"desfasado: {fh} ≠ {h}"))
        except Exception:
            res(FAIL, f"LittleFS: falta {info.relative_to(p.root)}")
        gzf = fsdir / "manifest.json.gz"
        if gzf.exists() and short_hash(gzip.decompress(gzf.read_bytes())) != h:
            res(FAIL, "LittleFS: manifest.json.gz no corresponde al manifest")
        if not libs["littlefs"]:
            res(FAIL, "hay data/oph pero el firmware no usa LittleFS")
        fs_envs = [e for e, v in p.envs.items() if v.get("board_build.filesystem", "littlefs") != "littlefs"]
        if fs_envs:
            res(WARN, f"entornos con otro filesystem: {', '.join(fs_envs)}")
    if not headers and not fsdir.exists():
        res(FAIL, "sin assets: ni oph_assets.h ni data/oph → `oph.py assets`")

    # coherencia manifest ↔ código
    used = {x["cmd"]["cmd"] for x in m.get("settings", []) + m.get("actions", [])}
    missing = sorted(c for c in used if f'"{c}"' not in text)
    res(OK if not missing else FAIL, "comandos del manifest presentes en el código" if not missing
        else f"comandos del manifest que no aparecen en el código: {', '.join(missing)}")
    keys = {s["status"] for s in m.get("settings", [])} | {f["key"] for f in m.get("status", {}).get("fields", [])}
    absent = sorted(k for k in keys if f'"{k}"' not in text)
    res(OK if not absent else WARN, "claves de estado presentes en el código" if not absent
        else f"claves de estado no encontradas como literal: {', '.join(absent[:15])}")
    if "auth" in m:
        ro = set(m["auth"].get("readOnly", []))
        res(OK if set(OPH_CMDS) <= ro else FAIL, "auth.readOnly incluye oph.info / oph.get" if set(OPH_CMDS) <= ro
            else "auth.readOnly no incluye oph.info / oph.get")
    else:
        res(OK, "sin auth en el manifest (equipo abierto)")
    if '"oph"' not in text:
        res(WARN, "ping / /api/info no anuncian \"oph\":{v,hash} (recomendado)")

    for level, msg in results:
        print(f"{level} {msg}")
    fails = sum(1 for l, _ in results if l == FAIL)
    print(f"\n{'OK' if not fails else f'{fails} fallos'} · {sum(1 for l, _ in results if l == WARN)} avisos")
    return 1 if fails else 0


# ───────────────────────── probe (WiFi) ─────────────────────────

def http(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, dict(r.headers), r.read(LIMIT + 1)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def cmd_probe(a):
    base = f"http://{a.host}"
    fails = 0

    def say(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{OK if ok else FAIL} {msg}")

    try:
        st, _, body = http(base + "/oph/info")
    except Exception as e:
        print(f"{FAIL} no responde {base}: {e}")
        return 1
    say(st == 200, f"GET /oph/info → {st}")
    info = json.loads(body or b"{}") if st == 200 else {}
    st, hd, body = http(base + "/oph/manifest.json", {"Accept-Encoding": "gzip"})
    say(st == 200, f"GET /oph/manifest.json → {st} · {len(body)} B · {hd.get('Content-Encoding', 'identity')}")
    try:
        raw = decode_resource(body, hd.get("Content-Encoding", "identity"), info.get("sha256"))
    except ValueError as error:
        say(False, str(error))
        return 1
    h = short_hash(raw)
    say(h == info.get("hash"), f"hash del manifest {h} {'=' if h == info.get('hash') else '≠'} /oph/info {info.get('hash')}")
    etag = (hd.get("ETag") or "").strip('"')
    say(etag == h, f"ETag {etag or '—'}")
    st, _, _ = http(base + "/oph/manifest.json", {"If-None-Match": f'"{h}"'})
    say(st == 304, f"If-None-Match → {st}")
    try:
        m = json.loads(raw)
        print(f"  manifest {m.get('id')} rev {m.get('rev')} · {len(m.get('settings', []))} ajustes · {len(m.get('actions', []))} acciones")
        if a.device:
            local, _ = load_manifest(a.device)
            say(compact(local) == raw, "coincide con el manifest del repo")
        if "icon" in m:
            st, _, icon = http(base + m["icon"]["path"])
            say(st == 200 and hashlib.sha256(icon).hexdigest() == m["icon"]["sha256"], f"icono → {st} · {len(icon)} B · sha256")
    except ValueError:
        say(False, "el manifest no es JSON válido")
    print("OK" if not fails else f"{fails} fallos")
    return 1 if fails else 0


# ───────────────────────── probe-ble ─────────────────────────

def cmd_probe_ble(a):
    try:
        import asyncio
        from bleak import BleakClient, BleakScanner
    except ImportError:
        print("Necesita bleak: pip install bleak")
        return 2
    local = load_manifest(a.device)[0] if a.device else None

    async def main():
        dev = await BleakScanner.find_device_by_filter(lambda d, ad: (d.name or "").startswith(a.name), timeout=10)
        if not dev:
            print(f"{FAIL} no se encuentra ningún equipo «{a.name}…»")
            return 1
        print(f"{OK} {dev.name} ({dev.address})")
        ble = (local or {}).get("transports", {}).get("ble", {})
        cmd_uuid = a.command or ble.get("command")
        rsp_uuid = a.response or ble.get("response")
        if not (cmd_uuid and rsp_uuid):
            print("Faltan UUIDs: pasa --device o --command/--response")
            return 2
        buf, lines = bytearray(), asyncio.Queue()

        def on_notify(_, data):
            buf.extend(data)
            if len(buf) > 4096:
                buf.clear()
                return
            while b"\n" in buf:
                i = buf.index(b"\n")
                lines.put_nowait(bytes(buf[:i]))
                del buf[:i + 1]

        async def ask(obj):
            await client.write_gatt_char(cmd_uuid, json.dumps(obj).encode(), response=True)
            while True:
                r = json.loads(await asyncio.wait_for(lines.get(), 5))
                if r.get("cmd") == obj["cmd"]:
                    return r

        async with BleakClient(dev) as client:
            await client.start_notify(rsp_uuid, on_notify)
            info = await ask({"cmd": "oph.info"})
            print(f"{OK} oph.info → {info}")
            data, off, total, encoding = b"", 0, None, None
            started = asyncio.get_running_loop().time()
            while total is None or off < total:
                if asyncio.get_running_loop().time() - started > 30:
                    raise ValueError("manifest transfer timeout")
                r = await ask({"cmd": "oph.get", "res": "manifest", "off": off, "len": 512})
                if "error" in r:
                    print(f"{FAIL} oph.get → {r['error']}")
                    return 1
                if (r.get("off") != off or r.get("res") != "manifest" or
                    r.get("sha256") != info.get("sha256") or
                    not isinstance(r.get("total"), int) or not 0 < r["total"] <= LIMIT or
                    (total is not None and (total != r["total"] or encoding != r.get("enc")))):
                    raise ValueError("inconsistent manifest chunk")
                total, encoding = r["total"], r.get("enc")
                if not isinstance(r.get("d"), str) or len(r["d"]) > 684:
                    raise ValueError("invalid base64 size")
                chunk = base64.b64decode(r["d"], validate=True)
                if not chunk or len(chunk) > 512 or off + len(chunk) > total:
                    raise ValueError("invalid chunk progress")
                data, off = data + chunk, off + len(chunk)
            raw = decode_resource(data, encoding, info.get("sha256"))
            h = short_hash(raw)
            print(f"{OK if h == info['hash'] else FAIL} {total} B en {-(-total // 512)} trozos · hash {h}")
            r = await ask({"cmd": "oph.get", "res": "manifest", "off": total + 1})
            print(f"{OK if r.get('error') == 'range' else FAIL} off > total → {r.get('error')}")
            if local:
                print(f"{OK if compact(local) == raw else FAIL} coincide con el manifest del repo")
        return 0

    try:
        return asyncio.run(asyncio.wait_for(main(), 60))
    except (ValueError, TimeoutError) as error:
        print(f"{FAIL} {error}")
        return 1


# ───────────────────────── main ─────────────────────────

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan"); s.add_argument("project"); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("draft"); s.add_argument("project"); s.add_argument("--id", required=True)
    s.add_argument("--name", required=True); s.add_argument("--category", choices=["fcu", "accessory", "remote"], required=True)
    s.add_argument("--vendor", default="Sychev-Lab"); s.add_argument("--langs", default="es,en")
    s.add_argument("--out", required=True); s.set_defaults(fn=cmd_draft)

    s = sub.add_parser("generate"); s.add_argument("--catalog", required=True); s.add_argument("--out", required=True)
    s.add_argument("--fw"); s.add_argument("--icon"); s.add_argument("--langs", default="es,en")
    s.set_defaults(fn=cmd_generate)

    s = sub.add_parser("validate"); s.add_argument("manifests", nargs="+"); s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("assets"); s.add_argument("device"); s.add_argument("--project")
    s.add_argument("--mode", choices=["header", "littlefs", "both"], default="header"); s.add_argument("--header")
    s.set_defaults(fn=cmd_assets)

    s = sub.add_parser("check"); s.add_argument("project"); s.add_argument("--device", required=True)
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("probe"); s.add_argument("--host", default="192.168.1.1"); s.add_argument("--device")
    s.set_defaults(fn=cmd_probe)

    s = sub.add_parser("probe-ble"); s.add_argument("--name", required=True); s.add_argument("--device")
    s.add_argument("--command"); s.add_argument("--response"); s.set_defaults(fn=cmd_probe_ble)

    a = ap.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
