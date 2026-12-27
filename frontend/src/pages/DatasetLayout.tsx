import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { rowhouseApi } from '../api/rowhouse'
import { AppShell } from '../components/layout/AppShell'
import { ErrorState, LoadingState } from '../components/ui/Surface'
import type { Dataset } from '../types/api'

interface DatasetLayoutProps {
  children: (ctx: { dataset: Dataset; aiConfigured: boolean }) => ReactNode
  topBarActions?: (ctx: { dataset: Dataset }) => ReactNode
}

export function DatasetLayout({ children, topBarActions }: DatasetLayoutProps) {
  const { datasetId = '' } = useParams<{ datasetId: string }>()

  const datasetQuery = useQuery({
    queryKey: ['dataset', datasetId],
    queryFn: () => rowhouseApi.getDataset(datasetId),
    enabled: Boolean(datasetId),
  })

  const projectQuery = useQuery({
    queryKey: ['project', datasetQuery.data?.project_id],
    queryFn: () => rowhouseApi.getProject(datasetQuery.data!.project_id),
    enabled: Boolean(datasetQuery.data?.project_id),
  })

  const aiStatusQuery = useQuery({
    queryKey: ['ai-status'],
    queryFn: () => rowhouseApi.aiStatus(),
    staleTime: 60_000,
  })

  const dataset = datasetQuery.data

  return (
    <AppShell
      projectName={projectQuery.data?.name}
      datasetName={dataset?.name}
      datasetVersion={dataset?.active_version_number}
      aiConfigured={aiStatusQuery.data?.configured}
      topBarActions={dataset && topBarActions ? topBarActions({ dataset }) : undefined}
    >
      {datasetQuery.isLoading ? (
        <LoadingState label="Loading dataset workspace..." />
      ) : datasetQuery.isError || !dataset ? (
        <div className="space-y-4">
          <ErrorState
            title="Dataset unavailable"
            message={
              datasetQuery.error instanceof Error
                ? datasetQuery.error.message
                : 'This dataset could not be found.'
            }
          />
          <Link to="/" className="inline-block text-[13px] font-medium text-accent hover:underline">
            Return to Projects
          </Link>
        </div>
      ) : (
        children({ dataset, aiConfigured: Boolean(aiStatusQuery.data?.configured) })
      )}
    </AppShell>
  )
}
