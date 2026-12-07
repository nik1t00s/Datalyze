import { useEffect, useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowUpRight,
  BarChart3,
  Check,
  ChevronLeft,
  ChevronRight,
  Database,
  Download,
  FileSpreadsheet,
  FlaskConical,
  FolderOpen,
  Layers,
  LoaderCircle,
  Moon,
  Play,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Square,
  Sun,
  Table2,
  Upload,
  X,
} from "lucide-react";
import type { State, API, Cell, Chart } from "./types";
import Plot from "./Plot";
const api: API = window.datalyze;
type Page = "data" | "charts" | "models" | "predict";
const pages = [
  ["data", "Данные", Table2],
  ["charts", "Графики", BarChart3],
  ["models", "Модели", Layers],
  ["predict", "Прогноз", FlaskConical],
] as const;
const labels = {
  data: "Данные",
  charts: "Графики",
  models: "Модели",
  predict: "Прогноз",
};
const pct = (v: number | null | undefined) =>
  typeof v === "number" ? (v * 100).toFixed(1) + "%" : "—";
function Empty({ title, body }: { title: string; body: string }) {
  return (
    <div className="empty">
      <div className="empty-grid">
        <i />
        <i />
        <i />
        <i />
        <BarChart3 size={35} />
      </div>
      <h3>{title}</h3>
      <p>{body}</p>
    </div>
  );
}
function Grid({
  columns,
  rows,
  offset = 0,
}: {
  columns: string[];
  rows: Cell[][];
  offset?: number;
}) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th className="row-number">#</th>
            {columns.map((name) => (
              <th key={name}>{name}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              <td className="row-number">{offset + i + 1}</td>
              {row.map((v, j) => (
                <td key={j} title={v === null ? "Нет значения" : String(v)}>
                  {v === null ? <span className="null">пусто</span> : String(v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function App() {
  const [state, setState] = useState<State | null>(null),
    [page, setPage] = useState<Page>("data"),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [pending, setPending] = useState(false);
  const [source, setSource] = useState<{
      token: string;
      name: string;
      sheets: string[];
    } | null>(null),
    [encoding, setEncoding] = useState("auto"),
    [delimiter, setDelimiter] = useState("auto"),
    [sheet, setSheet] = useState(""),
    [showKaggle, setShowKaggle] = useState(false),
    [reference, setReference] = useState(""),
    [archiveFile, setArchiveFile] = useState("");
  const [query, setQuery] = useState(""),
    [filterColumn, setFilterColumn] = useState(""),
    [operator, setOperator] = useState("contains"),
    [sort, setSort] = useState(""),
    [descending, setDescending] = useState(false),
    [columns, setColumns] = useState<string[]>([]),
    [showColumns, setShowColumns] = useState(false),
    [applied, setApplied] = useState<Record<string, unknown>>({});
  const [x, setX] = useState(""),
    [ys, setYs] = useState<string[]>([]),
    [kind, setKind] = useState<"bar" | "line">("bar"),
    [aggregation, setAggregation] = useState("mean"),
    [chartFilter, setChartFilter] = useState(false),
    [chartParams, setChartParams] = useState<Record<string, unknown> | null>(
      null,
    );
  const [target, setTarget] = useState(""),
    [features, setFeatures] = useState<string[]>([]),
    [layers, setLayers] = useState("50,25"),
    [rate, setRate] = useState("0.001"),
    [activation, setActivation] = useState("relu"),
    [epochs, setEpochs] = useState(100),
    [testSize, setTestSize] = useState(0.2),
    [modelName, setModelName] = useState("Исследовательская модель"),
    [values, setValues] = useState<Record<string, string>>({});
  function apply(value: State) {
    setState((previous) =>
      !previous || value.revision >= previous.revision ? value : previous,
    );
  }
  useEffect(() => {
    let alive = true;
    api
      .bootstrap()
      .then((s) => {
        if (alive) apply(s);
      })
      .catch((e) => setError(String(e)));
    const off = api.onState(apply),
      offError = api.onError(setError);
    return () => {
      alive = false;
      off();
      offError();
    };
  }, []);
  useEffect(() => {
    if (state) document.documentElement.dataset.theme = state.theme;
  }, [state?.theme]);
  useEffect(() => {
    document.querySelector("main")?.scrollTo({ top: 0 });
  }, [page]);
  useEffect(() => {
    if (page === "models") document.querySelector("main")?.scrollTo({ top: 0 });
  }, [state?.model?.id]);
  const schema =
    state?.dataset?.name +
    "|" +
    state?.dataset?.columns.map((c) => c.name).join("|");
  useEffect(() => {
    if (!state?.dataset) return;
    const c = state.dataset.columns,
      names = c.map((c) => c.name),
      t = names.includes("Cancer_Type")
        ? "Cancer_Type"
        : names.includes("Group")
          ? "Group"
          : names.at(-1) || "";
    setColumns(names);
    setQuery("");
    setFilterColumn("");
    setSort("");
    setApplied({});
    setTarget(t);
    setFeatures(
      names
        .filter(
          (n) =>
            n !== t &&
            !["Cancer_Type", "Mutation_Type", "Risk_Level"].includes(n) &&
            !/(?:^id$|_id$|^Observation$|Date)/i.test(n),
        )
        .slice(0, 50),
    );
    setX(c.find((c) => c.type !== "number")?.name || names[0]);
    setYs(
      c
        .filter((c) => c.type === "number")
        .slice(0, 1)
        .map((c) => c.name),
    );
    setChartParams(null);
  }, [schema]);
  useEffect(() => {
    setValues({});
  }, [state?.model?.id]);
  async function run(fn: () => Promise<unknown>, success = "") {
    setPending(true);
    setError("");
    setNotice("");
    try {
      const value = await fn();
      if (value && typeof value === "object" && "revision" in value)
        apply(value as State);
      if (success && value !== null) setNotice(success);
      return value;
    } catch (e) {
      setError(String(e).replace(/^Error: /, ""));
    } finally {
      setPending(false);
    }
  }
  if (!state)
    return (
      <div className="boot">
        <div className="brand-icon">
          <Activity />
        </div>
        <h1>Datalyze</h1>
        <p>{error || "Открываем рабочее пространство…"}</p>
      </div>
    );
  const locked = state.busy || pending,
    dataset = state.dataset,
    model = state.model;
  async function pick() {
    const result = (await run(() => api.pickData())) as typeof source;
    if (result) {
      setSource(result);
      setSheet(result.sheets[0] || "");
      setEncoding("auto");
      setDelimiter("auto");
    }
  }
  async function view(offset = 0) {
    const params = {
      query,
      filter_column: filterColumn,
      operator,
      sort,
      descending,
      columns,
      offset,
      size: 50,
    };
    const result = await run(() => api.page(params));
    if (result)
      setApplied({
        query,
        filter_column: filterColumn,
        operator,
        sort,
        descending,
        columns,
      });
  }
  const fieldValue = (name: string) =>
    Object.prototype.hasOwnProperty.call(values, name) ? values[name] : "";
  const currentChart = {
    x,
    ys,
    kind,
    aggregation,
    view: chartFilter ? { ...applied, columns: undefined } : {},
  };
  const hasFilter = !!applied.query;
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Activity size={23} />
          </div>
          <div>
            <strong>Datalyze</strong>
            <small>От данных к пониманию</small>
          </div>
        </div>
        <span className="nav-label">РАБОЧЕЕ ПРОСТРАНСТВО</span>
        <nav>
          {pages.map(([id, label, Icon]) => (
            <button
              className={page === id ? "active" : ""}
              key={id}
              onClick={() => {
                setPage(id);
                setError("");
                setNotice("");
              }}
            >
              <Icon size={19} />
              {label}
              {id === "models" && state.models.length > 0 && (
                <em>{state.models.length}</em>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-dataset">
          <Database size={19} />
          <strong>{dataset?.name || "Таблица не открыта"}</strong>
          <p>
            {dataset
              ? `${dataset.rows.toLocaleString("ru-RU")} строк · ${dataset.columns.length} колонок`
              : "CSV и Excel · локальная обработка"}
          </p>
        </div>
        <div className="sidebar-note">
          <ShieldCheck size={19} />
          <strong>Ваши данные остаются у вас</strong>
          <p>
            Таблицы обрабатываются на компьютере. Kaggle подключается только по
            вашей команде.
          </p>
        </div>
        <button
          className="theme"
          disabled={locked}
          onClick={() =>
            run(() =>
              api.theme({ theme: state.theme === "dark" ? "light" : "dark" }),
            )
          }
        >
          {state.theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}{" "}
          {state.theme === "dark" ? "Светлая тема" : "Тёмная тема"}
        </button>
      </aside>
      <div className="body">
        <header className="topbar">
          <span>
            Datalyze <ChevronRight size={13} />
            <b>{labels[page]}</b>
          </span>
          <span className="local">
            <i />
            Локальное рабочее пространство
          </span>
        </header>
        {(error || state.error || notice || state.warning) && (
          <div
            className={
              "banner " + (error || state.error || state.warning ? "error" : "")
            }
            role={error || state.error ? "alert" : "status"}
          >
            <span>{error || state.error || state.warning || notice}</span>
            <button
              aria-label="Скрыть сообщение"
              onClick={() => {
                setError("");
                setNotice("");
                run(() => api.dismiss());
              }}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {state.busy && (
          <div className="activity">
            <LoaderCircle className="spin" size={17} />
            <span>{state.message}</span>
            {state.progress > 0 && <progress value={state.progress} max={1} />}
            <button disabled={pending} onClick={() => run(() => api.cancel())}>
              <Square size={13} />
              Остановить
            </button>
          </div>
        )}
        <main>
          {page === "data" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">ИССЛЕДУЙТЕ СПОКОЙНО</span>
                  <h1>Данные обретают смысл.</h1>
                  <p>
                    Откройте таблицу, рассмотрите детали и найдите
                    закономерности.
                  </p>
                </div>
                <div className="button-row">
                  <button
                    className="secondary"
                    disabled={locked}
                    onClick={() => setShowKaggle(!showKaggle)}
                  >
                    <Download size={16} />
                    Kaggle
                  </button>
                  <button className="primary" disabled={locked} onClick={pick}>
                    <Plus size={17} />
                    Открыть таблицу
                  </button>
                </div>
              </div>
              {showKaggle && (
                <section className="card kaggle-panel">
                  <div className="section-title">
                    <h2>Набор данных с Kaggle</h2>
                    <button
                      onClick={() => setShowKaggle(false)}
                      aria-label="Закрыть Kaggle"
                    >
                      <X size={17} />
                    </button>
                  </div>
                  <p>
                    Публичный набор или доступный вашему аккаунту. Ключ берётся
                    из настроенного Kaggle API; его не нужно вставлять здесь.
                  </p>
                  <div className="button-row">
                    <input
                      aria-label="Набор Kaggle"
                      placeholder="owner/dataset или ссылка на набор"
                      value={reference}
                      onChange={(e) => setReference(e.target.value)}
                      disabled={locked}
                    />
                    <button
                      className="primary"
                      disabled={locked || !reference.trim()}
                      onClick={() => run(() => api.kaggle({ reference }))}
                    >
                      Загрузить архив
                    </button>
                  </div>
                  {state.archive && (
                    <div className="archive-picker">
                      <label>
                        Выберите таблицу из архива
                        <select
                          aria-label="Таблица из Kaggle"
                          value={archiveFile || state.archive.files[0]}
                          disabled={locked}
                          onChange={(e) => setArchiveFile(e.target.value)}
                        >
                          {state.archive.files.map((n) => (
                            <option key={n}>{n}</option>
                          ))}
                        </select>
                      </label>
                      <button
                        className="secondary"
                        disabled={locked}
                        onClick={() =>
                          run(() =>
                            api.archive({
                              name: archiveFile || state.archive!.files[0],
                            }),
                          )
                        }
                      >
                        Открыть выбранную
                      </button>
                    </div>
                  )}
                </section>
              )}
              {!dataset ? (
                <section className="welcome card">
                  <div className="welcome-copy">
                    <div className="mini-tag">
                      <Database size={14} />
                      ВАША МАСТЕРСКАЯ ДАННЫХ
                    </div>
                    <h2>
                      Большая картина
                      <br />
                      начинается с таблицы.
                    </h2>
                    <p>
                      CSV или Excel, понятный просмотр, аккуратные графики и
                      экспериментальные модели — в одном пространстве.
                    </p>
                    <div className="button-row">
                      <button
                        className="primary"
                        disabled={locked}
                        onClick={pick}
                      >
                        <FolderOpen size={17} />
                        Выбрать файл
                      </button>
                      <button
                        className="secondary"
                        disabled={locked}
                        onClick={() => run(() => api.demo())}
                      >
                        Попробовать на примере
                      </button>
                    </div>
                    <small>
                      Пример синтетический и не содержит персональных данных.
                    </small>
                  </div>
                  <div className="welcome-art" aria-hidden="true">
                    <div className="art-top">
                      <i />
                      <i />
                      <i />
                    </div>
                    <div className="art-chart">
                      {[35, 58, 44, 82, 63, 96, 76].map((h, i) => (
                        <span style={{ height: h + "%" }} key={i} />
                      ))}
                    </div>
                    <div className="art-rows">
                      <i />
                      <i />
                      <i />
                    </div>
                    <span className="art-chip">
                      <Check size={15} />
                      Пространство для открытий
                    </span>
                  </div>
                </section>
              ) : (
                <>
                  <section className="stats">
                    <div>
                      <span>
                        <Table2 size={16} />
                        Строки
                      </span>
                      <strong>{dataset.rows.toLocaleString("ru-RU")}</strong>
                      <small>в исходной таблице</small>
                    </div>
                    <div>
                      <span>
                        <Layers size={16} />
                        Колонки
                      </span>
                      <strong>{dataset.columns.length}</strong>
                      <small>
                        {
                          dataset.columns.filter((c) => c.type === "number")
                            .length
                        }{" "}
                        числовых признаков
                      </small>
                    </div>
                    <div>
                      <span>
                        <Activity size={16} />
                        Пропуски
                      </span>
                      <strong>{dataset.missing.toLocaleString("ru-RU")}</strong>
                      <small>пустых ячеек</small>
                    </div>
                    <div>
                      <span>
                        <Database size={16} />
                        Размер в памяти
                      </span>
                      <strong>
                        {(dataset.memory / 1024 / 1024).toFixed(2)} <em>МБ</em>
                      </strong>
                      <small>{dataset.duplicates} полных дубликатов</small>
                    </div>
                  </section>
                  <section className="card dataset-card">
                    <div className="section-title">
                      <div className="file-title">
                        <div className="file-icon">
                          <FileSpreadsheet size={22} />
                        </div>
                        <div>
                          <h2>{dataset.name}</h2>
                          <p>
                            {dataset.format.toUpperCase()}
                            {dataset.sheet ? " · " + dataset.sheet : ""} ·
                            исходник не изменяется
                          </p>
                        </div>
                      </div>
                      <div className="button-row">
                        <button
                          className="secondary"
                          disabled={locked}
                          onClick={() => setShowColumns(!showColumns)}
                        >
                          <SlidersHorizontal size={15} />
                          Колонки
                        </button>
                        <button
                          className="secondary"
                          disabled={locked}
                          onClick={() =>
                            run(
                              () => api.exportData(applied),
                              "Таблица сохранена",
                            )
                          }
                        >
                          <Upload size={15} />
                          Экспорт вида
                        </button>
                      </div>
                    </div>
                    <div className="filter-tools">
                      <label className="search">
                        <Search size={16} />
                        <input
                          aria-label="Поиск в таблице"
                          value={query}
                          disabled={locked}
                          onChange={(e) => setQuery(e.target.value)}
                          placeholder="Значение для поиска или сравнения…"
                          onKeyDown={(e) => {
                            if (e.key === "Enter") view();
                          }}
                        />
                      </label>
                      <select
                        aria-label="Колонка фильтра"
                        value={filterColumn}
                        disabled={locked}
                        onChange={(e) => setFilterColumn(e.target.value)}
                      >
                        <option value="">Все колонки</option>
                        {dataset.columns.map((c) => (
                          <option key={c.name}>{c.name}</option>
                        ))}
                      </select>
                      <select
                        aria-label="Оператор фильтра"
                        value={operator}
                        disabled={locked}
                        onChange={(e) => setOperator(e.target.value)}
                      >
                        {[
                          ["contains", "Содержит"],
                          ["eq", "="],
                          ["gt", ">"],
                          ["lt", "<"],
                          ["ge", "≥"],
                          ["le", "≤"],
                        ].map(([v, n]) => (
                          <option value={v} key={v}>
                            {n}
                          </option>
                        ))}
                      </select>
                      <button
                        className="primary"
                        disabled={locked || !columns.length}
                        onClick={() => view()}
                      >
                        Применить
                      </button>
                    </div>
                    {showColumns && (
                      <div className="columns-picker">
                        {dataset.columns.map((c) => (
                          <label key={c.name}>
                            <input
                              type="checkbox"
                              checked={columns.includes(c.name)}
                              disabled={locked}
                              onChange={(e) =>
                                setColumns(
                                  e.target.checked
                                    ? [...columns, c.name]
                                    : columns.filter((n) => n !== c.name),
                                )
                              }
                            />
                            <span>
                              {c.name}
                              <small>
                                {c.type === "number"
                                  ? "число"
                                  : c.type === "date"
                                    ? "дата"
                                    : "текст"}{" "}
                                · {c.missing} пропусков
                              </small>
                            </span>
                          </label>
                        ))}
                      </div>
                    )}
                    <div className="table-meta">
                      <span>
                        {state.table?.total.toLocaleString("ru-RU")} строк в
                        представлении{hasFilter ? " · фильтр применён" : ""}
                      </span>
                      <div>
                        <span>Сортировка</span>
                        <select
                          aria-label="Сортировать по"
                          value={sort}
                          disabled={locked}
                          onChange={(e) => setSort(e.target.value)}
                        >
                          <option value="">Исходный порядок</option>
                          {dataset.columns.map((c) => (
                            <option key={c.name}>{c.name}</option>
                          ))}
                        </select>
                        <button
                          className={
                            descending
                              ? "sort-button descending"
                              : "sort-button"
                          }
                          aria-label="Обратный порядок"
                          aria-pressed={descending}
                          disabled={locked}
                          onClick={() => setDescending(!descending)}
                        >
                          <ArrowDown size={15} />
                        </button>
                      </div>
                    </div>
                    {state.table && (
                      <Grid
                        columns={state.table.columns}
                        rows={state.table.rows}
                        offset={state.table.offset}
                      />
                    )}
                    <div className="pagination">
                      <span>
                        {state.table?.total
                          ? `${state.table.offset + 1}–${Math.min(state.table.offset + 50, state.table.total)} из ${state.table.total}`
                          : "Нет совпадений"}
                      </span>
                      <div>
                        <button
                          className="secondary"
                          aria-label="Предыдущая страница"
                          disabled={locked || !state.table?.offset}
                          onClick={() =>
                            run(() =>
                              api.page({
                                ...applied,
                                offset: Math.max(
                                  0,
                                  (state.table?.offset || 0) - 50,
                                ),
                                size: 50,
                              }),
                            )
                          }
                        >
                          <ChevronLeft size={16} />
                        </button>
                        <button
                          className="secondary"
                          aria-label="Следующая страница"
                          disabled={
                            locked ||
                            !state.table ||
                            state.table.offset + 50 >= state.table.total
                          }
                          onClick={() =>
                            run(() =>
                              api.page({
                                ...applied,
                                offset: state.table!.offset + 50,
                                size: 50,
                              }),
                            )
                          }
                        >
                          <ChevronRight size={16} />
                        </button>
                      </div>
                    </div>
                  </section>
                  <div className="next-steps">
                    <button onClick={() => setPage("charts")}>
                      <BarChart3 size={22} />
                      <span>
                        <strong>Посмотреть на графике</strong>
                        <small>Сравнения и тенденции</small>
                      </span>
                      <ArrowUpRight size={18} />
                    </button>
                    <button onClick={() => setPage("models")}>
                      <Layers size={22} />
                      <span>
                        <strong>Создать модель</strong>
                        <small>Цель, признаки и проверка</small>
                      </span>
                      <ArrowUpRight size={18} />
                    </button>
                  </div>
                </>
              )}
            </>
          )}
          {page === "charts" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">ПОСМОТРИТЕ ПОД ДРУГИМ УГЛОМ</span>
                  <h1>Закономерности видны.</h1>
                  <p>Сравнивайте группы и следите за изменениями.</p>
                </div>
                <button
                  className="secondary"
                  disabled={locked || !state.chart || !chartParams}
                  onClick={() =>
                    run(() => api.exportChart(chartParams!), "График сохранён")
                  }
                >
                  <Download size={16} />
                  Сохранить PNG
                </button>
              </div>
              {dataset ? (
                <>
                  <section className="card chart-controls">
                    <div>
                      <label>
                        Ось X
                        <select
                          aria-label="Ось X"
                          value={x}
                          disabled={locked}
                          onChange={(e) => {
                            setX(e.target.value);
                            setYs(ys.filter((y) => y !== e.target.value));
                          }}
                        >
                          {dataset.columns.map((c) => (
                            <option key={c.name}>{c.name}</option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Вид
                        <select
                          aria-label="Вид графика"
                          value={kind}
                          disabled={locked}
                          onChange={(e) =>
                            setKind(e.target.value as "bar" | "line")
                          }
                        >
                          <option value="bar">Столбчатый</option>
                          <option value="line">Линейный</option>
                        </select>
                      </label>
                      <label>
                        Агрегация
                        <select
                          aria-label="Агрегация"
                          value={aggregation}
                          disabled={locked}
                          onChange={(e) => setAggregation(e.target.value)}
                        >
                          <option value="mean">Среднее</option>
                          <option value="sum">Сумма</option>
                          <option value="count">Количество непустых</option>
                        </select>
                      </label>
                    </div>
                    <div className="chart-series">
                      <span>Ряды Y · до трёх</span>
                      {dataset.columns
                        .filter((c) => c.type === "number" && c.name !== x)
                        .map((c) => (
                          <label key={c.name}>
                            <input
                              type="checkbox"
                              checked={ys.includes(c.name)}
                              disabled={
                                locked ||
                                (!ys.includes(c.name) && ys.length >= 3)
                              }
                              onChange={(e) =>
                                setYs(
                                  e.target.checked
                                    ? [...ys, c.name]
                                    : ys.filter((y) => y !== c.name),
                                )
                              }
                            />
                            {c.name}
                          </label>
                        ))}
                    </div>
                    <div className="button-row">
                      <label className="checkline">
                        <input
                          type="checkbox"
                          checked={chartFilter}
                          disabled={locked}
                          onChange={(e) => setChartFilter(e.target.checked)}
                        />
                        Использовать применённый фильтр таблицы
                      </label>
                      <button
                        className="primary"
                        disabled={locked || !ys.length}
                        onClick={async () => {
                          const result = await run(() =>
                            api.chart(currentChart),
                          );
                          if (result) setChartParams(currentChart);
                        }}
                      >
                        <BarChart3 size={16} />
                        Построить
                      </button>
                    </div>
                  </section>
                  <section className="card plot-card">
                    {state.chart ? (
                      <>
                        <div className="section-title">
                          <h2>{state.chart.ys.join(" · ")}</h2>
                          <span className="tag">
                            {state.chart.aggregation} · {state.chart.x}
                          </span>
                        </div>
                        <Plot data={state.chart} />
                        <div className="chart-caption">
                          <span>
                            {state.chart.source_rows} исходных строк ·{" "}
                            {state.chart.used_rows} с известной X
                          </span>
                          <span>
                            {state.chart.shown} из {state.chart.groups} групп
                            {state.chart.groups > 100
                              ? " · показаны первые 100"
                              : ""}
                          </span>
                        </div>
                      </>
                    ) : (
                      <Empty
                        title="У каждой таблицы свой ритм"
                        body="Выберите оси и агрегацию. Повторяющиеся значения X объединяются в группы."
                      />
                    )}
                  </section>
                </>
              ) : (
                <Empty
                  title="Начните с таблицы"
                  body="Откройте CSV, Excel или синтетический пример в разделе «Данные»."
                />
              )}
            </>
          )}
          {page === "models" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    ЭКСПЕРИМЕНТ С ПРОЗРАЧНЫМИ ПРАВИЛАМИ
                  </span>
                  <h1>От признаков — к модели.</h1>
                  <p>
                    Выберите цель, обучите сеть и оцените её на отложенных
                    данных.
                  </p>
                </div>
                <button
                  className="secondary"
                  disabled={locked}
                  onClick={() => run(() => api.openModel())}
                >
                  <FolderOpen size={16} />
                  Открыть модель
                </button>
              </div>
              <div className="research-note">
                <FlaskConical size={19} />
                <span>
                  Исследовательская классификация. Результаты не предназначены
                  для медицинских решений.
                </span>
              </div>
              <div className="model-layout">
                <section className="card training-card">
                  <div className="section-title">
                    <h2>Новый эксперимент</h2>
                    <span className="step">01</span>
                  </div>
                  {dataset ? (
                    <>
                      <label>
                        Название
                        <input
                          aria-label="Название модели"
                          value={modelName}
                          maxLength={120}
                          disabled={locked}
                          onChange={(e) => setModelName(e.target.value)}
                        />
                      </label>
                      <label>
                        Целевая колонка
                        <select
                          aria-label="Целевая колонка"
                          value={target}
                          disabled={locked}
                          onChange={(e) => {
                            setTarget(e.target.value);
                            setFeatures(
                              features.filter((n) => n !== e.target.value),
                            );
                          }}
                        >
                          {dataset.columns.map((c) => (
                            <option key={c.name}>{c.name}</option>
                          ))}
                        </select>
                      </label>
                      <div className="feature-header">
                        <strong>
                          Признаки <em>{features.length}</em>
                        </strong>
                        <button
                          disabled={locked}
                          onClick={() => setFeatures([])}
                        >
                          Снять выбор
                        </button>
                      </div>
                      <div className="feature-list">
                        {dataset.columns
                          .filter((c) => c.name !== target)
                          .map((c) => (
                            <label key={c.name}>
                              <input
                                type="checkbox"
                                checked={features.includes(c.name)}
                                disabled={locked}
                                onChange={(e) =>
                                  setFeatures(
                                    e.target.checked
                                      ? [...features, c.name]
                                      : features.filter((n) => n !== c.name),
                                  )
                                }
                              />
                              <span>
                                {c.name}
                                <small>
                                  {c.type === "number" ? "число" : "категория"}
                                </small>
                              </span>
                            </label>
                          ))}
                      </div>
                      <details className="advanced">
                        <summary>
                          <Settings2 size={16} />
                          Параметры сети
                        </summary>
                        <div className="parameter-grid">
                          <label>
                            Скрытые слои
                            <input
                              aria-label="Скрытые слои"
                              value={layers}
                              disabled={locked}
                              onChange={(e) => setLayers(e.target.value)}
                            />
                          </label>
                          <label>
                            Активация
                            <select
                              aria-label="Активация"
                              value={activation}
                              disabled={locked}
                              onChange={(e) => setActivation(e.target.value)}
                            >
                              {["relu", "tanh", "logistic"].map((v) => (
                                <option key={v}>{v}</option>
                              ))}
                            </select>
                          </label>
                          <label>
                            Скорость обучения
                            <input
                              aria-label="Скорость обучения"
                              value={rate}
                              disabled={locked}
                              onChange={(e) => setRate(e.target.value)}
                            />
                          </label>
                          <label>
                            Эпохи
                            <input
                              aria-label="Эпохи"
                              type="number"
                              min={1}
                              max={500}
                              value={epochs}
                              disabled={locked}
                              onChange={(e) =>
                                setEpochs(Number(e.target.value))
                              }
                            />
                          </label>
                          <label>
                            Тестовая доля
                            <select
                              aria-label="Тестовая доля"
                              value={testSize}
                              disabled={locked}
                              onChange={(e) =>
                                setTestSize(Number(e.target.value))
                              }
                            >
                              {[0.1, 0.2, 0.3, 0.4, 0.5].map((v) => (
                                <option key={v} value={v}>
                                  {Math.round(v * 100)}%
                                </option>
                              ))}
                            </select>
                          </label>
                        </div>
                      </details>
                      <p className="quiet-note">
                        Обучение на всей открытой таблице. Пропуски признаков
                        заполняются по обучающей части; строки без цели
                        исключаются. Фильтр предпросмотра не влияет на
                        эксперимент.
                      </p>
                      <button
                        className="primary full"
                        disabled={locked || !features.length || !target}
                        onClick={() =>
                          run(() =>
                            api.train({
                              name: modelName,
                              target,
                              features,
                              layers: layers
                                .split(",")
                                .map((v) => Number(v.trim())),
                              rate: Number(rate),
                              activation,
                              epochs,
                              test_size: testSize,
                            }),
                          )
                        }
                      >
                        <Play size={16} />
                        Обучить модель
                      </button>
                    </>
                  ) : (
                    <Empty
                      title="Нужны исходные данные"
                      body="Откройте таблицу и выберите целевую колонку. Метки автоматически не создаются."
                    />
                  )}
                </section>
                <div className="model-right">
                  <section className="card model-result">
                    <div className="section-title">
                      <h2>Результаты проверки</h2>
                      <span className="step">02</span>
                    </div>
                    {model ? (
                      <>
                        <div className="model-title">
                          <h3>{model.name}</h3>
                          <p>
                            Цель: {model.target} · {model.features.length}{" "}
                            признаков
                          </p>
                        </div>
                        <div className="metrics">
                          <div>
                            <strong>{pct(model.metrics.accuracy)}</strong>
                            <span>Accuracy · тест</span>
                          </div>
                          <div>
                            <strong>{pct(model.metrics.baseline)}</strong>
                            <span>Базовый частый класс</span>
                          </div>
                          <div>
                            <strong>
                              {pct(model.metrics.balanced_accuracy)}
                            </strong>
                            <span>Balanced accuracy</span>
                          </div>
                        </div>
                        <p className="metric-caption">
                          Обучение: {model.metrics.train_rows ?? "—"} строк ·
                          тест: {model.metrics.test_rows ?? "—"} · исключено без
                          цели: {model.metrics.excluded_target ?? "—"}
                        </p>
                        {model.metrics.loss.length > 0 && (
                          <div className="loss">
                            <span>Ошибка обучения по эпохам</span>
                            <svg
                              viewBox="0 0 500 100"
                              role="img"
                              aria-label="Ошибка обучения"
                            >
                              <polyline
                                fill="none"
                                stroke="var(--accent)"
                                strokeWidth="2.5"
                                points={model.metrics.loss
                                  .map(
                                    (loss, i) =>
                                      `${(i / Math.max(1, model.metrics.loss.length - 1)) * 490 + 5},${95 - (loss / Math.max(...model.metrics.loss, 1e-8)) * 85}`,
                                  )
                                  .join(" ")}
                              />
                            </svg>
                          </div>
                        )}
                        {model.metrics.confusion.length > 0 && (
                          <details className="confusion">
                            <summary>
                              Матрица ошибок · строки: истинный класс
                            </summary>
                            <div className="table-scroll">
                              <table>
                                <thead>
                                  <tr>
                                    <th>Истина / прогноз</th>
                                    {model.classes.map((c) => (
                                      <th key={c}>{c}</th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody>
                                  {model.metrics.confusion.map((row, i) => (
                                    <tr key={i}>
                                      <th>{model.classes[i]}</th>
                                      {row.map((v, j) => (
                                        <td key={j}>{v}</td>
                                      ))}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </details>
                        )}
                        <div className="button-row">
                          <button
                            className="secondary"
                            disabled={locked}
                            onClick={() =>
                              run(() => api.exportModel(), "Модель сохранена")
                            }
                          >
                            <Download size={15} />
                            Экспорт модели
                          </button>
                          <button
                            className="primary"
                            disabled={locked}
                            onClick={() => setPage("predict")}
                          >
                            К прогнозу <ArrowUpRight size={15} />
                          </button>
                        </div>
                      </>
                    ) : (
                      <Empty
                        title="Хорошая модель начинается с проверки"
                        body="После обучения здесь появятся метрики тестовой выборки, базовый результат и кривая ошибки."
                      />
                    )}
                  </section>
                  <section className="card model-library">
                    <div className="section-title">
                      <h2>Сохранённые модели</h2>
                      <span className="tag">{state.models.length}</span>
                    </div>
                    {state.models.length ? (
                      state.models.map((row) => (
                        <button
                          className={
                            "saved-model " +
                            (model?.id === row.id ? "selected" : "")
                          }
                          key={row.id}
                          disabled={locked}
                          onClick={() =>
                            run(() => api.select_model({ id: row.id }))
                          }
                        >
                          <div className="file-icon">
                            <Layers size={18} />
                          </div>
                          <span>
                            <strong>{row.name}</strong>
                            <small>
                              {row.target} ·{" "}
                              {new Date(row.created).toLocaleDateString(
                                "ru-RU",
                              )}
                            </small>
                          </span>
                          <em>{pct(row.accuracy)}</em>
                        </button>
                      ))
                    ) : (
                      <p>
                        Обученные модели сохраняются локально и доступны после
                        перезапуска.
                      </p>
                    )}
                  </section>
                </div>
              </div>
            </>
          )}
          {page === "predict" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">ПРОВЕРЬТЕ НОВОЕ НАБЛЮДЕНИЕ</span>
                  <h1>Что скажет модель?</h1>
                  <p>Введите признаки или обработайте всю открытую таблицу.</p>
                </div>
                <button
                  className="secondary"
                  disabled={locked}
                  onClick={() => run(() => api.openModel())}
                >
                  <FolderOpen size={16} />
                  Открыть модель
                </button>
              </div>
              <div className="research-note">
                <FlaskConical size={19} />
                <span>
                  Класс модели и её вероятности — экспериментальный результат,
                  не диагноз и не клинический риск.
                </span>
              </div>
              {model ? (
                <>
                  <div className="selected-model">
                    <Layers size={22} />
                    <div>
                      <strong>{model.name}</strong>
                      <span>
                        Цель: {model.target} · {model.classes.length} классов
                      </span>
                    </div>
                    <button
                      className="text-button"
                      onClick={() => setPage("models")}
                    >
                      Выбрать другую <ChevronRight size={14} />
                    </button>
                  </div>
                  <div className="prediction-grid">
                    <section className="card prediction-form">
                      <h2>Одно наблюдение</h2>
                      <p>
                        Пустое поле использует обработку пропусков модели.
                        Неизвестные категории будут отмечены.
                      </p>
                      <div className="parameter-grid">
                        {model.features.map((f) => (
                          <label key={f.name}>
                            {f.name}
                            {f.kind === "number" ? (
                              <input
                                aria-label={f.name}
                                inputMode="decimal"
                                placeholder={String(f.median ?? "")}
                                value={fieldValue(f.name) || ""}
                                disabled={locked}
                                onChange={(e) =>
                                  setValues({
                                    ...values,
                                    [f.name]: e.target.value,
                                  })
                                }
                              />
                            ) : (
                              <>
                                <input
                                  aria-label={f.name}
                                  list={"category-" + f.name}
                                  placeholder="Категория или пустое значение"
                                  value={fieldValue(f.name) || ""}
                                  disabled={locked}
                                  onChange={(e) =>
                                    setValues({
                                      ...values,
                                      [f.name]: e.target.value,
                                    })
                                  }
                                />
                                <datalist id={"category-" + f.name}>
                                  {f.categories
                                    ?.filter((v) => v !== null)
                                    .map((v) => (
                                      <option value={v!} key={v} />
                                    ))}
                                </datalist>
                              </>
                            )}
                          </label>
                        ))}
                      </div>
                      <button
                        className="primary full"
                        disabled={locked}
                        onClick={() =>
                          run(() =>
                            api.predict({
                              values: Object.fromEntries(
                                model.features.map((f) => [
                                  f.name,
                                  fieldValue(f.name)?.trim()
                                    ? f.kind === "number"
                                      ? fieldValue(f.name)
                                      : fieldValue(f.name)
                                    : null,
                                ]),
                              ),
                            }),
                          )
                        }
                      >
                        <FlaskConical size={16} />
                        Получить прогноз
                      </button>
                    </section>
                    <section className="card prediction-result">
                      <h2>Результат модели</h2>
                      {state.prediction ? (
                        <>
                          <span className="eyebrow">ПРЕДСКАЗАННЫЙ КЛАСС</span>
                          <h3>{state.prediction.classes[0]}</h3>
                          <div className="probabilities">
                            {model.classes.map((name, i) => (
                              <div key={name}>
                                <div>
                                  <span>{name}</span>
                                  <strong>
                                    {pct(state.prediction!.probabilities[0][i])}
                                  </strong>
                                </div>
                                <progress
                                  max={1}
                                  value={state.prediction!.probabilities[0][i]}
                                />
                              </div>
                            ))}
                          </div>
                          <p className="quiet-note">
                            Вероятности модели не являются калиброванной
                            уверенностью или медицинской вероятностью.
                          </p>
                          {Object.keys(state.prediction.unknown).length > 0 && (
                            <div className="inline-warning">
                              Неизвестные категории:{" "}
                              {Object.keys(state.prediction.unknown).join(", ")}
                              . Использовано нулевое кодирование.
                            </div>
                          )}
                        </>
                      ) : (
                        <Empty
                          title="Место для результата"
                          body="Форма построена по признакам выбранной модели. Порядок колонок при прогнозе сохраняется."
                        />
                      )}
                    </section>
                  </div>
                  <section className="card batch-card">
                    <div className="section-title">
                      <div>
                        <h2>Вся открытая таблица</h2>
                        <p>
                          {dataset
                            ? `${dataset.name} · ${dataset.rows} строк`
                            : "Откройте таблицу с признаками выбранной модели"}
                        </p>
                      </div>
                      <div className="button-row">
                        <button
                          className="secondary"
                          disabled={locked || !state.batch}
                          onClick={() =>
                            run(
                              () => api.exportData({}, true),
                              "Прогноз сохранён",
                            )
                          }
                        >
                          <Download size={15} />
                          Экспорт CSV / XLSX
                        </button>
                        <button
                          className="primary"
                          disabled={locked || !dataset}
                          onClick={() => run(() => api.predict_batch())}
                        >
                          Рассчитать
                        </button>
                      </div>
                    </div>
                    {state.batch && (
                      <>
                        <p className="batch-caption">
                          Предпросмотр первых {Math.min(50, state.batch.total)}{" "}
                          из {state.batch.total} результатов. Экспорт содержит
                          исходные колонки и новый столбец прогноза.
                        </p>
                        <Grid
                          columns={state.batch.columns}
                          rows={state.batch.rows}
                        />
                        {Object.keys(state.batch.unknown).length > 0 && (
                          <p className="inline-warning">
                            Есть неизвестные категории:{" "}
                            {Object.entries(state.batch.unknown)
                              .map(([name, n]) => `${name}: ${n}`)
                              .join(", ")}
                            .
                          </p>
                        )}
                      </>
                    )}
                  </section>
                </>
              ) : (
                <Empty
                  title="Сначала выберите модель"
                  body="Обучите модель в разделе «Модели» или откройте сохранённый файл .datalyze."
                />
              )}
            </>
          )}
        </main>
        <footer>
          <span>
            <ShieldCheck size={13} />
            Исходные файлы не изменяются
          </span>
          <span>{state.message}</span>
        </footer>
      </div>
      {source && (
        <div className="modal-backdrop">
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="Настройки импорта"
          >
            <div className="section-title">
              <h2>Открыть таблицу</h2>
              <button
                aria-label="Закрыть импорт"
                onClick={() => setSource(null)}
              >
                <X size={18} />
              </button>
            </div>
            <p className="source-name">{source.name}</p>
            {source.sheets.length ? (
              <label>
                Лист Excel
                <select
                  aria-label="Лист Excel"
                  value={sheet}
                  onChange={(e) => setSheet(e.target.value)}
                >
                  {source.sheets.map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
            ) : (
              <>
                <label>
                  Кодировка
                  <select
                    aria-label="Кодировка"
                    value={encoding}
                    onChange={(e) => setEncoding(e.target.value)}
                  >
                    <option value="auto">Определить автоматически</option>
                    <option value="utf-8-sig">UTF-8</option>
                    <option value="cp1251">Windows-1251</option>
                  </select>
                </label>
                <label>
                  Разделитель
                  <select
                    aria-label="Разделитель"
                    value={delimiter}
                    onChange={(e) => setDelimiter(e.target.value)}
                  >
                    <option value="auto">Определить автоматически</option>
                    <option value=",">Запятая</option>
                    <option value=";">Точка с запятой</option>
                    <option value={"\t"}>Табуляция</option>
                    <option value="|">Вертикальная черта</option>
                  </select>
                </label>
              </>
            )}
            <div className="quiet-note">
              Чтение без изменения исходника. До 100 000 строк и 200 колонок.
            </div>
            <div className="button-row modal-actions">
              <button className="secondary" onClick={() => setSource(null)}>
                Отмена
              </button>
              <button
                className="primary"
                disabled={locked}
                onClick={async () => {
                  const result = await run(() =>
                    api.importData({
                      token: source.token,
                      options: { encoding, delimiter, sheet },
                    }),
                  );
                  if (result) setSource(null);
                }}
              >
                Открыть данные
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
