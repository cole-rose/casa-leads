export type State =
  | 'NEW'
  | 'EXPLORING'
  | 'QUALIFYING'
  | 'AVAILABILITY_REQUESTED'
  | 'OWNER_TO_SCHEDULE'
  | 'SHOWING_COMPLETE'
  | 'APPLIED_DIRECTLY'
  | 'DISQUALIFIED'
  | 'UNIT_PENDING'
  | 'INCOME_PENDING'
  | 'SHOWING_REQUESTED'
  | 'SHOWING_SCHEDULED'
  | 'QUALIFIED'

export interface LeadRow {
  email: string
  name: string
  state: State
  unit_preference: string
  income_verified: string
  last_updated: string
  last_email_id: string
}

export interface ThreadMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface LeadDetail extends LeadRow {
  thread: ThreadMessage[]
}

export interface LogsResponse {
  lines: string[]
}
