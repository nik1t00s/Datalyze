import numpy as np
import pandas as pd
from backend import data, ml, jobs
from backend.service import Service


def test_import_without_console_input(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda *_: (_ for _ in ()).throw(AssertionError("console input")),
    )
    path = tmp_path / "data.CSV"
    path.write_text("x,y\n1,2\n3,4\n")
    frame, _ = data.read(path)
    assert frame.shape == (2, 2)


def test_worker_failure_is_visible_and_connection_closed():
    messages = []

    class Connection:
        closed = False

        def send(self, value):
            messages.append(value)

        def close(self):
            self.closed = True

    connection = Connection()
    jobs.run("unknown", {}, connection)
    assert messages[0]["error"] and connection.closed


def test_bootstrap_without_console_or_automatic_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda *_: (_ for _ in ()).throw(AssertionError("console input")),
    )
    service = Service(tmp_path)
    assert service.frame is None and not service.snapshot()["busy"]


def test_preprocessing_fits_train_only_and_reorders_columns():
    frame = pd.DataFrame(
        {"x": range(40), "group": ["a", "b"] * 20, "target": [0, 1] * 20}
    )
    train, test, _, _, spec, _, split = ml.prepare(
        frame, "target", ["x", "group"], ml.settings({})
    )
    assert spec[0]["median"] == frame.iloc[split["train_indices"]]["x"].median()
    a, _ = ml.transform(frame[["group", "x"]].head(), spec)
    b, _ = ml.transform(frame[["x", "group"]].head(), spec)
    np.testing.assert_array_equal(a, b)
    assert len(train) == 32 and len(test) == 8


def test_form_schema_uses_trained_features():
    model = ml.train(
        data.demo(),
        dict(target="Group", features=["Measurement", "Channel"], epochs=3, layers=[5]),
    )
    assert [f["name"] for f in model["features"]] == ["Measurement", "Channel"]
    assert ml.predict(model, data.demo()[["Channel", "Measurement"]].head())["classes"]
