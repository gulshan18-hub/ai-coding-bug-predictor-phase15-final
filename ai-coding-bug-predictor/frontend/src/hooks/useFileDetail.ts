import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export function useFileDetail(fileId: string | undefined) {
  return useQuery({
    queryKey: ["file", fileId],
    queryFn: () => api.getFileDetail(fileId as string),
    enabled: fileId !== undefined,
  });
}
