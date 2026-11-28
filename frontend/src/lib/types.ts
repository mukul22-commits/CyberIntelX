// Response types mirrored from backend/app/api/v1/*.py Pydantic models.
// Keep these in sync when the backend contract changes.

export type Role =
  | 'officer'
  | 'investigator'
  | 'analyst'
  | 'supervisor'
  | 'admin'
  | 'system_auditor'

export interface CaseSummary {
  id: string
  case_number: string
  title: string
  category: string
  priority: string
  status: string
  assigned_officer_id: string | null
  source_complaint_id: string | null
  created_at: string
  updated_at: string
}

export interface CaseDetail extends CaseSummary {
  description: string
  status_changed_at: string
}

export interface CaseNote {
  id: string
  content: string
  is_internal: boolean
  author_id: string
  created_at: string
}

export interface CaseTimelineEvent {
  kind: string
  created_at: string
  actor: string
  old_status?: string | null
  new_status?: string | null
  note?: string | null
  is_internal?: boolean | null
}

export interface Complaint {
  id: string
  reference_number: string
  category: string
  subcategory?: string | null
  description: string
  contact_name?: string | null
  contact_phone?: string | null
  contact_email?: string | null
  status: string
  officer_assigned?: string | null
  internal_notes?: string | null
  evidence_files: Record<string, unknown>[]
  created_at: string
  updated_at: string
}

export interface ComplaintSummary {
  total: number
  by_status: Record<string, number>
  pending: number
  resolved: number
}

export interface ComplaintTimelineEvent {
  kind: string
  created_at: string
  actor: string
  detail?: string | null
}

export interface PublicComplaint {
  id: string
  reference_number: string
  category: string
  status: string
  status_label: string
  created_at: string
}

export interface PublicComplaintDetail {
  id: string
  reference_number: string
  category: string
  subcategory?: string | null
  description: string
  incident_datetime: string
  incident_location?: Record<string, unknown> | null
  status: string
  status_label: string
  evidence_files: Record<string, unknown>[]
  created_at: string
  updated_at: string
}

export interface PublicComplaintUpdate {
  id: string
  message: string
  created_at: string
  created_by?: string | null
}

export interface IntelEvent {
  id: string
  source: string
  title: string
  link?: string | null
  severity: string
  confidence: number
  threat_score?: number | null
  sentiment?: string | null
  related_iocs: string[]
  created_at: string
}

export interface CollectorStatus {
  name: string
  label: string
  last_status?: string | null
  last_run_at?: string | null
  items_added: number
}

export interface Ioc {
  id: string
  type: string
  value: string
  confidence: number
  severity: string
  source?: string | null
  tags: string[]
  first_seen: string
  last_seen: string
  created_at: string
}

export interface IocReputation {
  id: string
  ioc_id: string
  provider: string
  score: number
  verdict: string
  raw_data?: Record<string, unknown> | null
  last_checked: string
}

export interface AlertRule {
  id: string
  name: string
  description?: string | null
  severity: string
  trigger: string
  threshold: number
  window_minutes: number
  channels: string[]
  enabled: boolean
  created_at: string
}

export interface Alert {
  id: string
  rule_id: string
  rule_name?: string | null
  severity: string
  title: string
  message?: string | null
  source_type?: string | null
  source_id?: string | null
  related_value?: string | null
  status: string
  channels: string[]
  hit_count: number
  created_at: string
  assigned_to?: string | null
}

export interface AdminUser {
  id: string
  email: string
  full_name: string
  role: string
  is_active: boolean
  designation?: string | null
  phone?: string | null
  created_at: string
}

export interface AuditLogEntry {
  id: string
  actor_id?: string | null
  actor_role?: string | null
  action: string
  resource_type: string
  resource_id?: string | null
  before?: Record<string, unknown> | null
  after?: Record<string, unknown> | null
  result?: string | null
  severity?: string | null
  retention_expires_at?: string | null
  ip_address?: string | null
  request_id?: string | null
  block_index: number
  prev_block_hash?: string | null
  block_hash: string
  created_at: string
}

export interface AuditVerify {
  total_entries: number
  integrity_ok: boolean
  broken_at?: number | null
}

export interface Report {
  id: string
  report_type: string
  format: string
  status: string
  params?: Record<string, unknown> | null
  row_count?: number | null
  error?: string | null
  created_by: string
  created_at: string
}

export interface ThreatFeedItem {
  id: string
  source: string
  title: string
  link: string
  created_at: string
}

export interface ThreatFeedSummary {
  total: number
  by_source: Record<string, number>
}
