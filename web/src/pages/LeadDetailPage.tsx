import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import StateBadge from '../components/StateBadge'
import ThreadView from '../components/ThreadView'
import StateOverride from '../components/StateOverride'

export default function LeadDetailPage() {
  const { email } = useParams<{ email: string }>()
  const decoded = decodeURIComponent(email!)

  const { data: lead, isLoading, isError } = useQuery({
    queryKey: ['lead', decoded],
    queryFn: () => api.getLead(decoded),
  })

  const [logsOpen, setLogsOpen] = useState(false)
  const { data: logsData, isLoading: logsLoading, isError: logsError } = useQuery({
    queryKey: ['lead-logs', decoded],
    queryFn: () => api.getLeadLogs(decoded),
    enabled: logsOpen,
  })

  return (
    <div>
      <Link to="/" className="text-blue-600 hover:underline text-sm inline-block mb-4">
        ← Back to leads
      </Link>

      {isLoading && <p className="text-gray-500">Loading…</p>}
      {isError && <p className="text-red-500">Lead not found.</p>}

      {lead && (
        <div className="space-y-6">
          {/* Header card */}
          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-start justify-between flex-wrap gap-4 mb-4">
              <div>
                <h1 className="text-2xl font-bold text-gray-900">{lead.name || decoded}</h1>
                <p className="text-gray-500 text-sm">{lead.email}</p>
              </div>
              <StateBadge state={lead.state} />
            </div>

            <div className="grid grid-cols-2 md:grid-cols-3 gap-4 text-sm mb-6">
              <div>
                <span className="text-gray-400 block text-xs uppercase tracking-wide mb-0.5">Unit</span>
                <span className="text-gray-800">{lead.unit_preference || '—'}</span>
              </div>
              <div>
                <span className="text-gray-400 block text-xs uppercase tracking-wide mb-0.5">Income verified</span>
                <span className="text-gray-800">{lead.income_verified || '—'}</span>
              </div>
              <div>
                <span className="text-gray-400 block text-xs uppercase tracking-wide mb-0.5">Last updated</span>
                <span className="text-gray-800">
                  {lead.last_updated ? new Date(lead.last_updated).toLocaleString() : '—'}
                </span>
              </div>
            </div>

            <div>
              <p className="text-xs uppercase tracking-wide text-gray-400 mb-2">Override state</p>
              <StateOverride email={lead.email} currentState={lead.state} />
            </div>
          </div>

          {/* Thread */}
          <div className="bg-gray-50 rounded-lg shadow p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Conversation</h2>
            <ThreadView messages={lead.thread} />
          </div>

          {/* Per-lead bot logs */}
          <div className="bg-white rounded-lg shadow overflow-hidden">
            <button
              onClick={() => setLogsOpen((o) => !o)}
              className="w-full flex items-center justify-between px-6 py-4 text-left hover:bg-gray-50 transition-colors"
            >
              <span className="text-sm font-medium text-gray-700">Bot Activity Log</span>
              <span className="text-gray-400 text-sm">{logsOpen ? '▲' : '▼'}</span>
            </button>
            {logsOpen && (
              <div className="px-6 pb-6">
                {logsLoading && (
                  <p className="text-gray-400 text-sm">Loading…</p>
                )}
                {logsError && (
                  <p className="text-red-400 text-sm">Failed to load logs.</p>
                )}
                {logsData && logsData.lines.length === 0 && (
                  <p className="text-gray-400 text-sm italic">No log entries found for this lead.</p>
                )}
                {logsData && logsData.lines.length > 0 && (
                  <pre className="bg-gray-950 text-green-300 text-xs rounded p-4 overflow-auto max-h-64 font-mono leading-5 whitespace-pre-wrap break-all">
                    {logsData.lines.join('\n')}
                  </pre>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
