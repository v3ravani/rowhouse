import { useQuery } from '@tanstack/react-query'
import { Route, Routes } from 'react-router-dom'
import { apiRequest } from './api/client'
import { AppShell } from './components/layout/AppShell'
import { EmptyState, LoadingState } from './components/ui/Surface'
import { FolderKanban } from 'lucide-react'

interface HealthResponse {
  status: string
  app: string
  database: string
  ai_configured: boolean
}

function HomePlaceholder() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiRequest<HealthResponse>('/health'),
  })

  return (
    <AppShell aiConfigured={health.data?.ai_configured}>
      {health.isLoading ? (
        <LoadingState label="Connecting to Rowhouse workspace..." />
      ) : (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title="Welcome to Rowhouse"
          description="Your data, in perspective. Create a project or load the sample dataset to start analyzing."
        />
      )}
    </AppShell>
  )
}

export function App() {
  return (
    <Routes>
      <Route path="*" element={<HomePlaceholder />} />
    </Routes>
  )
}

export default App
