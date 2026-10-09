import { useNavigate, useParams } from "react-router-dom";
import { useFileDetail } from "../hooks/useFileDetail";
import { RiskBadge } from "../components/RiskBadge";
import { ShapFactorBars } from "../components/ShapFactorBars";

const DISPLAY_METRICS: { key: string; label: string }[] = [
  { key: "loc", label: "Lines of code" },
  { key: "num_functions", label: "Functions" },
  { key: "num_classes", label: "Classes" },
  { key: "cyclomatic_complexity", label: "Cyclomatic complexity" },
  { key: "max_nesting_depth", label: "Max nesting depth" },
  { key: "commit_count", label: "Commits" },
  { key: "unique_authors", label: "Authors" },
  { key: "churn", label: "Code churn" },
  { key: "bugfix_commit_count", label: "Historical bug fixes" },
];

export function FileDetail() {
  const { fileId } = useParams<{ fileId: string }>();
  const navigate = useNavigate();
  const { data, isLoading, error } = useFileDetail(fileId);

  if (isLoading) return <p className="text-sm text-ink-muted">Loading…</p>;
  if (error || !data) return <p className="text-sm text-risk-high">File not found.</p>;

  return (
    <div>
      <button onClick={() => navigate(-1)} className="text-sm text-accent hover:underline">
        ← Back
      </button>

      <div className="mt-3 flex items-baseline justify-between">
        <h1 className="font-mono text-lg font-semibold text-ink">{data.path}</h1>
        <RiskBadge risk={data.risk_label} probability={data.bug_probability} />
      </div>
      <p className="mt-1 text-sm text-ink-muted">
        Predicted bug risk — this describes likelihood based on historical patterns, not a
        confirmed defect.
      </p>

      <div className="mt-6 grid grid-cols-2 gap-8">
        <section>
          <h2 className="mb-3 text-sm font-medium text-ink">Metrics</h2>
          <dl className="space-y-1.5 text-sm">
            {DISPLAY_METRICS.map(({ key, label }) => (
              <div key={key} className="flex justify-between border-b border-border py-1">
                <dt className="text-ink-muted">{label}</dt>
                <dd className="font-mono text-ink">{String(data.features[key] ?? "—")}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section>
          <h2 className="mb-3 text-sm font-medium text-ink">Top contributing factors</h2>
          <ShapFactorBars factors={data.top_factors} />
        </section>
      </div>

      {data.snippet && (
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-medium text-ink">Source</h2>
          <pre className="overflow-x-auto rounded border border-border bg-surface p-4 font-mono text-xs leading-relaxed text-ink">
            {data.snippet}
          </pre>
        </section>
      )}
    </div>
  );
}
