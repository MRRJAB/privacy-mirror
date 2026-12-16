import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Notice, PageHeader, Panel, SeverityMark, categoryName } from "../components/ui";
import { useApp } from "../hooks/app";
import { ApiError, api, message } from "../services/api";
import { SEVERITIES, type BenchmarkResults, type StatsSummary } from "../types";

const TICK = { fill: "var(--muted)", fontSize: 12 };
const TOOLTIP = {
  contentStyle: { background: "var(--raised)", border: "1px solid var(--line)", borderRadius: 8, color: "var(--ink)" },
  itemStyle: { color: "var(--ink)" }, cursor: { fill: "var(--raised)", opacity: 0.6 },
};
const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];
const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${(v * 100).toFixed(1)} %`);

function Bars({ data, name }: { data: { label: string; value: number }[]; name: string }) {
  return (
    <ResponsiveContainer width="100%" height={40 + data.length * 30}>
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 44 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis type="category" dataKey="label" width={150} tick={TICK} axisLine={false} tickLine={false} interval={0} />
        <Tooltip {...TOOLTIP} />
        <Bar dataKey="value" name={name} fill="var(--series-1)" barSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false}>
          <LabelList dataKey="value" position="right" fill="var(--ink)" fontSize={12} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function Analytics() {
  const { t } = useApp();
  const [stats, setStats] = useState<StatsSummary | null>(null);
  const [bench, setBench] = useState<BenchmarkResults | "none" | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    api.stats().then((s) => { if (alive) setStats(s); }, (e: unknown) => { if (alive) setError(message(e)); });
    api.benchmarks().then((b) => { if (alive) setBench(b); }, (e: unknown) => {
      if (!alive) return;
      if (e instanceof ApiError && e.code === "not_found") setBench("none");
      else setError(message(e));
    });
    return () => { alive = false; };
  }, []);
  const clear = () => void api.clearStats().then(() => api.stats()).then(setStats, (e: unknown) => setError(message(e)));

  const top = Object.entries(stats?.by_category ?? {}).map(([c, value]) => ({ label: categoryName(c), value })).sort((a, b) => b.value - a.value).slice(0, 10);
  const cells = stats ? ([
    ["Analyses", stats.analyses], ["Files and texts protected", stats.files_protected],
    ["Median analysis time", stats.median_duration_ms == null ? "none yet" : `${(stats.median_duration_ms / 1000).toFixed(2)} s`],
  ] as const) : [];
  return (
    <>
      <PageHeader title={t("analytics.title")} lead="Counters only. The values that were found are never stored.">
        <Button disabled={!stats?.analyses} onClick={clear}>Clear counters</Button>
      </PageHeader>
      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
      {stats && (
        <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
          <Panel title="On this computer">
            <dl className="space-y-4 p-4">{cells.map(([k, v]) => <div key={k}><dt className="text-sm text-muted">{k}</dt><dd className="text-2xl font-semibold tabular-nums">{v}</dd></div>)}</dl>
            <ul className="space-y-1 border-t border-line p-4">{SEVERITIES.filter((s) => stats.by_severity[s]).map((s) => (
              <li key={s} className="flex justify-between text-sm"><SeverityMark severity={s} /><span className="tabular-nums">{stats.by_severity[s]}</span></li>
            ))}</ul>
          </Panel>
          <Panel title="Most frequent findings">{top.length ? <div className="p-3"><Bars data={top} name="Findings" /></div>
            : <p className="p-4 text-sm text-muted">Nothing yet. Check a screenshot or a text and the counters appear here.</p>}</Panel>
        </div>
      )}
      <h2 className="mt-9 mb-3 text-lg font-semibold">Measured detection quality</h2>
      {bench === "none" && <Notice>No benchmark has been run on this installation. Run <code className="font-mono">python scripts/run_benchmarks.py</code> to measure it.</Notice>}
      {bench && bench !== "none" && <Benchmark data={bench} />}
    </>
  );
}

const METRICS = [["precision", "Precision"], ["recall", "Recall"], ["critical_recall", "Recall on credentials"], ["effective_coverage", "Sensitive area hidden"]] as const;

function Benchmark({ data }: { data: BenchmarkResults }) {
  const modes = Object.entries(data.modes);
  const last = modes.at(-1)?.[1];
  const chart = METRICS.map(([key, name]) => ({ name, ...Object.fromEntries(modes.map(([k, m]) => [k, Math.round(m[key] * 1000) / 10])) }));
  const e = data.environment;
  return (
    <div className="space-y-5">
      <p className="max-w-3xl text-sm text-muted">{last?.images} synthetic pictures, {last?.entities} annotated values, {e.split} split, measured on {e.date} with {e.cpu}, {e.ram_gb} GB of memory, no GPU. Real screenshots are more varied, so expect lower results on them.</p>
      <Panel title="Quality by analysis mode (%)"><div className="p-3"><ResponsiveContainer width="100%" height={300}>
        <BarChart data={chart} margin={{ top: 20, right: 12 }} barGap={2}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="name" tick={TICK} axisLine={false} tickLine={false} />
          <YAxis domain={[0, 100]} tick={TICK} axisLine={false} tickLine={false} width={36} />
          <Tooltip {...TOOLTIP} /><Legend formatter={(v: string) => <span className="text-sm text-ink">{v}</span>} />
          {modes.map(([k, m], i) => (
            <Bar key={k} dataKey={k} name={m.label} fill={SERIES[i] ?? "var(--muted)"} maxBarSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false}>
              <LabelList dataKey={k} position="top" fill="var(--ink)" fontSize={11} />
            </Bar>
          ))}
        </BarChart></ResponsiveContainer></div></Panel>
      <Panel title="Detailed results"><div className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm">
        <thead className="text-muted"><tr>{["Mode", "Precision", "Recall", "F1", "Credentials fully hidden", "Harmless pictures with an alert", "Median time", "Peak memory"].map((h) => <th key={h} scope="col" className="px-4 py-2.5 text-start font-medium">{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-line border-t border-line tabular-nums">{modes.map(([k, m]) => (
          <tr key={k}><th scope="row" className="px-4 py-2.5 text-start font-medium">{m.label}</th>
            {[pct(m.precision), pct(m.recall), pct(m.f1), pct(m.critical_fully_hidden), `${m.negative_images_with_alert} of ${m.negative_images}`, `${(m.latency_ms.median / 1000).toFixed(2)} s`, `${m.peak_rss_mb} MB`].map((v, i) => <td key={i} className="px-4 py-2.5 whitespace-nowrap">{v}</td>)}</tr>
        ))}</tbody>
      </table></div></Panel>
    </div>
  );
}
