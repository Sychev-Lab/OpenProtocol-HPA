# Preguntas para decidir (una a una, con AskUserQuestion)

Haz solo las que `scan` no resuelve. Opción recomendada primero.

## 1. Origen del manifest
- **Catálogo de HPA Commander (Recomendado si existe `catalog/v1/devices/<id>/device.json`)** — una sola fuente de verdad; `generate`.
- **Borrador desde el código del firmware** — para equipos que no están en el catálogo; `draft` + completar leyendo los handlers.
- **Editar el manifest existente en `devices/<Equipo>`** — solo si el equipo no está en el catálogo.

## 2. Dónde guardar manifest e icono en el equipo
- **Header en flash, `oph_assets.h` (Recomendado)** — no hace falta `uploadfs`, sobrevive a la OTA de firmware, ~6–9 KB de flash.
- **LittleFS, `data/oph/*`** — firmware más pequeño y se cambia sin recompilar, pero hay que hacer `uploadfs` y la partición tiene que tener FS.
- **Ambos** — header como respaldo si falta el FS.

Avisos: si `scan` muestra `board_build.partitions = min_spiffs.csv` o no hay FS montado, LittleFS implica cambiar particiones (riesgo de borrar datos guardados): confirmarlo explícitamente.

## 3. Transportes
- **WiFi + BLE (Recomendado si el equipo tiene los dos)**
- **Solo WiFi**
- **Solo BLE**

## 4. Idiomas de los textos
- **es, en (Recomendado)** — ~17 KB en hatBlat
- **Solo es** — ~14 KB en hatBlat
- **Los 8 del catálogo** — puede pasar de 32 KB en equipos grandes: comprobar con `validate`

## 5. Icono
- **El del catálogo `media/icon.png` (Recomendado)** — se redimensiona a 96 px ≤ 8 KB
- **Otro PNG que indique el usuario**
- **Sin icono**

## 6. Alcance
- **Generar y validar los archivos** (manifest, icono, assets)
- **Además integrar el código en el firmware** (rutas, comandos BLE, anuncio en ping) y compilar
- **Además flashear y probar en el equipo** — requiere el equipo conectado; confirmar antes de flashear

## 7. Regeneración automática
- **Sí, pre-script de PlatformIO (Recomendado)** — `oph_assets.h` siempre al día con el repo OPH
- **No, a mano con `oph.py assets`**

## Defaults sin preguntar
- `fw`: la versión que declare el firmware (`FW_VERSION`, `#define VERSION`…); si no aparece, preguntar.
- `vendor`: `Sychev-Lab`.
- Carpeta: `devices/<NombreLegible>` (p. ej. `hatBlat`, `ThermalShield-Cyclope`).
