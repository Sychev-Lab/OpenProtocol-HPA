import { messages, t } from "./i18n.js";

let worker;
let sequence = 0;
const pending = new Map();

function stop(message) {
  worker?.terminate();
  worker = undefined;
  for (const request of pending.values()) {
    clearTimeout(request.timer);
    request.reject(new Error(message));
  }
  pending.clear();
}

function start() {
  worker = new Worker(new URL("./validation-worker.js", import.meta.url));
  worker.onmessage = ({ data }) => {
    const request = pending.get(data.id);
    if (!request) return;
    clearTimeout(request.timer);
    pending.delete(data.id);
    if (data.error) request.reject(new Error(t("validationFailed") + " " + data.error));
    else request.resolve(data.result);
  };
  worker.onerror = () => stop(t("workerFailed"));
}

export function validateInBrowser(text) {
  if (new TextEncoder().encode(text).length > 256 * 1024) {
    return Promise.resolve({ ok: false, diagnostics: t("documentTooLarge") });
  }
  if (!worker) start();
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    const timer = setTimeout(() => stop(t("timeout")), 45000);
    pending.set(id, { resolve, reject, timer });
    worker.postMessage({ id, text, messages });
  });
}
