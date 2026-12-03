# Changelog

Registro de cambios del protocolo y de sus herramientas. Fechas en formato ISO.

## v0.1 — borrador (2026-10-16)

### Especificación
- `SPEC.md`: descubrimiento, transporte WiFi (`/oph/*`) y BLE (`oph.get` troceado en base64), formato del manifest, construcción del menú, icono, seguridad, versiones.
- Tipos `enumKey` y `string`; claves de estado de los ajustes independientes de `status.fields`.
- Límites: manifest ≤ 32 KB, icono 64–128 px ≤ 8 KB, ≤ 64 ajustes, ≤ 32 acciones.
- `docs/ARCHITECTURE.md`: piezas, flujos WiFi / BLE / LCD, confianza y decisiones.

### Herramientas
- `tools/catalog_to_manifest.py`: manifest desde el `device.json` del catálogo (idiomas seleccionables, icono con `px` y `sha256`).
- `tools/validate_manifest.py`: schema, tamaños, coherencia y plantillas.
- `tools/embed_header.py`: `oph_assets.h` con manifest gzip, icono, `OPH_HASH` y `OPH_INFO_JSON`; escribe `manifest.min.json`.
- `schema/manifest.schema.json`.

### Equipos
- `devices/hatBlat`: 32 ajustes · 17 acciones · 17,6 KB (gzip 4,4 KB) · icono 96 px.
- `devices/ThermalShield-Cyclope`: 10 ajustes · 9 acciones · 7,7 KB (gzip 2,1 KB) · icono 96 px.
- `examples/universal-lcd.manifest.json`.

### Skill de Claude Code `oph`
- CLI `skill/oph/scripts/oph.py`: `scan`, `draft`, `generate`, `validate`, `assets` (header / LittleFS), `check`, `probe`, `probe-ble`.
- Snippets C++ compilados en ESP32-C3 (espressif32 6.3.1): rutas async y síncronas (header y LittleFS), comandos BLE, anuncio en `ping`, pre-build de PlatformIO, cliente BLE para el LCD.
- Guía de decisiones y de dónde enganchar el código en hatBlat, ThermalShield y Universal LCD.

## Revisión de la especificación (2026-11-01)

- Separado el reconocimiento de modelo de la relación de confianza: un manifest sin confianza establecida queda en consulta, sin ajustes, acciones ni OTA.
- Aclarada la plantilla `args` frente al mensaje plano; exigido digest SHA-256 completo.
- Conservadas las condiciones operativas (`allowZero`, `requires`), validación endurecida y regresiones añadidas.
- Corregida la presencia del icono y acotado el esqueleto de descarga.
- Primer recorrido de consulta: ThermalShield sirve endpoints y comandos del manifest; HPA Commander (iOS) descarga y muestra una descripción sin catálogo, con SHA-256, caché y límites. Es una proyección de solo lectura.

## v0.1.1 — sin publicar

- Builder y linter viven en este repositorio (`tools/builder/`, `tools/linter/`) junto al validador, el schema y los manifests, con pruebas propias en `tests/`.
- README dividido en `README.md` (inglés) y `README.es.md` (español).
- Licencia MPL-2.0 (`LICENSE`) y ficha de cita (`CITATION.cff`).

### Pendiente
- Clientes OPH genéricos en Swift/Kotlin/LCD y sus adaptadores de política y descompresión.
- Descubrimiento común e identidad de instancia.
- Pruebas en placa real (`probe`, `probe-ble`, checklist de `IMPLEMENTING.md` §7) y recorrido contra hardware desconocido para el catálogo.
