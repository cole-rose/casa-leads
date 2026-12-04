import { useNavigate } from 'react-router-dom'
import type { LeadRow } from '../types/api'
import StateBadge from './StateBadge'

export default function LeadTable({ leads }: { leads: LeadRow[] }) {
  const navigate = useNavigate()

  if (leads.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow text-center py-16 text-gray-400">
        No leads found.
      </div>
    )
  }

  return (
    <div className="bg-white rounded-lg shadow overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            {['Name', 'Email', 'State', 'Unit', 'Income', 'Last Updated'].map((h) => (
              <th
                key={h}
                className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider whitespace-nowrap"
              >
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="bg-white divide-y divide-gray-200">
          {leads.map((lead) => (
            <tr
              key={lead.email}
              className="hover:bg-gray-50 cursor-pointer"
              onClick={() => navigate(`/lead/${encodeURIComponent(lead.email)}`)}
            >
              <td className="px-4 py-3 text-sm font-medium text-gray-900 whitespace-nowrap">
                {lead.name || '—'}
              </td>
              <td className="px-4 py-3 text-sm text-gray-500">{lead.email}</td>
              <td className="px-4 py-3">
                <StateBadge state={lead.state} />
              </td>
              <td className="px-4 py-3 text-sm text-gray-500 whitespace-nowrap">
                {lead.unit_preference || '—'}
              </td>
              <td className="px-4 py-3 text-sm text-gray-500 whitespace-nowrap">
                {lead.income_verified || '—'}
              </td>
              <td className="px-4 py-3 text-sm text-gray-500 whitespace-nowrap">
                {lead.last_updated
                  ? new Date(lead.last_updated).toLocaleString()
                  : '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
