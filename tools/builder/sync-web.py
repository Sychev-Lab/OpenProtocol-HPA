"""Generate standalone static builder assets for the open-hpa.com repository."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCHEMA = ROOT / "schema/manifest.schema.json"
# Solo válido en el checkout del monorepo; fuera de él hay que pasar --destination.
DEFAULT_DESTINATION = ROOT.parent / "open-hpa_com/public/oph-builder"


def assets():
    html = (HERE / "index.html").read_bytes()
    html = html.replace(b'<body>', b'<body data-mode="static">')
    html = html.replace(b'href="/style.css"', b'href="./style.css"')
    html = html.replace(b'src="/app.js"', b'src="./app.js"')
    html = html.replace(b'href="/api/schema"', b'href="./manifest.schema.json"')
    yield "index.html", html
    for name in ("app.js", "style.css", "i18n.js", "browser-check.js", "validation-worker.js"):
        yield name, (HERE / name).read_bytes()
    for path in sorted((HERE / "locales").glob("*.json")):
        yield "locales/" + path.name, path.read_bytes()
    yield "manifest.schema.json", SCHEMA.read_bytes()
    for name, path in {
        "thermalshield": ROOT / "devices/ThermalShield-Cyclope/manifest.json",
        "hatblat": ROOT / "devices/hatBlat/manifest.json",
        "lcd": ROOT / "examples/universal-lcd.manifest.json",
    }.items():
        yield f"examples/{name}.json", path.read_bytes()
    sources = {}
    for path in (HERE / "validation.py", ROOT / "tools/linter/lint.py", ROOT / "tools/validate_manifest.py", SCHEMA):
        sources[f"/oph/{path.relative_to(ROOT).as_posix()}"] = path.read_text(encoding="utf-8")
    bundle = json.dumps(sources, ensure_ascii=False, indent=2) + "\n"
    yield "validator-sources.json", bundle.encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=DEFAULT_DESTINATION, help="donde escribir los activos")
    parser.add_argument("--check", action="store_true", help="Fail if generated files differ")
    args = parser.parse_args()
    changed = []
    for name, content in assets():
        path = args.destination / name
        if not path.is_file() or path.read_bytes() != content:
            changed.append(name)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    if args.check and changed:
        parser.exit(1, "Activos del builder desactualizados: " + ", ".join(changed) + "\n")


if __name__ == "__main__":
    main()
