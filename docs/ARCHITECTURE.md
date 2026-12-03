# Arquitectura de OPH

Cómo encajan el equipo, el catálogo, HPA Commander y el Universal LCD. La norma está en [`SPEC.md`](../SPEC.md); la implementación en firmware, en [`IMPLEMENTING.md`](../IMPLEMENTING.md).

## Piezas

```mermaid
flowchart LR
    subgraph Repo["Repos"]
        CAT["catalog/v1/devices/&lt;id&gt;/device.json<br/>(hpa-commander · fuente de verdad)"]
        GEN["tools/catalog_to_manifest.py<br/>skill oph: generate / draft"]
        DEV["devices/&lt;Equipo&gt;/<br/>manifest.json · manifest.min.json · icon.png"]
        EMB["tools/embed_header.py<br/>skill oph: assets"]
    end
    subgraph FW["Firmware ESP32"]
        H["oph_assets.h<br/>(gzip + icono + hash)"]
        FS["LittleFS data/oph/*"]
        W["WiFi: /oph/info · /oph/manifest.json · /oph/icon.png"]
        B["BLE/WS: oph.info · oph.get"]
    end
    subgraph Clientes
        APP["HPA Commander<br/>iOS · Android · Watch"]
        LCD["Universal LCD"]
    end
    CAT --> GEN --> DEV --> EMB
    EMB --> H & FS
    H & FS --> W & B
    W & B --> APP
    B --> LCD
    CAT -. "ficha rica, OTA, verificación" .-> APP
```

| Pieza | Papel |
|---|---|
| **Catálogo** (S3) | Ficha completa (textos, guías, fotos), firmware con `sha256` y lista de equipos **verificados**. |
| **Manifest** | Mínimo operativo que vive en el equipo: qué leer, qué ajustar, qué acciones, con límites. |
| **Firmware** | Sirve el manifest y **valida** cada escritura (rango, enum, auth). |
| **Clientes** | Arman el menú con widgets fijos y aplican las reglas de seguridad. |

## Flujo WiFi

```mermaid
sequenceDiagram
    participant C as Cliente
    participant E as Equipo (192.168.1.1)
    C->>E: GET /oph/info
    E-->>C: {"oph":1,"id":"…","rev":8,"hash":"72a7…","sha256":"<64 hex>"}
    alt hash en caché
        C->>C: usa el manifest guardado
    else
        C->>E: GET /oph/manifest.json (If-None-Match)
        E-->>C: 200 gzip · ETag "72a7…"  (o 304)
        C->>C: SHA-256 == sha256 · límites · guarda
    end
    C->>E: GET /oph/icon.png (si no viene del catálogo)
    C->>E: auth → comandos de escritura (WS / REST)
```

## Flujo BLE

```mermaid
sequenceDiagram
    participant C as Cliente
    participant E as Equipo
    C->>E: write command {"cmd":"oph.info"}
    E-->>C: notify response {"cmd":"oph.info",…,"hash":"…"}
    loop hasta off == total
        C->>E: {"cmd":"oph.get","res":"manifest","off":N,"len":512}
        E-->>C: {"off":N,"total":4395,"enc":"gzip","d":"<base64>"}
    end
    C->>C: gunzip · SHA-256 · límites · guarda
```

Con MTU 185, hatBlat (4,4 KB gzip) son 9 peticiones, ~1–2 s.

## Universal LCD como cliente

```mermaid
sequenceDiagram
    participant A as HPA Commander
    participant L as Universal LCD
    participant T as Destino (hatBlat / ThermalShield)
    A->>L: setTarget (id del destino)
    L->>T: conecta por BLE
    L->>T: oph.info / oph.get
    L->>L: guarda en LittleFS /oph-cache/<id>.json
    L->>L: menú desde groups · settings · actions<br/>(oculta liveFire / destructive)
    L->>T: comandos de ajuste en vivo
```

Así el LCD deja de tener menús fijos por equipo: cualquier equipo OPH nuevo aparece con su menú.

## Confianza

El ID reconoce un modelo; no verifica identidad ni concede permisos. Se aplica SPEC §7: un manifest sin fuente de confianza establecida es solo consultable. La política de comandos autorizados proviene del cliente/catálogo confiable y no de etiquetas recibidas. Hash de caché (16 hex) y SHA-256 completo (64 hex) son campos separados; ninguno autentica al emisor.

## Decisiones

| Decisión | Por qué |
|---|---|
| JSON, no YAML | Firmware y apps ya hablan JSON; YAML añade un parser y comprimido no ahorra bytes. |
| Canal de comandos existente, sin servicio BLE nuevo | Cada firmware solo añade dos comandos; los clientes no cambian la conexión. |
| Manifest generado del catálogo | Una sola fuente de verdad: catálogo, app y equipo no se desincronizan. |
| Hash corto (16 hex) para caché, SHA-256 completo para integridad | Anuncio barato en `ping`; verificación fuerte al descargar. |
| Header en flash por defecto | Funciona sin `uploadfs` y sobrevive a la OTA; LittleFS como opción. |
| Widgets fijos, sin expresiones | Un manifest malicioso no puede ejecutar nada ni enviar a otros hosts. |
