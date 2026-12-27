import { useMutation } from '@tanstack/react-query'
import { api } from '@/services/api'
import type { AIAskRequest } from '@/types'

export function useAskAI() {
  return useMutation({
    mutationFn: (body: AIAskRequest) => api.askAI(body),
  })
}
