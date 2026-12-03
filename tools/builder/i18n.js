const locales = ["en", "es", "de", "fr", "it", "ru", "ja", "zh"];
const requested = new URLSearchParams(location.search).get("lang");
export const locale = locales.includes(requested) ? requested : "es";

const response = await fetch(new URL(`./locales/${locale}.json`, import.meta.url));
export const messages = await response.json();

export function t(key, params = {}) {
  return messages[key].replace(/\{(\w+)\}/g, (_, name) => params[name]);
}

document.documentElement.lang = locale;
document.title = t("title");

for (const node of document.querySelectorAll("[data-i18n]")) {
  node.textContent = t(node.dataset.i18n, { filename: node.dataset.filename });
}
for (const node of document.querySelectorAll("[data-i18n-label]")) {
  node.setAttribute("aria-label", t(node.dataset.i18nLabel));
}
