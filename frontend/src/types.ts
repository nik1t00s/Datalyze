export type Cell = string | number | boolean | null;
export interface Column {
  name: string;
  type: "number" | "text" | "date";
  missing: number;
  unique: number;
}
export interface Dataset {
  name: string;
  format: string;
  rows: number;
  columns: Column[];
  missing: number;
  duplicates: number;
  memory: number;
  sheet: string | null;
}
export interface Table {
  columns: string[];
  rows: Cell[][];
  total: number;
  offset: number;
}
export interface Chart {
  x: string;
  ys: string[];
  kind: "bar" | "line";
  aggregation: string;
  columns: string[];
  rows: Cell[][];
  groups: number;
  shown: number;
  source_rows: number;
  used_rows: number;
}
export interface Feature {
  name: string;
  kind: "number" | "category";
  median?: number;
  categories?: Array<string | null>;
}
export interface Metrics {
  accuracy: number | null;
  balanced_accuracy: number | null;
  baseline: number | null;
  train_rows: number | null;
  test_rows: number | null;
  excluded_target: number;
  confusion: number[][];
  loss: number[];
}
export interface Model {
  id: string;
  name: string;
  target: string;
  created: string;
  features: Feature[];
  classes: string[];
  metrics: Metrics;
}
export interface State {
  revision: number;
  theme: "light" | "dark";
  busy: boolean;
  progress: number;
  message: string;
  error: string;
  warning: string;
  dataset: Dataset | null;
  table: Table | null;
  chart: Chart | null;
  model: Model | null;
  models: Array<{
    id: string;
    name: string;
    target: string;
    created: string;
    accuracy: number | null;
  }>;
  prediction: {
    classes: string[];
    probabilities: number[][];
    unknown: Record<string, number>;
  } | null;
  batch: {
    columns: string[];
    rows: Cell[][];
    total: number;
    unknown: Record<string, number>;
  } | null;
  archive: { files: string[]; reference: string } | null;
}
type Params = Record<string, unknown>;
export interface API {
  dismiss(): Promise<State>;
  bootstrap(): Promise<State>;
  theme(p: Params): Promise<State>;
  demo(): Promise<State>;
  page(p: Params): Promise<State>;
  chart(p: Params): Promise<State>;
  train(p: Params): Promise<State>;
  select_model(p: Params): Promise<State>;
  predict(p: Params): Promise<State>;
  predict_batch(): Promise<State>;
  kaggle(p: Params): Promise<State>;
  archive(p: Params): Promise<State>;
  cancel(): Promise<State>;
  pickData(): Promise<{ token: string; name: string; sheets: string[] } | null>;
  importData(p: Params): Promise<State>;
  openModel(): Promise<State | null>;
  exportData(view: Params, batch?: boolean): Promise<string | null>;
  exportModel(): Promise<string | null>;
  exportChart(p: Params): Promise<string | null>;
  onState(fn: (s: State) => void): () => void;
  onError(fn: (error: string) => void): () => void;
}
declare global {
  interface Window {
    datalyze: API;
  }
}
