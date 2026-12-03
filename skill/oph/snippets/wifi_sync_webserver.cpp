// OPH · WiFi · WebServer síncrono (core de Arduino-ESP32). Usado por: Universal LCD.
// Elige UNA fuente: OPH_FROM_PROGMEM (oph_assets.h) o LittleFS (data/oph/*).
#include <WebServer.h>
#ifdef OPH_FROM_PROGMEM
#include "oph_assets.h"
#else
#include <LittleFS.h>
#endif

void ophRoutes(WebServer& server) {
  static const char* headers[] = {"If-None-Match"};
  server.collectHeaders(headers, 1);  // sin esto hasHeader() siempre es false

  server.on("/oph/info", HTTP_GET, [&server]() {
#ifdef OPH_FROM_PROGMEM
    server.send(200, "application/json", OPH_INFO_JSON);
#else
    File f = LittleFS.open("/oph/info.json", "r");
    server.streamFile(f, "application/json");
    f.close();
#endif
  });

  server.on("/oph/manifest.json", HTTP_GET, [&server]() {
#ifdef OPH_FROM_PROGMEM
    const String hash = OPH_HASH;
#else
    extern String ophHash;  // ver ophBegin() en wifi_async_littlefs.cpp
    const String hash = ophHash;
#endif
    if (server.header("If-None-Match") == "\"" + hash + "\"") { server.send(304); return; }
    server.sendHeader("ETag", "\"" + hash + "\"");
    server.sendHeader("Cache-Control", "no-cache");
#ifdef OPH_FROM_PROGMEM
    server.sendHeader("Content-Encoding", "gzip");
    server.send_P(200, "application/json", (const char*)OPH_MANIFEST_GZ, OPH_MANIFEST_GZ_LEN);
#else
    // streamFile añade Content-Encoding: gzip solo si el nombre pedido no acaba en .gz: lo ponemos a mano
    File f = LittleFS.open("/oph/manifest.json.gz", "r");
    server.sendHeader("Content-Encoding", "gzip");
    server.streamFile(f, "application/json");
    f.close();
#endif
  });

  server.on("/oph/icon.png", HTTP_GET, [&server]() {
#ifdef OPH_FROM_PROGMEM
#ifdef OPH_HAS_ICON
    server.send_P(200, "image/png", (const char*)OPH_ICON_PNG, OPH_ICON_PNG_LEN);
#else
    server.send(404);
#endif
#else
    File f = LittleFS.open("/oph/icon.png", "r");
    if (!f) { server.send(404); return; }
    server.streamFile(f, "image/png");
    f.close();
#endif
  });
}
