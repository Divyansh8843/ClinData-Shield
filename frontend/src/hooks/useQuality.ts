import { useQuery } from '@tanstack/react-query'
import { api } from '@/services/api'

export function useQualityReports() {
  return useQuery({
    queryKey: ['quality'],
    queryFn: api.listQuality,
  })
}

export function useQualityReport(id: string | null) {
  return useQuery({
    queryKey: ['quality', id],
    queryFn: () => api.getQuality(id!),
    enabled: !!id,
  })
}
