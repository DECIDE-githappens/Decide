import React, { useState, useEffect, useCallback } from 'react';
import {
  FileBarChart,
  ShieldCheck,
  AlertTriangle,
  RefreshCw,
  AlertCircle,
  TrendingUp,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts';
import { getDecisions, DecisionRecord } from '../services/api';

interface DepartmentAggregation {
  department: string;
  loss_saved: number;
}

export const Reports: React.FC = () => {
  const [reports, setReports] = useState<DecisionRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDecisions({ resolved: true });
      setReports(data);
    } catch (err: any) {
      setError(err?.message || 'Unable to load historical analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  // Aggregate loss_saved by department so each department appears exactly once
  const departmentData: DepartmentAggregation[] = React.useMemo(() => {
    if (!reports || reports.length === 0) return [];

    const map: Record<string, number> = {};
    reports.forEach((record) => {
      const dept = record.department || 'Unassigned';
      const saved = Number(record.loss_saved) || 0;
      map[dept] = (map[dept] || 0) + saved;
    });

    return Object.entries(map).map(([department, loss_saved]) => ({
      department,
      loss_saved,
    }));
  }, [reports]);

  // Filter records with fairness_flag == true or human_override == true
  const flaggedRecords = React.useMemo(() => {
    return reports.filter(
      (record) => record.fairness_flag === true || record.human_override === true
    );
  }, [reports]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: 0,
    }).format(value);
  };

  return (
    <div className="min-h-screen bg-[#F7F9FB] py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto space-y-8">
        {/* Page Header */}
        <div className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-[0_6px_24px_rgba(15,23,42,0.06)]">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 rounded-lg bg-teal-50 border border-[#10B7B5]/30 flex items-center justify-center text-[#0D8F8D] shrink-0">
                <FileBarChart className="w-6 h-6" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-[#111827] tracking-tight">
                  Resolved History &amp; Analytics
                </h1>
                <p className="text-sm text-[#64748B] mt-0.5">
                  Historical business impact and governance review of completed decisions.
                </p>
              </div>
            </div>
            <div className="flex items-center space-x-2 text-xs font-medium text-[#64748B] bg-slate-50 border border-[#E8EDF2] px-3 py-1.5 rounded-lg self-start sm:self-auto">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              <span>Read-Only Governance System</span>
            </div>
          </div>
        </div>

        {/* Error State */}
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center space-y-4 shadow-[0_6px_24px_rgba(15,23,42,0.06)]">
            <div className="flex justify-center text-red-500">
              <AlertCircle className="w-10 h-10" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-red-900">
                Unable to load historical analytics.
              </h3>
              <p className="text-sm text-red-700 mt-1">{error}</p>
            </div>
            <button
              onClick={fetchReports}
              className="inline-flex items-center space-x-2 bg-red-600 text-white px-4 py-2 rounded-lg font-medium text-sm hover:bg-red-700 transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Retry</span>
            </button>
          </div>
        )}

        {/* Historical Analytics Section */}
        <section className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-[0_6px_24px_rgba(15,23,42,0.06)] space-y-6">
          <div className="flex items-center justify-between border-b border-[#E8EDF2] pb-4">
            <div>
              <h2 className="text-lg font-semibold text-[#111827] flex items-center space-x-2">
                <TrendingUp className="w-5 h-5 text-[#3B82F6]" />
                <span>Historical Analytics</span>
              </h2>
              <p className="text-xs text-[#64748B] mt-0.5">
                Total financial loss saved grouped by department across resolved decisions.
              </p>
            </div>
          </div>

          {loading ? (
            /* Loading State Placeholder Chart */
            <div className="h-72 w-full bg-slate-50 border border-dashed border-slate-200 rounded-lg flex items-center justify-center animate-pulse">
              <div className="text-center text-[#64748B] space-y-2">
                <RefreshCw className="w-6 h-6 animate-spin mx-auto text-blue-500" />
                <p className="text-sm font-medium">Loading analytics data...</p>
              </div>
            </div>
          ) : !error && departmentData.length === 0 ? (
            /* Empty Analytics State */
            <div className="h-64 w-full bg-slate-50 border border-slate-200 rounded-lg flex items-center justify-center text-center p-6">
              <p className="text-base font-semibold text-[#111827]">
                No historical analytics available.
              </p>
            </div>
          ) : !error ? (
            /* Horizontal Bar Chart */
            <div className="w-full h-80 pt-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  layout="vertical"
                  data={departmentData}
                  margin={{ top: 10, right: 30, left: 40, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" horizontal={false} />
                  <XAxis
                    type="number"
                    tickFormatter={(val) => `$${val}`}
                    tick={{ fill: '#64748B', fontSize: 12 }}
                    stroke="#CBD5E1"
                    label={{
                      value: 'Loss Saved ($)',
                      position: 'insideBottom',
                      offset: -10,
                      fill: '#64748B',
                      fontSize: 12,
                    }}
                  />
                  <YAxis
                    type="category"
                    dataKey="department"
                    tick={{ fill: '#111827', fontSize: 13, fontWeight: 500 }}
                    stroke="#CBD5E1"
                    width={130}
                    label={{
                      value: 'Department',
                      angle: -90,
                      position: 'insideLeft',
                      offset: -20,
                      fill: '#64748B',
                      fontSize: 12,
                    }}
                  />
                  <Tooltip
                    formatter={(value: any) => [formatCurrency(Number(value)), 'Total Loss Saved']}
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E8EDF2',
                      borderRadius: '8px',
                      boxShadow: '0 4px 12px rgba(15,23,42,0.08)',
                    }}
                  />
                  <Legend verticalAlign="top" align="right" wrapperStyle={{ paddingBottom: '10px' }} />
                  <Bar
                    dataKey="loss_saved"
                    name="Loss Saved ($)"
                    fill="#3B82F6"
                    radius={[0, 6, 6, 0]}
                    barSize={28}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : null}
        </section>

        {/* Governance & Bias Audit Section */}
        <section className="bg-white border border-[#E8EDF2] rounded-xl p-6 shadow-[0_6px_24px_rgba(15,23,42,0.06)] space-y-6">
          <div className="flex items-center justify-between border-b border-[#E8EDF2] pb-4">
            <div>
              <h2 className="text-lg font-semibold text-[#111827] flex items-center space-x-2">
                <ShieldCheck className="w-5 h-5 text-emerald-600" />
                <span>Governance &amp; Bias Audit</span>
              </h2>
              <p className="text-xs text-[#64748B] mt-0.5">
                Audit trail for decisions involving human overrides or fairness flags.
              </p>
            </div>
          </div>

          {loading ? (
            /* Loading State Placeholder Table */
            <div className="space-y-3 animate-pulse">
              <div className="h-10 bg-slate-100 rounded-lg w-full"></div>
              <div className="h-12 bg-slate-50 rounded-lg w-full"></div>
              <div className="h-12 bg-slate-50 rounded-lg w-full"></div>
            </div>
          ) : !error && flaggedRecords.length === 0 ? (
            /* Empty Governance State */
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-8 text-center">
              <p className="text-base font-semibold text-[#111827]">
                No governance issues detected.
              </p>
              <p className="text-xs text-[#64748B] mt-1">
                All resolved decisions adhere fully to AI recommendation benchmarks without override or bias flags.
              </p>
            </div>
          ) : !error ? (
            /* Governance Table */
            <div className="overflow-x-auto border border-[#E2E8F0] rounded-lg">
              <table className="min-w-full divide-y divide-[#E2E8F0] text-left">
                <thead className="bg-[#F8FAFC]">
                  <tr>
                    <th scope="col" className="px-6 py-3.5 text-xs font-semibold text-[#111827] uppercase tracking-wider">
                      Decision ID
                    </th>
                    <th scope="col" className="px-6 py-3.5 text-xs font-semibold text-[#111827] uppercase tracking-wider">
                      Department
                    </th>
                    <th scope="col" className="px-6 py-3.5 text-xs font-semibold text-[#111827] uppercase tracking-wider">
                      Action Taken
                    </th>
                    <th scope="col" className="px-6 py-3.5 text-xs font-semibold text-[#111827] uppercase tracking-wider">
                      Override Reason
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-[#E2E8F0]">
                  {flaggedRecords.map((record) => (
                    <tr
                      key={record.decision_id}
                      className="hover:bg-[#F1F5F9] transition-colors"
                    >
                      {/* Decision ID with Fairness Indicator */}
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-[#111827]">
                        <div className="flex items-center space-x-2">
                          <span>{record.decision_id}</span>
                          {record.fairness_flag && (
                            <span
                              className="inline-flex items-center space-x-1 text-xs font-semibold text-red-700 bg-red-50 border border-red-200 px-2 py-0.5 rounded-full"
                              title="Fairness Flagged"
                            >
                              <AlertTriangle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                              <span>Fairness Flag</span>
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Department */}
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-[#64748B]">
                        {record.department || '—'}
                      </td>

                      {/* Action Taken */}
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-[#64748B]">
                        {record.action_taken || '—'}
                      </td>

                      {/* Override Reason */}
                      <td className="px-6 py-4 text-sm text-[#64748B] max-w-xs break-words">
                        {record.human_override
                          ? record.override_reason || '—'
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </section>
      </div>
    </div>
  );
};

export default Reports;
