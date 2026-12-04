import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import LeadTable from '../components/LeadTable'

export default function LeadListPage() {
  const { data: leads, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['leads'],
    queryFn: api.getLeads,
    refetchInterval: 60_000,
  })

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Leads</h1>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="text-sm text-blue-600 hover:underline disabled:opacity-50"
        >
          {isFetching ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {isLoading && <p className="text-gray-500">Loading…</p>}
      {isError && <p className="text-red-500">Failed to load leads. Is the server running?</p>}
      {leads && <LeadTable leads={leads} />}
    </div>
  )
}
