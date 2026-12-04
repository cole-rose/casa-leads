import type { State } from '../types/api'

export const STATE_LABELS: Record<State, string> = {
  // Current states
  UNIT_PENDING: 'Intro Sent',
  INCOME_PENDING: 'Qualifying',
  SHOWING_REQUESTED: 'Availability Requested',
  SHOWING_SCHEDULED: 'Showing Scheduled',
  QUALIFIED: 'Qualified',
  DISQUALIFIED: 'Disqualified',
  // Legacy states (kept for backward compatibility)
  NEW: 'New — Not Replied',
  EXPLORING: 'Exploring',
  QUALIFYING: 'Qualifying',
  AVAILABILITY_REQUESTED: 'Availability Requested',
  OWNER_TO_SCHEDULE: 'Owner to Schedule',
  SHOWING_COMPLETE: 'Showing Complete',
  APPLIED_DIRECTLY: 'Applied Directly',
}

export const STATE_COLORS: Record<State, string> = {
  // Current states
  UNIT_PENDING: 'bg-gray-100 text-gray-700',
  INCOME_PENDING: 'bg-indigo-100 text-indigo-700',
  SHOWING_REQUESTED: 'bg-amber-100 text-amber-700',
  SHOWING_SCHEDULED: 'bg-teal-100 text-teal-700',
  QUALIFIED: 'bg-green-100 text-green-700',
  DISQUALIFIED: 'bg-red-100 text-red-700',
  // Legacy states
  NEW: 'bg-gray-100 text-gray-700',
  EXPLORING: 'bg-blue-100 text-blue-700',
  QUALIFYING: 'bg-indigo-100 text-indigo-700',
  AVAILABILITY_REQUESTED: 'bg-amber-100 text-amber-700',
  OWNER_TO_SCHEDULE: 'bg-orange-100 text-orange-800',
  SHOWING_COMPLETE: 'bg-purple-100 text-purple-700',
  APPLIED_DIRECTLY: 'bg-green-100 text-green-700',
}

export const ALL_STATES: State[] = [
  'UNIT_PENDING',
  'INCOME_PENDING',
  'SHOWING_REQUESTED',
  'SHOWING_SCHEDULED',
  'QUALIFIED',
  'DISQUALIFIED',
  'APPLIED_DIRECTLY',
  // Legacy
  'NEW',
  'EXPLORING',
  'QUALIFYING',
  'AVAILABILITY_REQUESTED',
  'OWNER_TO_SCHEDULE',
  'SHOWING_COMPLETE',
]
