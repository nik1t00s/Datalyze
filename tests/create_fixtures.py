"""Только синтетические файлы для собственного временного профиля UI-тестов."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from neural_network import CancerPredictor

if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if not root.name.startswith("datalyze-e2e-"):
        raise SystemExit("Только собственный временный профиль теста.")
    with pd.ExcelWriter(root / "owned.xlsx", engine="openpyxl") as writer:
        pd.DataFrame({"x": [1]}).to_excel(writer, sheet_name="One", index=False)
        pd.DataFrame({"x": [10, 20], "text": ["one", "two"]}).to_excel(
            writer, sheet_name="Two", index=False
        )
    frame = pd.DataFrame(
        {"x": range(40), "group": ["a", "b"] * 20, "target": ["Low", "High"] * 20}
    )
    model = CancerPredictor(hidden_layer_sizes=(5,))
    model.model.max_iter = 3
    x, _, y, _ = model.preprocess_data(frame, "target")
    model.train(x, y)
    model.save_model(root / "owned-legacy.pkl")
