# Equipos OPH

Una carpeta por equipo con lo que el firmware **sirve tal cual**:

| Archivo | Qué es |
|---|---|
| `manifest.json` | Manifest legible (se revisa en los PR). Generado del catálogo, **no se edita a mano** |
| `manifest.min.json` | Los bytes exactos que sirve el equipo; el `hash` OPH es el SHA-256 de este archivo |
| `icon.png` | Icono del equipo (96 px, ≤ 8 KB) que se sirve en `/oph/icon.png` y por `oph.get res=icon` |

| Equipo | Estado OPH | Ajustes · acciones | Manifest · gzip |
|---|---|---|---|
| [hatBlat](hatBlat) | archivos listos, falta firmware | 32 · 17 | 17,6 KB · 4,4 KB |
| [ThermalShield-Cyclope](ThermalShield-Cyclope) | archivos listos, falta firmware | 10 · 9 | 7,7 KB · 2,1 KB |

## Regenerar

```bash
C=../../catalog/v1/devices   # desde apps/OpenProtocol-HPA dentro de hpa-commander
python3 tools/catalog_to_manifest.py $C/open-hpa-v3-hatblat/device.json --fw 3.0.0 \
  --icon devices/hatBlat/icon.png --pretty -o devices/hatBlat/manifest.json
python3 tools/catalog_to_manifest.py $C/thermalshield/device.json --fw 2.0.0 \
  --icon devices/ThermalShield-Cyclope/icon.png --pretty -o devices/ThermalShield-Cyclope/manifest.json
python3 tools/validate_manifest.py devices/*/manifest.json
python3 tools/embed_header.py devices/hatBlat -o ../hpa-fcu-open-hpa-v3-hatBlat/firmware/src/oph_assets.h
python3 tools/embed_header.py devices/ThermalShield-Cyclope -o ../thermal-camera-js-mini256-9-wifi/src/oph_assets.h
```

Cómo implementarlo en el firmware: [`../IMPLEMENTING.md`](../IMPLEMENTING.md).
