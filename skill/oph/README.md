# Skill `oph` para Claude Code

Paquete para generar, validar, empaquetar e integrar OpenProtocol-HPA en un firmware, y probarlo en el equipo.

```
skill/oph/
├── SKILL.md                 ← instrucciones que lee Claude (flujo + preguntas)
├── scripts/oph.py           ← CLI: scan · draft · generate · validate · assets · check · probe · probe-ble
├── snippets/                ← código C++ listo para pegar (compilado y probado en ESP32-C3)
└── references/
    ├── decisions.md         ← preguntas al usuario con la opción recomendada
    └── snippets.md          ← qué snippet usar y dónde engancharlo en cada firmware
```

## Instalar

El skill ya funciona al abrir Claude Code **dentro de este repo** (`.claude/skills/oph` es un enlace a `skill/oph`).

Para tenerlo en otro proyecto (p. ej. `hpa-commander` o el repo de un firmware):

```bash
# solo en ese proyecto
ln -s <ruta>/OpenProtocol-HPA/skill/oph <proyecto>/.claude/skills/oph
# o para todos tus proyectos
ln -s <ruta>/OpenProtocol-HPA/skill/oph ~/.claude/skills/oph
```

Usa un enlace (no copia): los scripts buscan `tools/` y `devices/` del repo OPH a partir de su ruta real.

## Usar

En Claude Code escribe `/oph` o pídelo con tus palabras:

- «Genera el manifest OPH del hatBlat desde el catálogo y valídalo»
- «Crea el manifest OPH del universal-lcd a partir de su código»
- «Añade OPH al firmware del ThermalShield con LittleFS»
- «Comprueba que el hatBlat cumple OPH»
- «Prueba el equipo conectado por WiFi en 192.168.1.1»

Claude escanea el proyecto, te pregunta **una cosa cada vez** lo que no pueda deducir (origen del manifest, header o LittleFS, transportes, idiomas, icono, hasta dónde llegar) y ejecuta el flujo de `SKILL.md`.

## Sin Claude

```bash
OPH=skill/oph/scripts/oph.py
python3 $OPH scan ../hpa-fcu-open-hpa-v3-hatBlat
python3 $OPH generate --catalog ../../catalog/v1/devices/thermalshield/device.json \
        --fw 2.0.0 --icon ../../catalog/v1/devices/thermalshield/media/icon.png --out devices/ThermalShield-Cyclope
python3 $OPH validate devices/ThermalShield-Cyclope
python3 $OPH assets devices/ThermalShield-Cyclope --project ../thermal-camera-js-mini256-9-wifi --mode header
python3 $OPH check ../thermal-camera-js-mini256-9-wifi --device devices/ThermalShield-Cyclope
python3 $OPH probe --host 192.168.1.1 --device devices/ThermalShield-Cyclope
```

`check` devuelve código 1 si hay fallos: sirve también para CI.
