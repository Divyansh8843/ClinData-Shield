import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/services/api'

export function useDatasets() {
  return useQuery({
    queryKey: ['datasets'],
    queryFn: api.listDatasets,
  })
}

export function useDatasetProfile(id: string | null) {
  return useQuery({
    queryKey: ['datasets', id, 'profile'],
    queryFn: () => api.getDatasetProfile(id!),
    enabled: !!id,
  })
}

export function useUploadDatasets() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (files: File[]) => api.uploadDatasets(files),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['datasets'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}

export function useLoadDemo() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.loadDemoDatasets,
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['datasets'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}

export function useLoadCoherent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.loadCoherentDatasets,
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['datasets'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}

export function useClearDatasets() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (mode: 'all' | 'demo' | 'official' = 'all') => api.clearDatasets(mode),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['datasets'] })
      void qc.invalidateQueries({ queryKey: ['pipeline'] })
      void qc.invalidateQueries({ queryKey: ['quality'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
      void qc.invalidateQueries({ queryKey: ['clinical'] })
      void qc.invalidateQueries({ queryKey: ['reports'] })
    },
  })
}

export function useRunPipeline() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (datasetIds?: string[]) => api.runPipeline(datasetIds),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['datasets'] })
      void qc.invalidateQueries({ queryKey: ['pipeline'] })
      void qc.invalidateQueries({ queryKey: ['quality'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}

export function usePipelineRuns() {
  return useQuery({
    queryKey: ['pipeline'],
    queryFn: api.listPipelineRuns,
  })
}
