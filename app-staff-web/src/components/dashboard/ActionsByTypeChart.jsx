import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import { useTheme } from '../../context/ThemeContext';
import { ACTION_TYPE_COLORS } from '../../constants/chartColors';

export default function ActionsByTypeChart({ data, onClick, selectedType }) {
  const { theme } = useTheme();
  const handleBarClick = (entry, index, event) => {
    console.log('🔍 Bar clicked, entry:', entry);

    // Prevent any default chart selection behavior
    if (event) {
      event.stopPropagation();
      if (event.target) {
        event.target.blur(); // Remove focus from the clicked element
      }
    }

    if (onClick && entry && entry.typeKey) {
      console.log('✅ Extracted typeKey:', entry.typeKey);
      onClick(entry.typeKey);
    } else {
      console.log('❌ Bar click data structure not as expected:', entry);
    }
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

  return (
    <div
      style={{
        width: '100%',
        height: 300,
        outline: 'none',
        userSelect: 'none'
      }}
      onClick={(e) => e.stopPropagation()}
    >
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 5, right: 30, left: 0, bottom: 5 }} barCategoryGap="20%">
          <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
          <XAxis
            dataKey="type"
            tick={{ fontSize: 12, fill: chartColors.text, fontWeight: 500 }}
            tickLine={{ stroke: chartColors.stroke }}
            stroke={chartColors.stroke}
          />
          <YAxis
            tick={{ fontSize: 12, fill: chartColors.text, fontWeight: 500 }}
            tickLine={{ stroke: chartColors.stroke }}
            stroke={chartColors.stroke}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: chartColors.tooltipBg,
              border: `1px solid ${chartColors.tooltipBorder}`,
              borderRadius: '8px',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.2)',
              color: chartColors.tooltipText
            }}
            cursor={false}
          />
          <Legend wrapperStyle={{ fontSize: '14px', color: chartColors.text, fontWeight: 600 }} />
          <Bar
            dataKey="count"
            name="Actions"
            radius={[8, 8, 0, 0]}
            onClick={handleBarClick}
            style={{ cursor: onClick ? 'pointer' : 'default' }}
            isAnimationActive={false}
          >
            {data.map((entry, index) => {
              const isSelected = selectedType === entry.typeKey;
              return (
                <Cell
                  key={`cell-${index}`}
                  fill={ACTION_TYPE_COLORS[entry.typeKey] || '#6b7280'}
                  fillOpacity={isSelected ? 1 : (selectedType ? 0.3 : 1)}
                  stroke={isSelected ? '#2563eb' : 'none'}
                  strokeWidth={isSelected ? 2 : 0}
                  style={{ outline: 'none' }}
                />
              );
            })}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
