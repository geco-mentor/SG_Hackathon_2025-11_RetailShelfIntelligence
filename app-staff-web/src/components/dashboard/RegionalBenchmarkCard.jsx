import { TrendingUp, TrendingDown, Award, Target } from 'lucide-react';
import './KPICard.css';

export default function RegionalBenchmarkCard({
  title,
  storeValue,
  regionalValue,
  unit = '',
  icon: Icon,
  color = '#3b82f6',
  higherIsBetter = true
}) {
  const difference = storeValue - regionalValue;
  const isPositive = higherIsBetter ? difference >= 0 : difference <= 0;

  const getTrendIcon = () => {
    if (Math.abs(difference) < 0.1) return <Target size={16} />;
    return isPositive ? <TrendingUp size={16} /> : <TrendingDown size={16} />;
  };

  const getTrendClass = () => {
    if (Math.abs(difference) < 0.1) return 'trend-neutral';
    return isPositive ? 'trend-positive' : 'trend-negative';
  };

  return (
    <div className="kpi-card">
      <div className="kpi-header">
        <div className="kpi-icon" style={{ backgroundColor: `${color}15`, color }}>
          {Icon && <Icon size={24} />}
        </div>
        <div className="kpi-title">{title}</div>
      </div>

      <div className="kpi-value">
        {storeValue}{unit}
        {isPositive && Math.abs(difference) >= 0.1 && (
          <Award size={20} style={{ marginLeft: '8px', color: '#10b981' }} />
        )}
      </div>

      <div className="benchmark-comparison">
        <div className="benchmark-row">
          <span className="benchmark-label">Regional Avg:</span>
          <span className="benchmark-value">{regionalValue}{unit}</span>
        </div>

        <div className={`kpi-change ${getTrendClass()}`}>
          {getTrendIcon()}
          <span>{Math.abs(difference).toFixed(1)}{unit}</span>
          <span className="kpi-change-label">
            {isPositive ? 'above' : 'below'} average
          </span>
        </div>
      </div>
    </div>
  );
}
