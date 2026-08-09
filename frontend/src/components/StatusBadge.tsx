interface StatusBadgeProps {
  level?: string | null;
}

export default function StatusBadge({ level }: StatusBadgeProps) {
  let bgColor = 'bg-gray-100';
  let textColor = 'text-gray-800';

  const normalizedLevel = level ? level.toLowerCase() : 'pending';

  switch (normalizedLevel) {
    case 'critical':
      bgColor = 'bg-status-criticalBg';
      textColor = 'text-status-criticalText';
      break;
    case 'high':
      bgColor = 'bg-status-highBg';
      textColor = 'text-status-highText';
      break;
    case 'medium':
      bgColor = 'bg-status-mediumBg';
      textColor = 'text-status-mediumText';
      break;
    case 'low':
      bgColor = 'bg-status-lowBg';
      textColor = 'text-status-lowText';
      break;
    case 'pending':
    default:
      bgColor = 'bg-gray-200';
      textColor = 'text-gray-600';
      break;
  }

  const displayLevel = level || 'Pending';

  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${bgColor} ${textColor}`}>
      {displayLevel}
    </span>
  );
}
