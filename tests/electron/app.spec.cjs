const { test, expect, _electron: electron } = require("@playwright/test");
const fs = require("node:fs"),
  path = require("node:path"),
  os = require("node:os"),
  crypto = require("node:crypto"),
  { execFileSync } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
let app, page, profile, childProcess;
async function launch() {
  app = await electron.launch({
    executablePath: process.env.DATALYZE_EXECUTABLE || require("electron"),
    args: [
      ...(process.env.DATALYZE_EXECUTABLE ? [] : [root]),
      `--profile-dir=${profile}`,
    ],
    timeout: 40000,
  });
  childProcess = app.process();
  page = await app.firstWindow();
  await page.getByRole("heading", { name: "Данные обретают смысл." }).waitFor();
}
test.beforeEach(async () => {
  profile = fs.mkdtempSync(path.join(os.tmpdir(), "datalyze-e2e-"));
  await launch();
});
test.afterEach(async () => {
  if (app) {
    const process = childProcess;
    await app
      .evaluate(({ dialog }) => {
        dialog.showMessageBox = async () => ({ response: 1 });
      })
      .catch(() => {});
    await app.close().catch(() => {});
    await expect
      .poll(() => process.exitCode !== null || process.signalCode !== null, {
        timeout: 15000,
      })
      .toBe(true);
    app = null;
  }
  fs.rmSync(profile, {
    recursive: true,
    force: true,
    maxRetries: 10,
    retryDelay: 100,
  });
});
const state = () => page.evaluate(() => window.datalyze.bootstrap());
async function done() {
  await expect
    .poll(async () => (await state()).busy, { timeout: 30000 })
    .toBe(false);
  expect((await state()).error).toBe("");
}
async function demo() {
  await page
    .getByRole("button", { name: "Попробовать на примере", exact: true })
    .click();
  await done();
  await expect(
    page.getByRole("heading", { name: "Синтетический пример", exact: true }),
  ).toBeVisible();
}
async function nav(name) {
  await page
    .getByRole("navigation")
    .getByRole("button", { name, exact: false })
    .click();
}
async function pick(file) {
  await app.evaluate(({ dialog }, file) => {
    dialog.showOpenDialog = async () => ({
      canceled: false,
      filePaths: [file],
    });
  }, file);
  await page
    .getByRole("button", { name: "Открыть таблицу", exact: true })
    .click();
  await page.getByRole("dialog", { name: "Настройки импорта" }).waitFor();
}
async function exportTo(file) {
  await app.evaluate(({ dialog }, file) => {
    dialog.showSaveDialog = async () => ({ canceled: false, filePath: file });
  }, file);
}
async function train(epochs = 5) {
  await nav("Модели");
  await page.locator("details.advanced summary").click();
  await page
    .getByRole("spinbutton", { name: "Эпохи", exact: true })
    .fill(String(epochs));
  await page
    .getByRole("button", { name: "Обучить модель", exact: true })
    .click();
  await done();
  expect((await state()).model).not.toBeNull();
}

test("empty startup, sandbox, cancel picker and rejected ungranted path", async () => {
  expect((await state()).dataset).toBeNull();
  const prefs = await app.evaluate(({ BrowserWindow }) => {
    const p =
      BrowserWindow.getAllWindows()[0].webContents.getLastWebPreferences();
    return {
      sandbox: p.sandbox,
      context: p.contextIsolation,
      node: p.nodeIntegration,
    };
  });
  expect(prefs).toEqual({ sandbox: true, context: true, node: false });
  expect(await page.evaluate(() => typeof window.require)).toBe("undefined");
  await app.evaluate(({ dialog }) => {
    dialog.showOpenDialog = async () => ({ canceled: true });
  });
  await page
    .getByRole("button", { name: "Открыть таблицу", exact: true })
    .click();
  expect((await state()).dataset).toBeNull();
  expect(
    await page.evaluate(() =>
      window.datalyze.importData({ token: "not-selected", options: {} }).then(
        () => false,
        () => true,
      ),
    ),
  ).toBe(true);
});

test("CSV import, literal filter, sorting, projection and paging", async () => {
  const file = path.join(profile, "owned.csv");
  fs.writeFileSync(
    file,
    "Name,Value,Other\n" +
      Array.from(
        { length: 120 },
        (_, i) => `${i % 2 ? "a[" : "plain"},${i},group`,
      ).join("\n"),
  );
  const before = fs.readFileSync(file);
  await pick(file);
  await page
    .getByRole("button", { name: "Открыть данные", exact: true })
    .click();
  await done();
  expect((await state()).dataset.rows).toBe(120);
  await page.getByRole("button", { name: "Следующая страница" }).click();
  await expect.poll(async () => (await state()).table.offset).toBe(50);
  await page.getByRole("textbox", { name: "Поиск в таблице" }).fill("[");
  await page
    .getByRole("combobox", { name: "Колонка фильтра" })
    .selectOption("Name");
  await page
    .getByRole("combobox", { name: "Сортировать по" })
    .selectOption("Value");
  await page.getByRole("button", { name: "Обратный порядок" }).click();
  await page.getByRole("button", { name: "Применить", exact: true }).click();
  await expect.poll(async () => (await state()).table.total).toBe(60);
  expect((await state()).table.rows[0][1]).toBe(119);
  await page.getByRole("button", { name: "Колонки", exact: true }).click();
  await page
    .locator(".columns-picker label")
    .filter({ hasText: "Other" })
    .getByRole("checkbox")
    .uncheck();
  await page.getByRole("button", { name: "Применить", exact: true }).click();
  await expect
    .poll(async () => (await state()).table.columns)
    .toEqual(["Name", "Value"]);
  expect(fs.readFileSync(file)).toEqual(before);
});

test("data export CSV and XLSX, cancellation, collision, source unchanged", async () => {
  await demo();
  const csv = path.join(profile, "owned-export.csv"),
    xlsx = path.join(profile, "owned-export.xlsx");
  await exportTo(csv);
  await page.getByRole("button", { name: "Экспорт вида" }).click();
  await expect
    .poll(() => fs.existsSync(csv) && fs.statSync(csv).size > 0)
    .toBe(true);
  expect(fs.readFileSync(csv, "utf8")).toContain("Measurement");
  await exportTo(xlsx);
  await page.getByRole("button", { name: "Экспорт вида" }).click();
  await expect
    .poll(() => fs.existsSync(xlsx) && fs.statSync(xlsx).size > 0)
    .toBe(true);
  expect(fs.readFileSync(xlsx).subarray(0, 2).toString()).toBe("PK");
  const before = fs.readFileSync(csv);
  await exportTo(csv);
  await page.getByRole("button", { name: "Экспорт вида" }).click();
  await expect(page.getByRole("alert")).toContainText("существует");
  expect(fs.readFileSync(csv)).toEqual(before);
  await app.evaluate(({ dialog }) => {
    dialog.showSaveDialog = async () => ({ canceled: true });
  });
  await page.getByRole("button", { name: "Экспорт вида" }).click();
  expect((await state()).dataset.rows).toBe(180);
});

test("real grouped charts, line mode and scientific PNG export", async () => {
  await demo();
  await nav("Графики");
  await page
    .getByRole("combobox", { name: "Ось X", exact: true })
    .selectOption("Channel");
  await page.getByRole("button", { name: "Построить", exact: true }).click();
  await done();
  expect((await state()).chart.groups).toBe(3);
  await expect(
    page.getByRole("img", { name: /Столбчатый график/ }),
  ).toBeVisible();
  await page
    .getByRole("combobox", { name: "Вид графика" })
    .selectOption("line");
  await page.getByRole("button", { name: "Построить", exact: true }).click();
  await done();
  await expect(
    page.getByRole("img", { name: /Линейный график/ }),
  ).toBeVisible();
  const png = path.join(profile, "owned-chart.png");
  await exportTo(png);
  await page.getByRole("button", { name: "Сохранить PNG" }).click();
  await expect.poll(() => fs.existsSync(png)).toBe(true);
  expect(fs.readFileSync(png).subarray(0, 8)).toEqual(
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
  );
});

test("actual training, single prediction, batch export and model persistence", async () => {
  await demo();
  await train();
  let s = await state();
  expect(s.model.metrics.train_rows + s.model.metrics.test_rows).toBe(180);
  expect(s.model.metrics.accuracy).toBeGreaterThanOrEqual(0);
  const id = s.model.id;
  const artifact = path.join(profile, "owned-model.datalyze");
  await exportTo(artifact);
  await page
    .getByRole("button", { name: "Экспорт модели", exact: true })
    .click();
  await expect
    .poll(() => {
      try {
        return JSON.parse(fs.readFileSync(artifact, "utf8")).format;
      } catch {
        return "";
      }
    })
    .toBe("datalyze-mlp");
  expect(JSON.parse(fs.readFileSync(artifact, "utf8")).format).toBe(
    "datalyze-mlp",
  );
  await nav("Прогноз");
  await page
    .getByRole("textbox", { name: "Measurement", exact: true })
    .fill("55");
  await page.getByLabel("Channel", { exact: true }).fill("UNSEEN");
  await page
    .getByRole("button", { name: "Получить прогноз", exact: true })
    .click();
  await expect.poll(async () => !!(await state()).prediction).toBe(true);
  await expect(page.locator(".inline-warning")).toContainText("Channel");
  await page.getByRole("button", { name: "Рассчитать", exact: true }).click();
  await expect.poll(async () => (await state()).batch?.total).toBe(180);
  const batch = path.join(profile, "owned-batch.csv");
  await exportTo(batch);
  await page.getByRole("button", { name: "Экспорт CSV / XLSX" }).click();
  await expect
    .poll(() => fs.existsSync(batch) && fs.statSync(batch).size > 0)
    .toBe(true);
  expect(fs.readFileSync(batch, "utf8")).toContain("Model_Prediction");
  await app.close();
  await launch();
  expect((await state()).dataset).toBeNull();
  await nav("Модели");
  await page.locator(".saved-model").first().click();
  expect((await state()).model.id).toBe(id);
});

test("cancel training preserves previously completed model and dataset", async () => {
  await demo();
  await train(2);
  const id = (await state()).model.id;
  await page.getByRole("textbox", { name: "Скрытые слои" }).fill("300,300");
  await page
    .getByRole("spinbutton", { name: "Эпохи", exact: true })
    .fill("500");
  await page
    .getByRole("button", { name: "Обучить модель", exact: true })
    .click();
  await expect.poll(async () => (await state()).busy).toBe(true);
  await page.getByRole("button", { name: "Остановить", exact: true }).click();
  await done();
  expect((await state()).model.id).toBe(id);
  expect((await state()).dataset.rows).toBe(180);
});

test("Excel sheet selection and failed import retain previous dataset", async () => {
  execFileSync(
    path.join(root, ".build-env/Scripts/python.exe"),
    [path.join(root, "tests/create_fixtures.py"), profile],
    { windowsHide: true, stdio: "pipe" },
  );
  const file = path.join(profile, "owned.xlsx"),
    before = fs.readFileSync(file);
  await pick(file);
  await page.getByRole("combobox", { name: "Лист Excel" }).selectOption("Two");
  await page
    .getByRole("button", { name: "Открыть данные", exact: true })
    .click();
  await done();
  expect((await state()).dataset.sheet).toBe("Two");
  expect((await state()).table.rows[0][0]).toBe(10);
  expect(fs.readFileSync(file)).toEqual(before);
  const bad = path.join(profile, "bad.csv");
  fs.writeFileSync(bad, "a,a\n1,2\n");
  await pick(bad);
  await page
    .getByRole("button", { name: "Открыть данные", exact: true })
    .click();
  await expect.poll(async () => (await state()).busy).toBe(false);
  expect((await state()).error).toContain("повторяются");
  expect((await state()).dataset.sheet).toBe("Two");
  await page.getByRole("button", { name: "Скрыть сообщение" }).click();
  await expect.poll(async () => (await state()).error).toBe("");
});

test("legacy model requires native trust then converts without invented metrics", async () => {
  execFileSync(
    path.join(root, ".build-env/Scripts/python.exe"),
    [path.join(root, "tests/create_fixtures.py"), profile],
    { windowsHide: true, stdio: "pipe" },
  );
  const file = path.join(profile, "owned-legacy.pkl"),
    before = fs.readFileSync(file);
  await nav("Модели");
  await app.evaluate(({ dialog }, file) => {
    dialog.showOpenDialog = async () => ({
      canceled: false,
      filePaths: [file],
    });
    dialog.showMessageBox = async (owner, options) => {
      globalThis.trustPrompt = options;
      return { response: 0 };
    };
  }, file);
  await page
    .getByRole("button", { name: "Открыть модель", exact: true })
    .click();
  expect((await state()).model).toBeNull();
  expect(await app.evaluate(() => globalThis.trustPrompt.defaultId)).toBe(0);
  await app.evaluate(({ dialog }) => {
    dialog.showMessageBox = async () => ({ response: 1 });
  });
  await page
    .getByRole("button", { name: "Открыть модель", exact: true })
    .click();
  await done();
  expect((await state()).model.metrics.accuracy).toBeNull();
  expect((await state()).model.classes.sort()).toEqual(["High", "Low"]);
  expect(fs.readFileSync(file)).toEqual(before);
});

test("untrusted model JSON rejected without losing selected model", async () => {
  await demo();
  await train(2);
  const id = (await state()).model.id;
  const file = path.join(profile, "bad.datalyze");
  fs.writeFileSync(
    file,
    JSON.stringify({ format: "datalyze-mlp", version: 999 }),
  );
  await app.evaluate(({ dialog }, file) => {
    dialog.showOpenDialog = async () => ({
      canceled: false,
      filePaths: [file],
    });
  }, file);
  await page
    .getByRole("button", { name: "Открыть модель", exact: true })
    .click();
  await expect.poll(async () => (await state()).busy).toBe(false);
  expect((await state()).error).toBeTruthy();
  expect((await state()).model.id).toBe(id);
});

test("three sizes, both themes, zoom and keyboard with final screenshots", async () => {
  await demo();
  fs.mkdirSync(path.join(root, "docs/screenshots"), { recursive: true });
  for (const [width, height] of [
    [1400, 920],
    [1100, 760],
    [940, 680],
  ]) {
    await app.evaluate(
      ({ BrowserWindow }, { width, height }) =>
        BrowserWindow.getAllWindows()[0].setSize(width, height),
      { width, height },
    );
    await page.waitForTimeout(250);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
  await app.evaluate(({ BrowserWindow }) =>
    BrowserWindow.getAllWindows()[0].setSize(1400, 920),
  );
  await page.waitForTimeout(250);
  await page.screenshot({
    path: path.join(root, "docs/screenshots/table-light.png"),
  });
  await page.getByRole("button", { name: "Тёмная тема", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.waitForTimeout(250);
  await page.screenshot({
    path: path.join(root, "docs/screenshots/table-dark.png"),
  });
  await nav("Графики");
  await page
    .getByRole("combobox", { name: "Ось X", exact: true })
    .selectOption("Channel");
  await page.getByRole("button", { name: "Построить", exact: true }).click();
  await done();
  await page.screenshot({
    path: path.join(root, "docs/screenshots/chart-dark.png"),
  });
  await page.keyboard.press("Tab");
  expect(
    await page.evaluate(() => document.activeElement.tagName !== "BODY"),
  ).toBe(true);
  await app.evaluate(({ BrowserWindow }) => {
    BrowserWindow.getAllWindows()[0].setSize(940, 680);
    BrowserWindow.getAllWindows()[0].webContents.setZoomFactor(1.5);
  });
  await page.waitForTimeout(250);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await app.evaluate(({ BrowserWindow }) => {
    BrowserWindow.getAllWindows()[0].webContents.setZoomFactor(1);
    BrowserWindow.getAllWindows()[0].setSize(1400, 920);
  });
  await train(3);
  await page.screenshot({
    path: path.join(root, "docs/screenshots/model-dark.png"),
  });
});

test("close active operation can continue then stops owned backend and task", async () => {
  await demo();
  await nav("Модели");
  await page.evaluate(() =>
    window.datalyze.train({
      target: "Group",
      features: ["Measurement", "Channel"],
      layers: [300, 300],
      epochs: 500,
    }),
  );
  await expect.poll(async () => (await state()).busy).toBe(true);
  await app.evaluate(({ dialog, BrowserWindow }) => {
    dialog.showMessageBox = async (owner, options) => {
      globalThis.exitPrompt = options;
      return { response: 0 };
    };
    BrowserWindow.getAllWindows()[0].close();
  });
  await expect
    .poll(() => app.evaluate(() => globalThis.exitPrompt?.title))
    .toBe("Операция выполняется");
  expect((await state()).busy).toBe(true);
  await app.evaluate(({ dialog, BrowserWindow }) => {
    dialog.showMessageBox = async () => ({ response: 1 });
    BrowserWindow.getAllWindows()[0].close();
  });
  await expect
    .poll(
      () => childProcess.exitCode !== null || childProcess.signalCode !== null,
      { timeout: 15000 },
    )
    .toBe(true);
});

test("second instance focuses existing workspace", async () => {
  await demo();
  execFileSync(
    process.env.DATALYZE_EXECUTABLE || require("electron"),
    [
      ...(process.env.DATALYZE_EXECUTABLE ? [] : [root]),
      `--profile-dir=${profile}`,
    ],
    { timeout: 10000, windowsHide: true, stdio: "ignore" },
  );
  expect((await state()).dataset.rows).toBe(180);
  expect(
    await app.evaluate(
      ({ BrowserWindow }) => BrowserWindow.getAllWindows().length,
    ),
  ).toBe(1);
});

test("reserved JavaScript property names remain valid feature names", async () => {
  const file = path.join(profile, "reserved.csv");
  fs.writeFileSync(
    file,
    "constructor,__proto__,Target\n" +
      Array.from(
        { length: 40 },
        (_, i) => `${i},${i * 2},${i % 2 ? "A" : "B"}`,
      ).join("\n"),
  );
  await pick(file);
  await page
    .getByRole("button", { name: "Открыть данные", exact: true })
    .click();
  await done();
  await train(2);
  await nav("Прогноз");
  await page
    .getByRole("button", { name: "Получить прогноз", exact: true })
    .click();
  await expect.poll(async () => !!(await state()).prediction).toBe(true);
  expect((await state()).error).toBe("");
});
