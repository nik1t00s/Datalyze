"""Исследовательская MLP-классификация; переносимый JSON без pickle."""

import json, math, warnings
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix
from sklearn.preprocessing import RobustScaler
from threadpoolctl import threadpool_limits


def settings(value):
    layers = value.get("layers", [50, 25])
    epochs = value.get("epochs", 100)
    rate = value.get("rate", 0.001)
    activation = value.get("activation", "relu")
    test = value.get("test_size", 0.2)
    if (
        not isinstance(layers, list)
        or not 1 <= len(layers) <= 3
        or any(type(item) is not int or not 1 <= item <= 512 for item in layers)
    ):
        raise ValueError("Слои: 1–3 значения от 1 до 512.")
    if type(epochs) is not int or not 1 <= epochs <= 500:
        raise ValueError("Количество эпох: 1–500.")
    if (
        type(rate) not in (float, int)
        or not math.isfinite(rate)
        or not 0.000001 <= rate <= 1
    ):
        raise ValueError("Скорость обучения: от 0.000001 до 1.")
    if activation not in ("relu", "tanh", "logistic"):
        raise ValueError("Неизвестная функция активации.")
    if type(test) not in (float, int) or not 0.1 <= test <= 0.5:
        raise ValueError("Тестовая доля: 0.1–0.5.")
    return dict(
        layers=layers, epochs=epochs, rate=rate, activation=activation, test_size=test
    )


def token(value):
    return None if pd.isna(value) else str(value)


def prepare(frame, target, features, config):
    if (
        target not in frame
        or not isinstance(features, list)
        or not features
        or len(features) > 50
        or len(features) != len(set(features))
        or target in features
        or any(name not in frame for name in features)
    ):
        raise ValueError("Выберите существующую цель и от 1 до 50 отдельных признаков.")
    frame = frame.loc[frame[target].notna(), features + [target]].replace(
        [np.inf, -np.inf], np.nan
    )
    frame = frame.loc[frame[target].notna()]
    if not 10 <= len(frame) <= 50_000:
        raise ValueError("Для обучения нужно 10–50 000 строк с известной целью.")
    y = frame[target].map(str)
    counts = y.value_counts()
    classes = sorted(counts.index)
    if not 2 <= len(classes) <= 50 or counts.min() < 2:
        raise ValueError("Нужно 2–50 классов, не менее двух строк каждого класса.")
    train, test = train_test_split(
        np.arange(len(frame)),
        test_size=config["test_size"],
        stratify=y,
        random_state=42,
    )
    source = frame.iloc[train]
    spec = []
    dimension = 0
    for name in features:
        if pd.api.types.is_numeric_dtype(frame[name]):
            values = pd.to_numeric(source[name], errors="coerce").replace(
                [np.inf, -np.inf], np.nan
            )
            median = values.median()
            median = 0.0 if pd.isna(median) else float(median)
            scaler = RobustScaler().fit(values.fillna(median).to_numpy().reshape(-1, 1))
            spec.append(
                dict(
                    name=name,
                    kind="number",
                    median=median,
                    center=float(scaler.center_[0]),
                    scale=float(scaler.scale_[0]),
                )
            )
            dimension += 1
        else:
            categories = list(dict.fromkeys(token(item) for item in source[name]))
            if len(categories) > 200:
                raise ValueError(
                    "Слишком много значений в признаке "
                    + name
                    + ". Исключите идентификаторы и свободный текст."
                )
            spec.append(dict(name=name, kind="category", categories=categories))
            dimension += len(categories)
    if dimension > 2000 or dimension * len(frame) > 5_000_000:
        raise ValueError(
            "Слишком большая матрица признаков. Сократите строки или категории."
        )
    widths = [dimension] + config["layers"] + [1 if len(classes) == 2 else len(classes)]
    if sum(a * b + b for a, b in zip(widths, widths[1:])) > 2_000_000:
        raise ValueError("Слишком большая сеть. Уменьшите слои или число признаков.")
    matrix, _ = transform(frame, spec)
    labels = np.array([classes.index(label) for label in y])
    return (
        matrix[train],
        matrix[test],
        labels[train],
        labels[test],
        spec,
        classes,
        dict(
            train_rows=len(train),
            test_rows=len(test),
            omitted_target=len(frame.index) * 0,
            train_indices=train.tolist(),
            test_indices=test.tolist(),
        ),
    )


def transform(frame, spec):
    parts = []
    unknown = {}
    for feature in spec:
        name = feature["name"]
        if name not in frame:
            raise ValueError("Не хватает признака: " + name)
        if feature["kind"] == "number":
            raw = frame[name]
            series = pd.to_numeric(raw, errors="coerce")
            invalid = raw.notna() & series.isna()
            if invalid.any():
                raise ValueError("В числовом признаке " + name + " есть текст.")
            series = series.replace([np.inf, -np.inf], np.nan).fillna(feature["median"])
            parts.append(
                (
                    (series.to_numpy(dtype=float) - feature["center"])
                    / feature["scale"]
                ).reshape(-1, 1)
            )
        else:
            values = [token(value) for value in frame[name]]
            categories = feature["categories"]
            mapping = {value: i for i, value in enumerate(categories)}
            encoded = np.zeros((len(frame), len(categories)))
            count = 0
            for index, value in enumerate(values):
                if value in mapping:
                    encoded[index, mapping[value]] = 1
                else:
                    count += 1
            if count:
                unknown[name] = count
            parts.append(encoded)
    matrix = np.hstack(parts)
    if not np.isfinite(matrix).all():
        raise ValueError("Признаки дают неконечные значения после нормализации.")
    return matrix, unknown


def train(frame, params, progress=lambda *_: None):
    config = settings(params)
    target = params["target"]
    features = params["features"]
    name = params.get("name", "Исследовательская модель")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("Название модели: 1–120 символов.")
    with threadpool_limits(limits=1):
        x_train, x_test, y_train, y_test, spec, classes, split = prepare(
            frame, target, features, config
        )
        model = MLPClassifier(
            hidden_layer_sizes=tuple(config["layers"]),
            activation=config["activation"],
            learning_rate_init=config["rate"],
            max_iter=1,
            random_state=42,
        )
        loss = []
        for epoch in range(config["epochs"]):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model.partial_fit(x_train, y_train, classes=np.arange(len(classes)))
            if not math.isfinite(model.loss_):
                raise ValueError("Обучение разошлось. Уменьшите скорость обучения.")
            loss.append(float(model.loss_))
            progress(
                (epoch + 1) / config["epochs"], f'Эпоха {epoch+1} из {config["epochs"]}'
            )
        predicted = model.predict(x_test)
        accuracy = float(accuracy_score(y_test, predicted))
        baseline = float(np.mean(y_test == np.bincount(y_train).argmax()))
        artifact = dict(
            format="datalyze-mlp",
            version=1,
            name=name.strip(),
            target=target,
            created=datetime.now().isoformat(timespec="seconds"),
            features=spec,
            classes=classes,
            activation=config["activation"],
            weights=[weight.tolist() for weight in model.coefs_],
            biases=[bias.tolist() for bias in model.intercepts_],
            config=config,
            metrics=dict(
                accuracy=accuracy,
                balanced_accuracy=float(balanced_accuracy_score(y_test, predicted)),
                baseline=baseline,
                train_rows=len(x_train),
                test_rows=len(x_test),
                excluded_target=len(frame) - len(x_train) - len(x_test),
                confusion=confusion_matrix(
                    y_test, predicted, labels=np.arange(len(classes))
                ).tolist(),
                loss=loss,
            ),
        )
        validate_model(artifact)
        return artifact


def validate_model(model):
    if (
        not isinstance(model, dict)
        or model.get("format") != "datalyze-mlp"
        or model.get("version") != 1
    ):
        raise ValueError("Неизвестный формат модели.")
    features = model.get("features")
    classes = model.get("classes")
    weights = model.get("weights")
    biases = model.get("biases")
    if (
        not isinstance(features, list)
        or not 1 <= len(features) <= 50
        or not isinstance(classes, list)
        or not 2 <= len(classes) <= 50
        or any(not isinstance(item, str) for item in classes)
        or len(set(classes)) != len(classes)
    ):
        raise ValueError("Повреждена схема модели.")
    dimension = 0
    seen = set()
    for feature in features:
        name = feature.get("name")
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("Повреждены имена признаков.")
        seen.add(name)
        if feature.get("kind") == "number":
            if (
                any(
                    type(feature.get(key)) not in (int, float)
                    or not math.isfinite(feature[key])
                    for key in ("median", "center", "scale")
                )
                or feature["scale"] <= 0
            ):
                raise ValueError("Повреждена нормализация.")
            dimension += 1
        elif feature.get("kind") == "category":
            categories = feature.get("categories")
            if (
                not isinstance(categories, list)
                or not 1 <= len(categories) <= 200
                or any(
                    item is not None and not isinstance(item, str)
                    for item in categories
                )
                or len(set(categories)) != len(categories)
            ):
                raise ValueError("Повреждены категории.")
            dimension += len(categories)
        else:
            raise ValueError("Неизвестный тип признака.")
    if (
        not isinstance(weights, list)
        or not isinstance(biases, list)
        or not 2 <= len(weights) <= 4
        or len(weights) != len(biases)
        or dimension > 2000
    ):
        raise ValueError("Повреждены слои сети.")
    total = 0
    for weight, bias in zip(weights, biases):
        a = np.asarray(weight, dtype=float)
        b = np.asarray(bias, dtype=float)
        if (
            a.ndim != 2
            or b.ndim != 1
            or a.shape[0] != dimension
            or a.shape[1] != len(b)
            or not 1 <= len(b) <= 512
            or not np.isfinite(a).all()
            or not np.isfinite(b).all()
        ):
            raise ValueError("Несовместимые веса сети.")
        total += a.size + b.size
        dimension = len(b)
    if (
        total > 2_000_000
        or dimension != (1 if len(classes) == 2 else len(classes))
        or model.get("activation") not in ("relu", "tanh", "logistic")
    ):
        raise ValueError("Некорректная архитектура модели.")
    for name in ("name", "target", "created"):
        if (
            not isinstance(model.get(name), str)
            or not model[name]
            or len(model[name]) > 300
        ):
            raise ValueError("Некорректное описание модели.")
    metrics = model.get("metrics", {})
    if not isinstance(metrics, dict):
        raise ValueError("Некорректные метрики.")
    for name in ("accuracy", "balanced_accuracy", "baseline"):
        value = metrics.get(name)
        if value is None and model.get("legacy") is True:
            continue
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("Некорректные метрики качества.")
    loss = metrics.get("loss")
    if (
        not isinstance(loss, list)
        or len(loss) > 500
        or any(
            type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in loss
        )
    ):
        raise ValueError("Некорректная кривая обучения.")
    confusion = metrics.get("confusion")
    if not isinstance(confusion, list) or (
        confusion
        and (
            len(confusion) != len(classes)
            or any(
                not isinstance(row, list)
                or len(row) != len(classes)
                or any(type(v) is not int or v < 0 for v in row)
                for row in confusion
            )
        )
    ):
        raise ValueError("Некорректная матрица ошибок.")
    for key in ("train_rows", "test_rows", "excluded_target"):
        count = metrics.get(key)
        if count is None and model.get("legacy") is True:
            continue
        if type(count) is not int or not 0 <= count <= 100_000:
            raise ValueError("Некорректный размер выборки.")
    try:
        datetime.fromisoformat(model["created"])
    except ValueError:
        raise ValueError("Некорректная дата модели.")
    return model


def predict(model, frame):
    validate_model(model)
    if len(frame) > 100_000:
        raise ValueError("Не более 100 000 строк за прогноз.")
    if not len(frame):
        raise ValueError("Нет строк для прогноза.")
    if len(frame) > 1000:
        parts = [
            predict(model, frame.iloc[offset : offset + 1000])
            for offset in range(0, len(frame), 1000)
        ]
        unknown = {}
        for part in parts:
            for name, count in part["unknown"].items():
                unknown[name] = unknown.get(name, 0) + count
        return dict(
            classes=[value for part in parts for value in part["classes"]],
            probabilities=[value for part in parts for value in part["probabilities"]],
            unknown=unknown,
        )
    values, unknown = transform(frame, model["features"])
    for index, (weight, bias) in enumerate(zip(model["weights"], model["biases"])):
        with np.errstate(over="ignore", invalid="ignore"):
            values = values @ np.asarray(weight) + np.asarray(bias)
        if not np.isfinite(values).all():
            raise ValueError(
                "Вычисления модели переполнены. Проверьте значения признаков."
            )
        if index < len(model["weights"]) - 1:
            if model["activation"] == "relu":
                values = np.maximum(values, 0)
            elif model["activation"] == "tanh":
                values = np.tanh(values)
            else:
                values = 1 / (1 + np.exp(-np.clip(values, -700, 700)))
    if values.shape[1] == 1:
        positive = 1 / (1 + np.exp(-np.clip(values[:, 0], -700, 700)))
        probabilities = np.column_stack([1 - positive, positive])
    else:
        values -= values.max(axis=1, keepdims=True)
        probabilities = np.exp(values)
        probabilities /= probabilities.sum(axis=1, keepdims=True)
    return dict(
        classes=[model["classes"][i] for i in probabilities.argmax(axis=1)],
        probabilities=probabilities.tolist(),
        unknown=unknown,
    )


def read_model(path):
    path = Path(path)
    if path.suffix.lower() != ".datalyze" or path.stat().st_size > 60_000_000:
        raise ValueError(
            "Поддерживаются модели .datalyze до 60 МБ. Pickle автоматически не загружается."
        )
    try:
        return validate_model(json.loads(path.read_text(encoding="utf-8")))
    except (KeyError, TypeError, OverflowError) as error:
        raise ValueError("Повреждённый файл модели.") from error


def trusted_legacy(path):
    """Только после системного подтверждения доверенного файла пользователем."""
    import joblib

    loaded = joblib.load(path)
    if not isinstance(loaded, dict) or not isinstance(
        loaded.get("model"), MLPClassifier
    ):
        raise ValueError("Ожидалась прежняя MLP-модель Datalyze.")
    model = loaded["model"]
    scaler = loaded.get("scaler")
    encoder = loaded.get("encoder")
    labels = loaded.get("label_encoder")
    spec = []
    numeric = loaded.get(
        "numeric_columns", list(getattr(scaler, "feature_names_in_", []))
    )
    categorical = loaded.get(
        "categorical_columns", list(getattr(encoder, "feature_names_in_", []))
    )
    for i, name in enumerate(numeric):
        spec.append(
            dict(
                name=str(name),
                kind="number",
                median=float(scaler.center_[i]),
                center=float(scaler.center_[i]),
                scale=float(scaler.scale_[i]),
            )
        )
    for i, name in enumerate(categorical):
        spec.append(
            dict(
                name=str(name),
                kind="category",
                categories=[
                    None if pd.isna(value) else str(value)
                    for value in encoder.categories_[i]
                ],
            )
        )
    classes = [str(value) for value in labels.classes_]
    if list(model.classes_) != list(range(len(classes))):
        raise ValueError("Старая модель обучена не на всех сохранённых классах.")
    artifact = dict(
        format="datalyze-mlp",
        version=1,
        legacy=True,
        name=Path(path).stem[:120] or "Импортированная модель",
        target="Цель прежней модели",
        created=datetime.now().isoformat(timespec="seconds"),
        features=spec,
        classes=classes,
        activation=model.activation,
        weights=[value.tolist() for value in model.coefs_],
        biases=[value.tolist() for value in model.intercepts_],
        metrics=dict(
            accuracy=None,
            balanced_accuracy=None,
            baseline=None,
            confusion=[],
            loss=[],
            train_rows=None,
            test_rows=None,
            excluded_target=None,
        ),
    )
    return validate_model(artifact)
