# OpenProtocol-HPA (OPH)

[English](README.md) · **Español**

Protocolo **ligero y abierto** para que un equipo HPA (FCU, cámara térmica, mando…) **se describa a sí mismo**: qué es, cómo se le habla, qué se puede leer, qué se puede ajustar y con qué límites. Con esa descripción —el **manifest**— HPA Commander (iOS, Android, Apple Watch) y el Universal LCD **montan el menú de ajustes solos**, sin conocer el equipo de antemano.

Es lo que justifica el «Open» de Open-HPA: cualquier fabricante o maker puede hacer un equipo compatible sirviendo un manifest, sin esperar a que se publique una app nueva.

> El equipo sirve un JSON pequeño (`manifest`) por **WiFi** (`GET /oph/manifest.json`) y por **Bluetooth** (comando `oph.get` en el canal de comandos que ya tiene), más un **icono** opcional. La app lo valida, lo cachea por hash y pinta los ajustes con widgets fijos (interruptor, lista, número, botón).

## Límites del formato

| Campo | Límite |
|---|---|
| Manifest compacto | ≤ 32 768 bytes |
| Icono | PNG 64–128 px, cuadrado, ≤ 8 192 bytes |
| Ajustes | ≤ 64 |
| Acciones | ≤ 32 |

## Empezar con tu propio equipo

1. Escribe el manifest. `schema/manifest.schema.json` es la norma ejecutable; [`SPEC.md`](SPEC.md) describe transporte, formato y seguridad.
2. Valídalo y comprueba su peso real:

   ```bash
   python3 tools/validate_manifest.py rutas/al/manifest.json
   python3 tools/linter/lint.py rutas/al/manifest.json --package
   ```

3. Edítalo con ayuda visual: el [builder](tools/builder/README.md) levanta un editor local con vista previa del menú móvil y el mismo comprobador.

   ```bash
   python3 tools/builder/server.py
   ```

4. Sirve el manifest desde el firmware por WiFi y BLE. [`IMPLEMENTING.md`](IMPLEMENTING.md) trae el código y el checklist.
5. Publica la ficha para que HPA Commander conozca el equipo: abre un issue o un PR con el `manifest.json` y el icono. El catálogo de la app es hoy la fuente de confianza; la carga de manifests genéricos desde la app está en desarrollo.

Aplicaciones: [App Store](https://apps.apple.com/us/app/beatplay/id6822731284) · [Google Play](https://play.google.com/store/apps/details?id=xyz.sychev.hpacommander)

## Herramientas

Todo es Python 3 sin dependencias salvo `jsonschema` (`python3 -m pip install jsonschema`).

| Herramienta | Para qué |
|---|---|
| [`tools/validate_manifest.py`](tools/validate_manifest.py) | Valida schema, límites de tamaño y reglas de seguridad de un manifest |
| [`tools/linter/`](tools/linter/README.md) | Comprobaciones extra: referencias de estado, enums, plantillas fuera de contexto, coherencia del paquete (bytes, SHA-256, icono) |
| [`tools/builder/`](tools/builder/README.md) | Editor web del manifest con validación y vista previa; `server.py` para usarlo en local y `sync-web.py` para generar los assets de open-hpa.com |
| [`tools/catalog_to_manifest.py`](tools/catalog_to_manifest.py) | Genera el manifest a partir de un `device.json` del catálogo de HPA Commander |
| [`tools/embed_header.py`](tools/embed_header.py) | Genera `oph_assets.h` (manifest gzip + icono + hash) para el firmware |
| [`skill/oph/`](skill/oph/README.md) | Skill `/oph` para Claude Code: genera, valida, empaqueta, integra y prueba OPH en un firmware |

Atajos del skill, con rutas de ejemplo (sustituye `mi-equipo` y `firmware-mio` por los tuyos):

```bash
OPH=skill/oph/scripts/oph.py
python3 $OPH scan     ../firmware-mio                          # qué rutas y comandos OPH hay ya en el código
python3 $OPH draft    ../firmware-mio --id mi-equipo --name "Mi Equipo" --category fcu \
                      --out devices/mi-equipo              # borrador: escribe <out>/manifest.json
python3 $OPH validate devices/mi-equipo/manifest.json          # ¿pasa schema y límites?
python3 $OPH check    ../firmware-mio --device devices/mi-equipo   # ¿el firmware cumple el manifest?
python3 $OPH assets   devices/mi-equipo --project ../firmware-mio --mode header
python3 $OPH probe    --host 192.168.4.1 --device devices/mi-equipo   # equipo encendido, por WiFi
python3 $OPH probe-ble --name "MI-EQUIPO" --device devices/mi-equipo  # equipo encendido, por BLE
```

Pruebas del repositorio:

```bash
python3 -m unittest discover -s tests -v
```

## Documentación

| Documento | Para quién |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Visión general: piezas, flujos WiFi/BLE/LCD, confianza, decisiones |
| [`SPEC.md`](SPEC.md) | La norma, para implementar clientes o equipos |
| [`IMPLEMENTING.md`](IMPLEMENTING.md) | Firmware: paso a paso, código y checklist |
| [`devices/README.md`](devices/README.md) | Qué sirve cada equipo y cómo regenerarlo |
| [`tools/builder/README.md`](tools/builder/README.md) | Editor del manifest |
| [`tools/linter/README.md`](tools/linter/README.md) | Comprobador de coherencia |
| [`skill/oph/README.md`](skill/oph/README.md) | Instalar y usar el skill |

## Contenido

| Ruta | Qué es |
|---|---|
| `SPEC.md` | La especificación: transporte, formato, menús, seguridad, versiones |
| `schema/manifest.schema.json` | JSON Schema del manifest |
| `devices/` | Lo que sirve cada equipo: `manifest.json`, `manifest.min.json` e `icon.png` |
| `examples/` | Manifests de ejemplo de equipos de terceros |
| `tools/` | Validador, linter, builder y generadores |
| `tests/` | Pruebas de conformidad, linter y builder (`unittest`) |
| `skill/oph/` | Skill de Claude Code |

## Relación con el catálogo de HPA Commander

El catálogo es la ficha **rica** —descripciones, guías, firmware, fotos— y la fuente de confianza para OTA. El manifest es el **mínimo operativo** que vive en el propio equipo:

- Equipo **en el catálogo** → la app usa el catálogo; el manifest sirve para detectar la revisión exacta del firmware y avisar si no cuadran.
- Equipo **fuera del catálogo** → un manifest sin confianza establecida se limita a consulta: no concede ajustes, acciones ni OTA. Un ID conocido no autentica al equipo.

## Alcance

La especificación, el schema, el validador, el linter, el builder y el skill están en este repositorio y se ejecutan de forma determinista. Los perfiles de `devices/` describen equipos de Sychev-Lab en fase de pruebas: **ningún equipo está certificado** y las pruebas en placa de los flujos WiFi y BLE siguen abiertas. Un `v0.1` no es una declaración de conformidad: la conformidad de un equipo se mide con `python3 -m unittest discover -s tests` y con `tools/linter/lint.py --package` sobre su propio paquete.

## Contribuir

Cualquier aporte debe conservar la atribución y la licencia: si modificas un fichero de este repositorio y distribuyes esa versión, publicas también la versión modificada bajo MPL-2.0. Los manifests nuevos de equipo entran como `devices/<equipo>/` regenerados con las herramientas del repo, no escritos a mano.

## Licencia y cita

El código y los documentos de este repositorio están bajo **Mozilla Public License 2.0** ([`LICENSE`](LICENSE)): conservas la atribución, y si modificas un fichero del repo y distribuyes esa versión, publicas los cambios bajo la misma licencia. Enlazar o copiar el protocolo en un firmware propio no obliga a abrir ese firmware.

Si usas OpenProtocol-HPA en un trabajo citable, la ficha está en [`CITATION.cff`](CITATION.cff).

## Enlaces

- HPA Commander: [App Store](https://apps.apple.com/us/app/beatplay/id6822731284) · [Google Play](https://play.google.com/store/apps/details?id=xyz.sychev.hpacommander)
- Kits, modelos 3D y tutoriales: [sychev.xyz/lab](https://sychev.xyz/lab) — la página de software del laboratorio enlazará pronto builder, linter y skill.
- Web del protocolo: [open-hpa.com](https://open-hpa.com)
