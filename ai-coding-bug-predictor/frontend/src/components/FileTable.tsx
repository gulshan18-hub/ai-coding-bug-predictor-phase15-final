import { Link } from "react-router-dom";
import type { FileSummary } from "../types";
import { RiskBadge } from "./RiskBadge";

interface FileTableProps {
  files: FileSummary[];
  sortBy: string;
  descending: boolean;
  onSortChange: (field: string) => void;
}

const COLUMNS: { key: string; label: string; align?: "right" }[] = [
  { key: "path", label: "File" },
  { key: "bug_probability", label: "Risk", align: "right" },
  { key: "cyclomatic_complexity", label: "Complexity", align: "right" },
  { key: "loc", label: "LOC", align: "right" },
  { key: "churn", label: "Churn", align: "right" },
  { key: "commit_count", label: "Commits", align: "right" },
  { key: "unique_authors", label: "Authors", align: "right" },
];

export function FileTable({ files, sortBy, descending, onSortChange }: FileTableProps) {
  return (
    <table className="w-full border-collapse text-sm">
      <thead>
        <tr className="border-b border-border-strong text-left text-ink-muted">
          {COLUMNS.map((col) => (
            <th
              key={col.key}
              className={`cursor-pointer select-none py-2 pr-4 font-medium ${col.align === "right" ? "text-right" : ""}`}
              onClick={() => onSortChange(col.key)}
            >
              {col.label}
              {sortBy === col.key && (descending ? " \u2193" : " \u2191")}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {files.map((file) => (
          <tr key={file.id} className="border-b border-border hover:bg-bg">
            <td className="py-2 pr-4">
              <Link to={`/files/${file.id}`} className="font-mono text-accent hover:underline">
                {file.path}
              </Link>
            </td>
            <td className="py-2 pr-4 text-right">
              <RiskBadge risk={file.risk_label} probability={file.bug_probability} />
            </td>
            <td className="py-2 pr-4 text-right font-mono">{file.cyclomatic_complexity}</td>
            <td className="py-2 pr-4 text-right font-mono">{file.loc}</td>
            <td className="py-2 pr-4 text-right font-mono">{file.churn}</td>
            <td className="py-2 pr-4 text-right font-mono">{file.commit_count}</td>
            <td className="py-2 pr-4 text-right font-mono">{file.unique_authors}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
