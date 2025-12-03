import React, { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { useTheme } from '../../context/ThemeContext';
import { format } from 'date-fns';
import { CheckCircle, Clock } from 'lucide-react';

function ActionsTrendChart({ data }) {
  const { theme } = useTheme();
  const [selectedBars, setSelectedBars] = useState({ completed: true, pending: true });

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
    setSelectedBars(prev => ({
      ...prev,
      [dataKey]: !prev[dataKey]
    }));
  };

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      const completionRate = data.total > 0
        ? Math.round((data.completed / data.total) * 100)
        : 0;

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
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <CheckCircle size={16} color="#10b981" />
              <span style={{ color: chartColors.tooltipText, fontSize: '13px' }}>
                <strong style={{ color: '#10b981' }}>{data.completed}</strong> Tasks Completed
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Clock size={16} color="#f59e0b" />
              <span style={{ color: chartColors.tooltipText, fontSize: '13px' }}>
                <strong style={{ color: '#f59e0b' }}>{data.pending}</strong> Still Pending
              </span>
            </div>

            <div style={{
              marginTop: '8px',
              paddingTop: '8px',
              borderTop: `1px solid ${chartColors.tooltipBorder}`
            }}>
              <span style={{ color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.7)', fontSize: '12px' }}>
                Completion Rate: <strong style={{ color: completionRate >= 70 ? '#10b981' : '#ef4444' }}>{completionRate}%</strong>
              </span>
            </div>
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div style={{ width: '100%', height: 350 }}>
      {/* Simple Summary at the top */}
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
            ✅ Completed
          </div>
          <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#10b981' }}>
            {data.reduce((sum, d) => sum + (d.completed || 0), 0)}
          </div>
        </div>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ fontSize: '12px', color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.6)', marginBottom: '4px' }}>
            ⏳ Pending
          </div>
          <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#f59e0b' }}>
            {data.reduce((sum, d) => sum + (d.pending || 0), 0)}
          </div>
        </div>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ fontSize: '12px', color: theme === 'dark' ? 'rgba(255, 255, 255, 0.7)' : 'rgba(0, 0, 0, 0.6)', marginBottom: '4px' }}>
            📊 Total Tasks
          </div>
          <div style={{ fontSize: '24px', fontWeight: 'bold', color: chartColors.text }}>
            {data.reduce((sum, d) => sum + (d.total || 0), 0)}
          </div>
        </div>
      </div>

      <ResponsiveContainer>
        <BarChart data={formattedData} margin={{ top: 5, right: 30, left: 0, bottom: 5 }}>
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
            label={{
              value: 'Number of Tasks',
              angle: -90,
              position: 'insideLeft',
              style: { fill: chartColors.text, fontSize: 12 }
            }}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: theme === 'dark' ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.05)' }} />
          <Legend
            onClick={handleLegendClick}
            wrapperStyle={{ fontSize: '14px', color: chartColors.text, fontWeight: 600, paddingTop: '10px', cursor: 'pointer' }}
            iconType="square"
            iconSize={12}
          />
          <Bar
            dataKey="completed"
            fill="#10b981"
            name="✅ Completed Tasks"
            radius={[4, 4, 0, 0]}
            stackId="a"
            opacity={selectedBars.completed ? 1 : 0.2}
            fillOpacity={selectedBars.completed ? 1 : 0.3}
          />
          <Bar
            dataKey="pending"
            fill="#f59e0b"
            name="⏳ Pending Tasks"
            radius={[4, 4, 0, 0]}
            stackId="a"
            opacity={selectedBars.pending ? 1 : 0.2}
            fillOpacity={selectedBars.pending ? 1 : 0.3}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default React.memo(ActionsTrendChart);
