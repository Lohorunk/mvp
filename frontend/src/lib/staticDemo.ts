/** Статическая демо-версия: сборка с VITE_STATIC_DEMO=1 работает без бэкенда.
 *  Ответы API заранее выгружены в data/*.json (scripts/export_static_demo.py), вход — начальником станции. */
export const STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === "1";

type Params = Record<string, string | number | null | undefined>;

/** Имя файла с ответом: путь + отсортированные непустые параметры (то же правило в экспортёре).
 *  Методика в демо одна (действующая), поэтому methodology_id в имя не входит. */
export function staticKey(path: string, params: Params | undefined, ext = ".json") {
  const parts = Object.entries(params ?? {})
    .filter(([k, v]) => k !== "methodology_id" && v !== null && v !== undefined && v !== "")
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([k, v]) => `${k}-${v}`);
  const base = path.replace(/^\//, "").replace(/\//g, "_");
  return `${import.meta.env.BASE_URL}data/${base}${parts.length ? `__${parts.join("_")}` : ""}${ext}`;
}
