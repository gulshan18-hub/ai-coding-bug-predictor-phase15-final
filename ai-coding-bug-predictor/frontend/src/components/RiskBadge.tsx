import type { RiskLabel } from "../types";

const STYLES: Record<RiskLabel, string> = {
  LOW: "bg-risk-low-bg text-risk-low",
  MEDIUM: "bg-risk-medium-bg text-risk-medium",
  HIGH: "bg-risk-high-bg text-risk-high",
};

interface RiskBadgeProps {
  risk: RiskLabel;
  probability?: number;
}

export function RiskBadge({ risk, probability }: RiskBadgeProps) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-sm font-medium ${STYLES[risk]}`}>
      {risk}
      {probability !== undefined && (
        <span className="font-mono text-xs opacity-80">{Math.round(probability * 100)}%</span>
      )}
    </span>
  );
}
