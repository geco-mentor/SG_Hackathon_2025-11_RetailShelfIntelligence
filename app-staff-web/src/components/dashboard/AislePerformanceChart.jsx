import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import { useTheme } from '../../context/ThemeContext';

export default function AislePerformanceChart({ data }) {
  const { theme } = useTheme();
  if (!data || data.length === 0) {
    return (
      <div style={{
        height: '400px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: theme === 'dark' ? 'rgba(255, 255, 255, 0.6)' : 'rgba(0, 0, 0, 0.6)'
      }}>
        No aisle performance data available
      </div>
    );
  }

  // Format data for the chart
  const chartData = data.map(item => ({
    aisle: item.aisle || 'Unknown',
    compliance: item.compliance || 0,
    violations: item.violations || 0,
    pending: item.pending_actions || 0
  }));

  // Color coding based on compliance score
  const getComplianceColor = (compliance) => {
    if (compliance >= 80) return '#10b981'; // Green
    if (compliance >= 60) return '#f59e0b'; // Orange
    return '#ef4444'; // Red
  };

  // Theme-dependent colors
  const chartColors = {
    text: theme === 'dark' ? '#ffffff' : '#1f2937',
    stroke: theme === 'dark' ? 'rgba(255, 255, 255, 0.3)' : 'rgba(0, 0, 0, 0.2)',
    grid: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipBg: theme === 'dark' ? 'rgba(0, 0, 0, 0.8)' : 'rgba(255, 255, 255, 0.95)',
    tooltipBorder: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipText: theme === 'dark' ? '#fff' : '#1f2937'
  };

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <div style={{
          backgroundColor: chartColors.tooltipBg,
          backdropFilter: 'blur(8px)',
          padding: '12px 16px',
          border: `1px solid ${chartColors.tooltipBorder}`,
          borderRadius: '8px',
          boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)'
        }}>
          <p style={{ margin: '0 0 10px 0', fontWeight: '600', color: chartColors.tooltipText, fontSize: '13px', borderBottom: `1px solid ${chartColors.tooltipBorder}`, paddingBottom: '8px' }}>
            Aisle {data.aisle}
          </p>
          <p style={{ margin: '6px 0', color: getComplianceColor(data.compliance), fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)' }}>Compliance:</span> <strong>{data.compliance}%</strong>
          </p>
          <p style={{ margin: '6px 0', color: 'rgba(239, 68, 68, 1)', fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)' }}>Violations:</span> <strong>{data.violations}</strong>
          </p>
          <p style={{ margin: '6px 0 0', color: 'rgba(245, 158, 11, 1)', fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)' }}>Pending Actions:</span> <strong>{data.pending}</strong>
          </p>
        </div>
      );
    }
    return null;
  };

  return (
    <ResponsiveContainer width="100%" height={400}>
      <BarChart data={chartData} margin={{ top: 20, right: 40, left: 20, bottom: 60 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
        <XAxis
          dataKey="aisle"
          tick={{ fill: chartColors.text, fontSize: 11, fontFamily: 'system-ui, -apple-system, sans-serif' }}
          stroke={chartColors.stroke}
          height={40}
        />
        <YAxis
          tick={{ fill: chartColors.text, fontSize: 11, fontFamily: 'system-ui, -apple-system, sans-serif' }}
          stroke={chartColors.stroke}
          label={{
            value: 'Compliance %',
            angle: -90,
            position: 'insideLeft',
            style: { fill: chartColors.text, fontSize: 12, fontWeight: 500, fontFamily: 'system-ui, -apple-system, sans-serif' }
          }}
          domain={[0, 100]}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: theme === 'dark' ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.05)' }} />
        <Legend
          wrapperStyle={{ paddingTop: '20px' }}
          iconType="circle"
          iconSize={10}
          formatter={(value) => <span style={{ color: chartColors.text }}>{value}</span>}
        />
        <Bar
          dataKey="compliance"
          radius={[8, 8, 0, 0]}
          name="Compliance %"
          minPointSize={5}
          maxBarSize={70}
        >
          {chartData.map((entry, index) => (
            <Cell key={`cell-${index}`} fill={getComplianceColor(entry.compliance)} opacity={0.9} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
