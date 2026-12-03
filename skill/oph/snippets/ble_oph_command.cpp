// OPH · BLE / WebSocket · comandos oph.info y oph.get en el canal de comandos JSON existente.
// Llamar desde el dispatcher de comandos: if (!strncmp(cmd, "oph.", 4)) { ophHandle(in, out); reply(out); }
// La respuesta se envía como una línea JSON por la característica «response» (troceo habitual).
// Variante PROGMEM; para LittleFS ver ophReadFs() abajo.
#include <ArduinoJson.h>
#include <mbedtls/base64.h>
#include "oph_assets.h"

static constexpr size_t OPH_MAX_CHUNK = 1024;  // SPEC §3.2

static void ophError(JsonDocument& out, const char* err) {
  out["cmd"] = "oph.get";
  out["error"] = err;
}

void ophHandle(JsonDocument& in, JsonDocument& out) {
  const char* cmd = in["cmd"] | "";
  if (!strcmp(cmd, "oph.info")) {
    out["cmd"] = "oph.info";
    out["oph"] = 1;
    out["id"] = OPH_ID;
    out["rev"] = OPH_REV;
    out["hash"] = OPH_HASH;
    out["sha256"] = OPH_SHA256;
    return;
  }
  if (strcmp(cmd, "oph.get")) return;

  const char* res = in["res"] | "manifest";
  const uint8_t* data = nullptr;
  size_t total = 0;
  const char* enc = "identity";
  if (!strcmp(res, "manifest")) {
    data = OPH_MANIFEST_GZ; total = OPH_MANIFEST_GZ_LEN; enc = "gzip";
  }
#ifdef OPH_HAS_ICON
  else if (!strcmp(res, "icon")) {
    data = OPH_ICON_PNG; total = OPH_ICON_PNG_LEN;
  }
#endif
  else { ophError(out, "notFound"); return; }

  size_t off = in["off"] | 0;
  size_t len = in["len"] | 512;
  if (len > OPH_MAX_CHUNK) len = OPH_MAX_CHUNK;
  if (len == 0 || off >= total) { ophError(out, "range"); return; }
  if (len > total - off) len = total - off;

  static uint8_t chunk[OPH_MAX_CHUNK];
  static unsigned char b64[OPH_MAX_CHUNK * 4 / 3 + 4];
  memcpy_P(chunk, data + off, len);  // en ESP32 PROGMEM es memoria mapeada, pero así vale también en AVR
  size_t olen = 0;
  mbedtls_base64_encode(b64, sizeof b64, &olen, chunk, len);  // termina en '\0'

  out["cmd"] = "oph.get";
  out["res"] = res;
  out["off"] = off;
  out["total"] = total;
  out["enc"] = enc;
  out["hash"] = OPH_HASH;
    out["sha256"] = OPH_SHA256;
#ifdef OPH_HAS_ICON
  if (!strcmp(res, "icon")) out["sha256"] = OPH_ICON_SHA256;
#endif
  out["d"] = (const char*)b64;  // buffer estático: serializar antes del siguiente oph.get
}

// ── Variante LittleFS: sustituye data/total por la lectura del fichero ──
// size_t ophReadFs(const char* path, size_t off, uint8_t* buf, size_t len, size_t* total) {
//   File f = LittleFS.open(path, "r"); if (!f) return 0;
//   *total = f.size(); f.seek(off); size_t n = f.read(buf, len); f.close(); return n;
// }
// manifest → "/oph/manifest.json.gz" (enc gzip) · icon → "/oph/icon.png" · hash → ophHash
