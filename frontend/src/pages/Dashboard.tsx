import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, BarChart, Bar
} from 'recharts';
import { DollarSign, FileText, AlertOctagon, Clock, AlertTriangle } from 'lucide-react';
import { fetchDashboardSummary, fetchDecisions, DashboardSummary, DecisionRecord } from '../services/api';
import KpiCard from '../components/KpiCard';
import StatusBadge from '../components/StatusBadge';

// Temporary Mock Data for historical debt
const mockLineData = [
  { name: 'Mon', debt: 450000 },
  { name: 'Tue', debt: 520000 },
  { name: 'Wed', debt: 580000 },
  { name: 'Thu', debt: 610000 },
  { name: 'Fri', debt: 651400 },
];

const PRIORITY_COLORS: Record<string, string> = {
  'Critical': '#DC2626',
  'High': '#EA580C',
  'Medium': '#D97706',
  'Low': '#16A34A'
};

const STAGE_COLORS = ['#10B7B5', '#0D8F8D', '#096968', '#4DDAD8', '#99EBEA'];

export default function Dashboard() {
  const [summaryData, setSummaryData] = useState<DashboardSummary | null>(null);
  const [decisions, setDecisions] = useState<DecisionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      const [summary, decs] = await Promise.all([
        fetchDashboardSummary(),
        fetchDecisions()
      ]);
      setSummaryData(summary);
      setDecisions(decs);
    } catch (err: any) {
      setError(err.message || 'Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const formatCurrency = (value: number) => {
    if (value >= 1000000) return `$${(value / 1000000).toFixed(1)}M`;
    if (value >= 1000) return `$${(value / 1000).toFixed(1)}k`;
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: 0
    }).format(value);
  };

  const kpis = [
    {
      title: 'Decision Debt',
      value: summaryData ? formatCurrency(summaryData.total_estimated_loss_per_day) : '$0',
      icon: <DollarSign className="w-6 h-6" />
    },
    {
      title: 'Total Pending',
      value: summaryData ? summaryData.total_open_decisions : 0,
      icon: <FileText className="w-6 h-6" />
    },
    {
      title: 'Critical Decisions',
      value: summaryData ? summaryData.critical_count : 0,
      icon: <AlertOctagon className="w-6 h-6" />
    },
    {
      title: 'Avg. Decision Age',
      value: summaryData ? `${summaryData.avg_decision_age_days}d` : '0d',
      icon: <Clock className="w-6 h-6" />
    }
  ];

  const topDecisions = decisions.slice(0, 5);

  // Prepare Analytics Data
  const priorityCount = decisions.reduce((acc, dec) => {
    const level = dec.risk_level || 'Pending';
    acc[level] = (acc[level] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  const pieData = Object.keys(PRIORITY_COLORS).map(key => ({
    name: key,
    value: priorityCount[key] || 0
  })).filter(d => d.value > 0);

  const stageCount = decisions.reduce((acc, dec) => {
    acc[dec.current_stage] = (acc[dec.current_stage] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  const barData = Object.entries(stageCount)
    .map(([name, value]) => ({ name, count: value }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 5); // top 5 stages

  return (
    <div className="px-4 py-8 max-w-[1440px] mx-auto space-y-8">
      {error && (
        <div className="bg-status-criticalBg text-status-criticalText p-4 rounded-lg flex justify-between items-center border border-red-200">
          <div className="flex items-center gap-2"><AlertTriangle className="w-5 h-5"/> {error}</div>
          <button onClick={loadData} className="px-4 py-2 bg-white text-status-criticalText rounded shadow-sm text-sm font-medium hover:bg-gray-50">Retry</button>
        </div>
      )}

      {/* Header and KPIs */}
      <div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {kpis.map((kpi, index) => (
            <KpiCard
              key={index}
              title={kpi.title}
              value={kpi.value}
              icon={kpi.icon}
              loading={loading}
            />
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[1.2fr_0.8fr] gap-8">
        
        {/* Left: Pending Decisions */}
        <div className="flex flex-col h-full">
          <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] overflow-hidden flex flex-col h-full">
            <div className="p-6 border-b border-gray-200 flex justify-between items-center bg-gray-50/50">
              <div className="flex items-center gap-3">
                <h2 className="text-xl font-bold text-gray-900">Top Pending Decisions</h2>
                {!loading && summaryData && (
                  <span className="bg-gray-200 text-gray-700 text-xs font-bold px-2 py-0.5 rounded-full">
                    {summaryData.total_open_decisions}
                  </span>
                )}
              </div>
              <button
                onClick={() => navigate('/decisions')}
                className="text-sm font-medium text-brand-primary hover:text-brand-dark flex items-center transition-colors"
              >
                View all pending decisions &rarr;
              </button>
            </div>
            
            <div className="flex-1 p-0 flex flex-col">
              {loading ? (
                <div className="p-6 space-y-4">
                  {[1,2,3,4,5].map(i => <div key={i} className="h-16 bg-gray-100 rounded-lg animate-pulse" />)}
                </div>
              ) : topDecisions.length === 0 ? (
                <div className="p-12 flex-1 flex items-center justify-center text-gray-500">No pending decisions.</div>
              ) : (
                <>
                  <div className="divide-y divide-gray-200 flex-1">
                    {topDecisions.map((dec) => (
                      <div key={dec.decision_id} className="p-4 sm:p-6 hover:bg-gray-50 transition-colors flex items-center justify-between">
                        <div className="flex-1 pr-4">
                          <div className="flex items-center gap-2 mb-1.5">
                            <span className="text-xs font-semibold text-gray-400 bg-gray-100 px-1.5 py-0.5 rounded">{dec.decision_id}</span>
                            <h3 className="font-semibold text-gray-900 line-clamp-1">{dec.title}</h3>
                          </div>
                          <div className="text-sm text-gray-500 flex items-center gap-2 flex-wrap">
                            <span className="font-medium text-gray-700">{dec.department}</span>
                            <span className="text-gray-300">•</span>
                            <span>{dec.current_stage}</span>
                          </div>
                          <div className="mt-2 flex gap-2">
                            <span className={`text-[10px] px-1.5 py-0.5 rounded border ${dec.title && dec.title !== 'Pending Decision Extraction' ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>S {dec.title && dec.title !== 'Pending Decision Extraction' ? '✓' : '⏳'}</span>
                            <span className={`text-[10px] px-1.5 py-0.5 rounded border ${dec.risk_score !== null && dec.primary_root_cause !== null ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>E {dec.risk_score !== null && dec.primary_root_cause !== null ? '✓' : '⏳'}</span>
                            <span className={`text-[10px] px-1.5 py-0.5 rounded border ${dec.recommended_action ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>A {dec.recommended_action ? '✓' : '⏳'}</span>
                            <span className={`text-[10px] px-1.5 py-0.5 rounded border ${dec.fairness_flag !== null && dec.audit_notes ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-gray-50 border-gray-200 text-gray-500'}`}>A {dec.fairness_flag !== null && dec.audit_notes ? '✓' : '⏳'}</span>
                          </div>
                        </div>
                        
                        <div className="flex items-center gap-4 sm:gap-8 shrink-0">
                          <div className="text-right hidden md:block w-24">
                            <p className="font-bold text-gray-900">{formatCurrency(dec.estimated_loss || 0)}</p>
                            <p className="text-xs text-gray-500 font-medium uppercase tracking-wider mt-0.5">Impact</p>
                          </div>
                          <div className="w-20 flex justify-center hidden sm:flex">
                            <StatusBadge level={dec.risk_level} />
                          </div>
                          <div className="text-right w-20">
                            {dec.remaining_hours <= 0 ? (
                              <span className="text-status-criticalText text-sm font-bold bg-status-criticalBg px-2 py-1 rounded">Breached</span>
                            ) : (
                              <div className="flex flex-col items-end">
                                <span className="text-gray-900 font-bold">{dec.remaining_hours}h</span>
                                <span className="text-gray-500 text-xs font-medium uppercase tracking-wider">left</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                  {summaryData && summaryData.total_open_decisions > 5 && (
                    <div className="p-4 border-t border-gray-200 bg-gray-50/50 text-center text-sm text-gray-500">
                      Showing 5 of {summaryData.total_open_decisions} decisions
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>

        {/* Right: Analytics Stack */}
        <div className="flex flex-col gap-8 h-full">
          
          {/* Top Right: Debt Over Time */}
          <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] p-6">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-lg font-bold text-gray-900">Decision Debt Over Time</h2>
              <span className="text-xs font-medium text-gray-500 bg-gray-100 px-2 py-1 rounded">Last 7 Days</span>
            </div>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={mockLineData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{fill: '#64748B', fontSize: 12}} dy={10} />
                  <YAxis 
                    axisLine={false} 
                    tickLine={false} 
                    tick={{fill: '#64748B', fontSize: 12}} 
                    dx={-10}
                    tickFormatter={(val) => `$${val/1000}k`}
                    width={50}
                  />
                  <Tooltip 
                    contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)', padding: '12px'}}
                    formatter={(value: number) => [formatCurrency(value), 'Debt']}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="debt" 
                    stroke="#10B7B5" 
                    strokeWidth={3}
                    dot={{r: 4, fill: '#10B7B5', strokeWidth: 2, stroke: '#FFFFFF'}}
                    activeDot={{r: 6, fill: '#10B7B5', stroke: '#FFFFFF', strokeWidth: 2}}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Bottom Right: Priority & Stage side-by-side */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-8 flex-1">
            
            {/* Decisions by Priority */}
            <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] p-6 flex flex-col">
              <h2 className="text-base font-bold text-gray-900 mb-4">Decisions by Priority</h2>
              <div className="flex-1 min-h-[180px] relative">
                {!loading && pieData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={pieData}
                        cx="50%"
                        cy="50%"
                        innerRadius={50}
                        outerRadius={75}
                        paddingAngle={4}
                        dataKey="value"
                      >
                        {pieData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={PRIORITY_COLORS[entry.name]} />
                        ))}
                      </Pie>
                      <Tooltip 
                        contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'}}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-gray-400 text-sm">Not enough data</div>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2 mt-4 text-xs text-gray-600 font-medium justify-items-center">
                {pieData.map(entry => (
                  <div key={entry.name} className="flex items-center gap-1.5 w-full max-w-[80px]">
                    <div className="w-2.5 h-2.5 rounded-full shrink-0" style={{backgroundColor: PRIORITY_COLORS[entry.name]}}></div>
                    <span className="truncate">{entry.name}</span>
                    <span className="ml-auto font-bold text-gray-900">{entry.value}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Decisions by Stage */}
            <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] p-6 flex flex-col">
              <h2 className="text-base font-bold text-gray-900 mb-4">Decisions by Stage</h2>
              <div className="flex-1 min-h-[220px]">
                {!loading && barData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={barData} layout="vertical" margin={{top: 0, right: 10, left: 0, bottom: 0}}>
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
                      <XAxis type="number" axisLine={false} tickLine={false} tick={{fill: '#64748B', fontSize: 10}} hide />
                      <YAxis type="category" dataKey="name" axisLine={false} tickLine={false} tick={{fill: '#111827', fontSize: 11}} width={85} interval={0} />
                      <Tooltip 
                        cursor={{fill: '#F7F9FB'}}
                        contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)', padding: '8px'}}
                      />
                      <Bar dataKey="count" radius={[0, 4, 4, 0]} barSize={16}>
                        {barData.map((_, index) => (
                          <Cell key={`cell-${index}`} fill={STAGE_COLORS[index % STAGE_COLORS.length]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-gray-400 text-sm">Not enough data</div>
                )}
              </div>
            </div>

          </div>
        </div>
      </div>

    </div>
  );
}
