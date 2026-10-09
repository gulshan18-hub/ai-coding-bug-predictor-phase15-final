import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export function useModelMetrics() {
  return useQuery({ queryKey: ["model-metrics"], queryFn: api.getModelMetrics });
}

export function useModelFeatures() {
  return useQuery({ queryKey: ["model-features"], queryFn: api.getModelFeatures });
}
