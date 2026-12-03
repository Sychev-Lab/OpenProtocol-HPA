// OPH · WiFi · ESPAsyncWebServer · assets en flash (oph_assets.h)
// Usado por: hatBlat, ThermalShield. Llamar a ophRoutes(server) antes de server.begin().
#include <ESPAsyncWebServer.h>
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
    AsyncWebServerResponse* res =
        req->beginResponse_P(200, "application/json", OPH_MANIFEST_GZ, OPH_MANIFEST_GZ_LEN);
    res->addHeader("Content-Encoding", "gzip");
    res->addHeader("ETag", "\"" OPH_HASH "\"");
    res->addHeader("Cache-Control", "no-cache");
    req->send(res);
  });

#ifdef OPH_HAS_ICON
  server.on("/oph/icon.png", HTTP_GET, [](AsyncWebServerRequest* req) {
    AsyncWebServerResponse* res = req->beginResponse_P(200, "image/png", OPH_ICON_PNG, OPH_ICON_PNG_LEN);
    res->addHeader("Cache-Control", "max-age=86400");
    req->send(res);
  });
#endif
}
