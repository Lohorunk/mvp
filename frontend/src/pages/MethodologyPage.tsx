import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { api } from "../api/client";
import { Card, ErrorBox, Spinner } from "../components/ui";
import { fmt2 } from "../lib/format";
import { useApi } from "../lib/useApi";
import type { MethodologyFull } from "../types/api";

export default function MethodologyPage() {
  const { data, error } = useApi<MethodologyFull>(() => api.methodology(), []);
  const { hash } = useLocation();
  useEffect(() => {
    if (!data || !hash) return;
    const id = decodeURIComponent(hash.slice(1));
    // на телефоне показатели выводятся карточками (id с префиксом m-) — прокручиваем к видимому варианту
    const el = [document.getElementById(id), document.getElementById(`m-${id}`)].find((x) => x && x.offsetParent !== null);
    el?.scrollIntoView({ block: "start" });
  }, [data, hash]);
  if (error) return <ErrorBox message={error} />;
  if (!data) return <div className="py-20"><Spinner /></div>;
  const m = data;
  const rules = [
    { id: "calc", title: "Итог", text: `Вклад показателя = балл × вес. Итог — сумма вкладов 21 показателя, максимум ${fmt2(m.max_score)}. Потеря = максимальный вклад − фактический.` },
    { id: "norm", title: "Норма", text: `${m.baseline_pct}% от максимума: ${fmt2(m.baseline_score)} балла по итогу и ${m.baseline_pct}% по каждому направлению.` },
    { id: "zones", title: "Зоны", text: `≥ ${m.baseline_pct}% — хорошо; ${m.reserve_pct}–${m.baseline_pct - 0.1}% — есть резерв; < ${m.reserve_pct}% — низкий результат. Цвет всегда сопровождается числом.` },
    { id: "groups", title: "Сравнение", text: "Место и среднее по умолчанию считаются внутри класса станции (3, 4, 5 класс); общий рейтинг ДЦС — по переключателю." },
    { id: "penalties", title: "Штрафы", text: `Из итога вычитаются баллы: ${m.penalties.map((x) => `${x.reason.toLowerCase()} — −${fmt2(x.points)}`).join("; ")}. Итог не опускается ниже 0.` },
    { id: "nodata", title: "Нет данных", text: "Если из системы-источника не пришли данные, это ошибка обмена, а не повод исключать станцию: показатель берётся за прошлый период и отмечается «нет данных». Все станции всегда в рейтинге и в среднем." },
    { id: "ties", title: "Одинаковые места", text: `Одинаковый балл — одинаковое место, следующее пропускается (6, 6, 8). Разрыв меньше ${fmt2(m.min_step)} балла (один критерий самого лёгкого показателя) отмечается «≈» и не считается значимой разницей.` },
    { id: "data", title: "Данные", text: "Показатели подгружаются из систем-источников автоматически, с периодичностью обмена каждой системы. В текущем месяце итог, место и изменения показываются на момент последней синхронизации и обновляются в течение дня; после окончания месяца итог фиксируется." },
  ];
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold tracking-tight sm:text-xl">Методика <span className="font-medium text-ink-mute">· {m.name}</span></h1>
      <Card title="Правила расчёта" bodyClass="px-0 pb-1 pt-2">
        <dl className="divide-y divide-line">
          {rules.map((r) => (
            <div key={r.id} id={r.id} className="grid scroll-mt-20 gap-1 px-4 py-2.5 sm:grid-cols-[160px_1fr] sm:px-5">
              <dt className="text-sm font-semibold">{r.title}</dt>
              <dd className="text-sm text-ink-soft">{r.text}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {m.directions.map((d) => (
        <Card key={d.code} title={`${d.code}. ${d.name}`} right={<span className="text-sm text-ink-mute num">макс. {fmt2(d.max_contribution)}</span>} bodyClass="pb-1 pt-2">
          {/* телефон: показатель карточкой — вес, максимум, критерии и влияние друг под другом */}
          <ul className="divide-y divide-line border-t border-line sm:hidden">
            {d.indicators.map((i) => (
              <li key={i.code} id={`m-ind-${i.code}`} className="scroll-mt-4 px-4 py-3 text-sm">
                <div className="font-medium"><span className="mr-1.5 text-ink-mute num">{i.code}</span>{i.name}</div>
                <div className="mt-0.5 text-xs text-ink-mute num">{i.source_system} · вес {fmt2(i.weight)} · макс. {i.max_score} × {fmt2(i.weight)} = <b className="text-ink">{fmt2(i.max_contribution)}</b></div>
                <ul className="mt-2 space-y-0.5 text-xs text-ink-soft">
                  {[...i.criteria].reverse().map((c) => <li key={c.score}><b className="text-ink num">{c.score}</b> — {c.text}</li>)}
                </ul>
                {i.why && <div className="mt-2 text-xs text-ink-soft"><b className="font-semibold text-ink">Влияние:</b> {i.why}</div>}
              </li>
            ))}
          </ul>
          <div className="hidden overflow-x-auto sm:block">
            <table className="w-full min-w-[900px] text-sm">
              <thead>
                <tr className="border-y border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
                  <th className="w-[26%] py-2 pl-5">Показатель</th>
                  <th className="py-2 pr-4 text-right">Вес</th>
                  <th className="py-2 pr-4 text-right">Макс.</th>
                  <th className="w-[36%] py-2 pr-4">Критерии</th>
                  <th className="py-2 pr-5">Влияние на результат</th>
                </tr>
              </thead>
              <tbody>
                {d.indicators.map((i) => (
                  <tr key={i.code} id={`ind-${i.code}`} className="scroll-mt-20 border-b border-line align-top last:border-0 target:bg-primary-soft">
                    <td className="py-2.5 pl-5">
                      <div className="font-medium"><span className="mr-1.5 text-ink-mute num">{i.code}</span>{i.name}</div>
                      <div className="mt-0.5 text-xs text-ink-mute">{i.source_system}</div>
                    </td>
                    <td className="py-2.5 pr-4 text-right num">{fmt2(i.weight)}</td>
                    <td className="whitespace-nowrap py-2.5 pr-4 text-right num">{i.max_score} × {fmt2(i.weight)} = <b>{fmt2(i.max_contribution)}</b></td>
                    <td className="py-2.5 pr-4">
                      <ul className="space-y-0.5 text-xs text-ink-soft">
                        {[...i.criteria].reverse().map((c) => <li key={c.score}><b className="text-ink num">{c.score}</b> — {c.text}</li>)}
                      </ul>
                    </td>
                    <td className="py-2.5 pr-5 text-xs text-ink-soft">{i.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ))}
    </div>
  );
}
