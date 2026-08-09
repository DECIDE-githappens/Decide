import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronDown, ChevronUp, AlertTriangle } from 'lucide-react';
import { fetchDecisions, DecisionRecord } from '../services/api';
import StatusBadge from '../components/StatusBadge';

export default function Queue() {
  const [decisions, setDecisions] = useState<DecisionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedRowId, setExpandedRowId] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadDecisions = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchDecisions();
      setDecisions(data);
    } catch (err: any) {
      setError(err.message || 'Unable to load pending decisions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDecisions();
  }, []);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: 0
    }).format(value);
  };

  const toggleRow = (id: string) => {
    setExpandedRowId(expandedRowId === id ? null : id);
  };

  if (error) {
    return (
      <div className="p-8 max-w-5xl mx-auto">
        <div className="bg-status-criticalBg text-status-criticalText p-6 rounded-xl border border-red-200 shadow-sm flex flex-col items-center text-center">
          <AlertTriangle className="w-12 h-12 mb-4" />
          <h2 className="text-lg font-semibold mb-2">Unable to load pending decisions.</h2>
          <p className="mb-6 opacity-80">{error}</p>
          <button 
            onClick={loadDecisions}
            className="px-6 py-2 bg-white text-status-criticalText rounded-lg font-medium shadow hover:bg-gray-50 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">All Pending Decisions</h1>
        <p className="text-gray-500 mt-2 text-lg">Ranked by business risk and financial impact.</p>
      </div>

      {loading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] h-24 animate-pulse"></div>
          ))}
        </div>
      ) : decisions.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] p-12 flex flex-col items-center justify-center text-gray-500">
          <div className="text-4xl mb-4">📭</div>
          <p className="text-lg font-medium">No pending decisions.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {decisions.map((decision) => {
            const isExpanded = expandedRowId === decision.decision_id;
            const isBreached = decision.remaining_hours <= 0;

            return (
              <div 
                key={decision.decision_id} 
                className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] overflow-hidden transition-all"
              >
                {/* Card Header (Always visible) */}
                <div 
                  className="p-6 cursor-pointer flex items-center justify-between hover:bg-gray-50 transition-colors"
                  onClick={() => toggleRow(decision.decision_id)}
                >
                  <div className="flex-1 grid grid-cols-12 gap-4 items-center">
                    <div className="col-span-2">
                      <span className="text-sm font-semibold text-gray-500 bg-gray-100 px-2 py-1 rounded">
                        {decision.decision_id}
                      </span>
                    </div>
                    
                    <div className="col-span-4 font-semibold text-gray-900 text-lg truncate">
                      {decision.title}
                    </div>
                    
                    <div className="col-span-2 text-gray-500 text-sm">
                      {decision.department}
                    </div>

                    <div className="col-span-2 flex justify-center">
                      <StatusBadge level={decision.risk_level} />
                    </div>

                    <div className="col-span-2 text-right">
                      {isBreached ? (
                        <span className="text-status-criticalText font-semibold text-sm">SLA Breached</span>
                      ) : (
                        <span className="text-gray-500 text-sm">{decision.remaining_hours}h remaining</span>
                      )}
                    </div>
                  </div>
                  
                  <div className="ml-4 text-gray-400">
                    {isExpanded ? <ChevronUp className="w-6 h-6" /> : <ChevronDown className="w-6 h-6" />}
                  </div>
                </div>

                {/* Expanded View */}
                {isExpanded && (
                  <div className="border-t border-gray-200 p-6 bg-gray-50/50">
                    
                    {/* Full Width: AI Pipeline Status */}
                    <div className="mb-8">
                      <h3 className="text-sm font-semibold text-gray-900 uppercase tracking-wider mb-3">AI Pipeline Status</h3>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        {/* Scout */}
                        <div className={`p-4 rounded-lg border ${decision.title && decision.title !== 'Pending Decision Extraction' ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>
                          <p className="font-semibold text-sm mb-1">Scout</p>
                          <p className="text-xs">{decision.title && decision.title !== 'Pending Decision Extraction' ? '✓ Complete' : '⏳ Pending'}</p>
                        </div>
                        {/* Economist */}
                        <div className={`p-4 rounded-lg border ${decision.risk_score !== null && decision.primary_root_cause !== null ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>
                          <p className="font-semibold text-sm mb-1">Economist</p>
                          <p className="text-xs">{decision.risk_score !== null && decision.primary_root_cause !== null ? '✓ Complete' : '⏳ Pending'}</p>
                        </div>
                        {/* Advocate */}
                        <div className={`p-4 rounded-lg border ${decision.recommended_action ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>
                          <p className="font-semibold text-sm mb-1">Advocate</p>
                          <p className="text-xs">{decision.recommended_action ? '✓ Complete' : '⏳ Pending'}</p>
                        </div>
                        {/* Auditor */}
                        <div className={`p-4 rounded-lg border ${decision.fairness_flag !== null && decision.audit_notes ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>
                          <p className="font-semibold text-sm mb-1">Auditor</p>
                          <p className="text-xs">{decision.fairness_flag !== null && decision.audit_notes ? '✓ Complete' : '⏳ Pending'}</p>
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8 mb-8">
                      {/* Left: Delay Reason & Recommendations */}
                      <div>
                        <div className="mb-6">
                          <h3 className="text-sm font-semibold text-gray-900 uppercase tracking-wider mb-2">Delay Reason</h3>
                          <p className="text-gray-600 bg-white p-4 rounded-lg border border-gray-200">
                            {decision.delay_reason || "No delay reason provided."}
                          </p>
                        </div>

                        <div>
                          <h3 className="text-sm font-semibold text-gray-900 uppercase tracking-wider mb-3">Top AI Recommendations</h3>
                          {decision.top_3_recommendations && decision.top_3_recommendations.length > 0 ? (
                            <ul className="space-y-3">
                              {decision.top_3_recommendations.map((rec, idx) => (
                                <li key={idx} className="bg-white p-4 rounded-lg border border-gray-200 border-l-4 border-l-brand-primary">
                                  <div className="flex justify-between items-start mb-1">
                                    <span className="font-semibold text-gray-900">{rec.action}</span>
                                    <span className="text-sm font-medium text-brand-primary bg-brand-light px-2 py-0.5 rounded">
                                      Confidence {Math.round(rec.confidence * 100)}%
                                    </span>
                                  </div>
                                  <p className="text-sm text-gray-500">{rec.reason}</p>
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="text-gray-500 italic text-sm">No recommendations available.</p>
                          )}
                        </div>
                      </div>

                      {/* Right: Financial Breakdown */}
                      <div className="flex flex-col h-full">
                        <h3 className="text-sm font-semibold text-gray-900 uppercase tracking-wider mb-3">Financial Breakdown</h3>
                        {decision.financial_breakdown ? (
                          <div className="grid grid-cols-2 gap-4 bg-white p-6 rounded-lg border border-gray-200 flex-1">
                            <div>
                              <p className="text-gray-500 text-sm mb-1">Revenue Loss</p>
                              <p className="text-xl font-bold text-gray-900">{formatCurrency(decision.financial_breakdown.revenue_loss)}</p>
                            </div>
                            <div>
                              <p className="text-gray-500 text-sm mb-1">SLA Penalty</p>
                              <p className="text-xl font-bold text-gray-900">{formatCurrency(decision.financial_breakdown.SLA_penalty)}</p>
                            </div>
                            <div>
                              <p className="text-gray-500 text-sm mb-1">Operational Cost</p>
                              <p className="text-xl font-bold text-gray-900">{formatCurrency(decision.financial_breakdown.operational_cost)}</p>
                            </div>
                            <div>
                              <p className="text-gray-500 text-sm mb-1">Customer Churn Cost</p>
                              <p className="text-xl font-bold text-gray-900">{formatCurrency(decision.financial_breakdown.customer_churn_cost)}</p>
                            </div>
                          </div>
                        ) : (
                          <div className="bg-white p-6 rounded-lg border border-gray-200 flex-1 flex items-center justify-center">
                            <p className="text-gray-500 italic text-sm">No financial data available.</p>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Action Bar */}
                    <div className="flex justify-end pt-4 border-t border-gray-200 mt-4">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/decisions/${decision.decision_id}/resolve`);
                        }}
                        className="bg-brand-primary hover:bg-brand-dark text-white px-6 py-2.5 rounded-lg font-medium transition-colors shadow-sm"
                      >
                        Take Action
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
