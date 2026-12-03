---
name: oph
description: OpenProtocol-HPA (OPH) toolkit. Use when the user wants to generate, validate or update an OPH manifest (the self-description JSON + icon a device serves), create one from an existing firmware project or from the HPA Commander catalog, add OPH to a firmware (WiFi routes /oph/*, BLE commands oph.info/oph.get, assets in PROGMEM header or LittleFS), check that a firmware conforms, or probe a live device over WiFi/BLE. Triggers: "OPH", "open protocol", "manifest del equipo", "oph_assets", "/oph/manifest.json", "oph.get".
---

# OPH — OpenProtocol-HPA

Toolkit to produce and verify everything a device needs to speak OPH. Spec: `SPEC.md` · firmware guide: `IMPLEMENTING.md` (both at the repo root, two levels above this skill).

Everything runs through one CLI (stdlib only):

```bash
OPH=<repo OpenProtocol-HPA>/skill/oph/scripts/oph.py
python3 $OPH --help
```

| Subcommand | What it does |
|---|---|
| `scan <project>` | Firmware report: PlatformIO envs, `src_dir`/`data_dir`, web server (async/sync), BLE stack, routes, commands, JSON keys, existing OPH pieces |
| `draft <project> --id --name --category --out <dir>` | Draft manifest from the code; leaves `_todo` fields that YOU must fill by reading the handlers |
| `generate --catalog <device.json> --out <dir> [--fw] [--icon]` | Manifest from the HPA Commander catalog (preferred for Sychev-Lab devices); resizes/compresses the icon to 96 px ≤ 8 KB |
| `validate <dir or manifest>` | Schema + size limits + internal coherence + leftover `_todo` + icon hash |
| `assets <dir> --project <p> --mode header\|littlefs\|both` | Writes `oph_assets.h` into `src_dir` and/or `data_dir/oph/{manifest.json.gz,info.json,icon.png}` |
| `check <project> --device <dir>` | Static conformance: OPH routes, BLE commands, assets present and up to date, header included, LittleFS mounted, every manifest command exists in the code |
| `probe --host <ip> [--device <dir>]` | Live WiFi test: `/oph/info`, manifest, hash, ETag, 304, icon |
| `probe-ble --name <prefix> [--device <dir>]` | Live BLE test (needs `pip install bleak`) |

Reusable firmware code is in `snippets/` — see `references/snippets.md` for which one to use.

## Workflow

Ask before deciding. Use **AskUserQuestion, one question at a time**, only for what you cannot infer from `scan`. The full question bank with defaults is in `references/decisions.md`.

### 1. Locate and scan

1. Identify the firmware project (folder with `platformio.ini`) and the OPH repo (`devices/`, `tools/`). If not obvious, ask.
2. Run `scan`. Summarise to the user in 3–5 lines: server type, BLE stack, filesystem, whether OPH already exists.

### 2. Decide (ask only what is open)

- **Source of the manifest**: catalog `device.json` (default when it exists) · draft from the code · edit an existing `devices/<Equipo>/manifest.json`.
- **Asset storage**: PROGMEM header (default: works without uploading FS, survives OTA) · LittleFS (`uploadfs`; lighter firmware, update without recompiling) · both.
- **Transports**: WiFi, BLE or both — default to whatever `scan` found.
- **Languages** (default `es,en`), **icon** source, **firmware version** for `fw`.
- **Scope**: only generate files · also patch the firmware · also build/flash and probe. Never flash without explicit confirmation (use the `esp-flash` skill if available).

### 3. Generate

- From catalog: `generate --catalog ... --out devices/<Equipo> --fw X --icon <png>`.
- From code: `draft ...`, then **read each command handler** in the firmware and fill every `_todo`: real type, `min`/`max`/`step`/`unit`, status key, readable labels in each language, `danger` (`liveFire` for anything that fires, `destructive` for resets/erase). Delete the `_todo` keys. Never invent ranges: if the handler does not clamp, say so and ask.
- Run `validate` until it prints `OK` with no `_todo`.

### 4. Package

`assets devices/<Equipo> --project <firmware> --mode <decision>`. For automatic regeneration offer the PlatformIO pre-script (`snippets/platformio_oph_prebuild.py`).

### 5. Integrate (only if the user asked)

Pick snippets per `references/snippets.md`, adapt names to the project's style, and wire:
- `ophRoutes(server)` before `server.begin()`; for LittleFS, `LittleFS.begin()` + `ophBegin()` in `setup()` and `board_build.filesystem = littlefs`.
- `ophHandle(in, out)` in the BLE (and WebSocket) command dispatcher; add `oph.*` to the read-only commands of `auth`.
- `ophAnnounce(doc)` in `ping` / `/api/info`.
Keep OPH work off the fire path (never in the trigger ISR).

### 6. Verify

1. `check <project> --device devices/<Equipo>` → must end in `OK`.
2. Build the firmware env(s) the user uses (`pio run -e <env>`).
3. If a device is reachable and the user agrees: `probe --host 192.168.1.1 --device devices/<Equipo>` and/or `probe-ble`.
4. Report faithfully: what passed, what failed with output, what was not tested (e.g. no hardware).

### 7. Close

- Bump `rev` in the catalog `device.json` when settings/actions changed, regenerate, re-run `check`.
- Remind the checklist in `IMPLEMENTING.md` §7 for things only hardware can prove.
- Commit in the OPH repo and in the firmware repo separately if the user's rules say so.

## Rules

- The manifest is generated, never hand-edited, for devices that exist in the catalog.
- Size limits: manifest ≤ 32 KB, icon ≤ 8 KB 64–128 px, ≤ 64 settings, ≤ 32 actions.
- OPH endpoints are read-only and need no auth; every write command still needs auth and range checks **in the firmware**.
- Manifests never contain URLs to other hosts or firmware download locations.
