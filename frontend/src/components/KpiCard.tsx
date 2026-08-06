import { ReactNode } from 'react';

interface KpiCardProps {
  title: string;
  value: string | number;
  icon?: ReactNode;
  loading?: boolean;
}

export default function KpiCard({ title, value, icon, loading }: KpiCardProps) {
  return (
    <div className="bg-white rounded-xl border border-gray-300 shadow-[0_6px_24px_rgba(15,23,42,0.06)] p-6 flex items-start justify-between">
      <div>
        <h3 className="text-gray-500 font-medium text-sm">{title}</h3>
        {loading ? (
          <div className="h-8 w-24 bg-gray-200 animate-pulse mt-2 rounded"></div>
        ) : (
          <div className="text-3xl font-bold text-gray-900 mt-2">{value}</div>
        )}
      </div>
      {icon && <div className="text-brand-primary bg-brand-light p-3 rounded-lg">{icon}</div>}
    </div>
  );
}
