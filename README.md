# OpenProtocol-HPA (OPH)

**English** · [Español](README.es.md)

A **lightweight, open** protocol that lets an HPA device (FCU, thermal camera, remote…) **describe itself**: what it is, how to talk to it, what can be read, what can be adjusted, and within which limits. From that description —the **manifest**— HPA Commander (iOS, Android, Apple Watch) and the Universal LCD **build the settings menu on their own**, without knowing the device in advance.

That is what justifies the "Open" in Open-HPA: any manufacturer or maker can ship a compatible device by serving a manifest, without waiting for a new app release.

> The device serves a small JSON (`manifest`) over **WiFi** (`GET /oph/manifest.json`) and over **Bluetooth** (the `oph.get` command on the command channel it already has), plus an optional **icon**. The app validates it, caches it by hash, and renders the settings with fixed widgets (switch, list, number, button).

## Format limits

| Field | Limit |
|---|---|
| Compact manifest | ≤ 32,768 bytes |
| Icon | PNG 64–128 px, square, ≤ 8,192 bytes |
| Settings | ≤ 64 |
| Actions | ≤ 32 |

## Getting started with your own device

1. Write the manifest. `schema/manifest.schema.json` is the executable norm; [`SPEC.md`](SPEC.md) describes transport, format and security.
2. Validate it and check its real weight:

   ```bash
   python3 tools/validate_manifest.py path/to/manifest.json
   python3 tools/linter/lint.py path/to/manifest.json --package
   ```

3. Edit it with visual help: the [builder](tools/builder/README.md) starts a local editor with a mobile menu preview and the same checker.

   ```bash
   python3 tools/builder/server.py
   ```

4. Serve the manifest from your firmware over WiFi and BLE. [`IMPLEMENTING.md`](IMPLEMENTING.md) has the code and the checklist.
5. Publish the entry so HPA Commander knows the device: open an issue or a PR with the `manifest.json` and the icon. The app's catalog is the source of trust for now; loading generic manifests from the app is still under development.

Apps: [App Store](https://apps.apple.com/us/app/beatplay/id6822731284) · [Google Play](https://play.google.com/store/apps/details?id=xyz.sychev.hpacommander)

## Tools

Everything is Python 3 with no dependencies beyond `jsonschema` (`python3 -m pip install jsonschema`).

| Tool | What it does |
|---|---|
| [`tools/validate_manifest.py`](tools/validate_manifest.py) | Validates schema, size limits and security rules of a manifest |
| [`tools/linter/`](tools/linter/README.md) | Extra checks: status references, enums, out-of-context templates, package consistency (bytes, SHA-256, icon) |
| [`tools/builder/`](tools/builder/README.md) | Web manifest editor with validation and preview; `server.py` to use it locally, `sync-web.py` to generate the open-hpa.com assets |
| [`tools/catalog_to_manifest.py`](tools/catalog_to_manifest.py) | Generates the manifest from an HPA Commander catalog `device.json` |
| [`tools/embed_header.py`](tools/embed_header.py) | Generates `oph_assets.h` (gzipped manifest + icon + hash) for firmware |
| [`skill/oph/`](skill/oph/README.md) | `/oph` skill for Claude Code: generates, validates, packages, integrates and tests OPH in a firmware |

Skill shortcuts, with example paths (replace `my-device` and `my-firmware` with your own):

```bash
OPH=skill/oph/scripts/oph.py
python3 $OPH scan     ../my-firmware                        # which OPH routes and commands already exist in the code
python3 $OPH draft    ../my-firmware --id my-device --name "My Device" --category fcu \
                      --out devices/my-device              # manifest draft from that firmware (writes <out>/manifest.json)
python3 $OPH validate devices/my-device/manifest.json       # does it pass schema and limits?
python3 $OPH check    ../my-firmware --device devices/my-device   # does the firmware honor the manifest?
python3 $OPH assets   devices/my-device --project ../my-firmware --mode header
python3 $OPH probe    --host 192.168.4.1 --device devices/my-device      # device powered on, over WiFi
python3 $OPH probe-ble --name "MY-DEVICE" --device devices/my-device     # device powered on, over BLE
```

Repository tests:

```bash
python3 -m unittest discover -s tests -v
```

## Documentation

| Document | For whom |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Overview: pieces, WiFi/BLE/LCD flows, trust, decisions |
| [`SPEC.md`](SPEC.md) | The standard, for implementing clients or devices |
| [`IMPLEMENTING.md`](IMPLEMENTING.md) | Firmware: step by step, code and checklist |
| [`devices/README.md`](devices/README.md) | What each device serves and how to regenerate it |
| [`tools/builder/README.md`](tools/builder/README.md) | Manifest editor |
| [`tools/linter/README.md`](tools/linter/README.md) | Consistency checker |
| [`skill/oph/README.md`](skill/oph/README.md) | Install and use the skill |

## Contents

| Path | What it is |
|---|---|
| `SPEC.md` | The specification: transport, format, menus, security, versions |
| `schema/manifest.schema.json` | JSON Schema for the manifest |
| `devices/` | What each device serves: `manifest.json`, `manifest.min.json` and `icon.png` |
| `examples/` | Third-party device example manifests |
| `tools/` | Validator, linter, builder and generators |
| `tests/` | Conformance, linter and builder tests (`unittest`) |
| `skill/oph/` | Claude Code skill |

## Relationship with the HPA Commander catalog

The catalog is the **rich** entry —descriptions, guides, firmware, photos— and the source of trust for OTA. The manifest is the **operational minimum** that lives on the device itself:

- Device **in the catalog** → the app uses the catalog; the manifest is there to detect the exact firmware revision and warn when the two disagree.
- Device **outside the catalog** → a manifest with no established trust is limited to read-only: no settings, no actions, no OTA. A known ID does not authenticate the device.

## Scope

The specification, schema, validator, linter, builder and skill live in this repository and run deterministically. The profiles in `devices/` describe Sychev-Lab devices in testing phase: **no device is certified** yet, and on-board testing of the WiFi and BLE flows is still open. A `v0.1` is not a conformance claim: a device's conformance is measured with `python3 -m unittest discover -s tests` and with `tools/linter/lint.py --package` on its own package.

## Contributing

Any contribution must keep attribution and license: if you modify a file in this repository and distribute that version, you also publish the modified version under MPL-2.0. New device manifests come in as `devices/<device>/` regenerated with the repo tools, not hand-written.

## License and citation

The code and documents in this repository are under the **Mozilla Public License 2.0** ([`LICENSE`](LICENSE)): you keep attribution, and if you modify a repo file and distribute that version, you publish the changes under the same license. Linking to or copying the protocol into your own firmware does not force you to open that firmware.

If you use OpenProtocol-HPA in citable work, the record is in [`CITATION.cff`](CITATION.cff).

## Links

- HPA Commander: [App Store](https://apps.apple.com/us/app/beatplay/id6822731284) · [Google Play](https://play.google.com/store/apps/details?id=xyz.sychev.hpacommander)
- Kits, 3D models and tutorials: [sychev.xyz/lab](https://sychev.xyz/lab) — the lab's software page will link the builder, linter and skill soon.
- Protocol website: [open-hpa.com](https://open-hpa.com)
