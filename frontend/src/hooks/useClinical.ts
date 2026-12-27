import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/services/api'
import type { ClinicalCriteria } from '@/types'

export function useResearchQuestion() {
  return useQuery({
    queryKey: ['clinical', 'question'],
    queryFn: api.getResearchQuestion,
  })
}

export function useClinicalResults() {
  return useQuery({
    queryKey: ['clinical', 'results'],
    queryFn: api.listClinicalResults,
  })
}

export function useRunClinicalQuery() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (criteria?: ClinicalCriteria) => api.runClinicalQuery(criteria),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['clinical'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}
