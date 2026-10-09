import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export function useAnalysisHeatmap(analysisId: string | null) {
  return useQuery({
    queryKey: ["analysis-heatmap", analysisId],
    queryFn: () => api.getAnalysisHeatmap(analysisId as string),
    enabled: analysisId !== null,
  });
}
