// Integration skeleton: implement transport, bounded gzip decoding and schema/policy hooks.
// No menu or command may be exposed before ophValidateManifest succeeds.
#include <ArduinoJson.h>
#include <vector>
#include <LittleFS.h>
#include <mbedtls/base64.h>
#include <mbedtls/sha256.h>
#include <mbedtls/version.h>

bool sendCommand(const JsonDocument& cmd);
bool waitResponse(const char* cmd, JsonDocument& out, uint32_t timeoutMs);
// Must support identity and gzip (including optional headers and trailer/CRC),
// reject trailing/invalid streams and NEVER allocate/output more than maxRaw bytes.
bool ophDecodeResource(const std::vector<uint8_t>& data, const String& encoding,
                       size_t maxRaw, std::vector<uint8_t>& raw);
// Must enforce SPEC/schema, references, numeric limits and an external trust policy.
// A known model ID or self-declared danger/readOnly never grants write permission.
bool ophValidateManifest(const JsonDocument& manifest);

static bool ophDigest(const uint8_t* bytes, size_t size, const String& expected) {
  uint8_t sha[32];
#if MBEDTLS_VERSION_MAJOR >= 3
  if (mbedtls_sha256(bytes, size, sha, 0)) return false;
#else
  if (mbedtls_sha256_ret(bytes, size, sha, 0)) return false;
#endif
  char hex[65];
  for (size_t i = 0; i < 32; ++i) sprintf(hex + i * 2, "%02x", sha[i]);
  return expected == hex;
}

bool ophFetch(JsonDocument& manifestOut) {
  constexpr size_t LIMIT = 32 * 1024;
  const uint32_t started = millis();
  JsonDocument q, info;
  q["cmd"] = "oph.info";
  if (!sendCommand(q) || !waitResponse("oph.info", info, 3000) || (info["oph"] | 0) != 1) return false;
  String id = info["id"] | "", digest = info["sha256"] | "";
  if (id.length() < 2 || id.length() > 48 || digest.length() != 64) return false;
  for (size_t i = 0; i < id.length(); ++i) { char ch = id[i]; if (!((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '-')) return false; }
  for (size_t i = 0; i < digest.length(); ++i) { char ch = digest[i]; if (!((ch >= 'a' && ch <= 'f') || (ch >= '0' && ch <= '9'))) return false; }
  const String path = String("/oph-cache/") + id + ".json";
  File cache = LittleFS.open(path, "r");
  if (cache) {
    if (cache.size() <= LIMIT) {
      String raw = cache.readString();
      if (ophDigest((const uint8_t*)raw.c_str(), raw.length(), digest) &&
          !deserializeJson(manifestOut, raw) && String(manifestOut["id"] | "") == id &&
          ophValidateManifest(manifestOut)) { cache.close(); return true; }
    }
    cache.close();
  }
  std::vector<uint8_t> served;
  size_t off = 0, total = 0;
  String encoding;
  do {
    if ((uint32_t)(millis() - started) >= 30000) return false;
    JsonDocument request, reply;
    request["cmd"] = "oph.get"; request["res"] = "manifest";
    request["off"] = off; request["len"] = 512;
    if (!sendCommand(request) || !waitResponse("oph.get", reply, 3000) || reply["error"]) return false;
    if (!reply["off"].is<size_t>() || !reply["total"].is<size_t>() ||
        reply["off"].as<size_t>() != off || String(reply["res"] | "") != "manifest" ||
        String(reply["sha256"] | "") != digest || !reply["d"].is<const char*>()) return false;
    size_t nextTotal = reply["total"].as<size_t>();
    String nextEncoding = reply["enc"] | "";
    if (!nextTotal || nextTotal > LIMIT || (off && (nextTotal != total || nextEncoding != encoding))) return false;
    if (nextEncoding != "gzip" && nextEncoding != "identity") return false;
    total = nextTotal; encoding = nextEncoding;
    const char* data = reply["d"];
    size_t size = strlen(data), decoded = 0;
    if (!size || size > 684) return false;
    uint8_t chunk[515];
    if (mbedtls_base64_decode(chunk, sizeof chunk, &decoded, (const uint8_t*)data, size) ||
        !decoded || decoded > 512 || decoded > total - off) return false;
    served.insert(served.end(), chunk, chunk + decoded);
    off += decoded;
  } while (off < total);
  std::vector<uint8_t> raw;
  if (!ophDecodeResource(served, encoding, LIMIT, raw) || raw.empty() || raw.size() > LIMIT ||
      !ophDigest(raw.data(), raw.size(), digest) ||
      deserializeJson(manifestOut, raw.data(), raw.size()) ||
      String(manifestOut["id"] | "") != id || !ophValidateManifest(manifestOut)) return false;
  LittleFS.mkdir("/oph-cache");
  const String temp = path + ".tmp";
  File out = LittleFS.open(temp, "w");
  if (!out) return false;
  bool written = out.write(raw.data(), raw.size()) == raw.size(); out.close();
  if (!written || !LittleFS.rename(temp, path)) { LittleFS.remove(temp); return false; }
  return true;
}
