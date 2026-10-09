import { useState } from "react";
import { useParams } from "react-router-dom";
import { useAnalysisStatus } from "../hooks/useAnalysisStatus";
import { useAnalysisFiles } from "../hooks/useAnalysisFiles";
import { useAnalysisHeatmap } from "../hooks/useAnalysisHeatmap";
import { RiskBadge } from "../components/RiskBadge";
import { FileTable } from "../components/FileTable";
import { DirectoryHeatmap } from "../components/DirectoryHeatmap";
import type { RiskLabel } from "../types";

function SummaryCard({ label, value, tone }: { label: string; value: number; tone?: RiskLabel }) {
  const toneClass = tone
    ? { LOW: "text-risk-low", MEDIUM: "text-risk-medium", HIGH: "text-risk-high" }[tone]
    : "text-ink";
  return (
    <div className="rounded border border-border bg-surface p-4">
      <div className="text-xs text-ink-muted">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${toneClass}`}>{value}</div>
    </div>
  );
}

export function Dashboard() {
  const { analysisId } = useParams<{ analysisId: string }>();
  const [sortBy, setSortBy] = useState("bug_probability");
  const [descending, setDescending] = useState(true);

  const { data: status } = useAnalysisStatus(analysisId ?? null);
  const { data: filesData } = useAnalysisFiles(analysisId ?? null, sortBy, descending);
  const { data: heatmap } = useAnalysisHeatmap(analysisId ?? null);

  if (!status) return null;

  function handleSortChange(field: string) {
    if (field === sortBy) {
      setDescending((prev: boolean) => !prev);
    } else {
      setSortBy(field);
      setDescending(true);
    }
  }

  const counts = status.risk_counts ?? { LOW: 0, MEDIUM: 0, HIGH: 0 };

  return (
    <div>
      <div className="flex items-baseline justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">{status.source_ref}</h1>
          <p className="text-sm text-ink-muted">{status.files_analyzed} files analyzed</p>
        </div>
        {status.overall_risk && <RiskBadge risk={status.overall_risk} />}
      </div>

      <div className="mt-6 grid grid-cols-4 gap-3">
        <SummaryCard label="Files analyzed" value={status.files_analyzed} />
        <SummaryCard label="High risk" value={counts.HIGH} tone="HIGH" />
        <SummaryCard label="Medium risk" value={counts.MEDIUM} tone="MEDIUM" />
        <SummaryCard label="Low risk" value={counts.LOW} tone="LOW" />
      </div>

      {heatmap && (
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-medium text-ink">Repository heatmap</h2>
          <div className="rounded border border-border bg-surface p-4">
            <DirectoryHeatmap root={heatmap} />
          </div>
        </section>
      )}

      <section className="mt-8">
        <h2 className="mb-3 text-sm font-medium text-ink">Files</h2>
        <div className="rounded border border-border bg-surface p-4">
          {filesData && (
            <FileTable
              files={filesData.files}
              sortBy={sortBy}
              descending={descending}
              onSortChange={handleSortChange}
            />
          )}
        </div>
      </section>
    </div>
  );
}
