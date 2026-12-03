const runtimeUrl = "https://cdn.jsdelivr.net/pyodide/v0.27.5/full/";
let runtime;
let queue = Promise.resolve();

async function initialize() {
  importScripts(runtimeUrl + "pyodide.js");
  const python = await self.loadPyodide({ indexURL: runtimeUrl });
  await python.loadPackage("jsonschema");
  const response = await fetch("./validator-sources.json");
  if (!response.ok) throw new Error(`validator-sources.json: HTTP ${response.status}`);
  const files = await response.json();
  for (const [path, content] of Object.entries(files)) {
    python.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    python.FS.writeFile(path, content);
  }
  python.runPython(`
import json
import sys
sys.path.insert(0, "/oph/tools/builder")
from validation import validate
`);
  return python;
}

self.onmessage = ({ data: { id, text, messages } }) => {
  queue = queue.then(async () => {
    try {
      runtime ??= initialize().catch(error => {
        runtime = undefined;
        throw error;
      });
      const python = await runtime;
      python.globals.set("manifest_text", text);
      python.globals.set("message_catalog", JSON.stringify(messages));
      try {
        const result = JSON.parse(python.runPython("json.dumps(validate(manifest_text, json.loads(message_catalog)))"));
        self.postMessage({ id, result });
      } finally {
        python.globals.delete("manifest_text");
        python.globals.delete("message_catalog");
      }
    } catch (error) {
      self.postMessage({ id, error: error.message });
    }
  });
};
