import { locale, t } from "./i18n.js";

const get = id => document.getElementById(id);
const source = get("source");
const section = get("section");
const fields = get("fields");
const browserMode = document.body?.dataset.mode === "static";
const schema = await fetch(browserMode ? "./manifest.schema.json" : "/api/schema").then(response => response.json());
const empty = () => ({ oph: 1, id: "", rev: 1, name: "", category: "accessory" });
const sections = [
  "identity", "langs", "icon", "transports", "auth", "status",
  "enums", "groups", "settings", "actions", "extensions",
];
const identity = Object.keys(schema.properties).filter(key => !sections.includes(key));
let manifest = empty();
let mode = "form";
let verified = null;
let generation = 0;
let activeSection = "identity";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, action) {
  const node = element("button", text);
  node.type = "button";
  node.onclick = action;
  return node;
}

function edited(message = t("pending")) {
  generation++;
  verified = null;
  get("download").disabled = true;
  get("compact").disabled = true;
  const status = get("status");
  delete status.dataset.state;
  status.textContent = message;
  get("diagnostics").hidden = true;
}

function definition(spec) {
  return spec.$ref?.startsWith("#/$defs/") ? schema.$defs[spec.$ref.split("/").at(-1)] : spec;
}

function initial(input) {
  const spec = definition(input);
  if (Object.hasOwn(spec, "const")) return spec.const;
  if (spec.enum) return spec.enum[0];
  if (spec.type === "object") {
    return Object.fromEntries((spec.required ?? []).map(key => [key, initial(spec.properties[key])]));
  }
  if (spec.type === "array") return [];
  if (spec.type === "boolean") return false;
  if (["number", "integer"].includes(spec.type)) return spec.minimum ?? 0;
  return "";
}

function fieldChecks() {
  const invalid = fields.querySelector(":invalid");
  return !invalid || invalid.reportValidity();
}

function jsonField(value, change) {
  const input = element("textarea", JSON.stringify(value, null, 2));
  input.rows = 5;
  input.spellcheck = false;
  input.addEventListener("input", () => {
    try {
      const current = JSON.parse(input.value);
      input.setCustomValidity("");
      change(current);
    } catch {
      input.setCustomValidity(t("invalidJson"));
      edited(t("fixJson"));
    }
  });
  return input;
}

function leaf(spec, value, change) {
  if (spec.oneOf && typeof value === "string") {
    const box = element("div", undefined, "row");
    box.append(leaf({ type: "string" }, value, change), button(t("translate"), () => {
      change({ en: value });
      renderForm();
    }));
    return box;
  }
  if (spec.oneOf || !spec.type && !spec.enum && !Object.hasOwn(spec, "const") || (value === null || typeof value === "object")) {
    return jsonField(value, change);
  }
  if (spec.enum || Object.hasOwn(spec, "const")) {
    const input = element("select");
    const options = spec.enum ?? [spec.const];
    for (const option of options.includes(value) ? options : [value, ...options]) {
      const node = element("option", String(option));
      node.value = JSON.stringify(option);
      input.append(node);
    }
    input.value = JSON.stringify(value);
    input.disabled = Object.hasOwn(spec, "const") && value === spec.const;
    input.onchange = () => change(JSON.parse(input.value));
    return input;
  }
  if (spec.type === "object") return jsonField(value, change);
  const input = element("input");
  if (spec.type === "boolean") {
    input.type = "checkbox";
    input.checked = value;
    input.oninput = () => change(input.checked);
  } else if (["integer", "number"].includes(spec.type)) {
    input.type = "number";
    input.step = spec.type === "integer" ? "1" : "any";
    input.value = value;
    input.oninput = () => change(input.value === "" ? "" : input.valueAsNumber);
  } else {
    input.value = value;
    input.oninput = () => change(input.value);
  }
  return input;
}

function mutate(update) {
  if (!fieldChecks()) return;
  update();
  edited();
  renderForm();
  renderPreview();
}

function controls(specInput, value, change, path) {
  const spec = definition(specInput);
  if (spec.type === "array" && Array.isArray(value)) {
    const list = element("div", undefined, "array");
    value.forEach((item, index) => {
      const panel = element("details", undefined, "item");
      const summary = element("summary", typeof item === "object" && item ? item.key || item.name || String(index + 1) : String(item));
      panel.append(summary);
      const bar = element("div", undefined, "toolbar item-tools");
      const up = button(t("moveUp"), () => mutate(() => {
        [value[index - 1], value[index]] = [value[index], value[index - 1]];
      }));
      const down = button(t("moveDown"), () => mutate(() => {
        [value[index + 1], value[index]] = [value[index], value[index + 1]];
      }));
      up.disabled = index === 0;
      down.disabled = index === value.length - 1;
      bar.append(up, down, button(t("remove"), () => mutate(() => value.splice(index, 1))));
      panel.append(bar, controls(spec.items, item, next => {
        value[index] = next;
        edited();
        renderPreview();
      }, path + "." + index));
      list.append(panel);
    });
    const add = button(t("add"), () => {
      mutate(() => value.push(initial(spec.items)));
      const rebuilt = document.getElementById("array-" + path);
      if (rebuilt) rebuilt.querySelector(":scope > details:last-of-type")?.setAttribute("open", "");
    });
    list.id = "array-" + path;
    list.append(add);
    return list;
  }
  if (spec.type === "object" && value && !Array.isArray(value) && typeof value === "object" && (spec.properties || typeof spec.additionalProperties === "object")) {
    const box = element("div", undefined, "object");
    for (const [key, child] of Object.entries(spec.properties ?? {})) {
      box.append(property(value, key, child, (spec.required ?? []).includes(key), path));
    }
    const extra = Object.entries(value).filter(([key]) => !Object.hasOwn(spec.properties ?? {}, key));
    if (typeof spec.additionalProperties === "object") {
      for (const [key] of extra) box.append(property(value, key, spec.additionalProperties, false, path));
      const keyInput = element("input");
      keyInput.placeholder = t("newKey");
      keyInput.setAttribute("aria-label", t("newKey"));
      box.append(keyInput, button(t("addKey"), () => {
        const key = keyInput.value.trim();
        if (key && !Object.hasOwn(value, key)) {
          mutate(() => Object.defineProperty(value, key, { value: initial(spec.additionalProperties), writable: true, enumerable: true, configurable: true }));
        }
      }));
    } else if (extra.length) {
      box.append(element("p", t("additionalProperties"), "muted"));
    }
    return box;
  }
  return leaf(spec, value, change);
}

function property(object, key, spec, required, path) {
  const box = element("div", undefined, "field");
  const head = element("div", undefined, "field-head");
  const label = element("span", key);
  head.append(label);
  if (!Object.hasOwn(object, key)) {
    head.append(button(t("add"), () => mutate(() => { object[key] = initial(spec); })));
    box.append(head);
    return box;
  }
  if (!required) head.append(button(t("remove"), () => mutate(() => { delete object[key]; })));
  const input = controls(spec, object[key], next => {
    object[key] = next;
    edited();
    renderPreview();
  }, path + "." + key);
  if (/^(INPUT|SELECT|TEXTAREA)$/.test(input.tagName)) input.setAttribute("aria-label", key);
  box.append(head, input);
  return box;
}

function renderForm() {
  fields.replaceChildren();
  fields.dataset.section = activeSection;
  if (activeSection === "extensions") {
    const extra = Object.fromEntries(Object.entries(manifest).filter(([key]) => !Object.hasOwn(schema.properties, key)));
    const input = jsonField(extra, next => {
      if (!next || Array.isArray(next) || typeof next !== "object" || Object.keys(next).some(key => Object.hasOwn(schema.properties, key))) {
        input.setCustomValidity(t("invalidExtensions"));
        edited(t("fixExtensions"));
        return;
      }
      const core = Object.entries(manifest).filter(([key]) => Object.hasOwn(schema.properties, key));
      manifest = Object.fromEntries([...core, ...Object.entries(next)]);
      edited();
    });
    input.setAttribute("aria-label", t("extensions"));
    fields.append(input);
  } else {
    const keys = activeSection === "identity" ? identity : [activeSection];
    for (const key of keys) {
      fields.append(property(manifest, key, schema.properties[key], schema.required.includes(key), "manifest"));
    }
  }
}

function labelFor(value) {
  if (typeof value === "string") return value;
  const labels = value ?? {};
  const regional = Object.keys(labels).find(code => code.startsWith(locale + "-"));
  return labels[locale] ?? labels[regional] ?? labels.en ?? labels.es ?? Object.values(labels)[0] ?? "";
}

const array = value => Array.isArray(value) ? value.filter(item => item && typeof item === "object") : [];

function previewControl(item, model) {
  const row = element("label", undefined, "preview-row");
  row.append(element("span", labelFor(item.label) || item.key || item.name || t("setting")));
  const input = element("input");
  if (item.type === "bool") input.type = "checkbox";
  if (["int", "float"].includes(item.type) && Number.isFinite(item.min) && Number.isFinite(item.max) && item.min <= item.max) {
    input.type = "range";
    input.min = item.allowZero && item.min > 0 ? 0 : item.min;
    input.max = item.max;
    input.step = item.allowZero ? "any" : item.step > 0 ? item.step : item.type === "int" ? 1 : "any";
    input.value = item.min;
    const output = element("output");
    const update = () => {
      const raw = Number(input.value);
      if (item.allowZero && item.min > 0) {
        const step = item.step > 0 ? item.step : item.type === "int" ? 1 : null;
        const clamped = raw < item.min ? (raw < item.min / 2 ? 0 : item.min) : raw;
        input.value = step && clamped >= item.min
          ? Math.min(item.max, item.min + Math.round((clamped - item.min) / step) * step)
          : clamped;
      }
      output.textContent = new Intl.NumberFormat(locale, { maximumFractionDigits: 8 })
        .format(Number(input.value) * (item.scale ?? 1)) + (item.unit ? " " + item.unit : "");
    };
    input.oninput = update;
    update();
    row.append(input, output);
    return row;
  }
  if (item.type === "enum" || item.type === "enumKey") {
    const select = element("select");
    for (const option of array(model.enums?.[item.enum])) {
      select.append(element("option", labelFor(option.label) || String(item.type === "enumKey" ? option.k : option.v)));
    }
    row.append(select);
  } else {
    if (["int", "float"].includes(item.type)) input.type = "number";
    row.append(input);
  }
  return row;
}

function renderPreview() {
  let model = manifest;
  if (mode === "json") {
    try { model = JSON.parse(source.value) ?? {}; }
    catch { get("preview").replaceChildren(element("p", t("completeJson"))); return; }
  }
  const screen = get("preview");
  screen.replaceChildren(element("h3", model.name || t("deviceName")));
  const settings = array(model.settings);
  const groups = array(model.groups);
  if (!groups.length && !settings.length && !array(model.actions).length) {
    screen.append(element("p", t("emptyPreview"), "muted"));
  }
  const grouped = new Set(groups.map(group => group.key));
  for (const group of [...groups, { key: null, label: t("ungrouped") }]) {
    const matches = settings.filter(item => group.key === null ? !grouped.has(item.group) : item.group === group.key);
    if (!matches.length) continue;
    const panel = element("section", undefined, "preview-group");
    panel.append(element("h4", labelFor(group.label) || group.key), ...matches.map(item => previewControl(item, model)));
    screen.append(panel);
  }
  if (array(model.actions).length) {
    const panel = element("section", undefined, "preview-group");
    panel.append(element("h4", t("actions")));
    for (const action of array(model.actions)) {
      const note = element("p", "", "muted");
      const card = element("div", undefined, "preview-action");
      card.append(...array(action.params).map(param => previewControl(param, model)));
      card.append(button(labelFor(action.label) || action.key || t("action"), () => {
        note.textContent = t("simulatedAction");
      }), note);
      panel.append(card);
    }
    screen.append(panel);
  }
}

function setMode(next) {
  mode = next;
  get("form").hidden = next === "json";
  source.hidden = next !== "json";
  get("source-label").hidden = source.hidden;
  get("form-mode").setAttribute("aria-pressed", next === "form");
  get("json-mode").setAttribute("aria-pressed", next === "json");
  if (next === "form") renderForm();
  renderPreview();
}

async function check(text) {
  if (browserMode) {
    const { validateInBrowser } = await import("./browser-check.js");
    return validateInBrowser(text);
  }
  const response = await fetch("/api/validate", {
    method: "POST", headers: { "Content-Type": "application/json", "Accept-Language": locale }, body: text,
  });
  return response.json();
}

function report(result) {
  const status = get("status");
  status.dataset.state = result.ok ? "valid" : "error";
  status.textContent = result.ok ? t("valid", { bytes: new Intl.NumberFormat(locale).format(result.bytes) }) : t("invalid");
  get("diagnostics").textContent = result.diagnostics + (result.ok ? "\nSHA-256 " + result.sha256 : "");
  get("diagnostics").hidden = false;
}

for (const key of sections) {
  const option = element("option", t(key));
  option.value = key;
  section.append(option);
}
section.onchange = () => {
  if (!fieldChecks()) { section.value = activeSection; return; }
  activeSection = section.value;
  renderForm();
};
source.oninput = () => { edited(); renderPreview(); };
get("json-mode").onclick = () => {
  if (mode === "json" || !fieldChecks()) return;
  source.value = JSON.stringify(manifest, null, 2);
  setMode("json");
};
get("form-mode").onclick = async () => {
  if (mode === "form") return;
  const revision = generation;
  try {
    const result = await check(source.value);
    if (revision !== generation) return;
    if (result.parseError) { report(result); return; }
    const parsed = JSON.parse(source.value);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      report({ ok: false, diagnostics: t("jsonObject") });
      return;
    }
    manifest = parsed;
    setMode("form");
  } catch (error) {
    report({ ok: false, diagnostics: error.message });
  }
};
get("new").onclick = () => { manifest = empty(); edited(); setMode("form"); };
get("import").onchange = async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    if (file.size > 256 * 1024) throw Error(t("fileTooLarge"));
    source.value = await file.text();
    edited();
    setMode("json");
  } catch (error) {
    report({ ok: false, diagnostics: error.message });
  }
};
get("example").onchange = async event => {
  const key = event.target.value;
  event.target.value = "";
  if (!key) return;
  const revision = generation;
  try {
    const response = await fetch(browserMode ? "./examples/" + key + ".json" : "/api/example/" + key);
    if (!response.ok) throw Error(t("exampleFailed"));
    const example = await response.json();
    if (revision !== generation) return;
    manifest = example;
    edited();
    setMode("form");
  } catch (error) {
    report({ ok: false, diagnostics: error.message });
  }
};
get("validate").onclick = async () => {
  if (mode === "form" && !fieldChecks()) return;
  edited(t("validating"));
  const revision = generation;
  try {
    const result = await check(mode === "form" ? JSON.stringify(manifest) : source.value);
    if (revision !== generation) return;
    report(result);
    if (result.ok) {
      verified = result;
      get("download").disabled = false;
      get("compact").disabled = false;
    }
  } catch (error) {
    if (revision === generation) report({ ok: false, diagnostics: error.message });
  }
};

function download(key, filename) {
  if (!verified) return;
  const url = URL.createObjectURL(new Blob([verified[key]], { type: "application/json" }));
  const link = element("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
get("download").onclick = () => download("pretty", "manifest.json");
get("compact").onclick = () => download("compact", "manifest.min.json");
setMode("form");
