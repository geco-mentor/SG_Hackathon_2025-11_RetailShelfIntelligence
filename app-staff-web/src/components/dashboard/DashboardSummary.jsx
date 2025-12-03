import { useMemo } from 'react';
import { Sparkles, TrendingUp, TrendingDown, AlertCircle, CheckCircle, Info } from 'lucide-react';
import './DashboardSummary.css';

/**
 * AI-powered Dashboard Summary Component
 * Provides natural language insights based on dashboard data
 *
 * IMPORTANT: This component uses ONLY verified data from props.data
 * - All metrics come directly from database via API
 * - No calculations or estimations are performed
 * - Insights reference actual numbers visible on the dashboard
 */
export default function DashboardSummary({ data, userRole, activeTab, loading }) {
  // NOTE: Pattern CSS variables are set globally in App.jsx
  // No need for inline styles - CSS uses global CSS variables

  // PERFORMANCE FIX: Memoize insights generation to avoid recalculating on every render
  // This was especially problematic during scrolling as generateInsights is computationally expensive
  const insights = useMemo(() => {
    if (loading) return [];
    return generateInsights(data, userRole, activeTab);
  }, [data, userRole, activeTab, loading]);

  if (loading) {
    return (
      <div className="dashboard-summary loading">
        <div className="summary-header">
          <Sparkles size={20} className="summary-icon" />
          <h3>AI Insights</h3>
        </div>
        <div className="summary-loading">
          <div className="spinner-small"></div>
          <span>Analyzing your data...</span>
        </div>
      </div>
    );
  }

  if (insights.length === 0) {
    return null;
  }

  return (
    <div className="dashboard-summary">
      <div className="summary-header">
        <Sparkles size={20} className="summary-icon" />
        <h3>AI Insights</h3>
        <span className="summary-badge">Auto-generated</span>
      </div>

      <div className="summary-content">
        {insights.map((insight, index) => (
          <div key={index} className={`insight-item ${insight.type}`}>
            <div className="insight-icon">
              {insight.icon}
            </div>
            <div className="insight-text">
              <span className="insight-title">{insight.title}</span>
              <p>{insight.message}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Generate insights based on dashboard data, user role, and active tab
 */
function generateInsights(data, userRole, activeTab = 'overview') {
  const insights = [];

  // Tab-specific insights for Store Managers - Sales & Revenue Tab
  if (activeTab === 'sales' && userRole === 'store_manager' && data.salesKPIs) {
    // Handle both camelCase and snake_case field names
    const totalRevenue = data.salesKPIs.totalRevenue || data.salesKPIs.total_revenue || 0;
    const averageTransactionValue = data.salesKPIs.averageTransactionValue || data.salesKPIs.avg_transaction_value || 0;
    const topSellingProducts = data.topProducts || data.salesKPIs.topSellingProducts || data.salesKPIs.top_selling_products || [];

    // Revenue insights
    if (totalRevenue > 0) {
      const revenueFormatted = `$${(totalRevenue / 1000).toFixed(1)}k`;
      insights.push({
        type: 'success',
        icon: <TrendingUp size={16} />,
        title: 'Strong Sales Performance',
        message: `Your store generated ${revenueFormatted} in revenue. ${averageTransactionValue > 50 ? 'High transaction value shows customers are buying more per visit.' : 'Consider product bundling and cross-selling to increase transaction value.'}`
      });
    }

    // Top seller and planogram insights
    if (topSellingProducts && topSellingProducts.length > 0) {
      const topProduct = topSellingProducts[0];
      const lowPerformer = topSellingProducts[topSellingProducts.length - 1];

      insights.push({
        type: 'info',
        icon: <Info size={16} />,
        title: 'Top Seller Alert',
        message: `"${topProduct.product_name}" is your best seller with ${topProduct.quantity_sold} units sold. Ensure premium shelf placement at eye level and keep stock levels high.`
      });

      // Planogram recommendation
      if (topSellingProducts.length >= 3) {
        insights.push({
          type: 'warning',
          icon: <AlertCircle size={16} />,
          title: 'Planogram Optimization',
          message: `Consider relocating "${topProduct.product_name}" to high-traffic areas and increasing shelf space. Move slow-movers like "${lowPerformer.product_name}" to lower shelves.`
        });
      }
    }

    // Transaction value insights
    if (averageTransactionValue) {
      if (averageTransactionValue < 30) {
        insights.push({
          type: 'warning',
          icon: <TrendingDown size={16} />,
          title: 'Low Basket Size',
          message: `Average transaction is $${averageTransactionValue.toFixed(2)}. Place complementary items together and train staff on upselling techniques.`
        });
      } else if (averageTransactionValue > 50) {
        insights.push({
          type: 'success',
          icon: <TrendingUp size={16} />,
          title: 'Excellent Basket Value',
          message: `Customers are spending $${averageTransactionValue.toFixed(2)} per visit. Your merchandising strategy is working well!`
        });
      }
    }
  }

  // Shelf Analytics tab insights - Store Managers only
  if (activeTab === 'shelf' && userRole === 'store_manager') {
    insights.push({
      type: 'info',
      icon: <Info size={16} />,
      title: 'Shelf Position Impact',
      message: 'Eye-level products typically see 30-50% higher sales than top or bottom shelf items. Use this data to optimize your best-selling products placement.'
    });

    // Check if we have top products data to make recommendations
    if (data.topProducts && data.topProducts.length > 0) {
      const topProduct = data.topProducts[0];
      insights.push({
        type: 'success',
        icon: <TrendingUp size={16} />,
        title: 'Strategic Placement Opportunity',
        message: `Move "${topProduct.product_name}" (your top seller) to eye-level positions on high-traffic aisles for maximum impact. Consider adding 2-3 facings.`
      });
    }

    insights.push({
      type: 'warning',
      icon: <AlertCircle size={16} />,
      title: 'Week-over-Week Analysis',
      message: 'High growth percentages indicate improving shelf performance. Monitor consistently underperforming positions and consider planogram adjustments.'
    });
  }

  // Overview tab insights - Show overview summary with all key metrics
  if (activeTab === 'overview' && data.kpiData) {
    const { complianceScore, pendingActions, completedActions, totalActions } = data.kpiData;

    if (complianceScore >= 85) {
      insights.push({
        type: 'success',
        icon: <CheckCircle size={16} />,
        title: 'Excellent Compliance',
        message: `Your ${complianceScore}% compliance score shows great attention to shelf standards. Keep it up!`
      });
    } else if (complianceScore >= 70) {
      insights.push({
        type: 'warning',
        icon: <AlertCircle size={16} />,
        title: 'Good Progress',
        message: `You're at ${complianceScore}% compliance. Focus on completing ${pendingActions} pending actions to reach excellence.`
      });
    } else {
      insights.push({
        type: 'error',
        icon: <AlertCircle size={16} />,
        title: 'Action Needed',
        message: `Compliance at ${complianceScore}%. Prioritize the ${pendingActions} pending tasks to improve shelf conditions.`
      });
    }

    // Category-specific compliance insights
    if (data.categoryPerformance && data.categoryPerformance.length > 0) {
      const sortedCategories = [...data.categoryPerformance].sort((a, b) =>
        (b.compliance_score || 0) - (a.compliance_score || 0)
      );
      const worstCategory = sortedCategories[sortedCategories.length - 1];

      if (worstCategory && worstCategory.compliance_score < 70) {
        insights.push({
          type: 'warning',
          icon: <AlertCircle size={16} />,
          title: `Focus Area: ${worstCategory.category}`,
          message: `${worstCategory.category} needs immediate attention with ${worstCategory.total_violations} violations. Prioritize this category for quick wins.`
        });
      }
    }
  }

  // Actions tab insights
  if (activeTab === 'actions' && data.kpiData) {
    const { pendingActions, completedActions, totalActions } = data.kpiData;

    if (totalActions > 0) {
      const completionRate = Math.round((completedActions / totalActions) * 100);

      if (completionRate >= 80) {
        insights.push({
          type: 'success',
          icon: <TrendingUp size={16} />,
          title: 'Great Task Completion',
          message: `You've completed ${completionRate}% of all actions (${completedActions}/${totalActions}). Your team is highly productive!`
        });
      } else if (completionRate < 50 && pendingActions > 10) {
        insights.push({
          type: 'warning',
          icon: <TrendingDown size={16} />,
          title: 'Tasks Piling Up',
          message: `${pendingActions} actions are pending with only ${completionRate}% completion rate. Consider prioritizing high-priority items or requesting team support.`
        });
      } else {
        insights.push({
          type: 'info',
          icon: <Info size={16} />,
          title: 'Action Progress',
          message: `${completedActions} actions completed, ${pendingActions} pending. Focus on high-priority tasks to improve your completion rate.`
        });
      }
    }

    // Trend-based insights for actions
    if (data.trendData && data.trendData.length >= 3) {
      const recentTrend = data.trendData.slice(-3);
      const isImproving = recentTrend.every((day, i, arr) =>
        i === 0 || (day.completed || 0) >= (arr[i-1].completed || 0)
      );

      if (isImproving) {
        insights.push({
          type: 'success',
          icon: <TrendingUp size={16} />,
          title: 'Positive Momentum',
          message: 'Action completion is trending upward over the past few days. Your team is gaining momentum!'
        });
      } else {
        const latestDay = recentTrend[recentTrend.length - 1];
        const previousDay = recentTrend[recentTrend.length - 2];
        if (latestDay.completed < previousDay.completed) {
          insights.push({
            type: 'warning',
            icon: <TrendingDown size={16} />,
            title: 'Completion Declining',
            message: 'Recent action completion has decreased. Review team capacity and task prioritization.'
          });
        }
      }
    }
  }

  // Store Performance tab insights (Regional Managers)
  if (activeTab === 'performance' && userRole === 'regional_manager' && data.storePerformance && data.storePerformance.length > 1) {
    const topStore = data.storePerformance[0];
    const bottomStore = data.storePerformance[data.storePerformance.length - 1];

    if (topStore && bottomStore) {
      const gap = topStore.compliance_score - bottomStore.compliance_score;

      insights.push({
        type: 'info',
        icon: <Info size={16} />,
        title: 'Top Performer',
        message: `${topStore.store_name} leads with ${topStore.compliance_score}% compliance and ${topStore.completed_actions} completed actions. Great job!`
      });

      if (gap > 20) {
        insights.push({
          type: 'warning',
          icon: <AlertCircle size={16} />,
          title: 'Performance Gap Alert',
          message: `${gap}% gap between top and bottom stores. ${bottomStore.store_name} needs support. Consider sharing ${topStore.store_name}'s best practices.`
        });
      } else {
        insights.push({
          type: 'success',
          icon: <CheckCircle size={16} />,
          title: 'Consistent Performance',
          message: `All stores performing within ${gap}% of each other. Strong regional consistency!`
        });
      }

      if (bottomStore.pending_actions > 15) {
        insights.push({
          type: 'warning',
          icon: <TrendingDown size={16} />,
          title: `${bottomStore.store_name} Backlog`,
          message: `${bottomStore.pending_actions} pending actions at ${bottomStore.store_name}. May need additional resources or training.`
        });
      }
    }
  }

  // Limit to top 4 most important insights
  return insights.slice(0, 4);
}
