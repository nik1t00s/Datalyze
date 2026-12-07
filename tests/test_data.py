import io, zipfile
import pandas as pd
import pytest
from openpyxl import load_workbook
from backend import data, charts, jobs


def test_cp1251_semicolon_and_quoted_cells(tmp_path):
    path = tmp_path / "пример.csv"
    path.write_bytes('Имя;Число\n"А;Б";2\nТест;3\n'.encode("cp1251"))
    frame, meta = data.read(path)
    assert frame.iloc[0, 0] == "А;Б"
    assert meta["delimiter"] == ";" and meta["encoding"] == "cp1251"


def test_utf8_sample_boundary(tmp_path):
    path = tmp_path / "unicode.csv"
    path.write_text("name\n" + "я" * 40000 + "\n", encoding="utf-8")
    frame, meta = data.read(path)
    assert meta["encoding"] == "utf-8-sig" and frame.iloc[0, 0] == "я" * 40000


def test_excel_sheets(tmp_path):
    path = tmp_path / "test.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame({"x": [1]}).to_excel(writer, sheet_name="One", index=False)
        pd.DataFrame({"x": [2, 3], "value": [None, "text"]}).to_excel(
            writer, sheet_name="Two", index=False
        )
    assert data.workbook_sheets(path) == ["One", "Two"]
    frame, meta = data.read(path, {"sheet": "Two"})
    assert list(frame.x) == [2, 3] and meta["sheet"] == "Two"


@pytest.mark.parametrize("content", ["", "a,a\n1,2\n", "a,b\n"])
def test_bad_tables(tmp_path, content):
    path = tmp_path / "bad.csv"
    path.write_text(content)
    with pytest.raises(Exception):
        data.read(path)


def test_literal_filter_sort_projection_and_unchanged_source():
    frame = pd.DataFrame({"name": ["a[", "ab", "a[", "none"], "x": [3, 1, 2, None]})
    before = frame.copy()
    result = data.page(
        frame, dict(query="[", filter_column="name", sort="x", columns=["x", "name"])
    )
    assert result["rows"] == [[2.0, "a["], [3.0, "a["]]
    pd.testing.assert_frame_equal(frame, before)


def test_numeric_filter_pagination_and_nulls():
    result = data.page(
        pd.DataFrame({"x": range(120)}),
        dict(query="10", filter_column="x", operator="ge", offset=50, size=50),
    )
    assert result["total"] == 110 and result["rows"][0] == [60]
    assert data.value(pd.NaT) is None and data.value(float("inf")) is None


@pytest.mark.parametrize(
    "options",
    [
        {"columns": []},
        {"columns": ["absent"]},
        {"query": "test", "operator": "bad"},
        {"sort": "absent"},
        {"offset": -1},
    ],
)
def test_invalid_view(options):
    with pytest.raises(ValueError):
        data.page(pd.DataFrame({"x": [1]}), options)


def test_export_roundtrip_and_no_overwrite(tmp_path):
    frame = pd.DataFrame({"name": ["alpha", "beta"], "x": [1, 2]})
    before = frame.copy()
    path = tmp_path / "export.csv"
    data.export(frame, path)
    reloaded, _ = data.read(path)
    assert list(reloaded) == ["name", "x"]
    content = path.read_bytes()
    with pytest.raises(FileExistsError):
        data.export(frame, path)
    assert path.read_bytes() == content
    pd.testing.assert_frame_equal(frame, before)


def test_formulas_are_text_in_exports(tmp_path):
    frame = pd.DataFrame({"payload": ["=1+2", "@test", "normal"], "number": [-2, 3, 4]})
    csv_path = tmp_path / "safe.csv"
    excel = tmp_path / "safe.xlsx"
    data.export(frame, csv_path)
    data.export(frame, excel)
    assert "'=1+2" in csv_path.read_text(encoding="utf-8-sig")
    book = load_workbook(excel, data_only=False)
    assert (
        book.active["A2"].value == "=1+2"
        and book.active["A2"].data_type == "s"
        and book.active["B2"].value == -2
    )


def test_aggregation_and_real_png():
    frame = pd.DataFrame({"group": ["A", "A", "B"], "value": [2, 4, 8]})
    params = dict(x="group", ys=["value"], kind="bar", aggregation="mean")
    assert charts.chart(frame, params)["rows"] == [["A", 3.0], ["B", 8.0]]
    assert charts.render_png(frame, params).startswith(b"\x89PNG")
    many = pd.DataFrame({"group": range(150), "value": range(150)})
    result = charts.chart(many, params)
    assert result["shown"] == 100 and result["groups"] == 150


@pytest.mark.parametrize(
    "params",
    [
        dict(x="bad", ys=["value"]),
        dict(x="group", ys=["group"]),
        dict(x="group", ys=["value"], aggregation="bad"),
    ],
)
def test_invalid_chart(params):
    with pytest.raises(ValueError):
        charts.chart(pd.DataFrame({"group": ["A"], "value": [1]}), params)


@pytest.mark.parametrize(
    "name", ["../escape.csv", "/absolute.csv", "C:/escape.csv", "folder\\escape.csv"]
)
def test_archive_traversal(name):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, "x\n1\n")
    with pytest.raises(ValueError):
        jobs.archive_files(
            buffer.getvalue().replace(
                b"folder/escape.csv", b"folder" + bytes([92]) + b"escape.csv"
            )
        )


def test_archive_file_choice():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("folder/one.csv", "x\n1\n")
        archive.writestr("two.csv", "x\n2\n")
        archive.writestr("readme.txt", "test")
    assert jobs.archive_files(buffer.getvalue()) == ["folder/one.csv", "two.csv"]
