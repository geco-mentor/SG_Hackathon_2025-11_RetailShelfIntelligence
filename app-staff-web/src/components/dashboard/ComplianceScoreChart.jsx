import React, { useMemo, useCallback } from 'react';
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from 'recharts';
import { useTheme } from '../../context/ThemeContext';
import { PRIORITY_COLORS } from '../../constants/chartColors';

const SEVERITY_MAP = {
  'Low Priority': 'Low',
  'Medium Priority': 'Medium',
  'High Priority': 'High'
};

const RADIAN = Math.PI / 180;

const renderCustomizedLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, percent }) => {
    const radius = innerRadius + (outerRadius - innerRadius) * 0.5;
    const x = cx + radius * Math.cos(-midAngle * RADIAN);
    const y = cy + radius * Math.sin(-midAngle * RADIAN);

    return (
      <text
        x={x}
        y={y}
        fill="white"
        textAnchor={x > cx ? 'start' : 'end'}
        dominantBaseline="central"
        fontSize="14px"
        fontWeight="600"
      >
        {`${(percent * 100).toFixed(0)}%`}
      </text>
    );
};

function ComplianceScoreChart({ data, onClick, selectedSeverity }) {
  const { theme } = useTheme();

  const handleClick = useCallback((data) => {
    if (onClick && data && data.name) {
      const severity = SEVERITY_MAP[data.name];
      onClick(severity);
    }
  }, [onClick]);

  // Theme-dependent colors
  const chartColors = {
    text: theme === 'dark' ? '#ffffff' : '#1f2937',
    stroke: theme === 'dark' ? 'rgba(255, 255, 255, 0.3)' : 'rgba(0, 0, 0, 0.2)',
    grid: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipBg: theme === 'dark' ? 'rgba(0, 0, 0, 0.8)' : 'rgba(255, 255, 255, 0.95)',
    tooltipBorder: theme === 'dark' ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
    tooltipText: theme === 'dark' ? '#fff' : '#1f2937'
  };

  return (
    <div style={{ width: '100%', height: 300 }}>
      <ResponsiveContainer>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            labelLine={false}
            label={renderCustomizedLabel}
            outerRadius={100}
            fill="#8884d8"
            dataKey="value"
            onClick={handleClick}
            style={{ cursor: onClick ? 'pointer' : 'default' }}
            isAnimationActive={false}
          >
            {data.map((entry, index) => {
              const severity = SEVERITY_MAP[entry.name];
              const isSelected = selectedSeverity === severity;
              return (
                <Cell
                  key={`cell-${index}`}
                  fill={PRIORITY_COLORS[index % PRIORITY_COLORS.length]}
                  fillOpacity={isSelected ? 1 : (selectedSeverity ? 0.3 : 1)}
                  stroke={isSelected ? '#2563eb' : 'none'}
                  strokeWidth={isSelected ? 2 : 0}
                  style={{ outline: 'none' }}
                />
              );
            })}
          </Pie>
          <Tooltip
            contentStyle={{
              backgroundColor: chartColors.tooltipBg,
              border: `1px solid ${chartColors.tooltipBorder}`,
              borderRadius: '8px',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.2)',
              color: chartColors.tooltipText
            }}
          />
          <Legend
            verticalAlign="bottom"
            height={36}
            wrapperStyle={{ fontSize: '14px', color: chartColors.text, fontWeight: 600 }}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export default React.memo(ComplianceScoreChart);
