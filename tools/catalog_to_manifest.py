#!/usr/bin/env python3
"""Genera un manifest OPH a partir de un device.json del catálogo de HPA Commander.

    python3 tools/catalog_to_manifest.py <device.json> [-o manifest.json] [--langs es,en]
                                         [--fw 3.1.0] [--icon icon.png]
"""
import argparse
import hashlib
import json
import pathlib
import sys

DANGER = {None: None, "liveFire": "liveFire", "destructive": "destructive", "caution": "caution"}
ROLES = None  # se copian todos; el cliente ignora los que no conoce


def text(value, langs):
    """LocalizedText del catálogo → solo los idiomas pedidos (cadena si queda uno)."""
    if not isinstance(value, dict):
        return value
    out = {l: value[l] for l in langs if l in value}
    if not out:
        out = {k: v for k, v in list(value.items())[:1]}
    return next(iter(out.values())) if len(out) == 1 else out


def command(cmd):
    return cmd  # mismo formato y plantillas que el catálogo


def convert(dev, langs, fw=None, icon=None):
    m = {
        "oph": 1,
        "id": dev["id"],
        "rev": dev["revision"],
        "name": dev["name"],
        "vendor": dev.get("manufacturer"),
        "category": dev["category"],
    }
    if fw:
        m["fw"] = fw
    m["langs"] = langs
    if icon:
        data = pathlib.Path(icon).read_bytes()
        px = int.from_bytes(data[16:20], "big")  # ancho en la cabecera IHDR del PNG
        m["icon"] = {"path": "/oph/icon.png", "px": px, "sha256": hashlib.sha256(data).hexdigest()}

    tr = dev.get("transports", {})
    t = {}
    if "ble" in tr:
        b = tr["ble"]; ch = b.get("characteristics", {})
        t["ble"] = {k: v for k, v in {
            "service": b.get("service"),
            "command": ch.get("command", {}).get("uuid"),
            "response": ch.get("response", {}).get("uuid"),
            "events": ch.get("events", {}).get("uuid"),
            "mtu": b.get("preferredMTU"),
        }.items() if v}
    if "wifi" in tr:
        w = tr["wifi"]
        t["wifi"] = {k: v for k, v in {
            "ssidPrefix": w.get("ssidPrefix"),
            "host": w.get("host"),
            "mdns": w.get("mdnsHost"),
        }.items() if v}
    if t:
        m["transports"] = t

    if a := dev.get("auth"):
        m["auth"] = {k: v for k, v in {
            "cmd": a.get("command"), "args": a.get("params"), "ok": a.get("okResponse"),
            "readOnly": sorted(set(a.get("readOnlyCommands", [])) | {"oph.info", "oph.get"}),
        }.items() if v is not None}

    if st := dev.get("status"):
        fields = []
        for f in st.get("fields", []):
            o = {"key": f["key"], "type": f["type"]}
            for k in ("enum", "unit"):
                if k in f: o[k] = f[k]
            if f.get("role"): o["role"] = f["role"]
            if "label" in f: o["label"] = text(f["label"], langs)
            fields.append(o)
        m["status"] = {"cmd": "status", "reply": st.get("responseCmd"), "fields": fields}

    used_enums = {s.get("enum") for s in dev.get("settings", [])} | {f.get("enum") for f in dev.get("status", {}).get("fields", [])}
    used_enums |= {p.get("enum") for a in dev.get("actions", []) for p in a.get("params", [])}
    enums = {}
    for name, values in (dev.get("enums") or {}).items():
        if name not in used_enums:
            continue
        enums[name] = [{"v": e["value"], "k": e.get("key"), **({"label": text(e["label"], langs)} if "label" in e else {})}
                       for e in values]
    if enums:
        m["enums"] = enums

    groups = [{"key": g["key"], "label": text(g["label"], langs), **({"icon": g["icon"]} if g.get("icon") else {})}
              for g in dev.get("settingGroups", [])]
    if groups:
        m["groups"] = groups

    settings = []
    for s in dev.get("settings", []):
        o = {"key": s["key"], "group": s["group"], "type": s["type"], "label": text(s["label"], langs),
             "status": s["statusKey"], "cmd": command(s["command"])}
        for k in ("enum", "min", "max", "step", "scale", "unit", "scope", "allowZero"):
            if k in s: o[k] = s[k]
        if s["type"] in ("int", "float") and ("min" not in o or "max" not in o):
            print(f"  ! {s['key']}: numérico sin min/max, se omite", file=sys.stderr)
            continue
        settings.append(o)
    if settings:
        m["settings"] = settings

    actions = []
    for a in dev.get("actions", []):
        o = {"key": a["key"], "label": text(a["label"], langs), "cmd": command(a["command"])}
        if DANGER.get(a.get("danger")): o["danger"] = DANGER[a["danger"]]
        elif a.get("danger"): o["danger"] = "caution"
        if a.get("requires"): o["requires"] = a["requires"]
        if a.get("confirm"): o["confirm"] = True
        if a.get("readOnly"): o["readOnly"] = True
        if a.get("params"):
            o["params"] = [{k: (text(v, langs) if k == "label" else v) for k, v in p.items()} for p in a["params"]]
        actions.append(o)
    if actions:
        m["actions"] = actions
    return {k: v for k, v in m.items() if v is not None}


def dumps(m):
    return json.dumps(m, ensure_ascii=False, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("device")
    ap.add_argument("-o", "--out")
    ap.add_argument("--langs", default="es,en")
    ap.add_argument("--fw")
    ap.add_argument("--icon")
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()
    dev = json.loads(pathlib.Path(args.device).read_text())
    m = convert(dev, args.langs.split(","), args.fw, args.icon)
    raw = json.dumps(m, ensure_ascii=False, indent=2) if args.pretty else dumps(m)
    if args.out:
        pathlib.Path(args.out).write_text(raw + "\n")
    else:
        print(raw)
    compact = dumps(m).encode()
    print(f"{m['id']}: {len(compact)} B, hash {hashlib.sha256(compact).hexdigest()[:16]}", file=sys.stderr)


if __name__ == "__main__":
    main()
