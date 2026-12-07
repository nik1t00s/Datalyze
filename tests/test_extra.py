import numpy as np
import pandas as pd
import pytest
from sklearn.neural_network import MLPClassifier
from backend import data, ml, charts
from backend.service import Service


def test_multiclass_portable_softmax_matches_sklearn():
    frame = data.demo()
    frame["Target"] = np.where(
        frame.Measurement < 45, "A", np.where(frame.Measurement < 55, "B", "C")
    )
    artifact = ml.train(
        frame,
        dict(
            target="Target", features=["Measurement", "Channel"], epochs=3, layers=[5]
        ),
    )
    x, _ = ml.transform(frame.head(), artifact["features"])
    model = MLPClassifier(activation=artifact["activation"])
    model.coefs_ = [np.array(v) for v in artifact["weights"]]
    model.intercepts_ = [np.array(v) for v in artifact["biases"]]
    model.n_layers_ = len(model.coefs_) + 1
    model.n_outputs_ = 3
    model.out_activation_ = "softmax"
    model.classes_ = np.arange(3)
    model.n_features_in_ = x.shape[1]
    np.testing.assert_allclose(
        ml.predict(artifact, frame.head())["probabilities"],
        model.predict_proba(x),
        rtol=1e-10,
    )


def test_own_legacy_pickle_converts_without_changing_inference(tmp_path):
    from neural_network import CancerPredictor

    frame = pd.DataFrame(
        {"x": range(40), "group": ["a", "b"] * 20, "target": ["Low", "High"] * 20}
    )
    old = CancerPredictor(hidden_layer_sizes=(5,))
    old.model.max_iter = 3
    x, _, y, _ = old.preprocess_data(frame, "target")
    old.train(x, y)
    path = tmp_path / "owned.pkl"
    old.save_model(path)
    before = path.read_bytes()
    converted = ml.trusted_legacy(path)
    new = ml.predict(converted, frame.head())
    old_x, _ = old.preprocess_data(frame.head())
    np.testing.assert_allclose(
        new["probabilities"], old.model.predict_proba(old_x), rtol=1e-10
    )
    assert converted["metrics"]["accuracy"] is None and path.read_bytes() == before


def test_chart_png_supports_missing_series_values():
    frame = pd.DataFrame({"group": ["A", "B"], "x": [1, None], "y": [None, 2]})
    image = charts.render_png(frame, dict(x="group", ys=["x", "y"], kind="bar"))
    assert image.startswith(b"\x89PNG")


def test_duplicate_excel_headers_rejected(tmp_path):
    path = tmp_path / "duplicate.xlsx"
    pd.DataFrame([[1, 2]], columns=["x", "x"]).to_excel(path, index=False)
    with pytest.raises(ValueError, match="повторяются"):
        data.read(path)


def test_failed_new_export_does_not_leave_own_partial_file(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("owned simulated failure")

    monkeypatch.setattr(pd.DataFrame, "to_csv", fail)
    path = tmp_path / "owned.csv"
    with pytest.raises(OSError):
        data.export(pd.DataFrame({"x": [1]}), path)
    assert not path.exists()
