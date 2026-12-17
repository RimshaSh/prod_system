export type Role = "ADMIN" | "RESPONDER" | "VIEWER";
export type Severity = "SEV1" | "SEV2" | "SEV3" | "SEV4";
export type IncidentStatus = "INVESTIGATING" | "IDENTIFIED" | "MONITORING" | "RESOLVED";
export type Health = "OPERATIONAL" | "DEGRADED" | "PARTIAL_OUTAGE" | "MAJOR_OUTAGE";
export type IncidentRole = "IC" | "COMMS_LEAD" | "RESPONDER";
export type Visibility = "INTERNAL" | "PUBLIC";
export type ActionType = "MITIGATION" | "FOLLOW_UP";
export type ActionStatus = "OPEN" | "IN_PROGRESS" | "DONE" | "CANCELLED";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}
export interface UserBrief {
  id: number;
  name: string;
  is_active: boolean;
}
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
export interface ServiceRef {
  id: number;
  name: string;
  tier: number;
}
export interface Service extends ServiceRef {
  description: string;
  team_id: number | null;
  is_archived: boolean;
  health: Health;
  created_at: string;
}
export interface Incident {
  id: number;
  key: string;
  title: string;
  description: string;
  severity: Severity;
  status: IncidentStatus;
  services: ServiceRef[];
  declared_by: UserBrief;
  commander: UserBrief | null;
  declared_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  last_update_at: string;
  version: number;
  ic_unavailable: boolean;
  stale_update: boolean;
  tta_seconds: number | null;
  ttr_seconds: number | null;
}
export interface Participant {
  user: UserBrief;
  role: IncidentRole;
  joined_at: string;
  left_at: string | null;
}
export interface StatusUpdate {
  id: number;
  incident_id: number;
  author: UserBrief;
  message: string;
  status_at_post: IncidentStatus;
  visibility: Visibility;
  created_at: string;
}
export interface ActionItem {
  id: number;
  incident_id: number;
  title: string;
  description: string;
  type: ActionType;
  status: ActionStatus;
  assignee: UserBrief | null;
  due_date: string | null;
  created_by_id: number;
  created_at: string;
  completed_at: string | null;
}
export interface TimelineEntry {
  id: number;
  incident_id: number;
  seq: number;
  type: string;
  actor: UserBrief | null;
  payload: Record<string, unknown>;
  is_public: boolean;
  is_deleted: boolean;
  created_at: string;
}
