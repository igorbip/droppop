"use strict";

const messages = {
  en: {
    theme: "Theme", themeLight: "Light", themeDark: "Black",
    language: "Language", scan: "Scan with your phone’s camera",
    sameNetwork: "Connect your phone to the same network as your PC.",
    joinWifi: "On your phone, join this Wi-Fi network",
    noNetwork: "No local network",
    networkHelp: "Connect this PC to Wi-Fi or Ethernet, then reopen Drop.",
    phoneConnectionHelp: "Phone can’t connect?",
    routerHelp: "If the PC is wired, connect the phone to Wi-Fi on the same router.",
    guestNetworkHelp: "Avoid guest Wi-Fi. On a trusted network, check that Windows Firewall allows Drop on private networks.",
    loading: "Starting…", qr: "Phone connection QR code", copyLink: "Copy link",
    downloads: "Downloads folder",
    textForPhone: "Text for your phone", textForPc: "Text for your PC",
    send: "Send text", choose: "Choose files", drop: "Drop files to share",
    empty: "Send text or choose files to start sharing.", copy: "Copy",
    copied: "Copied", copyError: "Couldn’t copy. Select the text and copy it manually.",
    sendError: "Couldn’t send the text. Try again.", sent: "Text added",
    fromPc: "From PC", fromPhone: "From phone", fromCard: "{source} · {time}",
    remove: "Remove", removeFile: "Remove from list", removeError: "Couldn’t remove the item.",
    openMedia: "Open", openMediaError: "Couldn’t open the file. Check which app opens this format in Windows.",
    showFile: "Show in folder", folderError: "Couldn’t open the folder.",
    pickerError: "Couldn’t open the file picker.", preferenceError: "Couldn’t save the setting.",
    connected: "Connected", reconnecting: "Reconnecting…",
    phoneOffline: "Lost connection. Check Wi-Fi and make sure Drop is open on the PC.",
    queued: "Waiting", progress: "{percent}%", saving: "Finishing…",
    complete: "Ready", failed: "Failed", tooLarge: "Over the 2 GiB limit",
    diskFull: "Not enough space", selectAll: "Select all", fileSelect: "Select {name}",
    openPhoto: "Open photo", closePhoto: "Close", downloadFile: "Download file",
    photoHint: "On iPhone, touch and hold the photo, then choose Save to Photos.",
    photoLoading: "Loading photo…", photoError: "Couldn’t open this image in the browser.",
    download: "Download {name}", zip: "Download ZIP ({count})",
  },
  ru: {
    theme: "Тема", themeLight: "Светлая", themeDark: "Чёрная",
    language: "Язык", scan: "Наведите камеру телефона на QR",
    sameNetwork: "Подключите телефон к той же сети, что и ПК.",
    joinWifi: "На телефоне выберите сеть Wi-Fi",
    noNetwork: "Локальная сеть недоступна",
    networkHelp: "Подключите ПК к Wi-Fi или Ethernet и откройте Drop заново.",
    phoneConnectionHelp: "Телефон не подключается?",
    routerHelp: "Если ПК подключён кабелем, подключите телефон к Wi-Fi того же роутера.",
    guestNetworkHelp: "Выберите обычную сеть Wi-Fi вместо гостевой. В доверенной сети проверьте, что брандмауэр Windows разрешает Drop доступ в частных сетях.",
    loading: "Запускается…", qr: "QR-код для подключения телефона", copyLink: "Копировать ссылку",
    downloads: "Папка загрузок",
    textForPhone: "Текст для телефона", textForPc: "Текст для ПК",
    send: "Отправить текст", choose: "Выбрать файлы", drop: "Отпустите файлы для отправки",
    empty: "Отправьте текст или выберите файлы.", copy: "Копировать",
    copied: "Скопировано", copyError: "Не удалось скопировать. Выделите текст и скопируйте вручную.",
    sendError: "Не удалось отправить текст. Попробуйте ещё раз.", sent: "Текст добавлен",
    fromPc: "С ПК", fromPhone: "С телефона", fromCard: "{source} · {time}",
    remove: "Убрать", removeFile: "Удалить из списка", removeError: "Не удалось убрать элемент.",
    openMedia: "Открыть", openMediaError: "Не удалось открыть файл. Проверьте, какая программа открывает этот формат в Windows.",
    showFile: "Показать в папке", folderError: "Не удалось открыть папку.",
    pickerError: "Не удалось открыть окно выбора файлов.", preferenceError: "Не удалось сохранить настройку.",
    connected: "Подключено", reconnecting: "Переподключение…",
    phoneOffline: "Связь потеряна. Проверьте Wi-Fi и убедитесь, что Drop открыт на ПК.",
    queued: "Ожидает", progress: "{percent}%", saving: "Завершение…",
    complete: "Готово", failed: "Ошибка", tooLarge: "Больше 2 ГиБ",
    diskFull: "Недостаточно места", selectAll: "Выбрать все", fileSelect: "Выбрать файл {name}",
    openPhoto: "Открыть фото", closePhoto: "Закрыть", downloadFile: "Скачать файл",
    photoHint: "На iPhone нажмите и удерживайте фото, затем выберите «Сохранить в Фото».",
    photoLoading: "Фото загружается…", photoError: "Не удалось открыть изображение в браузере.",
    download: "Скачать {name}", zip: "Скачать ZIP ({count})",
  },
};

const $ = id => document.getElementById(id);
const browserLanguage = (navigator.language || "").toLowerCase().startsWith("ru") ? "ru" : "en";
let language = browserLanguage;

function t(key, values = {}) {
  return messages[language][key].replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

function setLanguage(value) {
  language = value === "ru" ? "ru" : "en";
  document.documentElement.lang = language;
  const controls = [
    ["data-label", "textContent"], ["data-placeholder", "placeholder"],
    ["data-aria-label", "aria-label"],
  ];
  for (const [attribute, target] of controls) {
    for (const node of document.querySelectorAll("[" + attribute + "]")) {
      const label = t(node.getAttribute(attribute));
      if (target === "aria-label") node.setAttribute(target, label);
      else node[target] = label;
    }
  }
  $("language").value = language;
}

function setTheme(value) {
  const theme = value === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
  $("theme").value = theme;
}

function bindTheme(save) {
  const control = $("theme");
  control.onchange = () => {
    setTheme(control.value);
    save(control.value);
  };
}

function fmtSize(bytes) {
  if (bytes < 1024) return bytes + " B";
  const units = ["KiB", "MiB", "GiB", "TiB"];
  let unit = -1;
  do { bytes /= 1024; unit++; } while (bytes >= 1024 && unit < units.length - 1);
  return new Intl.NumberFormat(language, {maximumFractionDigits: 1}).format(bytes) + " " + units[unit];
}

function describe(item) {
  const source = t(item.source === "pc" ? "fromPc" : "fromPhone");
  const time = new Date(item.ts * 1000).toLocaleTimeString(language, {
    hour: "2-digit", minute: "2-digit",
  });
  return t("fromCard", {source, time});
}

async function copyText(text, nativeCopy) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {}
  if (nativeCopy) {
    try {
      if (await nativeCopy(text)) return true;
    } catch {}
  }
  const field = document.createElement("textarea");
  const previous = document.activeElement;
  field.value = text;
  field.setAttribute("readonly", "");
  field.style.cssText = "position:fixed;opacity:0;pointer-events:none";
  document.body.appendChild(field);
  field.focus({preventScroll: true});
  field.select();
  field.setSelectionRange(0, text.length);
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    field.remove();
    previous?.focus({preventScroll: true});
  }
}

async function sendText(api) {
  const field = $("ta");
  const draft = field.value;
  if (!draft.trim() || $("send").disabled) return;
  $("send").disabled = true;
  try {
    const response = await fetch(api("/api/send"), {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: draft}),
    });
    if (!response.ok) throw new Error(response.status);
    if (field.value === draft) field.value = "";
    feedback("sent");
  } catch {
    feedback("sendError");
  } finally {
    $("send").disabled = false;
  }
}

function bindComposer(api) {
  $("send").onclick = () => sendText(api);
  $("ta").addEventListener("keydown", event => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      sendText(api);
    }
  });
}

function uploadFile(url, file, onProgress) {
  return new Promise(resolve => {
    const request = new XMLHttpRequest();
    const form = new FormData();
    form.append("file", file);
    request.open("POST", url);
    request.upload.onprogress = event => {
      if (event.lengthComputable) onProgress(Math.round(event.loaded * 100 / event.total));
    };
    request.onloadend = () => {
      const errors = {413: "tooLarge", 507: "diskFull"};
      resolve(request.status === 200 ? "complete" : (errors[request.status] || "failed"));
    };
    request.send(form);
  });
}

function transferStatus(task, key, percent) {
  task.status.dataset.state = key;
  task.status.dataset.percent = percent ?? "";
  task.status.textContent = t(key, {percent});
}

function transferRows(names) {
  const rows = $("transfers");
  if (!rows.querySelector('[data-state="queued"], [data-state="progress"], [data-state="saving"]')) {
    rows.replaceChildren();
  }
  rows.hidden = false;
  return names.map(name => {
    const row = document.createElement("li");
    const label = document.createElement("span");
    const status = document.createElement("span");
    label.textContent = name;
    status.setAttribute("aria-live", "polite");
    const task = {status};
    transferStatus(task, "queued");
    row.append(label, status);
    rows.append(row);
    return task;
  });
}

function translateTransfers() {
  for (const status of $("transfers").querySelectorAll("[data-state]")) {
    transferStatus({status}, status.dataset.state, status.dataset.percent);
  }
}

async function uploadFiles(api, files, tasks = transferRows(files.map(file => file.name))) {
  for (const [index, file] of files.entries()) {
    const task = tasks[index];
    transferStatus(task, "progress", 0);
    try {
      const result = await uploadFile(api("/api/upload"), file, percent => {
        transferStatus(task, percent === 100 ? "saving" : "progress", percent);
      });
      transferStatus(task, result);
    } catch {
      transferStatus(task, "failed");
    }
  }
}

function bindDrop(handleFiles) {
  let depth = 0;
  const isFileDrag = event => event.dataTransfer?.types?.includes("Files");
  document.addEventListener("dragover", event => {
    if (isFileDrag(event)) event.preventDefault();
  });
  document.addEventListener("dragenter", event => {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    if (++depth === 1) document.body.classList.add("drag");
  });
  document.addEventListener("dragleave", event => {
    if (isFileDrag(event) && --depth <= 0) {
      depth = 0;
      document.body.classList.remove("drag");
    }
  });
  document.addEventListener("drop", event => {
    const files = [...(event.dataTransfer?.files || [])];
    if (!files.length) return;
    event.preventDefault();
    depth = 0;
    document.body.classList.remove("drag");
    handleFiles(files);
  });
}

function connectFeed(api, reset, change, report = () => {}) {
  const events = new EventSource(api("/api/events"));
  let generation = 0;
  let pending = [];
  let synchronized = false;
  events.onmessage = event => {
    const data = JSON.parse(event.data);
    if (synchronized) change(data);
    else pending.push(data);
  };
  events.onopen = async () => {
    const version = ++generation;
    pending = [];
    synchronized = false;
    try {
      const response = await fetch(api("/api/items"));
      if (!response.ok) throw new Error(response.status);
      const items = await response.json();
      if (version !== generation) return;
      reset(items);
      pending.forEach(change);
      pending = [];
      synchronized = true;
      report("connected");
    } catch {
      if (version === generation) report("reconnecting");
    }
  };
  events.onerror = () => {
    generation++;
    report("reconnecting");
  };
}
