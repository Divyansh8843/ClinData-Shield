import { useQuery } from '@tanstack/react-query'
import { api } from '@/services/api'

export function useAuditEvents(limit = 100) {
  return useQuery({
    queryKey: ['audit', limit],
    queryFn: () => api.listAudit(limit),
  })
}

export function usePrivacyStatus() {
  return useQuery({
    queryKey: ['audit', 'privacy'],
    queryFn: api.getPrivacyStatus,
  })
}
