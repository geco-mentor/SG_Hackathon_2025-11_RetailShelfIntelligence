import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { useTheme } from '../../context/ThemeContext';

export default function CategoryPerformanceChart({ data }) {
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
        No category performance data available
      </div>
    );
  }

  // Format data for the chart
  const chartData = data.map(item => ({
    category: item.category || 'Unknown',
    compliance: item.compliance || 0,
    violations: item.violations || 0,
    scans: item.total_scans || 0
  }));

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
            {data.category}
          </p>
          <p style={{ margin: '6px 0', color: 'rgba(16, 185, 129, 1)', fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)' }}>Compliance:</span> <strong>{data.compliance}%</strong>
          </p>
          <p style={{ margin: '6px 0', color: 'rgba(239, 68, 68, 1)', fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)' }}>Violations:</span> <strong>{data.violations}</strong>
          </p>
          <p style={{ margin: '6px 0 0', color: chartColors.tooltipText, fontSize: '12px' }}>
            <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.6)' : 'rgba(0, 0, 0, 0.6)' }}>Total Scans:</span> {data.scans}
          </p>
        </div>
      );
    }
    return null;
  };

  return (
    <ResponsiveContainer width="100%" height={400}>
      <BarChart data={chartData} margin={{ top: 20, right: 60, left: 20, bottom: 80 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
        <XAxis
          dataKey="category"
          tick={{ fill: chartColors.text, fontSize: 11, fontFamily: 'system-ui, -apple-system, sans-serif' }}
          stroke={chartColors.stroke}
          height={60}
        />
        <YAxis
          yAxisId="left"
          tick={{ fill: chartColors.text, fontSize: 11, fontFamily: 'system-ui, -apple-system, sans-serif' }}
          stroke={chartColors.stroke}
          domain={[0, 100]}
        />
        <YAxis
          yAxisId="right"
          orientation="right"
          tick={{ fill: chartColors.text, fontSize: 11, fontFamily: 'system-ui, -apple-system, sans-serif' }}
          stroke={chartColors.stroke}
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
          fill="#10b981"
          radius={[8, 8, 0, 0]}
          name="Compliance %"
          yAxisId="left"
          maxBarSize={60}
          opacity={0.9}
        />
        <Bar
          dataKey="violations"
          fill="#ef4444"
          radius={[8, 8, 0, 0]}
          name="Violations"
          yAxisId="right"
          maxBarSize={60}
          opacity={0.9}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
