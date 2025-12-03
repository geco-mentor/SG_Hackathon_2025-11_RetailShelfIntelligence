# AI Chatbot Setup Guide

## Overview

The RetailShelf Intelligence Platform now includes an AI-powered chatbot for store managers! The chatbot can answer questions about store KPIs, compliance, sales, and provide recommendations using natural language.

## Features

✨ **Natural Language Queries**
- "What is my current compliance score?"
- "Show me all high priority pending actions"
- "What were my sales yesterday?"
- "How does my store compare to regional average?"
- "What are my top selling products this week?"

🤖 **Powered by GPT-4 Turbo**
- Advanced reasoning and business analytics
- Function calling to fetch real-time data
- Contextual follow-up suggestions

📊 **Connected to Your Analytics**
The chatbot intelligently calls your existing API endpoints:
- `/analytics/kpis` - Performance metrics
- `/analytics/compliance` - Compliance scores
- `/sales/kpis` - Revenue and sales data
- `/sales/product-performance` - Top products
- `/analytics/regional-benchmarks` - Regional comparisons
- `/api/actions` - Action items

## Setup Instructions

### Step 1: Get OpenAI API Key

1. Go to [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Click "Create new secret key"
3. Name it "RetailShelf Chatbot"
4. Copy the API key (starts with `sk-`)

### Step 2: Configure Environment Variables

1. Navigate to the API service directory:
```bash
cd svc-api
```

2. Copy the example environment file:
```bash
cp .env.example .env
```

3. Edit `.env` file and replace `sk-your-api-key-here` with your actual OpenAI API key:
```bash
OPENAI_API_KEY=sk-your-actual-api-key-here
```

**Note:** The `.env` file is already in `.gitignore` to protect your API key from being committed to version control.

### Step 3: Restart API Service

The chatbot is already integrated! Just restart your API service:

```bash
# If using the terminal windows
# Stop the API service (Ctrl+C in its terminal)
# Then restart it:
cd /Users/abinayavelusamy/Documents/AI\ Hackathon/RetailShelf/svc-api
source venv/bin/activate
python3 main.py
```

### Step 4: Test the Chatbot

1. Open the Staff Web Dashboard: http://localhost:5173
2. Login with any user credentials
3. Look for the purple chatbot button in the bottom-right corner
4. Click it and start chatting!

## Testing

### Check Chatbot Health

```bash
curl http://localhost:8000/chatbot/health
```

Expected response:
```json
{
  "status": "healthy",
  "model": "gpt-4-turbo-preview"
}
```

### Example Test Queries

Try these questions in the chatbot:

**Compliance & Actions:**
- "What is my current compliance score?"
- "Show me all pending actions"
- "What are my high priority actions?"

**Sales & Revenue:**
- "What were my sales yesterday?"
- "Show me the top 5 products by revenue"
- "What's my average transaction value?"

**Comparative Analysis:**
- "How does my compliance compare to regional average?"
- "Am I performing better than other stores?"

**Recommendations:**
- "What should I focus on today?"
- "Which category needs the most attention?"

## Architecture

### Backend Components

**Files Created:**
```
svc-api/
├── routers/
│   └── chatbot.py                     # POST /chatbot/chat endpoint
├── services/
│   └── chatbot/
│       ├── __init__.py
│       ├── openai_client.py           # GPT-4 integration
│       └── function_definitions.py    # API endpoint mappings
├── requirements.txt                   # Added: openai==1.12.0
└── main.py                            # Updated: included chatbot router
```

**How it Works:**
1. User sends message to `/chatbot/chat`
2. OpenAI GPT-4 analyzes the question
3. GPT decides which analytics function to call (if any)
4. Function makes internal HTTP request to analytics endpoint
5. GPT receives data and formulates natural language response
6. Response sent back to user with follow-up suggestions

### Frontend Components

**Files Created:**
```
app-staff-web/
└── src/
    ├── components/
    │   └── chatbot/
    │       ├── ChatbotWidget.jsx      # Main chat UI component
    │       └── ChatbotWidget.css      # Chatbot styles
    └── pages/
        └── Dashboard.jsx              # Updated: Added <ChatbotWidget />
```

**Features:**
- Floating chat button with pulsing animation
- Expandable chat panel
- Message history with user/assistant bubbles
- Suggestion chips for follow-up questions
- Typing indicator
- Mobile responsive
- Gradient purple theme

## Cost Estimation

**OpenAI API Costs (GPT-4 Turbo):**
- Input: $0.01 per 1,000 tokens
- Output: $0.03 per 1,000 tokens
- Average conversation: ~2,000 tokens = $0.05

**Monthly Estimates:**
- 500 conversations/month = ~$25/month
- 1,000 conversations/month = ~$50/month
- 2,000 conversations/month = ~$100/month

**Free Tier:**
OpenAI provides $5 in free credits for new accounts.

## Security

✅ **Implemented:**
- JWT authentication required for all chatbot requests
- Role-based access control (store managers see only their data)
- Store IDs filtered based on user permissions
- No raw SQL queries exposed in responses

✅ **Data Privacy:**
- Conversation data sent to OpenAI API
- No sensitive data (passwords, tokens) included in prompts
- User can optionally use Azure OpenAI for data residency

## Troubleshooting

### Chatbot Button Not Appearing

**Check:**
1. Web app is running: http://localhost:5173
2. You're logged in
3. Check browser console for errors

### "Service Not Available" Error

**Solution:**
```bash
# Check if OPENAI_API_KEY is configured
cd /Users/abinayavelusamy/Documents/AI\ Hackathon/RetailShelf/svc-api
grep OPENAI_API_KEY .env

# If not found, add it:
echo "OPENAI_API_KEY=sk-your-key-here" >> .env

# Restart API
python3 main.py
```

### "Could Not Connect" Error

**Check:**
1. API service is running on port 8000
2. Check API health: `curl http://localhost:8000/health`
3. Check chatbot health: `curl http://localhost:8000/chatbot/health`

### Slow Responses

**Normal behavior:**
- GPT-4 responses take 2-5 seconds
- If data fetching is needed, may take longer
- Check internet connection

## Limitations

- Requires internet connection (calls OpenAI API)
- ~2-5 second latency per response
- Cannot modify data (read-only analytics)
- English language only

## Future Enhancements

Potential improvements:
- [ ] Conversation history persistence
- [ ] Export chat transcript feature
- [ ] Voice input (Web Speech API)
- [ ] Chart generation from queries
- [ ] Proactive insights ("Your compliance dropped 10%")
- [ ] Multi-language support
- [ ] Mobile app integration

## Support

For issues or questions:
- Check API logs: Look at the API terminal for errors
- Check browser console: Look for JavaScript errors
- Verify OpenAI API key is valid
- Check OpenAI API status: https://status.openai.com/

## Example Conversation

```
User: What's my compliance score?