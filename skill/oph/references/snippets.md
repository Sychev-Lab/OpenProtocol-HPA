# Qué snippet usar

Todos compilados contra ESP32-C3 (espressif32 6.3.1, Arduino, ESPAsyncWebServer-esphome 3.3, ArduinoJson 7).

| Situación (según `scan`) | Snippet |
|---|---|
| ESPAsyncWebServer + assets en header | `snippets/wifi_async_progmem.cpp` |
| ESPAsyncWebServer + LittleFS | `snippets/wifi_async_littlefs.cpp` (llamar `ophBegin()` tras `LittleFS.begin()`) |
| `WebServer` síncrono (Universal LCD) | `snippets/wifi_sync_webserver.cpp` (`-DOPH_FROM_PROGMEM` o LittleFS) |
| Canal de comandos BLE / WebSocket | `snippets/ble_oph_command.cpp` → `ophHandle(in, out)` |
| Anunciar OPH en `ping` / `/api/info` | `snippets/announce_ping.cpp` → `ophAnnounce(doc)` |
| Regenerar `oph_assets.h` en cada build | `snippets/platformio_oph_prebuild.py` + `custom_oph_device` en `platformio.ini` |
| Equipo que **lee** manifests de otro (LCD) | `snippets/client_fetch_ble.cpp` → `ophFetch(doc)` |

## Dónde enganchar en los firmwares actuales

| Firmware | Servidor | Rutas en | Comandos en |
|---|---|---|---|
| hatBlat (`hpa-fcu-open-hpa-v3-hatBlat`) | async | `firmware/src/main.cpp` (`server.on(...)`, ~l. 630) | `firmware/src/api.h` (lista `readOnly` ~l. 102), `ble.h` |
| ThermalShield (`thermal-camera-js-mini256-9-wifi`) | async | `src/main.cpp` (~l. 353) | `src/thermal_api.h` (`strcmp(cmd, ...)`) |
| Universal LCD (`universal-lcd`) | síncrono | `src/api_server.h` (`_server->on(...)`) | cliente BLE del LCD (para `client_fetch_ble.cpp`) |

## Integración mínima (async + header + BLE)

```cpp
#include "oph_assets.h"
void ophRoutes(AsyncWebServer&);
void ophHandle(JsonDocument&, JsonDocument&);
void ophAnnounce(JsonDocument&);

// setup()
ophRoutes(server);        // antes de server.begin()

// dispatcher de comandos (BLE y WS)
if (!strncmp(cmd, "oph.", 4)) { JsonDocument out; ophHandle(in, out); reply(out); return; }

// auth: comandos de solo lectura
bool readOnly = ... || !strncmp(cmd, "oph.", 4);

// respuesta de ping y /api/info
ophAnnounce(doc);
```
