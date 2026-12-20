const { invoke } = window.__TAURI__.core;
const { open, save } = window.__TAURI__.dialog;
const { listen } = window.__TAURI__.event;
const $ = (id) => document.getElementById(id);
const IMAGE_TYPES = ["png", "jpg", "jpeg", "tif", "tiff", "bmp"];
const BUNDLED = ["deu", "eng", "fra", "spa", "ita"];
const DOWNLOADABLE = [
  "por", "nld", "pol", "tur", "rus", "jpn", "chi_sim",
  "ces", "slk", "dan", "swe", "nor", "fin", "hun", "ron", "hrv", "slv", "cat", "ukr", "bul", "ell", "lit", "lav", "est", "vie", "kor", "chi_tra",
];
const LEVELS = ["h1", "h2", "h3", "h4", "h5", "h6", "body", "small"];

function preset(name) {
  const [font, sizes] = name === "serif"
    ? ["Times New Roman", [26, 19, 16, 14, 12, 12, 12, 10]]
    : ["Arial", [24, 18, 15, 13, 12, 11, 11, 9]];
  return Object.fromEntries(LEVELS.map((key, i) => [key, {
    fontName: font, fontSize: sizes[i],
    bold: key.startsWith("h") && !(name === "serif" && key === "h6"),
  }]));
}

const DEFAULTS = {
  uiLang: (navigator.language || "de").slice(0, 2), theme: "system", autoOpen: true, format: "docx", dpi: 300,
  pageMode: "auto", pageFormat: "a4", orientation: "portrait", saveNext: true, languages: ["deu", "eng"],
  template: "", typography: preset("sans"),
};
const OBSOLETE = ["aiEnabled", "aiMethod", "aiProvider", "aiUrl", "aiModels"];

function loadSettings() {
  try {
    const stored = JSON.parse(localStorage.getItem("cnvrtr") || "{}");
    OBSOLETE.forEach((key) => delete stored[key]);
    return { ...DEFAULTS, ...stored };
  } catch {
    return { ...DEFAULTS };
  }
}
const settings = loadSettings();
if (!STRINGS[settings.uiLang]) settings.uiLang = "de";

function persist() {
  try {
    localStorage.setItem("cnvrtr", JSON.stringify(settings));
  } catch { /* Einstellungen gelten dann nur bis zum Beenden */ }
}
const t = (key, ...args) => {
  let text = STRINGS[settings.uiLang][key] ?? STRINGS.de[key] ?? key;
  args.forEach((arg) => { text = text.replace("%s", arg); });
  return text;
};
const baseName = (path) => path.split(/[\\/]/).pop();
const stem = (path) => path.replace(/\.[^.\\/]+$/, "");

// Oberfläche

let running = false;
let supporter = null; // { name, kind, seats, order, mail, code } oder null
let lastOutputs = [];

function applyTheme() {
  if (settings.theme === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = settings.theme;
}

function fillSelect(select, options, value) {
  select.replaceChildren(...options.map(([key, label]) => new Option(label, key)));
  select.value = String(value);
}

function translate() {
  document.documentElement.lang = settings.uiLang;
  document.querySelectorAll("[data-i18n]").forEach((node) => { node.textContent = t(node.dataset.i18n); });
  document.querySelectorAll("[data-i18n-label]").forEach((node) => node.setAttribute("aria-label", t(node.dataset.i18nLabel)));
  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => { node.placeholder = t(node.dataset.i18nPlaceholder); });
  updateDropText();
  fillSelect($("s-uiLang"), [["de", "Deutsch"], ["en", "English"], ["fr", "Français"], ["es", "Español"], ["it", "Italiano"]], settings.uiLang);
  fillSelect($("s-theme"), [["system", t("themeSystem")], ["light", t("themeLight")], ["dark", t("themeDark")]], settings.theme);
  fillSelect($("s-format"), [["docx", "Word (.docx)"], ["rtf", "Rich Text (.rtf)"], ["odt", "OpenDocument (.odt)"]], settings.format);
  fillSelect($("s-dpi"), [[100, t("qualityDraft")], [150, t("qualityStandard")], [220, t("qualityHigh")], [300, t("qualityMax")]], settings.dpi);
  fillSelect($("s-pageMode"), [["auto", t("pageAuto")], ["manual", t("pageManual")]], settings.pageMode);
  fillSelect($("s-pageFormat"), [["a4", "A4"], ["a3", "A3"], ["letter", "US Letter"], ["legal", "US Legal"]], settings.pageFormat);
  fillSelect($("s-orientation"), [["portrait", t("portrait")], ["landscape", t("landscape")]], settings.orientation);
  $("cancel").textContent = t("cancel");
  if (!running) $("status-line").textContent = t("ready");
  renderSettings();
  renderSupporter();
}

function updateDropText() {
  const merge = $("merge-mode").checked;
  $("drop-title").textContent = t(merge ? "mergeDropTitle" : "dropTitle");
  $("drop-sub").textContent = t(merge ? "mergeDropSub" : "dropSub");
}

function renderSettings() {
  $("s-autoOpen").checked = settings.autoOpen;
  $("s-saveNext").checked = settings.saveNext;
  $("manual-page").style.display = settings.pageMode === "manual" ? "" : "none";
  $("save-hint").textContent = t(settings.saveNext ? "saveNextOn" : "saveNextOff");
  const templated = settings.format === "docx" && settings.template;
  $("template-name").textContent = settings.template ? baseName(settings.template) : t("noTemplate");
  $("template-pick").disabled = settings.format !== "docx";
  $("template-remove").disabled = !settings.template;
  $("typography").querySelectorAll("input").forEach((input) => { input.disabled = Boolean(templated); });
  document.querySelectorAll("[data-preset]").forEach((button) => { button.disabled = Boolean(templated); });
  ["s-pageMode", "s-pageFormat", "s-orientation"].forEach((id) => { if ($(id)) $(id).disabled = Boolean(templated); });
  $("page-template-hint").hidden = !templated;
  $("page-template-hint").textContent = t("pageTemplated");
  $("fonts-hint").textContent = t(templated ? "fontsTemplated" : "fontsHint");
}

/** Füllt die Schriftauswahl einmal mit den installierten Schriften; ohne Erfolg bleibt die feste Liste. */
let fontsLoaded = false;
async function loadSystemFonts() {
  if (fontsLoaded) return;
  fontsLoaded = true;
  try {
    const names = await invoke("system_fonts");
    if (!Array.isArray(names) || names.length === 0) return;
    $("fonts").replaceChildren(...names.map((name) => Object.assign(document.createElement("option"), { value: name })));
  } catch { /* feste Liste aus index.html bleibt */ }
}

function supporterText(l) {
  if (l.kind === "private") return t("dispPrivate", l.name);
  if (l.kind === "company") return t("dispCompany", l.name, l.seats);
  if (l.kind === "enterprise") return t("dispEnterprise", l.name);
  return t("dispSupporter", l.name);
}

function renderSupporter() {
  $("supporter-state").hidden = !supporter;
  $("code-entry").hidden = Boolean(supporter);
  if (!supporter) return;
  $("supporter-display").textContent = supporterText(supporter);
  $("supporter-mail").textContent = supporter.mail || "–";
  $("supporter-order").textContent = supporter.order || "–";
  $("supporter-code").value = supporter.code;
  // Vom Administrator installiert: entfernen kann sie nur er (--remove-license)
  $("supporter-managed").hidden = !supporter.managed;
  $("code-remove").hidden = Boolean(supporter.managed);
}

/** Prüft Code und Mail in Rust; true bei Erfolg. */
async function activateCode(input, mailInput, errorBox) {
  const code = input.value.trim();
  if (!code) return false;
  try {
    supporter = await invoke("activate_supporter", { code, mail: mailInput.value.trim() });
    input.value = "";
    errorBox.textContent = "";
    renderSupporter();
    return true;
  } catch (e) {
    const err = String(e);
    errorBox.textContent = err === "mail" ? t("codeMailMismatch")
      : err.startsWith("program:") ? t("codeOtherProgram", err.slice(8)) : t("codeInvalid");
    return false;
  }
}

function renderTypography() {
  const box = $("typography");
  box.replaceChildren();
  for (const key of LEVELS) {
    const style = settings.typography[key];
    const label = document.createElement("span");
    label.textContent = t(`level_${key}`);
    const font = Object.assign(document.createElement("input"), { type: "text", value: style.fontName });
    font.setAttribute("list", "fonts");
    font.setAttribute("aria-label", `${label.textContent}: ${t("font")}`);
    font.onchange = () => {
      if (font.value.trim()) {
        style.fontName = font.value.trim();
        persist();
      } else {
        font.value = style.fontName;
      }
    };
    const size = Object.assign(document.createElement("input"), { type: "number", min: 6, max: 48, value: style.fontSize });
    size.setAttribute("aria-label", `${label.textContent}: ${t("size")}`);
    size.onchange = () => {
      const value = Math.min(48, Math.max(6, Number(size.value) || style.fontSize));
      size.value = style.fontSize = value;
      persist();
    };
    const boldLabel = document.createElement("label");
    boldLabel.className = "check";
    const bold = Object.assign(document.createElement("input"), { type: "checkbox", checked: style.bold });
    bold.onchange = () => { style.bold = bold.checked; persist(); };
    boldLabel.append(bold, t("bold"));
    box.append(label, font, size, boldLabel);
  }
}

async function renderLanguages() {
  let installed = [];
  try {
    installed = (await invoke("engine_side", { request: { action: "languages" } })).installed;
  } catch { /* Ohne Engine bleiben nur die mitgelieferten Sprachen */ }
  const box = $("languages");
  const more = $("languages-more");
  box.replaceChildren();
  more.replaceChildren();
  // Mitgelieferte zuerst, dann geladene, dann der Rest alphabetisch in der Oberflächensprache
  const rest = [...DOWNLOADABLE].sort((a, b) =>
    (installed.includes(b) - installed.includes(a)) || t(`lang_${a}`).localeCompare(t(`lang_${b}`), settings.uiLang));
  for (const code of [...BUNDLED, ...rest]) {
    const row = document.createElement("div");
    row.className = "lang";
    if (BUNDLED.includes(code) || installed.includes(code)) {
      const label = document.createElement("label");
      label.className = "check";
      const toggle = Object.assign(document.createElement("input"), { type: "checkbox", checked: settings.languages.includes(code) });
      toggle.onchange = () => {
        settings.languages = toggle.checked ? [...settings.languages, code] : settings.languages.filter((c) => c !== code);
        persist();
      };
      label.append(toggle, t(`lang_${code}`));
      row.append(label);
    } else {
      const name = document.createElement("span");
      name.textContent = t(`lang_${code}`);
      const load = Object.assign(document.createElement("button"), { textContent: t("load") });
      load.onclick = async () => {
        load.disabled = true;
        load.textContent = t("loading");
        $("language-error").textContent = "";
        try {
          await invoke("engine_side", { request: { action: "download_language", code } });
          settings.languages = [...settings.languages, code];
          persist();
          renderLanguages();
        } catch (error) {
          $("language-error").textContent = `${t("downloadFailed")} ${errorText(error)}`;
          load.disabled = false;
          load.textContent = t("load");
        }
      };
      row.append(name, load);
    }
    (row.querySelector("button") ? more : box).append(row);
  }
  const count = more.childElementCount;
  $("more-languages").hidden = count === 0;
  $("more-languages").querySelector("summary").textContent = t("moreLanguages", count);
}

function showTab(tab) {
  document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  document.querySelectorAll("[data-pane]").forEach((p) => { p.hidden = p.dataset.pane !== tab; });
}

function errorText(error) {
  try {
    const data = JSON.parse(error);
    const known = { no_content: "errNoContent", unsupported: "errUnsupported", merge_only_pdf: "errMergeOnlyPdf", too_large: "errTooLarge", checksum: "errChecksum" }[data.code];
    return known ? t(known) : data.error;
  } catch {
    return String(error);
  }
}

function setRunning(state) {
  running = state;
  $("pick").disabled = $("paste").disabled = $("merge-mode").disabled = state;
  $("progress").hidden = !state;
  $("cancel").hidden = !state;
  $("cancel").textContent = t("cancel");
  if (state) {
    $("message").textContent = "";
    $("warnings").replaceChildren();
    $("result-actions").hidden = true;
    setProgress(t("loadingFile"), null);
  }
}

function setProgress(text, share) {
  $("progress-text").textContent = text;
  $("status-line").textContent = text;
  const bar = $("progress-bar");
  if (share === null) bar.removeAttribute("value");
  else bar.value = share;
}

function showResult(result) {
  lastOutputs = result.outputs;
  const message = lastOutputs.length === 1 ? t("doneOne", baseName(lastOutputs[0])) : t("doneMany", lastOutputs.length);
  $("message").textContent = message;
  $("message").className = "ok";
  $("status-line").textContent = message;
  $("result-actions").hidden = false;
  $("warnings").replaceChildren(...(result.warnings || []).map((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
}

function showFailure(error) {
  const cancelled = error === "cancelled";
  $("message").textContent = cancelled ? t("cancelled") : errorText(error);
  $("message").className = cancelled ? "" : "bad";
  $("status-line").textContent = cancelled ? t("cancelled") : t("failed");
}

function choose(title, text, a, b) {
  return new Promise((resolve) => {
    $("choice-title").textContent = title;
    $("choice-text").textContent = text;
    $("choice-a").textContent = a;
    $("choice-b").textContent = b;
    const dialog = $("choice");
    const finish = (value) => { dialog.onclose = null; dialog.close(); resolve(value); };
    $("choice-a").onclick = () => finish("a");
    $("choice-b").onclick = () => finish("b");
    $("choice-cancel").onclick = () => finish(null);
    dialog.onclose = () => resolve(null);
    dialog.showModal();
  });
}

// Abläufe

function buildRequest(inputs, mode, target) {
  return {
    action: "convert", inputs, mode, ...target, format: settings.format, dpi: settings.dpi,
    lang: (settings.languages.length ? settings.languages : ["deu", "eng"]).join("+"),
    pageMode: settings.pageMode, pageFormat: settings.pageFormat, orientation: settings.orientation,
    typography: settings.typography, template: settings.template || null,
  };
}

function askSavePath(name) {
  const names = { docx: "Word", rtf: "Rich Text", odt: "OpenDocument" };
  return save({ defaultPath: name, filters: [{ name: names[settings.format], extensions: [settings.format] }] });
}

/** askOutput: Zwischendateien haben keinen sinnvollen Ordner, also immer fragen. */
async function convert(inputs, mode, { askOutput = false, suggested = null } = {}) {
  let target = {};
  const single = mode === "merged" || inputs.length === 1;
  if (askOutput || !settings.saveNext) {
    const suffix = mode === "merged" ? "-zusammengefuehrt" : "";
    const name = suggested ?? `${stem(inputs[0])}${suffix}`;
    const chosen = single
      ? await askSavePath(`${name}.${settings.format}`)
      : await open({ directory: true, title: t("chooseFolder") });
    if (!chosen) return;
    target = single ? { output: chosen } : { outputDir: chosen };
  }
  setRunning(true);
  try {
    const result = await invoke("engine", { request: buildRequest(inputs, mode, target) });
    showResult(result);
    if (settings.autoOpen) invoke("open_document", { path: result.outputs[0] }).catch(() => {});
  } catch (error) {
    showFailure(error);
  } finally {
    setRunning(false);
  }
}

async function start(paths) {
  if (running || !paths.length) return;
  if ($("merge-mode").checked) return mergeFlow(paths);
  if (paths.length === 1) return convert(paths, "separate");
  const answer = await choose(t("batchTitle"), t("batchText", paths.length), t("batchMerge"), t("batchSeparate"));
  if (answer) await convert(paths, answer === "a" ? "merged" : "separate");
}

async function mergeFlow(paths) {
  if (!paths.every((path) => path.toLowerCase().endsWith(".pdf"))) {
    $("message").textContent = t("errMergeOnlyPdf");
    $("message").className = "bad";
    return;
  }
  const answer = await choose(t("mergeTitle"), t("mergeText", paths.length), t("mergeRecognize"), t("mergeSave"));
  if (answer === "b") {
    const output = await save({ defaultPath: `${t("mergedName")}.pdf`, filters: [{ name: "PDF", extensions: ["pdf"] }] });
    if (!output) return;
    setRunning(true);
    try {
      showResult(await invoke("engine", { request: { action: "merge", inputs: paths, output } }));
    } catch (error) {
      showFailure(error);
    } finally {
      setRunning(false);
    }
  } else if (answer === "a") {
    const temp = await invoke("temp_path", { extension: "pdf" });
    setRunning(true);
    try {
      await invoke("engine", { request: { action: "merge", inputs: paths, output: temp } });
      setRunning(false);
      await convert([temp], "separate", { askOutput: true, suggested: t("mergedName") });
    } catch (error) {
      showFailure(error);
      setRunning(false);
    } finally {
      invoke("remove_temp", { path: temp });
    }
  }
}

/** Zwischenablagen liefern PNG, JPEG oder TIFF; zur Engine geht immer PNG. */
async function pngBytes(blob) {
  if (blob.type === "image/png") return blob.arrayBuffer();
  const bitmap = await createImageBitmap(blob);
  const canvas = Object.assign(document.createElement("canvas"), { width: bitmap.width, height: bitmap.height });
  canvas.getContext("2d").drawImage(bitmap, 0, 0);
  const png = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  return png.arrayBuffer();
}

async function convertBlob(blob) {
  if (running) return;
  const path = await invoke("write_temp_png", new Uint8Array(await pngBytes(blob)));
  try {
    const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "");
    await convert([path], "separate", { askOutput: true, suggested: `Scan-${stamp}` });
  } finally {
    invoke("remove_temp", { path });
  }
}

async function pasteButton() {
  $("message").className = "bad";
  try {
    for (const item of await navigator.clipboard.read()) {
      const type = item.types.find((name) => name.startsWith("image/"));
      if (type) {
        $("message").textContent = "";
        return convertBlob(await item.getType(type));
      }
    }
    $("message").textContent = t("errNoClipboardImage");
  } catch {
    $("message").textContent = t("errClipboard");
  }
}

// Ereignisse

$("pick").onclick = async () => {
  const merge = $("merge-mode").checked;
  const extensions = merge ? ["pdf"] : ["pdf", ...IMAGE_TYPES];
  const picked = await open({ multiple: true, filters: [{ name: t(merge ? "filterPdf" : "filterAll"), extensions }] });
  if (picked) start(Array.isArray(picked) ? picked : [picked]);
};
$("paste").onclick = pasteButton;
document.addEventListener("paste", (event) => {
  const item = [...event.clipboardData.items].find((entry) => entry.type.startsWith("image/"));
  if (item && !document.querySelector("dialog[open]")) {
    event.preventDefault();
    convertBlob(item.getAsFile());
  }
});
$("merge-mode").onchange = updateDropText;
$("cancel").onclick = () => invoke("cancel");
$("open-result").onclick = () => lastOutputs.forEach((path) => invoke("open_document", { path }).catch(showFailure));
$("reveal-result").onclick = () => invoke("reveal_document", { path: lastOutputs[0] }).catch(showFailure);

$("open-settings").onclick = () => { showTab("general"); $("settings").showModal(); loadSystemFonts(); };
$("open-support").onclick = () => { showTab("support"); $("settings").showModal(); };
$("close-settings").onclick = () => $("settings").close();
document.querySelectorAll("nav button").forEach((button) => { button.onclick = () => showTab(button.dataset.tab); });

function bind(id, key, parse = (value) => value) {
  $(id).onchange = (event) => {
    settings[key] = parse(event.target.type === "checkbox" ? event.target.checked : event.target.value);
    persist();
    if (key === "theme") applyTheme();
    if (key === "uiLang") {
      translate();
      renderTypography();
      renderLanguages();
      renderSettings();
    } else {
      renderSettings();
    }
  };
}
bind("s-uiLang", "uiLang");
bind("s-theme", "theme");
bind("s-autoOpen", "autoOpen");
bind("s-format", "format");
bind("s-dpi", "dpi", Number);
bind("s-pageMode", "pageMode");
bind("s-pageFormat", "pageFormat");
bind("s-orientation", "orientation");
bind("s-saveNext", "saveNext");
$("template-pick").onclick = async () => {
  const path = await open({ filters: [{ name: "Word", extensions: ["dotx", "docx"] }] });
  if (path) {
    settings.template = path;
    persist();
    renderSettings();
  }
};
$("template-remove").onclick = () => { settings.template = ""; persist(); renderSettings(); };
document.querySelectorAll("[data-preset]").forEach((button) => {
  button.onclick = () => {
    settings.typography = preset(button.dataset.preset);
    persist();
    renderTypography();
    renderSettings();
  };
});

listen("engine-progress", ({ payload }) => {
  const file = payload.fileCount > 1 ? ` (${payload.fileIndex}/${payload.fileCount})` : "";
  const label = { text: "stageText", ocr: "stageOcr", build: "stageBuild" }[payload.stage];
  const staged = payload.stage === "text" || payload.stage === "ocr";
  setProgress(t(label, payload.page, payload.total) + file, staged ? payload.page / payload.total : null);
});

window.__TAURI__.webview.getCurrentWebview().onDragDropEvent(({ payload }) => {
  if (payload.type === "enter" || payload.type === "over") $("drop").classList.add("over");
  else $("drop").classList.remove("over");
  if (payload.type === "drop" && !document.querySelector("dialog[open]")) start(payload.paths);
});

// Spenden, Hilfe, Beenden

document.querySelectorAll("[data-link]").forEach((node) => {
  node.addEventListener("click", () => {
    closeHelp();
    invoke("open_link", { name: node.dataset.link }).catch(showFailure);
  });
});
$("code-activate").onclick = () => activateCode($("code-input"), $("code-mail"), $("code-error"));
$("code-copy").onclick = () => navigator.clipboard.writeText(supporter?.code ?? "").catch(() => $("supporter-code").select());
$("code-remove").onclick = async () => { await invoke("remove_supporter"); supporter = null; renderSupporter(); };
$("code-input").onkeydown = (event) => { if (event.key === "Enter") $("code-activate").click(); };

function closeHelp() {
  $("help-menu").hidden = true;
  $("help-button").setAttribute("aria-expanded", "false");
}
$("help-button").onclick = (event) => {
  event.stopPropagation();
  const opening = $("help-menu").hidden;
  $("help-menu").hidden = !opening;
  $("help-button").setAttribute("aria-expanded", String(opening));
  if (opening) $("help-menu").querySelector("button").focus();
};
document.addEventListener("click", (event) => { if (!event.target.closest(".menu")) closeHelp(); });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !$("help-menu").hidden) { closeHelp(); $("help-button").focus(); }
});
$("open-about").onclick = () => { closeHelp(); $("about").showModal(); };
$("close-about").onclick = () => $("about").close();
$("open-license").onclick = async () => {
  // Der Text bleibt englisch: Nur das Original der Lizenz ist verbindlich.
  if (!$("license-text").textContent) $("license-text").textContent = await invoke("license_text");
  $("license").showModal();
};
$("close-license").onclick = () => $("license").close();

listen("quit-requested", () => {
  const dialog = $("quit");
  if (dialog.open) return;
  document.querySelectorAll("dialog[open]").forEach((open) => open.close());
  $("quit-code").hidden = true;
  $("quit-code-error").textContent = "";
  dialog.showModal();
});
$("quit-now").onclick = () => invoke("quit_app");
$("quit-support").onclick = () => {
  $("quit").close();
  invoke("open_link", { name: "donate" }).catch(showFailure);
};
$("quit-enter-code").onclick = () => {
  $("quit-code").hidden = false;
  $("quit-code-mail").focus();
};
$("quit-code-activate").onclick = async () => {
  if (await activateCode($("quit-code-input"), $("quit-code-mail"), $("quit-code-error"))) invoke("quit_app");
};
$("quit-code-input").onkeydown = (event) => { if (event.key === "Enter") $("quit-code-activate").click(); };

window.__TAURI__.app.getVersion().then((version) => {
  $("version").textContent = `v${version}`;
  $("about-version").textContent = `Cnvrtr Universal ${version}`;
});
invoke("supporter").then((l) => { supporter = l; renderSupporter(); }).catch(() => {});
applyTheme();
renderTypography();
translate();
showTab("general");
renderLanguages();
