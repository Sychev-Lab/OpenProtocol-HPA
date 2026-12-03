#!/usr/bin/env python3
"""Comprueba la coherencia de los manifests OPH: referencias, enums, plantillas y paquetes."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from validate_manifest import MAX_BYTES, check, default_message, templates


def references(manifest, translate=default_message):
    status = manifest.get("status", {})
    fields = status.get("fields", [])
    settings = manifest.get("settings", [])
    known = {item["key"] for item in fields} | {item["status"] for item in settings}
    enums = manifest.get("enums", {})
    actions = manifest.get("actions", [])

    if known and not all(status.get(key, "").strip() for key in ("cmd", "reply")):
        yield "status: " + translate("lintStatus", "se necesitan cmd y reply para interpretar el estado")

    typed = [(field, f"status.fields.{field['key']}") for field in fields]
    typed.extend((setting, f"settings.{setting['key']}") for setting in settings)
    typed.extend(
        (param, f"actions.{action['key']}.params.{param['name']}")
        for action in actions
        for param in action.get("params", [])
    )
    for item, path in typed:
        if item["type"] not in ("enum", "enumKey"):
            continue
        options = enums.get(item.get("enum"))
        if not options:
            yield f"{path}: " + translate("lintEmptyEnum", "enum ausente o vacío")
        elif item["type"] == "enumKey" and any("k" not in option for option in options):
            yield f"{path}: " + translate("lintEnumKey", "enumKey requiere k en cada opción")

    for collection, items in (("settings", settings), ("actions", actions)):
        for item in items:
            path = f"{collection}.{item['key']}"
            command = item["cmd"]
            if not command["cmd"].strip():
                yield f"{path}.cmd: " + translate("lintEmptyCommand", "comando vacío")
            allowed = {"$value"} if collection == "settings" else {
                "$" + param["name"] for param in item.get("params", [])
            }
            for token in templates(command.get("args", {})):
                if token.startswith("$status."):
                    if token.removeprefix("$status.") not in known:
                        yield f"{path}.cmd: " + translate("lintStatusReference", "referencia de estado sin declarar {token}", token=token)
                elif token not in allowed:
                    yield f"{path}.cmd: " + translate("lintTemplateContext", "plantilla fuera de contexto {token}", token=token)
            for condition in item.get("requires", {}):
                if condition.removeprefix("status.") not in known:
                    yield f"{path}.requires: " + translate("lintStatusReference", "referencia de estado sin declarar {token}", token=condition)


def package_errors(path, manifest, raw):
    compact = path.with_name("manifest.min.json")
    served_path = path
    served = raw
    if path.name == "manifest.json" and compact.is_file():
        served_path = compact
        served = compact.read_bytes()
        if json.loads(served) != manifest:
            yield f"{compact.name}: difiere de {path.name}"
    if len(served) > MAX_BYTES:
        yield f"{served_path.name}: ocupa {len(served)} bytes, supera {MAX_BYTES}"
    if "icon" in manifest:
        icon = path.with_name("icon.png").read_bytes()
        metadata = manifest["icon"]
        if len(icon) > 8 * 1024:
            yield "icon.png: supera 8192 bytes"
        if len(icon) < 33 or icon[:8] != b"\x89PNG\r\n\x1a\n" or icon[12:16] != b"IHDR":
            yield "icon.png: cabecera PNG inválida"
        else:
            width, height = struct.unpack(">II", icon[16:24])
            if not 64 <= width <= 128 or width != height or width != metadata.get("px", width):
                yield "icon.png: dimensiones inválidas o distintas de icon.px"
        if hashlib.sha256(icon).hexdigest() != metadata["sha256"]:
            yield "icon.png: SHA-256 distinto del manifest"


def lint_manifest(path, package=False, *, translate=default_message):
    try:
        raw = path.read_bytes()
        manifest = json.loads(raw)
        if not check(path, translate):
            return False
        errors = list(references(manifest, translate))
        if package:
            errors.extend(package_errors(path, manifest, raw))
        for error in errors:
            print(f"{path}: {error}", file=sys.stderr)
        return not errors
    except (OSError, ValueError) as error:
        print(f"{path}: {error}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", nargs="*", type=Path, help="manifests externos")
    parser.add_argument("--package", action="store_true", help="comprueba bytes y archivos adjuntos")
    args = parser.parse_args()
    defaults = not args.manifests
    valid = True

    paths = args.manifests
    if defaults:
        paths = sorted(ROOT.glob("devices/*/manifest.json")) + sorted(ROOT.glob("examples/*.json"))
        if not paths:
            parser.error("no hay manifests en devices/ ni examples/")
    for path in paths:
        valid = lint_manifest(path, package=defaults or args.package) and valid
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
