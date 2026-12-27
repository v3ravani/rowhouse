import { Navigate, Route, Routes } from 'react-router-dom'
import { AskDataPage } from './pages/AskDataPage'
import { ChartBuilderPage } from './pages/ChartBuilderPage'
import { CleaningPage } from './pages/CleaningPage'
import { ExplorerPage } from './pages/ExplorerPage'
import { InsightsPage } from './pages/InsightsPage'
import { OverviewPage } from './pages/OverviewPage'
import { ProfilePage } from './pages/ProfilePage'
import { ProjectPage } from './pages/ProjectPage'
import { ProjectsPage } from './pages/ProjectsPage'

export function App() {
  return (
    <Routes>
      <Route path="/" element={<ProjectsPage />} />
      <Route path="/projects/:projectId" element={<ProjectPage />} />
      <Route path="/datasets/:datasetId/overview" element={<OverviewPage />} />
      <Route path="/datasets/:datasetId/explorer" element={<ExplorerPage />} />
      <Route path="/datasets/:datasetId/profile" element={<ProfilePage />} />
      <Route path="/datasets/:datasetId/charts" element={<ChartBuilderPage />} />
      <Route path="/datasets/:datasetId/ask" element={<AskDataPage />} />
      <Route path="/datasets/:datasetId/insights" element={<InsightsPage />} />
      <Route path="/datasets/:datasetId/cleaning" element={<CleaningPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
