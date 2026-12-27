import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AppLayout } from '@/layouts/AppLayout'
import { OverviewPage } from '@/pages/OverviewPage'
import { DatasetsPage } from '@/pages/DatasetsPage'
import { QualityPage } from '@/pages/QualityPage'
import { ResearchPage } from '@/pages/ResearchPage'
import { AssistantPage } from '@/pages/AssistantPage'
import { PrivacyPage } from '@/pages/PrivacyPage'
import { ReportsPage } from '@/pages/ReportsPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<OverviewPage />} />
            <Route path="datasets" element={<DatasetsPage />} />
            <Route path="quality" element={<QualityPage />} />
            <Route path="research" element={<ResearchPage />} />
            <Route path="assistant" element={<AssistantPage />} />
            <Route path="privacy" element={<PrivacyPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
