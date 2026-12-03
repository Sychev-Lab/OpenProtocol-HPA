#!/usr/bin/env python3
"""Valida manifests OPH: schema, límites de tamaño (SPEC §7.2) y coherencia interna.

    python3 tools/validate_manifest.py examples/*.json
"""
import argparse
import gzip
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_BYTES = 32 * 1024
TEMPLATE = re.compile(r"^\$(value|password|status\.[A-Za-z0-9_]+|[A-Za-z0-9_]+)$")


def templates(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from templates(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from templates(v)
    elif isinstance(obj, str) and obj.startswith("$"):
        yield obj


def default_message(_key, message, /, **params):
    return message.format(**params)


def schema_message(error, translate):
    rule = error.validator
    key = {
        "required": "schemaRequired",
        "type": "schemaType",
        "const": "schemaConst",
        "enum": "schemaEnum",
        "pattern": "schemaPattern",
        "not": "schemaForbidden",
        "oneOf": "schemaOneOf",
    }.get(rule, "schemaConstraint")
    expected = error.validator_value
    if rule == "required":
        expected = [name for name in expected if name not in error.instance]
    return translate(
        key, "{detail}", detail=error.message, rule=rule,
        expected=json.dumps(expected, ensure_ascii=False),
        value=json.dumps(error.instance, ensure_ascii=False),
    )


def check(path, translate=default_message):
    errors = []
    m = json.loads(pathlib.Path(path).read_text())
    try:
        import jsonschema
        schema = json.loads((ROOT / "schema/manifest.schema.json").read_text())
        for e in jsonschema.Draft202012Validator(schema).iter_errors(m):
            errors.append(f"schema: {'/'.join(map(str, e.path))}: {schema_message(e, translate)}")
    except ImportError:
        print("ERROR: jsonschema es obligatorio: pip install jsonschema")
        return False

    if errors:
        for error in dict.fromkeys(errors): print("  ✗", error)
        return False

    raw = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()
    if len(raw) > MAX_BYTES:
        errors.append(translate("lintTooLarge", "tamaño {size} B > {limit} B", size=len(raw), limit=MAX_BYTES))

    groups = {g["key"] for g in m.get("groups", [])}
    enums = set(m.get("enums", {}))
    keys = set()
    for s in m.get("settings", []):
        if s["key"] in keys: errors.append(translate("lintDuplicateSetting", "ajuste duplicado {key}", key=s["key"]))
        keys.add(s["key"])
        if s["group"] not in groups: errors.append(f"{s['key']}: " + translate("lintUnknownGroup", "grupo «{group}» no existe", group=s["group"]))
        if s.get("enum") and s["enum"] not in enums: errors.append(f"{s['key']}: " + translate("lintUnknownEnum", "enum «{enum}» no existe", enum=s["enum"]))
        if "min" in s and "max" in s and s["min"] > s["max"]: errors.append(f"{s['key']}: min > max")
    for collection in (m.get("groups", []), m.get("actions", []), m.get("status", {}).get("fields", [])):
        names = [item["key"] for item in collection]
        if len(names) != len(set(names)): errors.append(translate("lintDuplicateKeys", "claves duplicadas en grupos/acciones/estado"))
    for s in m.get("settings", []):
        for t in templates(s["cmd"]):
            if t != "$value" and not t.startswith("$status."):
                errors.append(f"settings.{s['key']}: " + translate("lintUndeclaredTemplate", "plantilla {token} no declarada", token=t))
    for name, values in m.get("enums", {}).items():
        for field in ("v", "k"):
            present = [v[field] for v in values if v.get(field) is not None]
            if len(present) != len(set(present)): errors.append(f"enums.{name}: " + translate("lintDuplicateOption", "{field} duplicado", field=field))
    for a in m.get("actions", []):
        names = [p["name"] for p in a.get("params", [])]
        if len(names) != len(set(names)): errors.append(f"actions.{a['key']}: " + translate("lintDuplicateParameter", "parámetro duplicado"))
        for p in a.get("params", []):
            if p.get("enum") and p["enum"] not in enums: errors.append(f"actions.{a['key']}: " + translate("lintUnknownEnum", "enum «{enum}» no existe", enum=p["enum"]))
            if "min" in p and "max" in p and p["min"] > p["max"]: errors.append(f"acción {a['key']}: min > max")
        params = {p["name"] for p in a.get("params", [])}
        for t in templates(a["cmd"]):
            name = t[1:]
            if t != "$value" and not name.startswith("status.") and name not in params:
                errors.append(f"actions.{a['key']}: " + translate("lintTemplateParameter", "plantilla {token} sin parámetro", token=t))
    for t in templates([m.get("settings", []), m.get("actions", []), m.get("auth", {})]):
        if not TEMPLATE.match(t): errors.append(translate("lintInvalidTemplate", "plantilla no válida {token}", token=t))

    gz = len(gzip.compress(raw, 9))
    print(translate(
        "lintSummary",
        "{path}: {size} B · gzip {gzip} B · ~{chunks} trozos BLE de 512 B · "
        "hash {hash} · {settings} ajustes · {actions} acciones",
        path=path, size=len(raw), gzip=gz, chunks=-(-gz // 512),
        hash=hashlib.sha256(raw).hexdigest()[:16],
        settings=len(m.get("settings", [])), actions=len(m.get("actions", [])),
    ))
    for e in errors:
        print("  ✗", e)
    return not errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", nargs="+")
    args = parser.parse_args()
    try:
        ok = all([check(p) for p in args.manifests])
    except (ValueError, OSError) as error:
        parser.exit(1, f"ERROR: {error}\n")
    print("OK" if ok else "FALLOS")
    sys.exit(0 if ok else 1)
