interface StatusBadgeProps {
  level: string;
}

export default function StatusBadge({ level }: StatusBadgeProps) {
  let bgColor = 'bg-gray-100';
  let textColor = 'text-gray-800';

  switch (level.toLowerCase()) {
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
  }

  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${bgColor} ${textColor}`}>
      {level}
    </span>
  );
}
