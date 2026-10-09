import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export function useAnalysisFiles(analysisId: string | null, sortBy: string, descending: boolean) {
  return useQuery({
    queryKey: ["analysis-files", analysisId, sortBy, descending],
    queryFn: () => api.getAnalysisFiles(analysisId as string, sortBy, descending),
    enabled: analysisId !== null,
  });
}
