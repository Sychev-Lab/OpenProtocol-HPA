#!/usr/bin/env python3
"""Empaqueta el manifest (compacto + gzip) y el icono de un equipo en un header C para el firmware.

    python3 tools/embed_header.py devices/hatBlat -o ../hpa-fcu-open-hpa-v3-hatBlat/firmware/src/oph_assets.h

Escribe también devices/<equipo>/manifest.min.json: los bytes exactos que sirve el equipo
(el `hash` OPH se calcula sobre ellos).
"""
import argparse
import gzip
import hashlib
import json
import pathlib


def c_array(name, data):
    rows = [", ".join(f"0x{b:02x}" for b in data[i:i + 16]) for i in range(0, len(data), 16)]
    body = ",\n  ".join(rows)
    return f"static const uint8_t {name}[] PROGMEM = {{\n  {body}\n}};\nstatic const size_t {name}_LEN = {len(data)};\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("device_dir")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    d = pathlib.Path(args.device_dir)
    from validate_manifest import check
    if not check(d / "manifest.json"):
        raise SystemExit("Manifest inválido: no se generan assets")
    m = json.loads((d / "manifest.json").read_text())
    if "icon" in m:
        icon_data = (d / "icon.png").read_bytes()
        width = int.from_bytes(icon_data[16:20], "big")
        height = int.from_bytes(icon_data[20:24], "big")
        if (len(icon_data) > 8192 or icon_data[:8] != b"\x89PNG\r\n\x1a\n" or
            not 64 <= width <= 128 or width != height or width != m["icon"].get("px", width) or
            hashlib.sha256(icon_data).hexdigest() != m["icon"]["sha256"]):
            raise SystemExit("Icono inválido: dimensiones, tamaño o SHA-256")
    raw = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()
    (d / "manifest.min.json").write_bytes(raw)
    gz = gzip.compress(raw, 9, mtime=0)  # mtime=0 → mismo .h en cada build
    digest = hashlib.sha256(raw).hexdigest()
    parts = [
        "// Generado por OpenProtocol-HPA/tools/embed_header.py — no editar a mano.",
        "#pragma once",
        "#include <Arduino.h>",
        "",
        f'#define OPH_VERSION 1',
        f'#define OPH_ID "{m["id"]}"',
        f'#define OPH_REV {m["rev"]}',
        f'#define OPH_HASH "{digest[:16]}"',
        f'#define OPH_SHA256 "{digest}"',
        f"#define OPH_MANIFEST_RAW_LEN {len(raw)}",
        "#define OPH_INFO_JSON " + json.dumps(json.dumps({"oph": 1, "id": m["id"], "rev": m["rev"], "hash": digest[:16], "sha256": digest},
                                                          separators=(",", ":"))),
        "",
        "// Manifest comprimido (Content-Encoding: gzip / \"enc\":\"gzip\")",
        c_array("OPH_MANIFEST_GZ", gz),
    ]
    icon = d / "icon.png"
    if icon.exists():
        parts += ["#define OPH_HAS_ICON 1", f'#define OPH_ICON_SHA256 "{hashlib.sha256(icon.read_bytes()).hexdigest()}"', "// Icono PNG (GET /oph/icon.png · oph.get res=icon)", c_array("OPH_ICON_PNG", icon.read_bytes())]
    pathlib.Path(args.out).write_text("\n".join(parts) + "\n")
    print(f"{args.out}: manifest {len(raw)} B → gzip {len(gz)} B · hash {digest[:16]}"
          + (f" · icono {icon.stat().st_size} B" if icon.exists() else ""))


if __name__ == "__main__":
    main()
