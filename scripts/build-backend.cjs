const { spawnSync } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");
const root = path.resolve(__dirname, "..");
const python =
  process.env.DATALYZE_PYTHON ||
  path.join(root, ".build-env", "Scripts", "python.exe");
if (!fs.existsSync(python))
  throw new Error("Подготовьте .build-env по README перед сборкой backend.");
const result = spawnSync(
  python,
  [
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onedir",
    "--name",
    "datalyze-backend",
    "--distpath",
    "build/backend",
    "--workpath",
    "build/pyinstaller",
    "--specpath",
    "build",
    "--paths",
    ".",
    "--exclude-module",
    "tkinter",
    "--exclude-module",
    "PyQt6",
    "--exclude-module",
    "IPython",
    "--exclude-module",
    "pytest",
    "backend/worker.py",
  ],
  { cwd: root, stdio: "inherit", windowsHide: true },
);
if (result.error) throw result.error;
process.exitCode = result.status || 0;
