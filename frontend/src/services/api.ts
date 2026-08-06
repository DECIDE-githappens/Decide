const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export interface DecisionRecord {
  decision_id: string;
  title: string;
  department: string;
  current_stage: string;
  risk_level: string;
  recommended_action: string;
  estimated_loss: number;
  cost_per_day: number;
  projected_loss_3_days: number;
  projected_loss_7_days: number;
  loss_saved: number;
  sla_total_hours: number;
  elapsed_hours: number;
  remaining_hours: number;
  human_override: boolean;
  override_reason: string | null;
  action_taken: string | null;
  resolved: boolean;
  fairness_flag: boolean;
}

export interface DraftActionResponse {
  content: string;
}

export interface ResolveDecisionPayload {
  action_taken: string;
  override_reason?: string | null;
}

export async function getDecision(decisionId: string): Promise<DecisionRecord> {
  const response = await fetch(`${API_BASE_URL}/v1/decisions/${encodeURIComponent(decisionId)}`);
  if (!response.ok) {
    if (response.status === 404) {
      throw new Error(`Decision '${decisionId}' not found.`);
    }
    throw new Error(`Failed to load decision details (Status: ${response.status})`);
  }
  return await response.json();
}

export async function generateDraftAction(decisionId: string): Promise<DraftActionResponse> {
  const response = await fetch(`${API_BASE_URL}/v1/decisions/${encodeURIComponent(decisionId)}/draft-action`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
  });
  if (!response.ok) {
    throw new Error(`Failed to generate action draft (Status: ${response.status})`);
  }
  return await response.json();
}

export async function resolveDecision(
  decisionId: string,
  payload: ResolveDecisionPayload
): Promise<DecisionRecord> {
  const response = await fetch(`${API_BASE_URL}/v1/decisions/${encodeURIComponent(decisionId)}/resolve`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    if (response.status === 422) {
      throw new Error(errorData?.detail || 'Override reason is required when overriding recommended action.');
    }
    throw new Error(errorData?.detail || `Failed to resolve decision (Status: ${response.status})`);
  }

  return await response.json();
}

export async function getDecisions(params?: {
  resolved?: boolean;
  human_override?: boolean;
  fairness_flag?: boolean;
}): Promise<DecisionRecord[]> {
  const searchParams = new URLSearchParams();
  if (params?.resolved !== undefined) {
    searchParams.append('resolved', String(params.resolved));
  }
  if (params?.human_override !== undefined) {
    searchParams.append('human_override', String(params.human_override));
  }
  if (params?.fairness_flag !== undefined) {
    searchParams.append('fairness_flag', String(params.fairness_flag));
  }
  const queryString = searchParams.toString();
  const url = `${API_BASE_URL}/v1/decisions${queryString ? `?${queryString}` : ''}`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch decisions (Status: ${response.status})`);
  }
  return await response.json();
}

