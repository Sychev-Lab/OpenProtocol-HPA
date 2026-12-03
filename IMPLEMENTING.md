# Implementar OPH en un equipo

Guía práctica para firmwares ESP32. Todo esto lo automatiza el skill [`skill/oph`](skill/oph/README.md) (`/oph` en Claude Code) (Arduino + ArduinoJson + NimBLE + ESPAsyncWebServer, que es lo que usan hatBlat, ThermalShield y Universal LCD). La norma está en [`SPEC.md`](SPEC.md); aquí está **cómo se hace**.

## 1. Qué tiene que tener un equipo OPH

| Pieza | Dónde | Obligatorio |
|---|---|---|
| `manifest.json` | `devices/<Equipo>/` en este repo (generado del catálogo) | ✔ |
| `icon.png` | `devices/<Equipo>/` · PNG cuadrado 64–128 px, ≤ 8 KB | recomendado |
| `oph_assets.h` | En el firmware, generado con `tools/embed_header.py` | ✔ |
| `GET /oph/info` · `/oph/manifest.json` · `/oph/icon.png` | Servidor web del equipo | ✔ si hay WiFi |
| Comandos `oph.info` · `oph.get` | Canal de comandos BLE (y WS, si lo hay) | ✔ si hay BLE |
| `"oph":{"v":1,"hash":"…"}` en `ping` / `/api/info` | Respuesta existente | recomendado |

Un equipo **sin** WiFi ni Bluetooth (Wolverine, Secure Bomb) no implementa OPH: se queda como ficha `info` en el catálogo.

## 2. Flujo de trabajo

```
catalog/v1/devices/<id>/device.json        ← fuente de verdad (lo edita el equipo de producto)
        │  tools/catalog_to_manifest.py --fw <versión> --icon devices/<Equipo>/icon.png --pretty
        ▼
devices/<Equipo>/manifest.json             ← legible, se revisa en PR
        │  tools/validate_manifest.py      ← tiene que dar OK
        │  tools/embed_header.py devices/<Equipo> -o <firmware>/src/oph_assets.h
        ▼
devices/<Equipo>/manifest.min.json         ← bytes exactos que sirve el equipo (el hash sale de aquí)
<firmware>/src/oph_assets.h                ← gzip + icono + OPH_HASH, en flash
```

Regla: **cada vez que cambie un ajuste, una acción o un enum en el firmware**, se cambia primero el `device.json`, se regenera y se sube `rev`. El manifest nunca se edita a mano.

En PlatformIO se puede automatizar con un `extra_scripts = pre:tools/oph_build.py` que llame a `embed_header.py` antes de compilar.

## 3. WiFi (ESPAsyncWebServer)

```cpp
#include "oph_assets.h"

void ophRoutes(AsyncWebServer& server) {
  server.on("/oph/info", HTTP_GET, [](AsyncWebServerRequest* req) {
    req->send(200, "application/json", OPH_INFO_JSON);
  });

  server.on("/oph/manifest.json", HTTP_GET, [](AsyncWebServerRequest* req) {
    if (req->hasHeader("If-None-Match") &&
        req->getHeader("If-None-Match")->value() == "\"" OPH_HASH "\"") {
      req->send(304);
      return;
    }
    auto* res = req->beginResponse_P(200, "application/json", OPH_MANIFEST_GZ, OPH_MANIFEST_GZ_LEN);
    res->addHeader("Content-Encoding", "gzip");
    res->addHeader("ETag", "\"" OPH_HASH "\"");
    res->addHeader("Cache-Control", "no-cache");
    req->send(res);
  });

  server.on("/oph/icon.png", HTTP_GET, [](AsyncWebServerRequest* req) {
    req->send_P(200, "image/png", OPH_ICON_PNG, OPH_ICON_PNG_LEN);
  });
}
```

Las rutas OPH son **de solo lectura** y no piden `auth`: el manifest no es secreto (dice qué se puede tocar, no deja tocarlo).

## 4. BLE (canal de comandos JSON)

Se añade al `switch` de comandos que ya existe. La respuesta sale por la característica **response** como una línea JSON, troceada igual que el resto de respuestas.

La implementación de referencia está en [`ble_oph_command.cpp`](skill/oph/snippets/ble_oph_command.cpp). Incluye `sha256` completo y usa la macro `OPH_HAS_ICON` generada por `embed_header.py`. No copies versiones antiguas de este ejemplo.


Notas:

- `oph.info` y `oph.get` van en la lista `readOnly` de `auth`: se pueden pedir sin contraseña.
- Con MTU 185 un trozo de 512 B ocupa ~4 notificaciones; el manifest de hatBlat son ~9 trozos (≈1–2 s).
- **No** bloquees el bucle de disparo: atiende `oph.get` en la misma tarea que el resto de comandos BLE, nunca en la ISR del gatillo.

## 5. Lo que el firmware sigue teniendo que hacer

El manifest es una promesa; el firmware es el que la cumple:

1. **Validar todo comando de escritura**: rango (`min`/`max`), valor de enum válido y `auth` hecha si hay contraseña. Si no, error y no se aplica.
2. Que los comandos y claves de estado del manifest **existan de verdad** (el validador no puede comprobar el firmware: revísalo en el PR).
3. Que las acciones `liveFire` / `destructive` sigan teniendo sus propias protecciones (SAFE, bloqueos, doble confirmación en el equipo si aplica).
4. Subir `rev` del catálogo con cada cambio de manifest.

## 6. Cliente (Universal LCD, apps)

1. Al conectar: `oph.info` (o leer `oph` en el `ping`).
2. Si `id`+`hash` ya está en caché → usarlo.
3. Si no → `oph.get` por trozos hasta `total`, descomprimir, **comprobar SHA-256**, validar límites (SPEC §7.2) y guardar (LittleFS en el LCD, SQLite en la app).
4. Construir el menú (SPEC §5) y aplicar las reglas de seguridad (SPEC §7).

## 7. Checklist de conformidad

- [ ] `tools/validate_manifest.py devices/<Equipo>/manifest.json` → OK
- [ ] `curl -s http://192.168.1.1/oph/info` devuelve `id`, `rev` y el mismo `hash` que `OPH_HASH`
- [ ] `curl -s --compressed http://192.168.1.1/oph/manifest.json | shasum -a 256` empieza por `hash`
- [ ] `If-None-Match` con el hash devuelve `304`
- [ ] Por BLE, `oph.get` con `off` creciente reconstruye el gzip completo y el SHA-256 coincide
- [ ] `oph.get` con `off > total` → `error:"range"`; `res` desconocido → `error:"notFound"`
- [ ] Un ajuste numérico fuera de rango enviado a mano es **rechazado** por el firmware
- [ ] Un comando de escritura sin `auth` (con contraseña puesta) es **rechazado**
- [ ] El disparo no se ve afectado mientras se descarga el manifest

## 8. Plan por equipo

| Equipo | Carpeta | Firmware | Notas |
|---|---|---|---|
| hatBlat | [`devices/hatBlat`](devices/hatBlat) | `hpa-fcu-open-hpa-v3-hatBlat/firmware/src` · `api.h` (WiFi), `ble.h` (BLE) | 32 ajustes · 17 acciones · gzip 4,4 KB |
| Cyclope ThermalShield | [`devices/ThermalShield-Cyclope`](devices/ThermalShield-Cyclope) | `thermal-camera-js-mini256-9-wifi/src` · `thermal_api.h` | 10 ajustes · 9 acciones · gzip 2,1 KB |
| Universal LCD | (pendiente de carpeta) | `universal-lcd/src` | Primero como **cliente** (lee el manifest del destino), después como servidor de su propio manifest |

## Estado tras revisión de integración (2026-11-01)

Los snippets son referencias, no integración completada en los equipos. El cliente BLE requiere implementar `ophDecodeResource` con gzip completo y salida acotada, y `ophValidateManifest` con schema y política externa de confianza. No se ofrece una descompresión que asuma cabeceras fijas. Antes de usarlo hay que compilarlo con el toolchain del destino y ensayar fragmentación, caché, entradas truncadas y pérdida de enlace.
