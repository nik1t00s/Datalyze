"""Чтение, представление и экспорт таблиц без изменения исходника."""

import csv, io, math, zipfile, codecs
from pathlib import Path
import numpy as np
import pandas as pd

MAX_ROWS = 100_000
MAX_COLUMNS = 200
MAX_BYTES = 100_000_000


def validate(frame):
    if len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS:
        raise ValueError("Предел: 100 000 строк и 200 колонок.")
    if not len(frame.columns) or not len(frame):
        raise ValueError("Таблица пуста.")
    columns = [str(value).strip() for value in frame.columns]
    if any(not value for value in columns) or len(columns) != len(set(columns)):
        raise ValueError("Имена колонок должны быть непустыми и уникальными.")
    frame = frame.copy()
    frame.columns = columns
    if frame.memory_usage(deep=True).sum() > 200_000_000:
        raise ValueError("Таблица занимает более 200 МБ памяти.")
    return frame


def workbook_sheets(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Файл больше 100 МБ.")
    with zipfile.ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist()) > 300_000_000:
            raise ValueError("Распакованный Excel превышает 300 МБ.")
    with pd.ExcelFile(path, engine="openpyxl") as book:
        return book.sheet_names[:100]


def read(path, options=None):
    path = Path(path)
    options = options or {}
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Файл не найден или превышает 100 МБ.")
    before = (
        path.stat().st_dev,
        path.stat().st_ino,
        path.stat().st_size,
        path.stat().st_mtime_ns,
    )
    metadata = dict(
        name=path.name,
        format=path.suffix.lower()[1:],
        sheet=None,
        encoding=None,
        delimiter=None,
    )
    if path.suffix.lower() == ".csv":
        encoding = options.get("encoding", "auto")
        if encoding not in ("auto", "utf-8-sig", "cp1251"):
            raise ValueError("Неверная кодировка.")
        with path.open("rb") as stream:
            sample = stream.read(65536)
        if encoding == "auto":
            try:
                codecs.getincrementaldecoder("utf-8-sig")().decode(sample, final=False)
                encoding = "utf-8-sig"
            except UnicodeDecodeError:
                encoding = "cp1251"
        sample_text = codecs.getincrementaldecoder(encoding)().decode(
            sample, final=False
        )
        delimiter = options.get("delimiter", "auto")
        if delimiter == "auto":
            try:
                delimiter = (
                    csv.Sniffer().sniff(sample_text, delimiters=",;\t|").delimiter
                )
            except csv.Error:
                delimiter = ","
        if delimiter not in (",", ";", "\t", "|"):
            raise ValueError("Неверный разделитель.")
        header = next(csv.reader(io.StringIO(sample_text), delimiter=delimiter), [])
        if len(header) != len(set(value.strip() for value in header)):
            raise ValueError("В CSV повторяются заголовки колонок.")
        frame = pd.read_csv(path, encoding=encoding, sep=delimiter, nrows=MAX_ROWS + 1)
        metadata.update(encoding=encoding, delimiter=delimiter)
    elif path.suffix.lower() == ".xlsx":
        sheets = workbook_sheets(path)
        sheet = options.get("sheet") or sheets[0]
        if sheet not in sheets:
            raise ValueError("Лист не найден.")
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            headers = next(
                workbook[sheet].iter_rows(min_row=1, max_row=1, values_only=True), ()
            )
            names = [str(value).strip() for value in headers if value is not None]
            if len(names) != len(set(names)):
                raise ValueError("В Excel повторяются заголовки колонок.")
        finally:
            workbook.close()
        frame = pd.read_excel(
            path, sheet_name=sheet, nrows=MAX_ROWS + 1, engine="openpyxl"
        )
        metadata["sheet"] = sheet
    else:
        raise ValueError("Поддерживаются CSV и XLSX.")
    if before != (
        path.stat().st_dev,
        path.stat().st_ino,
        path.stat().st_size,
        path.stat().st_mtime_ns,
    ):
        raise ValueError("Файл изменился во время чтения. Повторите импорт.")
    return validate(frame), metadata


def value(item):
    if (
        item is None
        or item is pd.NA
        or pd.isna(item)
        or isinstance(item, float)
        and not math.isfinite(item)
    ):
        return None
    if isinstance(item, np.generic):
        return value(item.item())
    if isinstance(item, (pd.Timestamp,)):
        return item.isoformat()
    if isinstance(item, (str, int, float, bool)):
        return item
    return str(item)


def records(frame):
    return [
        [value(item) for item in row]
        for row in frame.itertuples(index=False, name=None)
    ]


def summary(frame, metadata):
    return {
        **metadata,
        "rows": len(frame),
        "columns": [
            dict(
                name=name,
                type=(
                    "number"
                    if pd.api.types.is_numeric_dtype(frame[name])
                    else (
                        "date"
                        if pd.api.types.is_datetime64_any_dtype(frame[name])
                        else "text"
                    )
                ),
                missing=int(frame[name].isna().sum()),
                unique=int(frame[name].nunique(dropna=True)),
            )
            for name in frame.columns
        ],
        "missing": int(frame.isna().sum().sum()),
        "duplicates": int(frame.duplicated().sum()),
        "memory": int(frame.memory_usage(deep=True).sum()),
    }


def view(frame, options=None):
    options = options or {}
    result = frame
    column = options.get("filter_column")
    query = options.get("query", "")
    if not isinstance(query, str) or len(query) > 1000:
        raise ValueError("Слишком длинный фильтр.")
    if query:
        if column and column not in frame.columns:
            raise ValueError("Колонка фильтра не найдена.")
        op = options.get("operator", "contains")
        if op == "contains":
            if column:
                mask = (
                    frame[column]
                    .astype("string")
                    .str.contains(query, case=False, na=False, regex=False)
                )
            else:
                mask = pd.Series(False, index=frame.index)
                for name in frame.columns:
                    mask |= (
                        frame[name]
                        .astype("string")
                        .str.contains(query, case=False, na=False, regex=False)
                    )
        elif op in ("eq", "gt", "lt", "ge", "le") and column:
            series = pd.to_numeric(frame[column], errors="coerce")
            try:
                number = float(query)
            except ValueError:
                raise ValueError("Для сравнения введите число.")
            if not math.isfinite(number):
                raise ValueError("Введите конечное число.")
            mask = {
                "eq": series.eq,
                "gt": series.gt,
                "lt": series.lt,
                "ge": series.ge,
                "le": series.le,
            }[op](number)
        else:
            raise ValueError("Неверный фильтр.")
        result = frame.loc[mask]
    sort = options.get("sort")
    if sort:
        if sort not in frame.columns:
            raise ValueError("Колонка сортировки не найдена.")
        result = result.sort_values(
            sort,
            ascending=not options.get("descending", False),
            kind="stable",
            na_position="last",
        )
    columns = options.get("columns")
    if columns is None:
        columns = list(frame.columns)
    if (
        not isinstance(columns, list)
        or not columns
        or len(set(columns)) != len(columns)
        or any(name not in frame.columns for name in columns)
    ):
        raise ValueError("Неверный список колонок.")
    return result[columns]


def page(frame, options):
    filtered = view(frame, options)
    offset = options.get("offset", 0)
    size = options.get("size", 50)
    if (
        type(offset) is not int
        or offset < 0
        or type(size) is not int
        or not 1 <= size <= 200
    ):
        raise ValueError("Неверная страница.")
    return dict(
        columns=list(filtered.columns),
        rows=records(filtered.iloc[offset : offset + size]),
        total=len(filtered),
        offset=offset,
    )


def export(frame, path, options=None):
    path = Path(path)
    if path.suffix.lower() not in (".csv", ".xlsx"):
        raise ValueError("Выберите CSV или XLSX.")
    selected = view(frame, options)
    # Резервируем только новое имя; существующие пользовательские файлы не заменяются.
    with path.open("xb") as stream:
        try:
            if path.suffix.lower() == ".csv":
                safe = selected.copy()
                for name in safe:
                    if not pd.api.types.is_numeric_dtype(safe[name]):
                        safe[name] = safe[name].map(
                            lambda item: (
                                "'" + item
                                if isinstance(item, str)
                                and item.startswith(("=", "+", "-", "@", "\t", "\r"))
                                else item
                            )
                        )
                safe.columns = [
                    (
                        "'" + name
                        if name.startswith(("=", "+", "-", "@", "\t", "\r"))
                        else name
                    )
                    for name in safe.columns
                ]
                stream.write(safe.to_csv(index=False).encode("utf-8-sig"))
            else:
                from openpyxl import Workbook

                book = Workbook(write_only=True)
                sheet = book.create_sheet("Данные")
                from openpyxl.cell import WriteOnlyCell

                for row in [list(selected.columns)] + records(selected):
                    cells = []
                    for item in row:
                        cell = WriteOnlyCell(sheet, value=item)
                        if isinstance(item, str):
                            cell.data_type = "s"
                        cells.append(cell)
                    sheet.append(cells)
                book.save(stream)
        except BaseException:
            stream.close()
            path.unlink(missing_ok=True)
            raise
    return str(path)


def demo():
    rng = np.random.default_rng(42)
    n = 180
    x = rng.normal(50, 12, n)
    return pd.DataFrame(
        {
            "Observation": [f"S-{i+1:03}" for i in range(n)],
            "Measurement": np.round(x, 2),
            "Intensity": np.round(x * 0.7 + rng.normal(0, 5, n), 2),
            "Group": np.where(x > 50, "B", "A"),
            "Channel": rng.choice(["North", "South", "West"], n),
            "Date": pd.date_range("2026-01-01", periods=n).strftime("%Y-%m-%d"),
        }
    )
