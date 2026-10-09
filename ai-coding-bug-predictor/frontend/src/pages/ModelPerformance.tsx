import { useModelFeatures, useModelMetrics } from "../hooks/useModelMetrics";
import type { CandidateMetrics, FeatureImportance, ModelCandidate } from "../types";

type NumericMetricKey = "accuracy" | "precision" | "recall" | "f1" | "roc_auc" | "pr_auc";

const METRIC_COLUMNS: { key: NumericMetricKey; label: string }[] = [
  { key: "accuracy", label: "Accuracy" },
  { key: "precision", label: "Precision" },
  { key: "recall", label: "Recall" },
  { key: "f1", label: "F1" },
  { key: "roc_auc", label: "ROC-AUC" },
  { key: "pr_auc", label: "PR-AUC" },
];

function formatMetric(value: number | null): string {
  return value === null ? "\u2014" : value.toFixed(3);
}

function ConfusionMatrix({ matrix }: { matrix: CandidateMetrics["confusion_matrix"] }) {
  // sklearn's confusion_matrix(labels=[0, 1]) -> [[TN, FP], [FN, TP]]
  const tn = matrix[0]?.[0] ?? 0;
  const fp = matrix[0]?.[1] ?? 0;
  const fn = matrix[1]?.[0] ?? 0;
  const tp = matrix[1]?.[1] ?? 0;
  const cells: { label: string; value: number; tone: string }[] = [
    { label: "True negative", value: tn, tone: "text-risk-low" },
    { label: "False positive", value: fp, tone: "text-risk-medium" },
    { label: "False negative", value: fn, tone: "text-risk-medium" },
    { label: "True positive", value: tp, tone: "text-risk-low" },
  ];
  return (
    <div className="grid grid-cols-2 gap-2">
      {cells.map((cell) => (
        <div key={cell.label} className="rounded border border-border bg-bg p-3 text-center">
          <div className={`text-xl font-semibold ${cell.tone}`}>{cell.value}</div>
          <div className="text-xs text-ink-muted">{cell.label}</div>
        </div>
      ))}
    </div>
  );
}

export function ModelPerformance() {
  const { data: report, isLoading, error } = useModelMetrics();
  const { data: featuresData } = useModelFeatures();

  if (isLoading) return <p className="text-sm text-ink-muted">Loading…</p>;
  if (error || !report) {
    return (
      <p className="text-sm text-risk-high">
        No trained model yet — run <code className="font-mono">python scripts/train.py</code> first.
      </p>
    );
  }

  const topImportance = featuresData?.features[0]?.mean_abs_shap || 1;

  return (
    <div className="max-w-4xl">
      <h1 className="text-xl font-semibold text-ink">Model performance</h1>
      <p className="mt-1 text-sm text-ink-muted">
        Trained {new Date(report.trained_at).toLocaleString()} on {report.dataset_size} examples (
        {report.train_size} train / {report.val_size} validation / {report.test_size} test).
      </p>

      {!report.reliable && (
        <div className="mt-4 rounded border border-risk-medium bg-risk-medium-bg p-4">
          <h2 className="text-sm font-medium text-risk-medium">
            These numbers are not a reliable evaluation
          </h2>
          <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-risk-medium">
            {report.warnings.map((warning: string) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      <section className="mt-8">
        <h2 className="mb-3 text-sm font-medium text-ink">Model comparison (validation set)</h2>
        <div className="overflow-x-auto rounded border border-border bg-surface">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-border-strong text-left text-ink-muted">
                <th className="px-4 py-2 font-medium">Model</th>
                {METRIC_COLUMNS.map((col) => (
                  <th key={col.key} className="px-4 py-2 text-right font-medium">
                    {col.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.candidates.map((candidate: ModelCandidate) => (
                <tr
                  key={candidate.name}
                  className={`border-b border-border ${candidate.name === report.selected_model ? "bg-bg" : ""}`}
                >
                  <td className="px-4 py-2 font-mono">
                    {candidate.name}
                    {candidate.name === report.selected_model && (
                      <span className="ml-2 rounded bg-accent px-1.5 py-0.5 text-xs text-white">
                        selected
                      </span>
                    )}
                  </td>
                  {METRIC_COLUMNS.map((col) => (
                    <td key={col.key} className="px-4 py-2 text-right font-mono">
                      {formatMetric(candidate.val_metrics[col.key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-ink-muted">
          Selected by PR-AUC, not accuracy — bug-prone files are typically the minority class, so
          accuracy alone rewards a model for just predicting the majority class.
        </p>
      </section>

      {report.test_metrics && (
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-medium text-ink">
            Test-set confusion matrix ({report.selected_model})
          </h2>
          <p className="mb-3 text-xs text-ink-muted">
            Touched once, after model selection — never used to choose between candidates.
          </p>
          <ConfusionMatrix matrix={report.test_metrics.confusion_matrix} />
        </section>
      )}

      {featuresData && (
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-medium text-ink">Global feature importance</h2>
          <p className="mb-3 text-xs text-ink-muted">
            Mean |SHAP value| across the training sample — how much each feature moves
            predictions on average, not which direction.
          </p>
          <div className="space-y-2">
            {featuresData.features.slice(0, 12).map((feature: FeatureImportance) => {
              const widthPct = (feature.mean_abs_shap / topImportance) * 100;
              return (
                <div
                  key={feature.feature}
                  className="grid grid-cols-[140px_1fr_auto] items-center gap-3 text-sm"
                >
                  <span className="truncate text-ink-muted">{feature.label}</span>
                  <div className="h-2 rounded-sm bg-border">
                    <div className="h-2 rounded-sm bg-accent" style={{ width: `${widthPct}%` }} />
                  </div>
                  <span className="font-mono text-xs text-ink-muted">
                    {feature.mean_abs_shap.toFixed(3)}
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
