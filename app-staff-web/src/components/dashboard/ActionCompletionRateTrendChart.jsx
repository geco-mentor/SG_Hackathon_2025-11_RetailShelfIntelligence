import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { useTheme } from '../../context/ThemeContext';
import { format } from 'date-fns';
import { TrendingUp, TrendingDown } from 'lucide-react';

function ActionCompletionRateTrendChart({ data }) {
  const { theme } = useTheme();
  const [selectedLines, setSelectedLines] = useState({ completion_rate: true });

  if (!data || data.length === 0) {
    return (
      <div style={{
        height: 300,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: theme === 'dark' ? 'rgba(255, 255, 255, 0.6)' : 'rgba(0, 0, 0, 0.6)'
      }}>
        <p>No data available</p>
      </div>
    );
  }

  // Format data for better readability
  const formattedData = data.map(item => ({
    ...item,
    date: format(new Date(item.date), 'MMM dd'),
    fullDate: item.date
  }));

  // Calculate average and trend
  const avgCompletionRate = data.reduce((sum, d) => sum + (d.completion_rate || 0), 0) / data.length;
  const firstRate = data[0]?.completion_rate || 0;
  const lastRate = data[data.length - 1]?.completion_rate || 0;
  const trend = lastRate - firstRate;

  // Theme-dependent colors
  const chartColors = {
    text: theme === 'dark' ? '#ffffff' : '#1f2937',
    stroke: theme === 'dark' ? 'rgba(255, 255, 255, 0.3)' : 'rgba(0, 0, 0, 0.2)',
    grid: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipBg: theme === 'dark' ? 'rgba(0, 0, 0, 0.8)' : 'rgba(255, 255, 255, 0.95)',
    tooltipBorder: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipText: theme === 'dark' ? '#fff' : '#1f2937'
  };

  const handleLegendClick = (e) => {
    const dataKey = e.dataKey;
    setSelectedLines(prev => ({
      ...prev,
      [dataKey]: !prev[dataKey]
    }));
  };

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;

      return (
        <div style={{
          background: chartColors.tooltipBg,
          border: `1px solid ${chartColors.tooltipBorder}`,
          borderRadius: '12px',
          padding: '16px',
          backdropFilter: 'blur(10px)',
          minWidth: '200px'
        }}>
          <p style={{
            margin: '0 0 12px 0',
            fontWeight: '700',
            color: chartColors.tooltipText,
            fontSize: '14px',
            borderBottom: `1px solid ${chartColors.tooltipBorder}`,
            paddingBottom: '8px'
          }}>
            {format(new Date(data.fullDate), 'EEEE, MMM dd')}
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{
              fontSize: '20px',
              fontWeight: '700',
              color: data.completion_rate >= 70 ? '#10b981' : data.completion_rate >= 50 ? '#f59e0b' : '#ef4444',
              textAlign: 'center',
              marginBottom: '8px'
            }}>
              {data.completion_rate}%
            </div>

            <div style={{ fontSize: '13px', color: chartColors.tooltipText }}>
              <strong style={{ color: '#10b981' }}>{data.completed}</strong> of <strong>{data.total}</strong> actions completed
            </div>

            <div style={{ fontSize: '13px', color: chartColors.tooltipText }}>
              <strong style={{ color: '#f59e0b' }}>{data.pending}</strong> still pending
            </div>
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div style={{ width: '100%', height: 350 }}>
      {/* Summary Statistics */}
      <div style={{
        display: 'flex',
        gap: '24px',
        marginBottom: '20px',
        padding: '16px',
        background: theme === 'dark' ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.05)',
        borderRadius: '8px',
        border: theme === 'dark' ? '1px solid rgba(255, 255, 255, 0.1)' : '1px solid rgba(0, 0, 0, 0.1)'
      }}>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ fontSize: '12px', color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.6)', marginBottom: '4px' }}>
            Average Completion Rate
          </div>
          <div style={{
            fontSize: '24px',
            fontWeight: 'bold',
            color: avgCompletionRate >= 70 ? '#10b981' : avgCompletionRate >= 50 ? '#f59e0b' : '#ef4444'
          }}>
            {avgCompletionRate.toFixed(1)}%
          </div>
        </div>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ fontSize: '12px', color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.6)', marginBottom: '4px' }}>
            Trend
          </div>
          <div style={{
            fontSize: '24px',
            fontWeight: 'bold',
            color: trend >= 0 ? '#10b981' : '#ef4444',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '4px'
          }}>
            {trend >= 0 ? <TrendingUp size={24} /> : <TrendingDown size={24} />}
            {Math.abs(trend).toFixed(1)}%
          </div>
        </div>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ fontSize: '12px', color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.6)', marginBottom: '4px' }}>
            Current Rate
          </div>
          <div style={{
            fontSize: '24px',
            fontWeight: 'bold',
            color: lastRate >= 70 ? '#10b981' : lastRate >= 50 ? '#f59e0b' : '#ef4444'
          }}>
            {lastRate.toFixed(1)}%
          </div>
        </div>
      </div>

      <ResponsiveContainer>
        <LineChart data={formattedData} margin={{ top: 5, right: 30, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} vertical={false} />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 13, fill: chartColors.text, fontWeight: 500 }}
            tickLine={false}
            stroke={chartColors.stroke}
            axisLine={{ stroke: chartColors.stroke }}
          />
          <YAxis
            tick={{ fontSize: 13, fill: chartColors.text, fontWeight: 500 }}
            tickLine={false}
            stroke={chartColors.stroke}
            axisLine={{ stroke: chartColors.stroke }}
            domain={[0, 100]}
            label={{
              value: 'Completion Rate (%)',
              angle: -90,
              position: 'insideLeft',
              style: { fill: chartColors.text, fontSize: 12 }
            }}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ stroke: chartColors.stroke, strokeWidth: 1 }} />
          <Legend
            onClick={handleLegendClick}
            wrapperStyle={{ fontSize: '14px', color: chartColors.text, fontWeight: 600, paddingTop: '10px', cursor: 'pointer' }}
            iconType="line"
            iconSize={16}
          />
          <Line
            type="monotone"
            dataKey="completion_rate"
            stroke="#8b5cf6"
            strokeWidth={3}
            name="Completion Rate (%)"
            dot={{ fill: '#8b5cf6', r: 5 }}
            activeDot={{ r: 7, fill: '#7c3aed' }}
            opacity={selectedLines.completion_rate ? 1 : 0.2}
            strokeOpacity={selectedLines.completion_rate ? 1 : 0.3}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export default React.memo(ActionCompletionRateTrendChart);
