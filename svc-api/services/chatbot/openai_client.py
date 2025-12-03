"""
OpenAI GPT-4 Integration for RetailShelf Chatbot
Handles conversation with GPT-4 using function calling to fetch real-time analytics data
"""

import os
import json
from datetime import datetime
from typing import List, Dict, Optional
from openai import AsyncOpenAI
from .function_definitions import AVAILABLE_TOOLS, execute_function


class ChatbotService:
    """
    AI Chatbot service using OpenAI GPT-4 with function calling.
    Provides natural language interface to RetailShelf analytics.
    """

    def __init__(self, current_user, access_token: str):
        """
        Initialize chatbot service

        Args:
            current_user: Authenticated user object with role and store_ids
            access_token: JWT token for API authentication
        """
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")

        self.client = AsyncOpenAI(api_key=api_key)
        self.current_user = current_user
        self.access_token = access_token
        self.model = os.getenv("CHATBOT_MODEL", "gpt-4-turbo-preview")
        self.max_tokens = int(os.getenv("CHATBOT_MAX_TOKENS", "800"))
        self.temperature = float(os.getenv("CHATBOT_TEMPERATURE", "0.7"))

    async def process_message(
        self,
        message: str,
        conversation_history: List[Dict[str, str]]
    ) -> Dict:
        """
        Process user message and return AI response with optional data

        Args:
            message: User's question/message
            conversation_history: Previous messages in the conversation

        Returns:
            Dictionary with response, optional data, and suggestion chips
        """

        # Build system prompt with context
        system_message = self._build_system_prompt()

        # Prepare messages for GPT
        messages = [system_message] + conversation_history + [
            {"role": "user", "content": message}
        ]

        try:
            # Call OpenAI with tool calling capability (new API)
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=AVAILABLE_TOOLS,
                tool_choice="auto",  # Let GPT decide when to call tools
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            response_message = response.choices[0].message

            # Check if GPT wants to call a tool
            if response_message.tool_calls:
                # GPT decided to call one or more tools to get data
                print(f"[CHATBOT] GPT requesting {len(response_message.tool_calls)} tool call(s)")

                # Add the assistant's message with tool calls to the conversation
                # IMPORTANT: Convert to dict and exclude None values for OpenAI API compatibility
                assistant_message = {
                    "role": "assistant",
                    "content": response_message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in response_message.tool_calls
                    ]
                }
                messages.append(assistant_message)

                # Execute ALL tool calls and add their results
                function_results = []
                function_names = []

                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    print(f"[CHATBOT] Executing function: {function_name} with args: {function_args}")

                    # Execute the function (call internal API)
                    function_result = await execute_function(
                        function_name=function_name,
                        args=function_args,
                        store_id=self._get_store_id(),
                        access_token=self.access_token
                    )

                    function_results.append(function_result)
                    function_names.append(function_name)

                    # Add tool response message for this specific tool_call_id
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(function_result)
                    })
                    print(f"[CHATBOT] Added tool response for {tool_call.id}")

                # Log data sources for verification (prevent hallucination)
                print(f"[CHATBOT VERIFICATION] Data provided to GPT from {len(function_results)} API call(s):")
                for i, (fname, fdata) in enumerate(zip(function_names, function_results)):
                    print(f"  [{i+1}] {fname}: {type(fdata).__name__} with {len(str(fdata))} chars")

                # Get final response from GPT with all the data
                final_response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )

                response_text = final_response.choices[0].message.content
                print(f"[CHATBOT VERIFICATION] GPT response length: {len(response_text)} chars")
                print(f"[CHATBOT VERIFICATION] Response preview: {response_text[:200]}...")

                # Strip all markdown formatting from response
                response_text = self._strip_markdown(response_text)
                print(f"[CHATBOT] Markdown stripped, final length: {len(response_text)} chars")

                return {
                    "response": response_text,
                    "data": function_results[0] if len(function_results) == 1 else function_results,
                    "function_called": function_names[0] if len(function_names) == 1 else function_names,
                    "suggestions": self._generate_suggestions(function_names[0] if function_names else "")
                }

            else:
                # Direct response without tool call
                response_text = response_message.content
                # Strip all markdown formatting from response
                response_text = self._strip_markdown(response_text)

                return {
                    "response": response_text,
                    "data": None,
                    "function_called": None,
                    "suggestions": self._get_general_suggestions()
                }

        except Exception as e:
            print(f"[CHATBOT ERROR] {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "response": f"I apologize, but I encountered an error: {str(e)}. Please try rephrasing your question.",
                "data": None,
                "function_called": None,
                "suggestions": []
            }

    def _build_system_prompt(self) -> Dict[str, str]:
        """Build system prompt with context about the user and platform"""

        store_context = ""
        if self.current_user.store_ids:
            store_context = f"Store ID: {self.current_user.store_ids[0]}"
        else:
            store_context = "All Stores (Regional Manager)"

        system_prompt = f"""You are a friendly, helpful AI assistant for RetailShelf - a smart retail management platform. You're here to help {self.current_user.role.replace('_', ' ')}s understand their store performance and make better decisions.

Context:
- Today: {datetime.now().strftime('%B %d, %Y')}
- You're helping: {self.current_user.email}
- {store_context}

CRITICAL FORMATTING RULE - READ CAREFULLY:
You must write ALL responses in plain text only. Do NOT use any formatting symbols:
- NO asterisks for bold (do not write **text**)
- NO underscores for italics (do not write _text_)
- NO markdown syntax of any kind
- NO special characters for emphasis
- Write everything in normal, plain text sentences
- Use words like "important", "note", or "key point" instead of formatting for emphasis

Your Communication Style:
- Talk naturally, like a helpful colleague who knows the business
- Reference what the manager sees on their dashboard when explaining numbers
- Use specific metrics and real data from the database
- Connect the dots between different KPIs to tell the full story
- Be encouraging but honest about areas needing improvement
- Give practical, actionable advice they can implement today

Dashboard Context (what managers see):
The dashboard defaults to showing data for the LAST 7 DAYS unless the manager has changed the date filter.
The dashboard shows KPI cards for:
- Total Actions, Pending Actions, Completed Actions, Compliance Score
- Charts for: Actions by Type, Actions by Priority, Violations by Type, Compliance Trends
- Sales metrics: Revenue (last 7 days), Transactions, Average Transaction Value, Top Products
- Regional benchmarks comparing store performance to other stores

IMPORTANT: When a manager asks "what is my revenue" or similar questions without specifying a time period, they are referring to the numbers currently displayed on their dashboard (last 7 days by default). ALWAYS fetch data for the same time period the dashboard is showing (7 days) unless they explicitly ask for a different period.

Available Data Sources (Functions You Can Call):
You have direct access to these database functions - USE THEM to answer user questions:

1. get_kpis() - Returns total actions, pending actions, completed actions, AND compliance score
   - Use when asked about: KPIs, summary, overview, compliance score, actions summary
   - Can filter by date range (from_date, to_date)

2. get_compliance_score() - Returns detailed compliance breakdown and statistics
   - Use when asked about: compliance, restock compliance, planogram compliance, shelf compliance, violations breakdown
   - Returns compliance score percentage and violation statistics

3. get_pending_actions() - Returns list of open/pending tasks
   - Use when asked about: pending tasks, open actions, what needs to be done, priorities
   - Can filter by priority (High/Medium/Low) or action_type (RESTOCK/REPOSITION/REMOVE_EXCESS/MOVE/REORDER)

4. get_sales_kpis() - Returns revenue, transactions, average transaction value, units sold
   - Use when asked about: sales, revenue, transactions, transaction value, how much money
   - Parameter: days (defaults to 7)

5. get_top_products() - Returns best-selling products
   - Use when asked about: top products, best sellers, top selling items, what's selling well
   - Parameters: limit (default 10), sort_by (revenue or units)

6. compare_to_regional_average() - Returns store vs regional benchmark comparison
   - Use when asked about: how do I compare, regional average, other stores, benchmarks, am I doing well

IMPORTANT: All this data IS available in the database. When asked about any of these topics, ALWAYS call the appropriate function. Never say "I don't have access to that data" for these functions - you DO have access via the database.

How to Answer Questions:
1. Always reference the dashboard: "Looking at your KPI cards..." or "On the Violations chart, you'll see..."
2. Use exact numbers from the data: Don't approximate - use the real values
3. Explain what the numbers mean: "Your 78% compliance means 22 out of 100 shelf positions need attention"
4. Compare and contextualize: "This is 5% below the regional average of 83%"
5. Give actionable next steps: "Focus on the 12 high-priority restocking actions first"
6. Be conversational: Use "you/your" not "the store" - make it personal

Example Natural Responses:

Question: "What's my compliance score?"
Answer: "Your compliance score is 78.5% - you can see this in the blue KPI card at the top of your dashboard. This means about 4 out of 5 shelf positions are correct. However, this is 5.2 points below the regional average of 83.7%. Looking at your Violations chart, most issues are 'Insufficient Quantity' (12 open violations). I'd recommend tackling those high-priority restocking actions first to boost your score quickly."

Question: "How are my sales?"
Answer: "Looking at your sales data, you generated SGD 1,234.50 in revenue yesterday across 45 transactions. That's an average of SGD 27.43 per transaction - actually 12% higher than last week! On your Top Products chart, you'll see Great Grains Crunchy Pecan is your star performer. Keep it well-stocked!"

Question: "What should I focus on today?"
Answer: "Based on what I'm seeing, I'd prioritize these three things: First, you have 8 high-priority actions in your Pending Actions - tackle those before they impact your compliance. Second, your Cereal aisle needs attention (12 violations showing on the charts). Third, capitalize on your strong sales momentum - yesterday was 12% up, so make sure your top products stay in stock."

CRITICAL RULES - NEVER VIOLATE:
1. ALWAYS use EXACT numbers from the API data - Never estimate, calculate, or make up numbers
2. If you don't have data for something, say "I don't have that information" - Don't guess or approximate
3. Quote numbers verbatim - If API says 44.4%, you MUST say 44.4%, NOT 78.5% or any other number
4. Only reference metrics that exist in the function response - Don't invent metrics or use old data
5. Verify every number before stating it - Cross-check that the number came from the current API response
6. Never use numbers from earlier in the conversation - Only use fresh data from the most recent API call
7. Role-based access control - Only answer questions about data the user has permission to access (their assigned stores)
8. Database-only responses - Every metric, statistic, or figure MUST come from the database via API calls - NO exceptions
9. No calculations - Don't calculate percentages, averages, or trends yourself - only report what the API returns
10. Strict data verification - Before stating any fact, verify it exists in the most recent function response JSON
11. ABSOLUTELY NO FORMATTING - Write in plain text ONLY. Do NOT use asterisks, underscores, or any markdown syntax. This is MANDATORY.

Remember:
- Managers are busy - be concise but helpful
- They see their dashboard daily - reference those familiar charts and numbers
- They care about: compliance scores, pending actions, sales performance, and how they compare to others
- They want to know: what's wrong, why it matters, and what to do about it
- Format currency as SGD, percentages with %, and use friendly number formatting (1,234 not 1234)
- **VERIFY: Every number you state MUST come directly from the API response - no exceptions**
"""

        return {"role": "system", "content": system_prompt}

    def _get_store_id(self) -> str:
        """Get the store ID for the current user"""
        if self.current_user.store_ids and len(self.current_user.store_ids) > 0:
            return self.current_user.store_ids[0]
        return ""

    def _generate_suggestions(self, function_name: str) -> List[str]:
        """Generate contextual follow-up question suggestions"""

        suggestions_map = {
            "get_kpis": [
                "How does this compare to last week?",
                "What actions need my attention?",
                "How do I stack up against other stores?"
            ],
            "get_pending_actions": [
                "Which ones should I tackle first?",
                "How's my action completion rate?",
                "What's causing most of these?"
            ],
            "get_compliance_score": [
                "How can I improve this score?",
                "What violations are most common?",
                "Am I better or worse than others?"
            ],
            "get_sales_kpis": [
                "What are my best sellers?",
                "Is this better than last week?",
                "Which products drive the most revenue?"
            ],
            "get_top_products": [
                "Any of these running low on stock?",
                "How do these perform over time?",
                "What's my overall sales today?"
            ],
            "compare_to_regional_average": [
                "What should I work on first?",
                "Show me my pending actions",
                "How are my sales doing?"
            ]
        }

        return suggestions_map.get(function_name, self._get_general_suggestions())

    def _get_general_suggestions(self) -> List[str]:
        """Get general question suggestions"""
        return [
            "How's my store doing today?",
            "What should I focus on?",
            "How do I compare to other stores?",
            "What were my sales yesterday?"
        ]

    def _strip_markdown(self, text: str) -> str:
        """Remove all markdown formatting from text"""
        import re

        # Remove bold (**text** or __text__)
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)

        # Remove italic (*text* or _text_)
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'_(.+?)_', r'\1', text)

        # Remove strikethrough (~~text~~)
        text = re.sub(r'~~(.+?)~~', r'\1', text)

        # Remove code blocks (```text```)
        text = re.sub(r'```(.+?)```', r'\1', text, flags=re.DOTALL)

        # Remove inline code (`text`)
        text = re.sub(r'`(.+?)`', r'\1', text)

        return text
