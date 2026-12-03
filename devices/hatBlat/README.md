# hatBlat (Open-HPA V3)

FCU de uno o dos solenoides, WiFi + BLE. Estado del producto: **beta**.

- Id: `open-hpa-v3-hatblat` · fuente: `catalog/v1/devices/open-hpa-v3-hatblat/device.json`
- Firmware: `hpa-fcu-open-hpa-v3-hatBlat/firmware/src` → rutas en `api.h`, comandos BLE en `ble.h`
- Manifest: 32 ajustes · 17 acciones (2 `liveFire`, varias `destructive`) · 17,6 KB · gzip 4,4 KB · ~9 trozos BLE

## Pendiente en el firmware
- [ ] `oph_assets.h` generado en el build
- [ ] `/oph/info`, `/oph/manifest.json`, `/oph/icon.png`
- [ ] `oph.info` / `oph.get` en BLE (y en el WebSocket)
- [ ] `oph` en `ping` y `/api/info`; añadir `oph.*` a los comandos de solo lectura de `auth`
- [ ] Checklist de `IMPLEMENTING.md` §7 en placa real (supermini y xiao)
