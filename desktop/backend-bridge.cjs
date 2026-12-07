"use strict";
const { spawn } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");
const readline = require("node:readline");
class BackendBridge {
  constructor({
    packaged,
    resources,
    root,
    profile,
    output,
    legacy,
    onJob,
    onError,
  }) {
    this.pending = new Map();
    this.counter = 0;
    this.snapshot = null;
    this.onJob = onJob;
    this.onError = onError;
    this.stderr = "";
    this.closed = false;
    const executable = packaged
      ? path.join(resources, "backend", "datalyze-backend.exe")
      : process.env.DATALYZE_PYTHON ||
        path.join(root, ".build-env", "Scripts", "python.exe");
    if (!fs.existsSync(executable))
      throw new Error(
        "Обработчик не найден. Подготовьте Python-окружение и сборку backend.",
      );
    this.process = spawn(
      executable,
      [
        ...(packaged ? [] : ["-u", path.join(root, "backend", "worker.py")]),
        "--profile-dir",
        profile,
      ],
      {
        windowsHide: true,
        stdio: ["pipe", "pipe", "pipe"],
        env: {
          ...process.env,
          MPLCONFIGDIR: path.join(profile, "matplotlib-cache"),
        },
      },
    );
    this.process.stderr.setEncoding("utf8");
    this.process.stderr.on("data", (chunk) => {
      this.stderr = (this.stderr + chunk).slice(-8000);
    });
    readline
      .createInterface({ input: this.process.stdout })
      .on("line", (line) => {
        let data;
        try {
          data = JSON.parse(line);
        } catch {
          return this.fail(new Error("Обработчик вернул некорректный ответ."));
        }
        if (data.event === "snapshot") {
          this.snapshot = data.payload;
          this.onJob(data.payload);
          return;
        }
        const request = this.pending.get(data.id);
        if (!request) return;
        this.pending.delete(data.id);
        clearTimeout(request.timer);
        if (data.error) request.reject(new Error(data.error));
        else request.resolve(data.result);
      });
    this.process.on("error", (error) => this.fail(error));
    this.process.on("exit", (code) => {
      this.closed = true;
      this.fail(
        new Error(this.stderr || `Обработчик завершился (код ${code}).`),
      );
      if (!this.disposing)
        this.onError(
          "Загрузчик неожиданно завершился. Перезапустите Datalyze.",
        );
    });
    this.process.stdin.on("error", (error) => {
      if (!this.closed) this.fail(error);
    });
  }
  fail(error) {
    for (const request of this.pending.values()) {
      clearTimeout(request.timer);
      request.reject(error);
    }
    this.pending.clear();
  }
  request(method, params = {}) {
    if (this.closed)
      return Promise.reject(
        new Error("Обработчик завершён. Перезапустите приложение."),
      );
    const id = ++this.counter;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error("Обработчик не ответил вовремя."));
      }, 30000);
      this.pending.set(id, { resolve, reject, timer });
      this.process.stdin.write(
        JSON.stringify({ id, method, params }) + "\n",
        (error) => {
          if (error) {
            clearTimeout(timer);
            this.pending.delete(id);
            reject(error);
          }
        },
      );
    });
  }
  async dispose() {
    if (this.closed) return true;
    this.disposing = true;
    try {
      await this.request("shutdown");
    } catch {
      this.disposing = false;
      return false;
    }
    this.process.stdin.end();
    for (let index = 0; index < 160 && !this.closed; index++)
      await new Promise((resolve) => setTimeout(resolve, 50));
    return this.closed;
  }
}
module.exports = { BackendBridge };
