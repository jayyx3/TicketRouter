export type Tone = "alert" | "amber" | "good" | "plain";

export interface SimilarTicket {
  ticket_id: string;
  similarity_score: number | null;
  product: string | null;
  product_area: string | null;
  category: string | null;
  urgency: string | null;
  status: string | null;
}

export interface TriageResult {
  product_area: string;
  category: string;
  urgency: "P1" | "P2" | "P3" | "P4";
  reasoning: string;
  known_issue: boolean;
  knowledge_base_match: { source: string; section: string | null; excerpt: string | null } | null;
  similar_tickets: SimilarTicket[];
  recommended_team: string;
  draft_response: string;
  /** Set when a person's earlier decision on the same issue was reused. */
  precedent?: { ticket_id: number; reviewed_by: string; model_team: string; model_category: string };
}

export interface Ticket {
  ticket_id: string;
  subject: string;
  body: string;
}

export type Urgency = TriageResult["urgency"];

/** A triaged ticket saved in the queue. */
export interface QueueTicket {
  id: number;
  created_at: string;
  created_by: string;
  subject: string;
  body: string;
  product: string | null;
  plan_tier: string | null;
  ai: TriageResult;
  flags: string[];
  category: string;
  urgency: Urgency;
  team: string;
  reply: string;
  status: "to_review" | "approved" | "closed";
  corrected: boolean;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface Incident {
  subject: string;
  product: string | null;
  ticket_ids: number[];
  first_at: string;
  window_minutes: number;
}

export interface TriageOutcome {
  ticket: QueueTicket;
  examples_used: number;
  incidents: Incident[];
}

export interface Options {
  categories: string[];
  urgencies: Urgency[];
  teams: string[];
}

export interface Account {
  account_id: string;
  company: string;
  tam: string;
  plan_tier: string;
  arr_usd: number;
  seats_licensed: number;
  seats_active: number;
  products: string[];
  health_status: string;
  usage_trend: string;
  open_tickets: number;
  renewal_date: string;
  last_qbr_date: string;
  primary_contact: { name: string; title: string };
  escalation_notes: string[];
  nps_score: number | null;
  region: string;
  industry: string;
}

export interface Risk {
  ticket_id: string;
  risk_type: string;
  severity: string;
  evidence_quote: string;
  explanation: string;
  recommended_action: string;
}

export interface BriefResult {
  ticket_count: number;
  brief: {
    executive_summary: { text: string };
    open_risks: Risk[];
    recommended_talking_points: { topic: string; rationale: string; suggested_question: string }[];
  };
}
