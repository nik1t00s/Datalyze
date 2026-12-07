import pandas as pd
import pytest
from backend.service import Service
from backend import data


def wait(service):
    service.worker.join(30)
    assert not service.worker.is_alive()
    assert not service.busy
    assert not service.error, service.error


def test_failed_import_keeps_previous_dataset(tmp_path):
    service = Service(tmp_path)
    service.handle("demo")
    wait(service)
    before = service.frame.copy()
    service.handle("import", dict(path=str(tmp_path / "missing.csv")))
    service.worker.join(30)
    assert service.error
    pd.testing.assert_frame_equal(service.frame, before)
    assert not service.busy
    service.handle("shutdown")


def test_real_process_cancel_keeps_previous_dataset(tmp_path):
    service = Service(tmp_path)
    service.frame = data.demo()
    before = service.frame.copy()
    service.handle(
        "train",
        dict(
            target="Group",
            features=["Measurement", "Channel"],
            layers=[200, 200],
            epochs=500,
        ),
    )
    service.handle("cancel")
    service.worker.join(30)
    assert not service.busy and not service.error
    pd.testing.assert_frame_equal(service.frame, before)
    assert service.model is None
    service.handle("shutdown")


def test_training_persistence_and_prediction_after_restart(tmp_path):
    service = Service(tmp_path)
    service.frame = data.demo()
    service.handle(
        "train",
        dict(target="Group", features=["Measurement", "Channel"], layers=[5], epochs=3),
    )
    wait(service)
    id = service.model_id
    assert len(service.models) == 1
    service.handle("predict", dict(values={"Measurement": 50, "Channel": "North"}))
    assert service.prediction["classes"]
    service.handle("shutdown")
    other = Service(tmp_path)
    other.handle("select_model", dict(id=id))
    assert other.model["features"][0]["name"] == "Measurement"
    other.handle("shutdown")


def test_busy_guard_and_shutdown(tmp_path):
    service = Service(tmp_path)
    service.handle("demo")
    with pytest.raises(ValueError):
        service.handle("theme", dict(theme="dark"))
    service.handle("shutdown")
    assert not service.busy and service.closed


def test_corrupted_user_files_preserved(tmp_path):
    (tmp_path / "models").mkdir()
    path = tmp_path / "models/own.datalyze"
    path.write_text("{bad")
    prefs = tmp_path / "preferences.json"
    prefs.write_text("{bad")
    service = Service(tmp_path)
    assert service.warning and not service.models
    assert path.read_text() == "{bad" and prefs.read_text() == "{bad"
