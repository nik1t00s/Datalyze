import copy, json
import numpy as np
import pandas as pd
import pytest
from sklearn.neural_network import MLPClassifier
from backend import data, ml


@pytest.fixture
def trained():
    return ml.train(
        data.demo(),
        dict(
            target="Group",
            features=["Measurement", "Intensity", "Channel"],
            epochs=5,
            layers=[6],
        ),
    )


def test_unrelated_missing_column_does_not_drop_rows():
    frame = data.demo()
    frame["unused"] = None
    model = ml.train(
        frame,
        dict(target="Group", features=["Measurement", "Channel"], epochs=2, layers=[4]),
    )
    assert model["metrics"]["train_rows"] + model["metrics"]["test_rows"] == 180


def test_imputation_uses_train_statistics_and_stratified_split():
    frame = data.demo()
    frame.loc[:15, "Measurement"] = np.nan
    frame.loc[:10, "Channel"] = None
    a, b, y, z, spec, classes, split = ml.prepare(
        frame, "Group", ["Measurement", "Channel"], ml.settings({})
    )
    assert len(a) + len(b) == 180 and np.isfinite(a).all()
    assert (
        spec[0]["median"] == frame.iloc[split["train_indices"]]["Measurement"].median()
    )
    assert set(y) == set(z)


def test_portable_inference_matches_sklearn(trained):
    x, _ = ml.transform(data.demo().head(), trained["features"])
    reference = MLPClassifier(activation=trained["activation"])
    reference.coefs_ = [np.array(v) for v in trained["weights"]]
    reference.intercepts_ = [np.array(v) for v in trained["biases"]]
    reference.n_layers_ = len(reference.coefs_) + 1
    reference.n_outputs_ = 1
    reference.out_activation_ = "logistic"
    reference.classes_ = np.arange(2)
    reference.n_features_in_ = x.shape[1]
    expected = reference.predict_proba(x)
    actual = ml.predict(trained, data.demo().head())
    np.testing.assert_allclose(
        actual["probabilities"], expected, rtol=1e-10, atol=1e-10
    )


def test_safe_roundtrip_unknown_category(tmp_path, trained):
    path = tmp_path / "model.datalyze"
    path.write_text(json.dumps(trained), encoding="utf-8")
    restored = ml.read_model(path)
    frame = data.demo().head()
    frame["Channel"] = "UNSEEN"
    result = ml.predict(restored, frame)
    assert result["unknown"] == {"Channel": 5} and len(result["classes"]) == 5


def test_missing_feature_and_invalid_number(trained):
    frame = data.demo().head()
    with pytest.raises(ValueError):
        ml.predict(trained, frame.drop(columns=["Channel"]))
    frame["Measurement"] = "not a number"
    with pytest.raises(ValueError):
        ml.predict(trained, frame)


def test_target_never_fabricated():
    frame = data.demo()
    before = frame.copy()
    with pytest.raises(ValueError):
        ml.train(frame, dict(target="Risk_Level", features=["Measurement"], epochs=1))
    pd.testing.assert_frame_equal(frame, before)
    assert "Risk_Level" not in frame


@pytest.mark.parametrize(
    "patch",
    [
        dict(layers=[0]),
        dict(layers=[513]),
        dict(epochs=0),
        dict(epochs=True),
        dict(rate=float("nan")),
        dict(rate=0),
        dict(test_size=0.9),
        dict(activation="bad"),
    ],
)
def test_parameters(patch):
    with pytest.raises(ValueError):
        ml.settings(patch)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda m: m.update(version=99),
        lambda m: m["features"][0].update(scale=0),
        lambda m: m["weights"][0][0].__setitem__(0, float("nan")),
        lambda m: m.update(classes=["only"]),
        lambda m: m.update(weights=[]),
    ],
)
def test_bad_model(trained, mutate):
    model = copy.deepcopy(trained)
    mutate(model)
    with pytest.raises(ValueError):
        ml.validate_model(model)


def test_pickle_not_implicit(tmp_path):
    path = tmp_path / "unsafe.pkl"
    path.write_bytes(b"not a pickle")
    with pytest.raises(ValueError):
        ml.read_model(path)


def test_rare_class():
    frame = pd.DataFrame({"x": range(10), "target": ["a"] * 9 + ["b"]})
    with pytest.raises(ValueError):
        ml.train(frame, dict(target="target", features=["x"], epochs=1))


def test_chunked_prediction(trained):
    frame = pd.concat([data.demo()] * 7, ignore_index=True)
    result = ml.predict(trained, frame)
    assert (
        len(result["classes"]) == 1260
        and result["classes"][:3] == ml.predict(trained, frame.head(3))["classes"]
    )
