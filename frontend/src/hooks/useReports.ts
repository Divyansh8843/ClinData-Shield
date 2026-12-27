import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/services/api'

export function useReports() {
  return useQuery({
    queryKey: ['reports'],
    queryFn: api.listReports,
  })
}

export function useCreateReport() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (resultId?: string) => api.createReport(resultId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['reports'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}
