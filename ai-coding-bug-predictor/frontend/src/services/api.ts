import type {
  AnalysisCreated,
  AnalysisFiles,
  AnalysisStatusResponse,
  FileDetail,
  HeatmapNode,
  ModelFeaturesResponse,
  TrainingReport,
} from "../types";

// Defaults to a same-origin relative path, which is what both Vite's dev
// proxy and nginx's reverse proxy (Docker Compose) provide. Platforms
// where the frontend and backend don't share an origin or a proxy —
// Render's per-service URLs, for instance — need this baked in at build
// time instead; see docker/frontend.Dockerfile's VITE_API_BASE_URL arg.
const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

export class ApiRequestError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiRequestError";
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  const body = await response.json().catch(() => null);
  return body?.error?.message ?? `Request failed with status ${response.status}`;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new ApiRequestError(response.status, await parseErrorMessage(response));
  }
  return response.json() as Promise<T>;
}

export const api = {
  analyzeDemo: (): Promise<AnalysisCreated> =>
    request("/repository/demo", { method: "POST" }),

  analyzeGithub: (githubUrl: string): Promise<AnalysisCreated> =>
    request("/repository/analyze", {
      method: "POST",
      body: JSON.stringify({ github_url: githubUrl }),
    }),

  uploadRepository: async (file: File): Promise<AnalysisCreated> => {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${API_BASE}/repository/upload`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      throw new ApiRequestError(response.status, await parseErrorMessage(response));
    }
    return response.json() as Promise<AnalysisCreated>;
  },

  getAnalysisStatus: (analysisId: string): Promise<AnalysisStatusResponse> =>
    request(`/analysis/${analysisId}`),

  getAnalysisFiles: (
    analysisId: string,
    sortBy = "bug_probability",
    descending = true
  ): Promise<AnalysisFiles> =>
    request(`/analysis/${analysisId}/files?sort_by=${sortBy}&descending=${descending}`),

  getAnalysisHeatmap: (analysisId: string): Promise<HeatmapNode> =>
    request(`/analysis/${analysisId}/heatmap`),

  getFileDetail: (fileId: string): Promise<FileDetail> => request(`/file/${fileId}`),

  getModelMetrics: (): Promise<TrainingReport> => request("/model/metrics"),

  getModelFeatures: (): Promise<ModelFeaturesResponse> => request("/model/features"),
};
