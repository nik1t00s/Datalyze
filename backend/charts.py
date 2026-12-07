import io
import pandas as pd
from .data import records, view


def chart(frame, params):
    frame = view(frame, params.get("view", {}))
    x = params.get("x")
    ys = params.get("ys", [])
    aggregation = params.get("aggregation", "mean")
    kind = params.get("kind", "bar")
    if (
        x not in frame
        or not isinstance(ys, list)
        or not 1 <= len(ys) <= 3
        or len(set(ys)) != len(ys)
        or any(name not in frame for name in ys)
        or x in ys
    ):
        raise ValueError("Выберите ось X и 1–3 отдельных числовых ряда Y.")
    if aggregation not in ("mean", "sum", "count") or kind not in ("bar", "line"):
        raise ValueError("Некорректные настройки графика.")
    if any(not pd.api.types.is_numeric_dtype(frame[name]) for name in ys):
        raise ValueError("Для Y нужны числовые колонки.")
    clean = (
        frame[[x] + ys]
        .replace([float("inf"), -float("inf")], float("nan"))
        .dropna(subset=[x])
    )
    grouped = (
        clean.groupby(x, sort=True, dropna=True)[ys].agg(aggregation).dropna(how="all")
    )
    if grouped.empty:
        raise ValueError("Нет значений для графика.")
    total = len(grouped)
    grouped = grouped.head(100).reset_index()
    return dict(
        x=x,
        ys=ys,
        kind=kind,
        aggregation=aggregation,
        columns=[x] + ys,
        rows=records(grouped),
        groups=total,
        shown=len(grouped),
        source_rows=len(frame),
        used_rows=len(clean),
    )


def render_png(frame, params):
    data = chart(frame, params)
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    figure = Figure(figsize=(12, 6), dpi=150, layout="constrained")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    palette = ["#298a91", "#8b79bf", "#d49b52"]
    for index, name in enumerate(data["ys"]):
        values = [
            float("nan") if row[index + 1] is None else row[index + 1]
            for row in data["rows"]
        ]
        positions = list(range(len(values)))
        if data["kind"] == "line":
            ax.plot(positions, values, label=name, color=palette[index], linewidth=1.8)
        else:
            ax.bar(
                [i + index * 0.8 / len(data["ys"]) for i in positions],
                values,
                width=0.8 / len(data["ys"]),
                label=name,
                color=palette[index],
            )
    step = max(1, len(data["rows"]) // 12)
    ticks = list(range(0, len(data["rows"]), step))
    ax.set_xticks(
        ticks, [str(data["rows"][i][0])[:35] for i in ticks], rotation=30, ha="right"
    )
    ax.set_xlabel(data["x"])
    ax.set_ylabel(data["aggregation"])
    ax.legend()
    ax.grid(axis="y", alpha=0.15)
    ax.set_axisbelow(True)
    ax.set_title(
        "Datalyze · "
        + data["aggregation"]
        + f' · {data["shown"]}/{data["groups"]} groups'
    )
    output = io.BytesIO()
    figure.savefig(output, format="png")
    return output.getvalue()
