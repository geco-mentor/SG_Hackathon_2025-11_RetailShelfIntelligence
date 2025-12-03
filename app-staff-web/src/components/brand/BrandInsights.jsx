import { Sparkles, TrendingUp, TrendingDown, AlertCircle, Info } from 'lucide-react';
import '../dashboard/DashboardSummary.css';

/**
 * Brand AI Insights Component
 * Provides natural language insights for brand dashboard data
 */
export default function BrandInsights({ loading, insights, brandName }) {
  if (loading) {
    return (
      <div className="dashboard-summary loading">
        <div className="summary-header">
          <Sparkles size={20} className="summary-icon" />
          <h3>AI Insights</h3>
        </div>
        <div className="summary-loading">
          <div className="spinner-small"></div>
          <span>Analyzing {brandName} performance...</span>
        </div>
      </div>
    );
  }

  // Generate formatted insights
  const formattedInsights = generateBrandInsights(insights);

  if (formattedInsights.length === 0 && !insights?.error) {
    return null;
  }

  return (
    <div className="dashboard-summary">
      <div className="summary-header">
        <Sparkles size={20} className="summary-icon" />
        <h3>AI Insights</h3>
        <span className="summary-badge">Auto-generated</span>
      </div>

      {insights?.error ? (
        <div className="summary-content">
          <div className="insight-item error">
            <div className="insight-icon">
              <AlertCircle size={16} />
            </div>
            <div className="insight-text">
              <span className="insight-title">Unable to Generate Insights</span>
              <p>{insights.error}</p>
            </div>
          </div>
        </div>
      ) : (
        <div className="summary-content">
          {formattedInsights.length > 0 ? (
            formattedInsights.map((insight, index) => (
              <div key={index} className={`insight-item ${insight.type}`}>
                <div className="insight-icon">
                  {insight.icon}
                </div>
                <div className="insight-text">
                  <span className="insight-title">{insight.title}</span>
                  <p>{insight.message}</p>
                </div>
              </div>
            ))
          ) : (
            <div className="insight-item info">
              <div className="insight-icon">
                <Info size={16} />
              </div>
              <div className="insight-text">
                <span className="insight-title">No Insights Available</span>
                <p>Once {brandName} has more data, AI will highlight top opportunities and risks.</p>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Generate brand-specific insights from API response
 */
function generateBrandInsights(insights) {
  if (!insights || !insights.insights || insights.insights.length === 0) {
    return [];
  }

  // Take the top 4 insights
  const rawInsights = insights.insights.slice(0, 4);

  return rawInsights.map((raw) => {
    // Clean the insight text
    const cleaned = (raw || '')
      .replace(/\[.*?\]/g, '') // remove bracketed meta like [Priority: High]
      .replace(/^\d+[\).\s-]*/, '') // remove leading numbers
      .replace(/\*\*(.*?)\*\*/g, '$1') // remove markdown bold **text**
      .replace(/__(.*?)__/g, '$1') // remove markdown bold __text__
      .replace(/\*(.*?)\*/g, '$1') // remove markdown italic *text*
      .replace(/_(.*?)_/g, '$1') // remove markdown italic _text_
      .trim();

    // Split by arrow if present
    const parts = cleaned.split('→');
    const titlePart = toSentenceCase(parts[0] || 'Insight');
    const messagePart = parts.length > 1
      ? parts.slice(1).join(' ').trim()
      : cleaned;

    // Determine insight type based on content
    const type = determineInsightType(cleaned);
    const icon = getInsightIcon(type);

    return {
      type,
      icon,
      title: titlePart,
      message: messagePart
    };
  });
}

/**
 * Determine the type of insight based on keywords
 */
function determineInsightType(text) {
  const lowerText = text.toLowerCase();

  // Check for positive indicators
  if (lowerText.includes('strong') ||
      lowerText.includes('excellent') ||
      lowerText.includes('great') ||
      lowerText.includes('improving') ||
      lowerText.includes('increased') ||
      lowerText.includes('growth')) {
    return 'success';
  }

  // Check for warning indicators
  if (lowerText.includes('declining') ||
      lowerText.includes('decreased') ||
      lowerText.includes('attention') ||
      lowerText.includes('concern') ||
      lowerText.includes('issue') ||
      lowerText.includes('problem')) {
    return 'warning';
  }

  // Check for critical indicators
  if (lowerText.includes('critical') ||
      lowerText.includes('urgent') ||
      lowerText.includes('severe') ||
      lowerText.includes('losing')) {
    return 'error';
  }

  // Default to info
  return 'info';
}

/**
 * Get icon for insight type
 */
function getInsightIcon(type) {
  switch (type) {
    case 'success':
      return <TrendingUp size={16} />;
    case 'warning':
      return <AlertCircle size={16} />;
    case 'error':
      return <TrendingDown size={16} />;
    case 'info':
    default:
      return <Info size={16} />;
  }
}

/**
 * Convert text to sentence case
 */
function toSentenceCase(text) {
  const lower = text.trim().toLowerCase();
  if (!lower) return '';
  return lower.charAt(0).toUpperCase() + lower.slice(1);
}
