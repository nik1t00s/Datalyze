from sklearn.neural_network import MLPClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import RobustScaler, LabelEncoder
from sklearn.metrics import accuracy_score
from sklearn.preprocessing import OneHotEncoder
import numpy as np
import joblib


class CancerPredictor:
    def __init__(
        self, hidden_layer_sizes=(100,), activation="relu", learning_rate_init=0.001
    ):
        self.model = MLPClassifier(
            hidden_layer_sizes=hidden_layer_sizes,
            activation=activation,
            learning_rate_init=learning_rate_init,
            max_iter=200,
            random_state=42,
        )
        self.encoder = OneHotEncoder(handle_unknown="ignore")
        self.scaler = RobustScaler()
        self.label_encoder = LabelEncoder()
        self.feature_names = None

    def preprocess_data(self, df, target_column=None):
        df = df.copy().replace([np.inf, -np.inf], np.nan).dropna()
        if target_column is not None:
            if target_column not in df.columns:
                raise ValueError(f"Целевая колонка не найдена: {target_column}")
            feature_columns = [
                column
                for column in df.columns
                if column != target_column
                and column not in ("Cancer_Type", "Mutation_Type")
            ]
            if not feature_columns:
                raise ValueError("Нет признаков для обработки.")
            self.feature_names = feature_columns
            features = df[feature_columns]
            target = self.label_encoder.fit_transform(df[target_column])
            train, test, y_train, y_test = train_test_split(
                features, target, test_size=0.2, random_state=42
            )
            numeric = train.select_dtypes(include=["number"]).columns.tolist()
            categorical = train.select_dtypes(
                include=["object", "string", "category"]
            ).columns.tolist()
            self.numeric_columns = numeric
            self.categorical_columns = categorical
            if numeric:
                self.scaler.fit(train[numeric])
            if categorical:
                self.encoder.fit(train[categorical])
            return (
                self._transform_features(train),
                self._transform_features(test),
                y_train,
                y_test,
            )
        return self._transform_features(df), None

    def _transform_features(self, frame):
        numeric = getattr(
            self, "numeric_columns", list(getattr(self.scaler, "feature_names_in_", []))
        )
        categorical = getattr(
            self,
            "categorical_columns",
            list(getattr(self.encoder, "feature_names_in_", [])),
        )
        required = numeric + categorical
        missing = [column for column in required if column not in frame.columns]
        if missing:
            raise ValueError("Не хватает признаков: " + ", ".join(missing))
        parts = []
        if numeric:
            parts.append(self.scaler.transform(frame[numeric]))
        if categorical:
            parts.append(self.encoder.transform(frame[categorical]).toarray())
        if not parts:
            raise ValueError("Сначала подготовьте обучающие данные.")
        return np.hstack(parts)

    def train(self, X_train, y_train):
        self.model.fit(X_train, y_train)

    def evaluate(self, X_test, y_test):
        y_pred = self.model.predict(X_test)
        return accuracy_score(y_test, y_pred)

    def save_model(self, path):
        to_dump = {
            "model": self.model,
            "encoder": self.encoder,
            "scaler": self.scaler,
            "label_encoder": self.label_encoder,
            "feature_names": self.feature_names,
            "numeric_columns": getattr(self, "numeric_columns", []),
            "categorical_columns": getattr(self, "categorical_columns", []),
        }
        joblib.dump(to_dump, path)

    @staticmethod
    def load_model(path):
        loaded = joblib.load(path)
        predictor = CancerPredictor(
            hidden_layer_sizes=loaded["model"].hidden_layer_sizes,
            activation=loaded["model"].activation,
            learning_rate_init=loaded["model"].learning_rate_init,
        )
        predictor.model = loaded["model"]
        predictor.encoder = loaded["encoder"]
        predictor.scaler = loaded["scaler"]
        predictor.label_encoder = loaded["label_encoder"]
        predictor.feature_names = loaded["feature_names"]
        predictor.numeric_columns = loaded.get(
            "numeric_columns", list(getattr(predictor.scaler, "feature_names_in_", []))
        )
        predictor.categorical_columns = loaded.get(
            "categorical_columns",
            list(getattr(predictor.encoder, "feature_names_in_", [])),
        )

        return predictor
