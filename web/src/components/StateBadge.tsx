import type { State } from '../types/api'
import { STATE_COLORS, STATE_LABELS } from '../constants/states'

export default function StateBadge({ state }: { state: string }) {
  const color = STATE_COLORS[state as State] ?? 'bg-gray-100 text-gray-700'
  const label = STATE_LABELS[state as State] ?? state
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${color}`}>
      {label}
    </span>
  )
}
