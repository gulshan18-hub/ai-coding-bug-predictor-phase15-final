import { useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";
import type { AnalysisCreated } from "../types";

export function Home() {
  const navigate = useNavigate();
  const [githubUrl, setGithubUrl] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startAnalysis(action: () => Promise<AnalysisCreated>) {
    setIsSubmitting(true);
    setError(null);
    try {
      const result = await action();
      navigate(`/analysis/${result.analysis_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong starting the analysis.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-semibold text-ink">AI Coding Bug Predictor</h1>
      <p className="mt-2 max-w-md text-sm text-ink-muted">
        Predicts which files in a repository are most likely to need a bug fix, and explains why.
        It predicts risk — it doesn&apos;t prove a bug exists.
      </p>

      <div className="mt-8 rounded border border-border bg-surface p-5">
        <h2 className="text-sm font-medium text-ink">Try it without your own repo</h2>
        <p className="mt-1 text-sm text-ink-muted">
          A small bundled repository with real commit history and real bug fixes.
        </p>
        <button
          onClick={() => startAnalysis(api.analyzeDemo)}
          disabled={isSubmitting}
          className="mt-3 rounded bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          Analyze demo repository
        </button>
      </div>

      <div className="mt-4 rounded border border-border bg-surface p-5">
        <h2 className="text-sm font-medium text-ink">Analyze a GitHub repository</h2>
        <p className="mt-1 text-sm text-ink-muted">Public repositories on github.com only.</p>
        <div className="mt-3 flex gap-2">
          <input
            type="text"
            value={githubUrl}
            onChange={(e: ChangeEvent<HTMLInputElement>) => setGithubUrl(e.target.value)}
            placeholder="https://github.com/owner/repo"
            className="flex-1 rounded border border-border-strong px-3 py-2 text-sm"
          />
          <button
            onClick={() => startAnalysis(() => api.analyzeGithub(githubUrl))}
            disabled={isSubmitting || !githubUrl}
            className="rounded bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            Analyze
          </button>
        </div>
      </div>

      <div className="mt-4 rounded border border-border bg-surface p-5">
        <h2 className="text-sm font-medium text-ink">Upload a ZIP</h2>
        <p className="mt-1 text-sm text-ink-muted">A .zip of a repository, with or without .git history.</p>
        <input
          type="file"
          accept=".zip"
          onChange={(e: ChangeEvent<HTMLInputElement>) => {
            const file = e.target.files?.[0];
            if (file) void startAnalysis(() => api.uploadRepository(file));
          }}
          disabled={isSubmitting}
          className="mt-3 text-sm"
        />
      </div>

      {error && (
        <p className="mt-4 rounded border border-risk-high bg-risk-high-bg px-3 py-2 text-sm text-risk-high">
          {error}
        </p>
      )}
    </div>
  );
}
