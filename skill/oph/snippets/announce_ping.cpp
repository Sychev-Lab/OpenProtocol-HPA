// OPH · anunciar soporte en respuestas existentes (ping, /api/info) para ahorrar una petición.
// Añadir donde se construye la respuesta de ping / info:
#include <ArduinoJson.h>
#include "oph_assets.h"

void ophAnnounce(JsonDocument& doc) {
  JsonObject o = doc["oph"].to<JsonObject>();  // ArduinoJson 7
  o["v"] = 1;
  o["hash"] = OPH_HASH;
}

// Y en la lista de comandos de solo lectura de auth (no piden contraseña):
//   bool readOnly = ... || !strncmp(cmd, "oph.", 4);
