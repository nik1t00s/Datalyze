const { app, BrowserWindow, ipcMain, dialog } = require("electron");
const path = require("node:path"),
  fs = require("node:fs"),
  crypto = require("node:crypto");
const { pathToFileURL } = require("node:url");
const { BackendBridge } = require("./backend-bridge.cjs");
app.commandLine.appendSwitch("lang", "ru-RU");
const isolated = process.argv.find((arg) => arg.startsWith("--profile-dir="));
if (isolated) app.setPath("userData", path.resolve(isolated.slice(14)));
const root = path.resolve(__dirname, ".."),
  renderer = path.join(root, "renderer/index.html"),
  grants = new Map();
let window,
  bridge,
  closing = false,
  prompt = false;
function backend() {
  if (!bridge)
    bridge = new BackendBridge({
      packaged: app.isPackaged,
      root,
      resources: process.resourcesPath,
      profile: app.getPath("userData"),
      onJob: (state) => {
        if (!window.isDestroyed())
          window.webContents.send("state:changed", state);
      },
      onError: (error) => {
        if (!window.isDestroyed())
          window.webContents.send("backend:error", error);
      },
    });
  return bridge;
}
function register(name, handler) {
  ipcMain.handle(name, (event, ...args) => {
    if (
      event.sender !== window.webContents ||
      event.senderFrame?.url !== pathToFileURL(renderer).href
    )
      throw new Error("Недопустимый источник команды.");
    return handler(...args);
  });
}
function createWindow() {
  window = new BrowserWindow({
    width: 1400,
    height: 920,
    minWidth: 940,
    minHeight: 680,
    title: "Datalyze",
    backgroundColor: "#f5f7f8",
    icon: path.join(root, "assets/icon.ico"),
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  window.setMenuBarVisibility(false);
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event) => event.preventDefault());
  for (const method of [
    "bootstrap",
    "dismiss",
    "theme",
    "demo",
    "page",
    "chart",
    "train",
    "select_model",
    "predict",
    "predict_batch",
    "kaggle",
    "archive",
    "cancel",
  ])
    register("api:" + method, (params) => backend().request(method, params));
  register("data:pick", async () => {
    const picked = await dialog.showOpenDialog(window, {
      title: "Открыть таблицу",
      properties: ["openFile"],
      filters: [{ name: "Таблицы", extensions: ["csv", "xlsx"] }],
    });
    if (picked.canceled) return null;
    const file = picked.filePaths[0];
    if (![".csv", ".xlsx"].includes(path.extname(file).toLowerCase()))
      throw new Error("Выберите CSV или XLSX.");
    const sheets =
      path.extname(file).toLowerCase() === ".xlsx"
        ? await backend().request("sheets", { path: file })
        : [];
    const token = crypto.randomUUID();
    grants.clear();
    grants.set(token, file);
    return { token, name: path.basename(file), sheets };
  });
  register("data:import", async ({ token, options }) => {
    const file = grants.get(token);
    if (!file) throw new Error("Сначала выберите файл в системном диалоге.");
    const result = await backend().request("import", { path: file, options });
    grants.delete(token);
    return result;
  });
  register("model:open", async () => {
    const picked = await dialog.showOpenDialog(window, {
      title: "Открыть модель",
      properties: ["openFile"],
      filters: [
        { name: "Модель Datalyze", extensions: ["datalyze", "pkl", "joblib"] },
      ],
    });
    if (picked.canceled) return null;
    const file = picked.filePaths[0];
    if ([".pkl", ".joblib"].includes(path.extname(file).toLowerCase())) {
      const answer = await dialog.showMessageBox(window, {
        type: "warning",
        buttons: ["Отмена", "Доверяю этому файлу"],
        defaultId: 0,
        cancelId: 0,
        title: "Импорт прежней модели",
        message: "Загрузить доверенную pickle-модель?",
        detail:
          "Формат pickle может выполнять код при загрузке. Выбирайте только свою модель или файл из доверенного источника. После импорта сохраним её в формате .datalyze.",
      });
      if (answer.response !== 1) return null;
      return backend().request("legacy_model", { path: file });
    }
    return backend().request("open_model", { path: file });
  });
  async function exportFile(method, params, title, defaultPath, filters) {
    const chosen = await dialog.showSaveDialog(window, {
      title,
      defaultPath,
      filters,
    });
    if (chosen.canceled) return null;
    try {
      return await backend().request(method, {
        ...params,
        path: chosen.filePath,
      });
    } catch (error) {
      if (
        String(error).includes("File exists") ||
        String(error).includes("существует")
      )
        throw new Error("Файл уже существует. Выберите другое имя.");
      throw error;
    }
  }
  register("data:export", (view, batch) =>
    exportFile(
      "export_data",
      { view, batch },
      "Экспорт таблицы",
      batch ? "Прогноз.csv" : "Данные.csv",
      [
        { name: "CSV", extensions: ["csv"] },
        { name: "Excel", extensions: ["xlsx"] },
      ],
    ),
  );
  register("model:export", () =>
    exportFile("export_model", {}, "Экспорт модели", "Модель.datalyze", [
      { name: "Datalyze", extensions: ["datalyze"] },
    ]),
  );
  register("chart:export", (params) =>
    exportFile("export_chart", { params }, "Сохранить график", "График.png", [
      { name: "PNG", extensions: ["png"] },
    ]),
  );
  window.on("close", async (event) => {
    if (closing) return;
    event.preventDefault();
    if (prompt) return;
    prompt = true;
    try {
      if (bridge?.snapshot?.busy) {
        const answer = await dialog.showMessageBox(window, {
          type: "question",
          buttons: ["Продолжить работу", "Остановить и выйти"],
          defaultId: 0,
          cancelId: 0,
          title: "Операция выполняется",
          message: "Остановить текущую операцию и выйти?",
          detail:
            "Предыдущие данные и сохранённые модели останутся. Незавершённое обучение не сохранится.",
        });
        if (answer.response !== 1) return;
      }
      if (bridge && !(await bridge.dispose())) {
        dialog.showErrorBox(
          "Завершение операции",
          "Обработчик ещё завершает работу. Повторите выход.",
        );
        return;
      }
      closing = true;
      window.close();
    } finally {
      prompt = false;
    }
  });
  window.loadFile(renderer);
}
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (window && !window.isDestroyed()) {
      if (window.isMinimized()) window.restore();
      window.show();
      window.focus();
    }
  });
  app.whenReady().then(createWindow);
  app.on("window-all-closed", () => app.quit());
}
