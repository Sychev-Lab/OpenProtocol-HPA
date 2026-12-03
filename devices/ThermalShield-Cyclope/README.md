# Cyclope ThermalShield

Control de la cámara térmica JS-MINI256-9, WiFi + BLE a la vez. Estado del producto: **alpha** (PCB lista; encapsulado, mirilla y ajuste al casco en desarrollo).

- Id: `thermalshield` · fuente: `catalog/v1/devices/thermalshield/device.json`
- Firmware: `thermal-camera-js-mini256-9-wifi/src` → `thermal_api.h`
- Manifest: 10 ajustes · 9 acciones · 7,7 KB · gzip 2,1 KB · ~5 trozos BLE

## Pendiente en el firmware
- [ ] `oph_assets.h` generado en el build
- [ ] `/oph/info`, `/oph/manifest.json`, `/oph/icon.png`
- [ ] `oph.info` / `oph.get` en BLE y WebSocket
- [ ] `oph` en `ping`
- [ ] Checklist de `IMPLEMENTING.md` §7 en placa real
