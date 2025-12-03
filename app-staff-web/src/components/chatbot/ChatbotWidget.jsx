import { useState, useRef, useEffect } from 'react';
import { MessageCircle, X, Send, Sparkles } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { getGradient } from '../../constants/personaThemes';
import './ChatbotWidget.css';

const DEFAULT_API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export default function ChatbotWidget({
  endpoint = `${DEFAULT_API_BASE}/chatbot/chat`,
  title = 'AI Assistant',
  subtitle = 'Online',
  contextKey = 'default',
  welcomeMessage = '👋 Hi! I\'m here to help you understand your store\'s performance. I can explain the numbers on your dashboard, compare you to other stores, and suggest what to focus on. What would you like to know?',
  welcomeSuggestions = [
    "How's my store doing today?",
    "What should I focus on?",
    "How do I compare to other stores?",
    "Explain my compliance score"
  ],
  placeholder = 'Ask about your store performance...',
  poweredBy = 'GPT-4',
  ariaLabel = 'Open AI Assistant'
}) {
  const suggestionsKey = JSON.stringify(welcomeSuggestions);
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState(createWelcomeMessages(welcomeMessage, welcomeSuggestions));
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  // Reset conversation when context changes (e.g., brand switch)
  useEffect(() => {
    setMessages(createWelcomeMessages(welcomeMessage, welcomeSuggestions));
  }, [contextKey, welcomeMessage, suggestionsKey]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const sendMessage = async (messageText = null) => {
    const textToSend = messageText || input;
    if (!textToSend.trim()) return;

    // Add user message
    const userMessage = {
      role: 'user',
      content: textToSend,
      timestamp: new Date()
    };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const token = localStorage.getItem('access_token');

      // Debug logging
      console.log('[Chatbot] Sending request to:', endpoint);
      console.log('[Chatbot] Token exists:', !!token);

      if (!token) {
        throw new Error('Not logged in. Please log in first.');
      }

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          message: textToSend,
          conversation_history: messages.map(m => ({
            role: m.role,
            content: m.content
          }))
        })
      });

      console.log('[Chatbot] Response status:', response.status);

      if (!response.ok) {
        // Try to get error details from response
        let errorDetail = `HTTP error! status: ${response.status}`;
        try {
          const errorData = await response.json();
          if (errorData.detail) {
            errorDetail = errorData.detail;
          }
        } catch (e) {
          // Response might not be JSON
        }
        throw new Error(errorDetail);
      }

      const data = await response.json();
      console.log('[Chatbot] Response received:', data);

      // Add assistant response
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.response,
        data: data.data,
        functionCalled: data.function_called,
        suggestions: data.suggestions || [],
        timestamp: new Date()
      }]);
    } catch (error) {
      console.error('[Chatbot] Error:', error);

      let errorMessage = '❌ Sorry, I encountered an error:\n\n';

      if (error.message.includes('Not logged in')) {
        errorMessage += '🔑 You need to log in first to use the chatbot.';
      } else if (error.message.includes('401') || error.message.includes('Unauthorized')) {
        errorMessage += '🔑 Your session has expired. Please log out and log in again.';
      } else if (error.message.includes('503') || error.message.includes('not available')) {
        errorMessage += '⚙️ The chatbot service is not configured. Please check:\n• OPENAI_API_KEY is set in svc-api/.env\n• The API service is running';
      } else if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
        errorMessage += '🌐 Cannot connect to the API service.\n• Is the API running on ' + endpoint + '?\n• Check your network connection';
      } else {
        errorMessage += error.message + '\n\nPlease make sure:\n1. The API service is running\n2. OPENAI_API_KEY is configured in svc-api/.env\n3. You are logged in';
      }

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: errorMessage,
        timestamp: new Date()
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleSuggestionClick = (suggestion) => {
    sendMessage(suggestion);
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const { personaTheme } = useTheme();
  const chatbotGradient = getGradient(personaTheme, 'dark');

  return (
    <>
      {/* Floating Chat Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="chatbot-float-button"
          style={{ background: chatbotGradient }}
          aria-label={ariaLabel}
        >
          <Sparkles size={24} />
          <span className="chatbot-pulse"></span>
        </button>
      )}

      {/* Chat Panel */}
      {isOpen && (
        <div className="chatbot-panel">
          {/* Header */}
          <div className="chatbot-header" style={{ background: chatbotGradient }}>
            <div className="chatbot-header-left">
              <Sparkles size={20} className="chatbot-icon" />
              <div>
                <h3>{title}</h3>
                <span className="chatbot-status">
                  <span className="status-dot"></span>
                  {subtitle}
                </span>
              </div>
            </div>
            <button onClick={() => setIsOpen(false)} className="chatbot-close-btn">
              <X size={20} />
            </button>
          </div>

          {/* Messages */}
          <div className="chatbot-messages">
            {messages.map((msg, idx) => (
              <div key={idx} className={`chatbot-message chatbot-message-${msg.role}`}>
                <div className="message-content" style={msg.role === 'user' ? { background: chatbotGradient } : {}}>
                  {msg.content}
                </div>

                {/* Suggestion Chips */}
                {msg.suggestions && msg.suggestions.length > 0 && (
                  <div className="suggestion-chips">
                    {msg.suggestions.map((suggestion, i) => (
                      <button
                        key={i}
                        onClick={() => handleSuggestionClick(suggestion)}
                        className="suggestion-chip"
                        disabled={loading}
                        style={{
                          '--chip-hover-border': personaTheme.primaryHover,
                          '--chip-hover-color': personaTheme.primaryHover
                        }}
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                )}

                <div className="message-timestamp">
                  {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </div>
              </div>
            ))}

            {/* Typing Indicator */}
            {loading && (
              <div className="chatbot-message chatbot-message-assistant">
                <div className="typing-indicator">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <div className="chatbot-input-container">
            <textarea
              className="chatbot-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder={placeholder}
              disabled={loading}
              rows="1"
              style={{
                '--input-focus-border': personaTheme.primaryHover,
                '--input-focus-shadow': personaTheme.focusRing
              }}
            />
            <button
              onClick={() => sendMessage()}
              disabled={loading || !input.trim()}
              className="chatbot-send-btn"
              style={{ background: chatbotGradient }}
              aria-label="Send message"
            >
              <Send size={20} />
            </button>
          </div>

          {/* Powered by */}
          <div className="chatbot-footer">
            <span>Powered by {poweredBy}</span>
          </div>
        </div>
      )}
    </>
  );
}

function createWelcomeMessages(welcomeMessage, welcomeSuggestions) {
  return [
    {
      role: 'assistant',
      content: welcomeMessage,
      timestamp: new Date(),
      suggestions: welcomeSuggestions
    }
  ];
}
