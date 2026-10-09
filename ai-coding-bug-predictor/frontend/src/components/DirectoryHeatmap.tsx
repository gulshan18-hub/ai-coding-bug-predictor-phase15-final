import { Link } from "react-router-dom";
import type { HeatmapNode, RiskLabel } from "../types";
import { RiskBadge } from "./RiskBadge";

const RISK_ORDER: Record<RiskLabel, number> = { HIGH: 0, MEDIUM: 1, LOW: 2 };

/** A directory's own "risk" is the worst risk among anything inside it —
 * rolled up so the tree surfaces trouble spots without the API inventing
 * a directory-level score of its own (see the schema docstring). */
function rollUpRisk(node: HeatmapNode): RiskLabel | null {
  if (node.is_file) return node.risk_label;
  const childRisks = node.children
    .map(rollUpRisk)
    .filter((r): r is RiskLabel => r !== null);
  if (childRisks.length === 0) return null;
  return [...childRisks].sort((a, b) => RISK_ORDER[a] - RISK_ORDER[b])[0];
}

function HeatmapRow({ node, depth }: { node: HeatmapNode; depth: number }) {
  const risk = rollUpRisk(node);
  return (
    <div>
      <div
        className="flex items-center justify-between border-b border-border py-1.5 text-sm"
        style={{ paddingLeft: `${depth * 1.25}rem` }}
      >
        {node.is_file ? (
          <Link to={`/files/${node.file_id}`} className="font-mono text-accent hover:underline">
            {node.name}
          </Link>
        ) : (
          <span className="font-medium text-ink">{node.name}/</span>
        )}
        {risk && <RiskBadge risk={risk} />}
      </div>
      {node.children.map((child) => (
        <HeatmapRow key={child.path} node={child} depth={depth + 1} />
      ))}
    </div>
  );
}

export function DirectoryHeatmap({ root }: { root: HeatmapNode }) {
  return (
    <div>
      {root.children.map((child) => (
        <HeatmapRow key={child.path} node={child} depth={0} />
      ))}
    </div>
  );
}
