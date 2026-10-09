import { useQuery, type Query } from "@tanstack/react-query";
import { api } from "../services/api";
import type { AnalysisStatusResponse } from "../types";

/** Polls while the analysis is still running, stops once it reaches a
 * terminal state — the pattern promised in the Phase 1 proposal. */
export function useAnalysisStatus(analysisId: string | null) {
  return useQuery({
    queryKey: ["analysis", analysisId],
    queryFn: () => api.getAnalysisStatus(analysisId as string),
    enabled: analysisId !== null,
    refetchInterval: (query: Query<AnalysisStatusResponse>) => {
      const status = query.state.data?.status;
      return status === "DONE" || status === "FAILED" ? false : 1500;
    },
  });
}
