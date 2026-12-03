// OPH · WiFi · ESPAsyncWebServer · assets en LittleFS (data/oph/*, subir con `pio run -t uploadfs`)
// Requiere LittleFS.begin() en setup() y board_build.filesystem = littlefs en platformio.ini.
#include <ESPAsyncWebServer.h>
#include <LittleFS.h>

static String ophHash;  // se lee de /oph/info.json al arrancar

bool ophBegin() {
  File f = LittleFS.open("/oph/info.json", "r");
  if (!f) return false;
  String s = f.readString();
  int i = s.indexOf("\"hash\":\"");
  if (i >= 0) ophHash = s.substring(i + 8, s.indexOf('"', i + 8));
  return ophHash.length() == 16;
}

void ophRoutes(AsyncWebServer& server) {
  server.on("/oph/info", HTTP_GET, [](AsyncWebServerRequest* req) {
    req->send(LittleFS, "/oph/info.json", "application/json");
  });

  server.on("/oph/manifest.json", HTTP_GET, [](AsyncWebServerRequest* req) {
    if (req->hasHeader("If-None-Match") && req->getHeader("If-None-Match")->value() == "\"" + ophHash + "\"") {
      req->send(304);
      return;
    }
    AsyncWebServerResponse* res = req->beginResponse(LittleFS, "/oph/manifest.json.gz", "application/json");
    res->addHeader("Content-Encoding", "gzip");
    res->addHeader("ETag", "\"" + ophHash + "\"");
    res->addHeader("Cache-Control", "no-cache");
    req->send(res);
  });

  server.on("/oph/icon.png", HTTP_GET, [](AsyncWebServerRequest* req) {
    if (!LittleFS.exists("/oph/icon.png")) { req->send(404); return; }
    req->send(LittleFS, "/oph/icon.png", "image/png");
  });
}
