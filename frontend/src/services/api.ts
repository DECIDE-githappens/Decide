export interface DashboardSummary {
  total_open_decisions: number;
  total_estimated_loss_per_day: number;
  breached_count: number;
  critical_count: number;
  avg_decision_age_days: number;
}

export interface FinancialBreakdown {
  revenue_loss: number;
  SLA_penalty: number;
  operational_cost: number;
  customer_churn_cost: number;
}

export interface AIRecommendation {
  action: string;
  confidence: number;
  reason: string;
}

export interface DecisionRecord {
  decision_id: string;
  title: string;
  department: string;
  current_stage: string;
  elapsed_hours: number;
  remaining_hours: number;
  breached: boolean;
  risk_score: number;
  risk_level: string;
  estimated_loss: number;
  recommended_action?: string;
  financial_breakdown?: FinancialBreakdown;
  top_3_recommendations?: AIRecommendation[];
  delay_reason?: string;
}

const API_BASE_URL = 'http://localhost:8000/v1'; // Assuming backend runs on 8000

export const fetchDashboardSummary = async (): Promise<DashboardSummary> => {
  const response = await fetch(`${API_BASE_URL}/dashboard/summary`);
  if (!response.ok) {
    throw new Error('Failed to fetch dashboard summary');
  }
  return response.json();
};

export const fetchDecisions = async (): Promise<DecisionRecord[]> => {
  const response = await fetch(`${API_BASE_URL}/decisions`);
  if (!response.ok) {
    throw new Error('Failed to fetch decisions');
  }
  return response.json();
};
