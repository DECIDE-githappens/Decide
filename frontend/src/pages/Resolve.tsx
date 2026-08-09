import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Sparkles,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Clock,
  DollarSign,
  Building2,
  GitBranch,
  ShieldAlert,
  ArrowRight,
  FileText,
  AlertCircle
} from 'lucide-react';
import {
  getDecision,
  generateDraftAction,
  resolveDecision,
  analyzeDecision,
  DecisionRecord
} from '../services/api';

export const Resolve: React.FC = () => {
  const { decision_id } = useParams<{ decision_id: string }>();
  const navigate = useNavigate();

  // State management
  const [decision, setDecision] = useState<DecisionRecord | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Draft action state
  const [draftContent, setDraftContent] = useState<string>('');
  const [generatingDraft, setGeneratingDraft] = useState<boolean>(false);
  const [draftError, setDraftError] = useState<string | null>(null);

  // Analysis state
  const [analyzing, setAnalyzing] = useState<boolean>(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  // Form state
  const [actionTaken, setActionTaken] = useState<string>('');
  const [overrideReason, setOverrideReason] = useState<string>('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);

  // Fetch decision data
  const loadDecision = useCallback(async () => {
    if (!decision_id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getDecision(decision_id);
      setDecision(data);
      setActionTaken(data.recommended_action || '');
    } catch (err: any) {
      setError(err.message || 'Unable to load decision details.');
    } finally {
      setLoading(false);
    }
  }, [decision_id]);

  useEffect(() => {
    loadDecision();
  }, [loadDecision]);

  // Derived state for override logic
  const isOverride = Boolean(
    decision && actionTaken && actionTaken !== decision.recommended_action
  );

  // Reset override reason when action equals recommended action
  useEffect(() => {
    if (!isOverride) {
      setOverrideReason('');
      setValidationError(null);
    }
  }, [isOverride]);

  // Handle draft generation
  const handleGenerateDraft = async () => {
    if (!decision_id) return;
    setGeneratingDraft(true);
    setDraftError(null);
    try {
      const res = await generateDraftAction(decision_id);
      setDraftContent(res.content);
    } catch (err: any) {
      setDraftError(err.message || 'Failed to generate draft action.');
    } finally {
      setGeneratingDraft(false);
    }
  };

  // Handle AI analysis
  const handleAnalyze = async () => {
    if (!decision_id) return;
    setAnalyzing(true);
    setAnalysisError(null);
    try {
      const updatedDecision = await analyzeDecision(decision_id);
      setDecision(updatedDecision);
      setActionTaken(updatedDecision.recommended_action || '');
    } catch (err: any) {
      setAnalysisError(err.message || 'Failed to run AI analysis.');
    } finally {
      setAnalyzing(false);
    }
  };

  // Form submission handler
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!decision_id || !decision) return;

    if (!actionTaken) {
      setValidationError('Please select an action taken.');
      return;
    }

    if (isOverride && !overrideReason.trim()) {
      setValidationError('Override reason is required when selecting an action different from the AI recommendation.');
      return;
    }

    setSubmitting(true);
    try {
      await resolveDecision(decision_id, {
        action_taken: actionTaken,
        override_reason: isOverride ? overrideReason : null
      });
      // Redirect to /reports on success using React Router navigation
      navigate('/reports');
    } catch (err: any) {
      setValidationError(err.message || 'Failed to resolve decision.');
    } finally {
      setSubmitting(false);
    }
  };

  // ----------------------------------------------------
  // Render Loading Skeleton State
  // ----------------------------------------------------
  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        <div className="h-8 w-64 bg-slate-200 rounded animate-pulse"></div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Skeleton Left Panel */}
          <div className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-sm space-y-4">
            <div className="h-6 w-40 bg-slate-200 rounded animate-pulse"></div>
            <div className="space-y-3">
              <div className="h-4 w-3/4 bg-slate-100 rounded animate-pulse"></div>
              <div className="h-4 w-1/2 bg-slate-100 rounded animate-pulse"></div>
              <div className="h-4 w-2/3 bg-slate-100 rounded animate-pulse"></div>
            </div>
            <div className="h-24 bg-[#DFF8F7]/50 rounded-lg animate-pulse"></div>
          </div>
          {/* Skeleton Right Panel */}
          <div className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-sm space-y-4">
            <div className="h-6 w-48 bg-slate-200 rounded animate-pulse"></div>
            <div className="h-48 bg-slate-100 rounded animate-pulse"></div>
            <div className="h-10 bg-slate-200 rounded animate-pulse"></div>
          </div>
        </div>
      </div>
    );
  }

  // ----------------------------------------------------
  // Render Error State
  // ----------------------------------------------------
  if (error || !decision) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="bg-white border border-[#E8EDF2] rounded-xl p-8 shadow-sm text-center max-w-lg mx-auto space-y-4">
          <div className="w-12 h-12 rounded-full bg-rose-50 border border-rose-200 text-rose-600 flex items-center justify-center mx-auto">
            <AlertTriangle className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-bold text-slate-900">Unable to load decision details.</h2>
          <p className="text-sm text-slate-500">{error || 'The requested decision record could not be found or fetched.'}</p>
          <button
            onClick={loadDecision}
            className="inline-flex items-center space-x-2 px-4 py-2 bg-[#10B7B5] hover:bg-[#0D8F8D] text-white font-medium text-sm rounded-lg transition-colors shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  // Action options dropdown array
  const defaultActions = [
    decision.recommended_action,
    "Escalate to Legal",
    "Approve Exception",
    "Reject Request",
    "Request Additional Data",
    "Manual Review"
  ].filter(Boolean) as string[];
  // Deduplicate options list
  const actionOptions = Array.from(new Set(defaultActions));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Page Header */}
      <div className="flex items-center justify-between border-b border-[#E8EDF2] pb-4">
        <div>
          <div className="flex items-center space-x-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#0D8F8D] bg-teal-50 px-2.5 py-1 rounded border border-[#10B7B5]/30">
              ID: {decision.decision_id}
            </span>
            {decision.resolved && (
              <span className="text-xs font-semibold uppercase tracking-wider text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded border border-emerald-200">
                Resolved
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-900 mt-1">{decision.title}</h1>
        </div>
      </div>

      {/* 2 Column Layout */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

        {/* -------------------------------------------------- */}
        {/* LEFT PANEL: Context Panel                          */}
        {/* -------------------------------------------------- */}
        <div className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-sm space-y-6 flex flex-col justify-between">
          <div className="space-y-6">
            <h2 className="text-lg font-bold text-slate-900 pb-2 border-b border-[#E8EDF2] flex items-center space-x-2">
              <FileText className="w-5 h-5 text-slate-500" />
              <span>Decision Context</span>
            </h2>

            {/* Context Grid Items */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="bg-[#F7F9FB] border border-[#E8EDF2] p-3.5 rounded-lg space-y-1">
                <span className="text-xs font-medium text-slate-500 flex items-center space-x-1">
                  <Building2 className="w-3.5 h-3.5 text-slate-400" />
                  <span>Department</span>
                </span>
                <p className="text-sm font-semibold text-slate-900">{decision.department}</p>
              </div>

              <div className="bg-[#F7F9FB] border border-[#E8EDF2] p-3.5 rounded-lg space-y-1">
                <span className="text-xs font-medium text-slate-500 flex items-center space-x-1">
                  <GitBranch className="w-3.5 h-3.5 text-slate-400" />
                  <span>Current Stage</span>
                </span>
                <p className="text-sm font-semibold text-slate-900">{decision.current_stage}</p>
              </div>

              <div className="bg-[#F7F9FB] border border-[#E8EDF2] p-3.5 rounded-lg space-y-1">
                <span className="text-xs font-medium text-slate-500 flex items-center space-x-1">
                  <DollarSign className="w-3.5 h-3.5 text-slate-400" />
                  <span>Estimated Loss</span>
                </span>
                <p className="text-base font-bold text-rose-600">
                  ${decision.estimated_loss.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                </p>
              </div>

              <div className="bg-[#F7F9FB] border border-[#E8EDF2] p-3.5 rounded-lg space-y-1">
                <span className="text-xs font-medium text-slate-500 flex items-center space-x-1">
                  <ShieldAlert className="w-3.5 h-3.5 text-slate-400" />
                  <span>Risk Level</span>
                </span>
                <p className="text-sm font-semibold">
                  <span className={`inline-block px-2 py-0.5 rounded text-xs font-bold ${
                    decision.risk_level.toLowerCase() === 'critical' || decision.risk_level.toLowerCase() === 'high'
                      ? 'bg-rose-100 text-rose-800'
                      : 'bg-amber-100 text-amber-800'
                  }`}>
                    {decision.risk_level}
                  </span>
                </p>
              </div>

              <div className="bg-[#F7F9FB] border border-[#E8EDF2] p-3.5 rounded-lg space-y-1 sm:col-span-2">
                <span className="text-xs font-medium text-slate-500 flex items-center space-x-1">
                  <Clock className="w-3.5 h-3.5 text-slate-400" />
                  <span>Remaining Hours</span>
                </span>
                <p className="text-sm font-semibold text-slate-900">{decision.remaining_hours} hrs</p>
              </div>
            </div>

            {/* Recommended Action Box (Highlighted) */}
            <div className="bg-[#DFF8F7] border border-[#10B7B5] rounded-xl p-5 shadow-sm space-y-2 relative">
              <div className="flex items-center space-x-2 text-[#0D8F8D] justify-between">
                <div className="flex items-center space-x-2">
                  <Sparkles className="w-5 h-5 text-[#10B7B5]" />
                  <span className="text-xs font-bold uppercase tracking-wider">AI Recommended Action</span>
                </div>
                <button
                  type="button"
                  onClick={handleAnalyze}
                  disabled={analyzing}
                  className="inline-flex items-center space-x-1.5 px-3 py-1.5 text-xs font-semibold text-white bg-[#10B7B5] hover:bg-[#0D8F8D] border border-[#10B7B5]/40 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin' : ''}`} />
                  <span>{analyzing ? 'Running AI Pipeline...' : 'Run Full AI Analysis'}</span>
                </button>
              </div>
              
              {analysisError && (
                <p className="text-xs text-rose-600 flex items-center space-x-1 mt-2">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>{analysisError}</span>
                </p>
              )}

              <p className="text-lg font-bold text-[#0D8F8D]">
                {decision.recommended_action || "Pending Analysis"}
              </p>
              <p className="text-xs text-teal-800">
                This recommendation is generated based on compliance rules, past resolution patterns, and financial risk mitigation analysis.
              </p>
            </div>
          </div>
        </div>

        {/* -------------------------------------------------- */}
        {/* RIGHT PANEL: Action Panel / Resolution Workspace    */}
        {/* -------------------------------------------------- */}
        <div className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-sm space-y-6 flex flex-col justify-between">
          <div className="space-y-6">
            <h2 className="text-lg font-bold text-slate-900 pb-2 border-b border-[#E8EDF2] flex items-center space-x-2">
              <Sparkles className="w-5 h-5 text-[#10B7B5]" />
              <span>Resolution Workspace</span>
            </h2>

            {/* Generate Action Draft Section */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <label className="text-sm font-semibold text-slate-700">AI Action Draft</label>
                <button
                  type="button"
                  onClick={handleGenerateDraft}
                  disabled={generatingDraft}
                  className="inline-flex items-center space-x-1.5 px-3 py-1.5 text-xs font-semibold text-[#0D8F8D] bg-teal-50 hover:bg-teal-100 border border-[#10B7B5]/40 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Sparkles className={`w-3.5 h-3.5 ${generatingDraft ? 'animate-spin' : ''}`} />
                  <span>{generatingDraft ? 'Generating...' : 'Generate Action Draft'}</span>
                </button>
              </div>

              {draftError && (
                <p className="text-xs text-rose-600 flex items-center space-x-1">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>{draftError}</span>
                </p>
              )}

              <textarea
                value={draftContent}
                onChange={(e) => setDraftContent(e.target.value)}
                placeholder="Click 'Generate Action Draft' to create an AI-assisted resolution draft..."
                className="w-full h-48 border-[#D9E2EC] rounded p-4 text-sm text-slate-800 focus:ring-2 focus:ring-[#10B7B5] focus:border-[#10B7B5] outline-none transition-all resize-y font-mono bg-slate-50/50"
              />
            </div>

            {/* Resolution Form */}
            <form onSubmit={handleSubmit} className="space-y-4 pt-4 border-t border-[#E8EDF2]">
              {/* Action Taken Select */}
              <div className="space-y-1.5">
                <label htmlFor="action-taken-select" className="text-sm font-semibold text-slate-700 block">
                  Action Taken <span className="text-rose-500">*</span>
                </label>
                <select
                  id="action-taken-select"
                  value={actionTaken}
                  onChange={(e) => setActionTaken(e.target.value)}
                  className="w-full border border-[#D9E2EC] rounded-lg p-2.5 text-sm text-slate-800 focus:ring-2 focus:ring-[#10B7B5] focus:border-[#10B7B5] outline-none bg-white"
                >
                  <option value="" disabled>Select an action...</option>
                  {actionOptions.map((act) => (
                    <option key={act} value={act}>
                      {act} {act === decision.recommended_action ? '(Recommended)' : ''}
                    </option>
                  ))}
                </select>
              </div>

              {/* Dynamic Mandatory Override Reason Field */}
              {isOverride && (
                <div className="space-y-1.5 bg-amber-50/60 border border-amber-200 rounded-lg p-3.5 animate-fadeIn">
                  <label htmlFor="override-reason-textarea" className="text-sm font-semibold text-amber-900 flex items-center space-x-1">
                    <AlertTriangle className="w-4 h-4 text-amber-600" />
                    <span>Override Reason <span className="text-rose-600">*</span></span>
                  </label>
                  <p className="text-xs text-amber-700">
                    The selected action differs from the AI recommendation ({decision.recommended_action}). You must state a valid justification for compliance audit logs.
                  </p>
                  <textarea
                    id="override-reason-textarea"
                    required
                    value={overrideReason}
                    onChange={(e) => setOverrideReason(e.target.value)}
                    placeholder="Enter justification for overriding the AI recommendation..."
                    className="w-full h-24 border border-amber-300 rounded p-3 text-sm text-slate-800 focus:ring-2 focus:ring-amber-500 focus:border-amber-500 outline-none bg-white"
                  />
                </div>
              )}

              {/* Validation Message Display */}
              {validationError && (
                <div className="bg-rose-50 border border-rose-200 rounded-lg p-3 text-xs text-rose-700 flex items-start space-x-2">
                  <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 shrink-0" />
                  <span>{validationError}</span>
                </div>
              )}

              {/* Submit Button */}
              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 px-4 bg-[#10B7B5] hover:bg-[#0D8F8D] text-white font-semibold text-sm rounded-lg shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-[#10B7B5] disabled:opacity-50 flex items-center justify-center space-x-2"
              >
                {submitting ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Resolving Decision...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Resolve Decision</span>
                  </>
                )}
              </button>
            </form>
          </div>
        </div>

      </div>
    </div>
  );
};
