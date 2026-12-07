import copy, json, multiprocessing, os, threading, time, uuid
from pathlib import Path
from . import data, ml, charts, jobs


class Service:
    def __init__(self, profile, send=lambda *_: None):
        self.profile = Path(profile).resolve()
        self.profile.mkdir(parents=True, exist_ok=True)
        self.model_dir = self.profile / "models"
        self.model_dir.mkdir(exist_ok=True)
        self.send = send
        self.lock = threading.RLock()
        self.worker = None
        self.process = None
        self.cancelled = threading.Event()
        self.closed = False
        self.frame = None
        self.metadata = None
        self.dataset = None
        self.table = None
        self.chart = None
        self.model = None
        self.model_id = None
        self.prediction = None
        self.batch = None
        self.archive = None
        self.progress = 0
        self.busy = False
        self.message = "Откройте таблицу или начните с примера"
        self.error = ""
        self.warning = ""
        self.revision = 0
        self.theme = "light"
        self.models = []
        settings = self.profile / "preferences.json"
        if settings.is_file():
            try:
                self.theme = json.loads(settings.read_text(encoding="utf-8"))["theme"]
                assert self.theme in ("light", "dark")
            except (ValueError, KeyError, OSError, AssertionError):
                self.theme = "light"
                self.warning = "Настройки темы повреждены. Файл сохранён до явного выбора новой темы."
        self.refresh_models()

    def refresh_models(self):
        self.models = []
        for path in sorted(
            self.model_dir.glob("*.datalyze"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )[:100]:
            try:
                value = ml.read_model(path)
                self.models.append(
                    dict(
                        id=path.stem,
                        name=value["name"],
                        target=value["target"],
                        created=value["created"],
                        accuracy=value["metrics"].get("accuracy"),
                    )
                )
            except (ValueError, OSError, TypeError):
                self.warning = (
                    "Некоторые модели не прочитаны; исходные файлы сохранены."
                )

    def snapshot(self):
        with self.lock:
            model = None
            if self.model:
                model = {
                    key: self.model[key]
                    for key in (
                        "name",
                        "target",
                        "created",
                        "features",
                        "classes",
                        "metrics",
                    )
                }
                model["id"] = self.model_id
            return copy.deepcopy(
                dict(
                    revision=self.revision,
                    theme=self.theme,
                    busy=self.busy,
                    progress=self.progress,
                    message=self.message,
                    error=self.error,
                    warning=self.warning,
                    dataset=self.dataset,
                    table=self.table,
                    chart=self.chart,
                    model=model,
                    models=self.models,
                    prediction=self.prediction,
                    batch=self.batch,
                    archive=(
                        {key: self.archive[key] for key in ("files", "reference")}
                        if self.archive
                        else None
                    ),
                )
            )

    def emit(self):
        with self.lock:
            self.revision += 1
            value = self.snapshot()
        self.send(dict(event="snapshot", payload=value))

    def idle(self):
        if self.busy:
            raise ValueError("Дождитесь завершения операции или остановите её.")
        if self.closed:
            raise ValueError("Обработчик завершён.")

    def require_data(self):
        if self.frame is None:
            raise ValueError("Сначала откройте таблицу.")

    def launch(self, kind, payload):
        self.idle()
        self.busy = True
        self.error = ""
        self.progress = 0
        self.message = "Подготавливаем операцию…"
        self.cancelled.clear()
        self.worker = threading.Thread(
            target=self.supervise, args=(kind, payload), daemon=True
        )
        self.worker.start()
        self.emit()
        return self.snapshot()

    def supervise(self, kind, payload):
        receiver = None
        process = None
        try:
            context = multiprocessing.get_context("spawn")
            receiver, sender = context.Pipe(duplex=False)
            process = context.Process(
                target=jobs.run, args=(kind, payload, sender), daemon=True
            )
            self.process = process
            process.start()
            sender.close()
            outcome = None
            last = 0
            while True:
                if self.cancelled.is_set():
                    if process.is_alive():
                        process.terminate()
                    raise InterruptedError(
                        "Операция остановлена. Предыдущие данные и модель сохранены."
                    )
                if receiver.poll(0.05):
                    message = receiver.recv()
                    if message.get("event") == "progress":
                        self.progress = message["fraction"]
                        self.message = message["message"]
                        if time.monotonic() - last > 0.15:
                            self.emit()
                            last = time.monotonic()
                    elif "error" in message:
                        raise ValueError(message["error"])
                    elif "result" in message:
                        outcome = message["result"]
                        break
                elif not process.is_alive():
                    raise ValueError("Обработчик операции завершился без результата.")
            process.join(5)
            if self.cancelled.is_set():
                raise InterruptedError("Операция остановлена.")
            with self.lock:
                if kind in ("import", "demo", "archive"):
                    frame, metadata = outcome
                    dataset = data.summary(frame, metadata)
                    table = data.page(frame, {})
                    self.frame = frame
                    self.metadata = metadata
                    self.dataset = dataset
                    self.table = table
                    self.chart = None
                    self.batch = None
                    self.prediction = None
                elif kind in ("train", "model", "legacy_model"):
                    model = ml.validate_model(outcome)
                    id = uuid.uuid4().hex
                    self.save_new(
                        self.model_dir / (id + ".datalyze"),
                        json.dumps(model, ensure_ascii=False, allow_nan=False).encode(
                            "utf-8"
                        ),
                    )
                    self.model = model
                    self.model_id = id
                    self.prediction = None
                    self.batch = None
                    self.refresh_models()
                elif kind == "chart":
                    self.chart = outcome
                elif kind == "kaggle":
                    self.archive = outcome
                self.progress = 1
                self.message = "Готово"
        except InterruptedError as error:
            self.message = str(error)
        except (Exception, EOFError) as error:
            self.error = str(error) or "Не удалось выполнить операцию"
            self.message = "Операция не выполнена"
        finally:
            if process:
                if process.is_alive():
                    process.terminate()
                process.join(5)
                process.close()
            if receiver:
                receiver.close()
            self.process = None
            self.busy = False
            self.emit()

    @staticmethod
    def save_new(path, content):
        path = Path(path)
        with path.open("xb") as stream:
            identity = os.fstat(stream.fileno()).st_ino
            try:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                try:
                    if path.stat().st_ino == identity:
                        path.unlink()
                except FileNotFoundError:
                    pass
                raise

    def handle(self, method, params=None):
        params = params or {}
        if not isinstance(params, dict):
            raise ValueError("Неверные параметры.")
        if method == "bootstrap":
            return self.snapshot()
        if method == "dismiss":
            self.error = ""
            self.warning = ""
            self.emit()
            return self.snapshot()
        if method == "cancel":
            self.cancelled.set()
            return self.snapshot()
        if method == "shutdown":
            self.cancelled.set()
            if self.worker:
                self.worker.join(15)
            if self.worker and self.worker.is_alive():
                raise ValueError("Обработчик ещё завершает операцию. Повторите выход.")
            self.closed = True
            return True
        with self.lock:
            self.idle()
            if method == "theme":
                theme = params.get("theme")
                if theme not in ("light", "dark"):
                    raise ValueError("Неизвестная тема.")
                path = self.profile / "preferences.json"
                temp = path.with_suffix(".tmp")
                temp.write_text(json.dumps(dict(theme=theme)), encoding="utf-8")
                temp.replace(path)
                self.theme = theme
            elif method == "import":
                return self.launch("import", params)
            elif method == "sheets":
                return data.workbook_sheets(params["path"])
            elif method == "demo":
                return self.launch("demo", {})
            elif method == "page":
                self.require_data()
                self.table = data.page(self.frame, params)
            elif method == "chart":
                self.require_data()
                return self.launch("chart", dict(frame=self.frame, params=params))
            elif method == "train":
                self.require_data()
                ml.settings(params)
                return self.launch("train", dict(frame=self.frame, params=params))
            elif method == "open_model":
                return self.launch("model", params)
            elif method == "legacy_model":
                return self.launch("legacy_model", params)
            elif method == "select_model":
                id = params.get("id")
                if not isinstance(id, str) or not any(
                    row["id"] == id for row in self.models
                ):
                    raise ValueError("Модель не найдена.")
                model = ml.read_model(self.model_dir / (id + ".datalyze"))
                self.model = model
                self.model_id = id
                self.prediction = None
                self.batch = None
            elif method == "predict":
                if self.model is None:
                    raise ValueError("Сначала выберите обученную модель.")
                import pandas as pd

                self.prediction = ml.predict(
                    self.model, pd.DataFrame([params["values"]])
                )
            elif method == "predict_batch":
                self.require_data()
                if self.model is None:
                    raise ValueError("Сначала выберите обученную модель.")
                result = ml.predict(self.model, self.frame)
                self.batch = dict(
                    total=len(result["classes"]),
                    columns=["Класс модели"],
                    rows=[[value] for value in result["classes"][:50]],
                    unknown=result["unknown"],
                )
                self.batch_result = result
            elif method == "export_data":
                self.require_data()
                path = Path(params["path"])
                if path.suffix.lower() not in (".csv", ".xlsx"):
                    raise ValueError("Выберите CSV или XLSX.")
                if params.get("batch"):
                    if self.batch is None:
                        raise ValueError("Сначала выполните пакетный прогноз.")
                    result = self.frame.copy()
                    column = "Model_Prediction"
                    while column in result:
                        column += "_"
                    result[column] = self.batch_result["classes"]
                    return data.export(result, path)
                return data.export(self.frame, path, params.get("view"))
            elif method == "export_model":
                if self.model is None:
                    raise ValueError("Модель не выбрана.")
                path = Path(params["path"])
                if path.suffix.lower() != ".datalyze":
                    raise ValueError("Используйте расширение .datalyze.")
                self.save_new(
                    path,
                    json.dumps(self.model, ensure_ascii=False, allow_nan=False).encode(
                        "utf-8"
                    ),
                )
                return str(path)
            elif method == "export_chart":
                self.require_data()
                path = Path(params["path"])
                if path.suffix.lower() != ".png":
                    raise ValueError("Используйте PNG.")
                self.save_new(path, charts.render_png(self.frame, params["params"]))
                return str(path)
            elif method == "kaggle":
                return self.launch("kaggle", params)
            elif method == "archive":
                if not self.archive:
                    raise ValueError("Сначала загрузите архив.")
                return self.launch(
                    "archive",
                    dict(
                        content=self.archive["bytes"],
                        name=params["name"],
                        options=params.get("options"),
                    ),
                )
            else:
                raise ValueError("Неизвестная команда.")
            self.emit()
            return self.snapshot()
