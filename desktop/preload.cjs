const { contextBridge, ipcRenderer } = require("electron");
const api = {};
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
  api[method] = (params) => ipcRenderer.invoke("api:" + method, params);
api.pickData = () => ipcRenderer.invoke("data:pick");
api.importData = (params) => ipcRenderer.invoke("data:import", params);
api.openModel = () => ipcRenderer.invoke("model:open");
api.exportData = (view, batch = false) =>
  ipcRenderer.invoke("data:export", view, batch);
api.exportModel = () => ipcRenderer.invoke("model:export");
api.exportChart = (params) => ipcRenderer.invoke("chart:export", params);
api.onState = (callback) => {
  const fn = (_, value) => callback(value);
  ipcRenderer.on("state:changed", fn);
  return () => ipcRenderer.removeListener("state:changed", fn);
};
api.onError = (callback) => {
  const fn = (_, value) => callback(value);
  ipcRenderer.on("backend:error", fn);
  return () => ipcRenderer.removeListener("backend:error", fn);
};
contextBridge.exposeInMainWorld("datalyze", api);
