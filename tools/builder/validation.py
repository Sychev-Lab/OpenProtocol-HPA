"""Shared document validation for the local server and the web builder."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "linter"))
from lint import MAX_BYTES, lint_manifest


def validate(raw, messages=None):
    catalog = messages or {}

    def translate(key, default, /, **params):
        return catalog.get(key, default).format(**params)

    def reject_constant(token):
        raise ValueError(translate("invalidNumber", "{token} no es un número JSON válido", token=token))

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(translate("duplicateKey", "Clave JSON duplicada: {key}", key=key))
            result[key] = value
        return result

    try:
        # Keep the JSON text from the browser intact until duplicate-key validation.
        manifest = json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_object)
        compact = json.dumps(manifest, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        pretty = json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        encoded = compact.encode("utf-8")
    except json.JSONDecodeError as error:
        diagnostics = translate("invalidSyntax", "JSON no válido en la línea {line}, columna {column}.",
                                line=error.lineno, column=error.colno)
        return {"ok": False, "parseError": True, "diagnostics": diagnostics}
    except UnicodeError:
        diagnostics = translate("invalidEncoding", "El documento JSON tiene una codificación no válida.")
        return {"ok": False, "parseError": True, "diagnostics": diagnostics}
    except RecursionError:
        diagnostics = translate("tooNested", "El documento JSON tiene demasiados niveles de anidación.")
        return {"ok": False, "parseError": True, "diagnostics": diagnostics}
    except ValueError as error:
        return {"ok": False, "parseError": True, "diagnostics": str(error)}
    if len(encoded) > MAX_BYTES:
        diagnostics = translate("sizeLimit", "Manifest de {size} bytes. Máximo: {limit}.",
                                size=len(encoded), limit=MAX_BYTES)
        return {"ok": False, "diagnostics": diagnostics}

    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "manifest.json"
        path.write_bytes(encoded)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            valid = lint_manifest(path, translate=translate)
    diagnostics = output.getvalue().replace(str(path), "manifest.json").strip()
    if not valid:
        return {"ok": False, "diagnostics": diagnostics}
    return {
        "ok": True, "diagnostics": diagnostics, "bytes": len(encoded),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "compact": compact, "pretty": pretty,
    }
