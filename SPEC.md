# OpenProtocol-HPA — Especificación v0.1 (borrador)

Palabras clave: **DEBE**, **NO DEBE**, **DEBERÍA**, **PUEDE**, en el sentido de RFC 2119.

## 1. Objetivo

Un equipo OPH se describe con un **manifest**: un JSON pequeño que dice

1. **qué es** (id, nombre, fabricante, categoría, firmware, icono);
2. **cómo se le habla** (BLE y/o WiFi, autenticación);
3. **qué se lee** (campos del estado);
4. **qué se ajusta** (ajustes con tipo, rango, unidad y comando);
5. **qué se puede hacer** (acciones con nivel de peligro).

Con eso un cliente (HPA Commander, Apple Watch, Universal LCD…) construye el menú sin código específico del equipo.

Requisitos de diseño:

- **Ligero**: cabe en la flash de un ESP32-C3 y se transmite por BLE en pocos segundos (§8).
- **Mismo contenido por BLE y WiFi**: un solo manifest, dos formas de pedirlo.
- **Declarativo y seguro**: el manifest describe, nunca ejecuta (§7).
- **Compatible con lo que ya hay**: reutiliza el canal de comandos JSON de hatBlat / ThermalShield / LCD; no hace falta un servicio BLE nuevo.

### ¿Por qué JSON y no YAML?

Los firmwares y las apps ya hablan JSON (ArduinoJson, `Codable`, kotlinx). YAML obligaría a meter otro parser en el cliente y no ahorra bytes una vez comprimido. El manifest se **escribe** como se quiera (el catálogo es la fuente: §10) pero se **sirve** como JSON, normalmente comprimido con gzip.

## 2. Descubrimiento

El cliente encuentra el equipo como hasta ahora (nombre / UUID de servicio BLE, SSID o mDNS). Para saber si habla OPH:

- **WiFi**: `GET /oph/info` → `200` con `{"oph":1,"id":"…","rev":8,"hash":"…","sha256":"<64 hex>"}`.
- **BLE**: comando `{"cmd":"oph.info"}` → respuesta `{"cmd":"oph.info","oph":1,"id":"…","rev":8,"hash":"…","sha256":"<64 hex>"}`.
- Además, el equipo **DEBERÍA** añadir `"oph":{"v":1,"hash":"…"}` a su respuesta de `ping` / `/api/info`, para no gastar una petición extra.

`hash` son los **16 primeros caracteres hex del SHA-256** del manifest sin comprimir. Las respuestas `oph.info`, `/oph/info` y `oph.get` DEBEN incluir además `sha256` (64 hex minúsculas). El hash corto solo identifica caché; el cliente verifica el digest completo de los bytes exactos sin comprimir, sin reserializar el JSON. Si coincide con el que el cliente tiene en caché, no se vuelve a pedir.

## 3. Transporte

### 3.1 WiFi (HTTP)

| Petición | Respuesta |
|---|---|
| `GET /oph/info` | §2 |
| `GET /oph/manifest.json` | El manifest. `ETag: "<hash>"`. **PUEDE** ir con `Content-Encoding: gzip`. Soporta `If-None-Match` → `304`. |
| `GET /oph/icon.png` | Icono (§6). Opcional. |

El host es **siempre el propio equipo** (la IP o el nombre mDNS por el que se ha conectado el cliente). El manifest **NO PUEDE** redirigir a otros hosts.

### 3.2 BLE (canal de comandos existente)

Se usan las características que el equipo ya tiene: **command** (write) y **response** (notify, JSON por líneas terminadas en `\n`).

Petición:

```json
{"cmd":"oph.get","res":"manifest","off":0,"len":512}
```

- `res`: `manifest` | `icon`.
- `off`: offset en bytes del recurso **tal como se sirve** (gzip si está comprimido).
- `len`: bytes pedidos; el equipo **PUEDE** devolver menos. Máximo 1024.

Respuesta (una línea JSON; si no cabe en una notificación se trocea como cualquier otra respuesta del canal):

```json
{"cmd":"oph.get","res":"manifest","off":0,"total":3184,"enc":"gzip","hash":"9f2c1a…","sha256":"<64 hex>","d":"<base64>"}
```

- `total`: tamaño total del recurso servido.
- `enc`: `identity` | `gzip`.
- `d`: los bytes en base64.

El cliente pide trozos consecutivos hasta `off + len(d) == total`, descomprime y **DEBE** comprobar que el SHA-256 completo coincide con `sha256`. Si no, descarta todo.

Errores: `{"cmd":"oph.get","error":"range"|"notFound"|"busy"}`.

## 4. Formato del manifest

```jsonc
{
  "oph": 1,                         // versión mayor del protocolo
  "id": "open-hpa-v3-hatblat",      // estable, [a-z0-9-]; igual al id del catálogo si existe
  "rev": 8,                         // revisión del manifest (sube con cada cambio)
  "name": "Open-HPA V3 hatBlat",
  "vendor": "Sychev-Lab",
  "category": "fcu",                // fcu | accessory | remote
  "fw": "3.1.0",                    // versión del firmware que lo sirve
  "langs": ["es", "en"],            // idiomas incluidos en los textos
  "icon": { "path": "/oph/icon.png", "px": 96, "sha256": "…" },
  "transports": { "ble": { … }, "wifi": { … } },
  "auth": { … },
  "status": { … },
  "enums": { … },
  "groups": [ … ],
  "settings": [ … ],
  "actions": [ … ]
}
```

### 4.1 Textos

Un texto es una cadena o un objeto por idioma: `"Dwell"` o `{"es":"Modo","en":"Mode"}`. El cliente usa el idioma del sistema, si no `en`, si no el primero de `langs`.

### 4.2 `transports`

```jsonc
"ble":  { "service": "6e400001-…", "command": "6e400003-…", "response": "6e400004-…",
          "events": "6e400005-…", "mtu": 185 },
"wifi": { "ssidPrefix": "~ Open-HPA", "host": "192.168.1.1", "mdns": "open-hpa.local",
          "ws": "/ws", "rest": "/api" }
```

Solo informativo para el cliente (ya está conectado cuando lee el manifest); sirve para reconectar por el otro transporte.

### 4.3 `auth`

```jsonc
{ "cmd": "auth", "args": { "pass": "$password" }, "ok": "authOk",
  "readOnly": ["ping", "status", "oph.info", "oph.get"] }
```

Todo comando que **no** esté en `readOnly` es de escritura y exige haber pasado `auth` si el equipo tiene contraseña.

### 4.4 `status`

```jsonc
{ "cmd": "status", "reply": "s",
  "fields": [ { "key": "fm", "type": "enum", "enum": "fireMode", "label": "Modo", "role": "fireMode" },
              { "key": "bat", "type": "int", "unit": "mV", "label": "Batería", "role": "battery" } ] }
```

`role` (opcional) dice al cliente qué campo usar para widgets genéricos, p. ej. `fireMode`, `profile`, `shots`, `battery`, `batteryPct`, `blockReason`, `error`, `connected`. Los roles desconocidos se ignoran.

### 4.5 `enums`

```jsonc
"fireMode": [ { "v": 0, "k": "SAFE", "label": "Seguro" }, { "v": 1, "k": "SEMI", "label": "Semi" } ]
```

### 4.6 `groups`

Secciones del menú, en orden: `{ "key": "fire", "label": "Disparo", "icon": "scope" }`. `icon` es un nombre de la lista fija de §5.3; los desconocidos se pintan con un icono genérico.

### 4.7 `settings`

| Campo | | |
|---|---|---|
| `key` | ✔ | id del ajuste |
| `group` | ✔ | `groups[].key` |
| `type` | ✔ | `bool` · `enum` (valor numérico) · `enumKey` (valor por nombre, `k`) · `int` · `float` · `string` |
| `label` | ✔ | texto |
| `status` | ✔ | clave del JSON de estado de la que sale el valor actual (no hace falta que esté en `status.fields`, que solo lista lo que se **muestra**) |
| `cmd` | ✔ | comando a enviar (§4.9) |
| `enum` | si `enum` | nombre en `enums` |
| `min` `max` `step` | si número | rango **obligatorio** para `int`/`float` |
| `scale` | | valor mostrado = valor bruto × `scale` |
| `unit` | | `ms`, `V`, `%`, `rps`… |
| `scope` | | `global` · `profile` |

### 4.8 `actions`

| Campo | | |
|---|---|---|
| `key` `label` `cmd` | ✔ | |
| `danger` | | `none` (defecto) · `caution` · `liveFire` · `destructive` |
| `confirm` | | pedir confirmación antes de enviar |
| `readOnly` | | no cambia nada en el equipo |
| `params` | | parámetros que pide el cliente: `{ "name", "type", "min", "max", "label"? }`; se usan como `$<name>` |

### 4.9 Comandos y plantillas

`cmd` es una **plantilla**, con `cmd` y un objeto `args` opcional. El cliente sustituye los valores y aplana `args` al nivel raíz del mensaje de red. NO envía un objeto `args` anidado. Las claves de `args` NO PUEDEN sobrescribir `cmd`. Las plantillas son valores completos, nunca interpolación de cadenas:

- `$value` → valor que el usuario está editando;
- `$status.<key>` → valor actual de ese campo de estado;
- `$<param>` → parámetro de la acción.

```json
{ "cmd": "setBurstCount", "args": { "value": "$value" } }
```

Con `$value = 3`, la plantilla anterior produce exactamente `{"cmd":"setBurstCount","value":3}`. Los booleanos se transmiten como `0`/`1`; los valores numéricos enviados son brutos (`scale` solo afecta a la presentación). Un valor de estado o parámetro ausente causa error local y no se envía nada. **No hay** expresiones, condiciones ni código.

## 5. Cómo se arma el menú

1. Una sección por `groups[]`, en orden; dentro, los `settings` de ese grupo en orden.
2. Widget según tipo: `bool` → interruptor · `enum`/`enumKey` → lista · `string` → campo de texto · `int`/`float` → paso a paso o deslizador (con `min`/`max`/`step`).
3. Las `actions` van en su propia sección; las `danger ≠ none` al final y con color de aviso.
4. Clientes con poca pantalla (Watch, LCD) **PUEDEN** mostrar solo los grupos y acciones con `danger: none`.

### 5.3 Iconos de grupo/acción

`scope`, `timer`, `bolt`, `battery`, `wifi`, `bluetooth`, `lock`, `lightbulb`, `camera`, `palette`, `crosshair`, `gear`, `power`, `refresh`, `trash`.

## 6. Icono

- PNG con transparencia, cuadrado, **64–128 px**, **≤ 8 KB**.
- `icon.sha256` en el manifest; el cliente **DEBE** comprobarlo.
- Opcional. Si el equipo está en el catálogo, la app usa las imágenes del catálogo.

## 7. Seguridad

El manifest viene del propio equipo y **no es de fiar por sí mismo**. Reglas para los clientes:

1. **Solo declarativo.** Nada en el manifest se ejecuta. El cliente solo construye mensajes JSON con plantillas y los envía **al mismo equipo** que sirvió el manifest. No hay URLs a terceros, ni scripts, ni HTML.
2. **Límites.** Manifest ≤ **32 KB** sin comprimir, ≤ 64 ajustes, ≤ 32 acciones, ≤ 32 valores por enum, textos ≤ 120 caracteres. Si se pasa, se rechaza entero.
3. **Rangos obligatorios.** Todo ajuste numérico trae `min`/`max`; el cliente no deja salir de ahí. El firmware **DEBE** validar igualmente y rechazar con error: el cliente no es la última barrera.
4. **Acciones peligrosas.** `liveFire` y `destructive` piden siempre confirmación, digan lo que digan `confirm`; nunca se ofrecen en widgets, Live Activities ni Apple Watch.
5. **Autenticación.** Las escrituras van después de `auth` si el equipo tiene contraseña. Un manifest nuevo **no puede** marcar como `readOnly` un comando que el cliente ya conocía como de escritura para ese `id` (evita «rebajar» la seguridad).
6. **Confianza.**
   - **Modelo reconocido**: el `id` aparece en el catálogo. Esto NO autentica el equipo ni su manifest y NO concede permisos.
   - **Definición confiable**: el cliente usa una definición operativa de una fuente configurada como confiable. Solo esa política puede autorizar escrituras y clasificar comandos; el manifest recibido no puede ampliar esos permisos.
   - **Manifest sin confianza establecida**: consulta/inspección solamente, sin comandos de ajustes/acciones ni OTA. Las etiquetas `danger` y `readOnly` recibidas son informativas y no permiten eludir esta regla.
   - Emparejamiento/autorización de una instancia física es independiente del modelo y del hash. Firmar una definición no autentica por sí solo el dispositivo conectado. El mecanismo de identidad y distribución de confianza queda pendiente antes de estabilizar v1.
7. **OTA fuera del manifest.** El manifest **no** indica de dónde bajar firmware. Las actualizaciones solo salen del catálogo, con `sha256`.
8. **Integridad.** Por BLE se comprueba el SHA-256 completo (§3.2); por WiFi se verifica también `sha256`; `ETag` solo compara el prefijo de caché.

## 8. Tamaños orientativos

| | hatBlat | ThermalShield | Universal LCD |
|---|---|---|---|
| Ajustes · acciones | 32 · 17 | 10 · 9 | 8 · 5 |
| Manifest (es+en) | 17,6 KB | 7,7 KB | 3,0 KB |
| gzip | 4,4 KB | 2,1 KB | 0,9 KB |
| Trozos BLE de 512 B | 9 | 5 | 2 |
| Icono (96 px) | 3,7 KB | 5,2 KB | — |

Con un solo idioma el manifest de hatBlat baja a ~14 KB. Por BLE a 185 de MTU son ~1–2 s.

(Medidos con `devices/` y `examples/`; `tools/validate_manifest.py` imprime los valores reales.)

## 9. Versiones

- `oph` es la versión **mayor**. Un cliente **DEBE** rechazar un `oph` mayor que el suyo.
- Campos nuevos **opcionales** no suben `oph`: los clientes ignoran lo que no conocen.
- `rev` sube con cada cambio del manifest del equipo; `hash` cambia con cualquier byte.

## 10. Fuente del manifest

Para los equipos de Sychev-Lab el manifest **no se escribe a mano**: se genera del `device.json` del catálogo con `tools/catalog_to_manifest.py` en el build del firmware. Así catálogo, app y equipo nunca se desincronizan.

## 11. Reglas de integración pendientes y límites de v0.1

El descubrimiento de fabricantes con UUID nuevos todavía requiere definir un mecanismo común. Reutilizar un canal conocido no resuelve ese primer contacto. Los clientes actuales dependen del catálogo: servir un manifest no garantiza que puedan descubrirlo o controlarlo. El soporte universal sigue pendiente.

Un ajuste puede declarar `allowZero: true`: cero es un valor bruto válido además del intervalo min/max. Una acción puede declarar `requires`, un mapa de claves `status.<campo>` a valores escalares: deben cumplirse todas por igualdad; un campo ausente deshabilita la acción. Estos campos nunca conceden permisos.

La descarga DEBE acotar tamaño servido y descomprimido a 32 KiB, comprobar continuidad de offset, total/encoding/digest constantes y avance positivo, y tener timeout total. `d` se mide después de decodificar base64. La caché se valida por digest completo antes de parsear. No se persiste ni usa un manifest sin validar schema, referencias y política.
