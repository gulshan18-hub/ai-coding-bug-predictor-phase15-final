import { useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useAnalysisStatus } from "../hooks/useAnalysisStatus";

const STEPS = ["PENDING", "INGESTING", "ANALYZING", "PREDICTING", "DONE"] as const;

export function Analysis() {
  const { analysisId } = useParams<{ analysisId: string }>();
  const navigate = useNavigate();
  const { data, error, isLoading } = useAnalysisStatus(analysisId ?? null);

  useEffect(() => {
    if (data?.status === "DONE" && analysisId) {
      navigate(`/analysis/${analysisId}/dashboard`, { replace: true });
    }
  }, [data?.status, analysisId, navigate]);

  if (isLoading) return <p className="text-sm text-ink-muted">Starting…</p>;
  if (error || !data) return <p className="text-sm text-risk-high">Could not load analysis status.</p>;

  if (data.status === "FAILED") {
    return (
      <div className="max-w-md rounded border border-risk-high bg-risk-high-bg p-5">
        <h1 className="text-sm font-medium text-risk-high">Analysis failed</h1>
        <p className="mt-2 text-sm text-risk-high">{data.error_message}</p>
      </div>
    );
  }

  const currentStepIndex = STEPS.indexOf(data.status as (typeof STEPS)[number]);

  return (
    <div className="max-w-md">
      <h1 className="text-lg font-semibold text-ink">Analyzing {data.source_ref}</h1>
      <ul className="mt-6 space-y-3">
        {STEPS.map((step, i) => (
          <li key={step} className="flex items-center gap-3 text-sm">
            <span
              className={`h-2 w-2 rounded-full ${
                i < currentStepIndex
                  ? "bg-risk-low"
                  : i === currentStepIndex
                    ? "bg-accent"
                    : "bg-border-strong"
              }`}
            />
            <span className={i <= currentStepIndex ? "text-ink" : "text-ink-muted"}>{step}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
