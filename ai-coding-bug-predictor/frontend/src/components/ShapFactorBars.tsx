import type { ContributingFactor } from "../types";

export function ShapFactorBars({ factors }: { factors: ContributingFactor[] }) {
  const maxAbs = Math.max(...factors.map((f) => Math.abs(f.shap_value)), 0.01);

  return (
    <div className="space-y-3">
      {factors.map((factor) => {
        const widthPct = (Math.abs(factor.shap_value) / maxAbs) * 100;
        const isPositive = factor.shap_value >= 0;
        return (
          <div key={factor.feature} className="grid grid-cols-[1fr_auto] items-center gap-3 text-sm">
            <div>
              <div className="mb-1 text-ink">{factor.label}</div>
              <div className="h-2 rounded-sm bg-border">
                <div
                  className={`h-2 rounded-sm ${isPositive ? "bg-risk-high" : "bg-risk-low"}`}
                  style={{ width: `${widthPct}%` }}
                />
              </div>
            </div>
            <span className={`font-mono text-xs ${isPositive ? "text-risk-high" : "text-risk-low"}`}>
              {isPositive ? "+" : ""}
              {factor.shap_value.toFixed(2)}
            </span>
          </div>
        );
      })}
    </div>
  );
}
