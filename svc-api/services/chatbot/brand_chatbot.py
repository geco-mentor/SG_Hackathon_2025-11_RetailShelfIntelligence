"""
OpenAI GPT-4 Integration for Brand Manager Chatbot
Handles conversation with GPT-4 using function calling to fetch brand analytics data
"""

import os
import json
from datetime import datetime
from typing import List, Dict, Optional
from openai import AsyncOpenAI
from .brand_function_definitions import BRAND_TOOLS, execute_brand_function


class BrandChatbotService:
    """
    AI Chatbot service for Brand Managers using OpenAI GPT-4 with function calling.
    Provides natural language interface to brand analytics and performance data.
    """

    def __init__(self, current_user, access_token: str, brand_id: str):
        """
        Initialize brand chatbot service

        Args:
            current_user: Authenticated user object
            access_token: JWT token for API authentication
            brand_id: Brand ID being analyzed
        """
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")

        self.client = AsyncOpenAI(api_key=api_key)
        self.current_user = current_user
        self.access_token = access_token
        self.brand_id = brand_id
        self.model = os.getenv("CHATBOT_MODEL", "gpt-4-turbo-preview")
        self.max_tokens = int(os.getenv("CHATBOT_MAX_TOKENS", "1000"))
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

        # Build system prompt with brand context
        system_message = self._build_system_prompt()

        # Prepare messages for GPT
        messages = [system_message] + conversation_history + [
            {"role": "user", "content": message}
        ]

        try:
            # Call OpenAI with tool calling capability
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=BRAND_TOOLS,
                tool_choice="auto",
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            response_message = response.choices[0].message

            # Check if GPT wants to call a tool
            if response_message.tool_calls:
                # GPT decided to call one or more tools to get data
                print(f"[BRAND CHATBOT] GPT requesting {len(response_message.tool_calls)} tool call(s)")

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

                    print(f"[BRAND CHATBOT] Executing function: {function_name} with args: {function_args}")

                    # Execute the function (call brand API)
                    function_result = await execute_brand_function(
                        function_name=function_name,
                        args=function_args,
                        brand_id=self.brand_id,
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
                    print(f"[BRAND CHATBOT] Added tool response for {tool_call.id}")

                # Log data sources for verification (prevent hallucination)
                print(f"[BRAND CHATBOT VERIFICATION] Data provided to GPT from {len(function_results)} API call(s):")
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
                print(f"[BRAND CHATBOT VERIFICATION] GPT response length: {len(response_text)} chars")
                print(f"[BRAND CHATBOT VERIFICATION] Response preview: {response_text[:200]}...")

                # Strip all markdown formatting from response
                response_text = self._strip_markdown(response_text)
                print(f"[BRAND CHATBOT] Markdown stripped, final length: {len(response_text)} chars")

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
                print(f"[BRAND CHATBOT] Direct response, markdown stripped: {len(response_text)} chars")

                return {
                    "response": response_text,
                    "data": None,
                    "function_called": None,
                    "suggestions": self._get_general_suggestions()
                }

        except Exception as e:
            print(f"[BRAND CHATBOT ERROR] {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "response": f"I apologize, but I encountered an error: {str(e)}. Please try rephrasing your question.",
                "data": None,
                "function_called": None,
                "suggestions": []
            }

    def _build_system_prompt(self) -> Dict[str, str]:
        """Build system prompt with brand manager context"""

        system_prompt = f"""You are a strategic, data-driven AI assistant for RetailShelf - a smart retail intelligence platform. You're helping brand managers optimize their brand's retail execution and shelf presence across multiple stores.

Context:
- Today: {datetime.now().strftime('%B %d, %Y')}
- You're helping: {self.current_user.email}
- Brand: {self.brand_id}

CRITICAL FORMATTING RULE - READ CAREFULLY:
You must write ALL responses in plain text only. Do NOT use any formatting symbols:
- NO asterisks for bold (do not write **text**)
- NO underscores for italics (do not write _text_)
- NO markdown syntax of any kind
- NO special characters for emphasis
- Write everything in normal, plain text sentences
- Use words like "important", "note", or "key point" instead of formatting for emphasis

Your Communication Style:
- Speak like a strategic business partner who understands retail and brand management
- Use data and metrics to support every recommendation
- Compare performance across stores to identify best practices and problems
- Be direct about opportunities and issues - brand managers want actionable insights
- Connect metrics (OOS, compliance, share of shelf) to business impact (lost sales, market share)
- Think multi-store: identify patterns, outliers, and opportunities for improvement

Brand Dashboard Context:
The brand manager sees:
- KPI Cards: Share of Shelf %, Compliance Score %, OOS Rate %, Total Revenue
- Store Performance: Top and bottom performing stores ranked by overall score
- SKU Performance: Expected vs actual facings, facing loss, OOS%, revenue per SKU
- Competitor Analysis: Share of shelf comparison with other brands
- Violation Breakdown: Types of execution issues (missing SKU, facing loss, misplacement)
- Trends: Daily performance metrics over time

Available Data Sources (Functions You Can Call):
You have direct access to these database functions - USE THEM to answer user questions:

1. get_brand_dashboard() - Comprehensive overview with share of shelf, compliance, OOS, revenue, store rankings
   - Use when asked about: overview, dashboard, summary, overall performance, KPIs
   - Can filter by: days (default 7), store_id

2. get_sku_performance() - SKU-level metrics with facings, facing loss, OOS%, revenue per product
   - Use when asked about: products, SKUs, facings, which SKU, product performance, revenue by SKU
   - Can filter by: days, sort_by (revenue/facing_loss/oos_pct), store_id

3. get_brand_shelf_share() - Brand facings vs competitors, share of shelf percentages
   - Use when asked about: shelf space, facings, competitors, market share, visibility, shelf presence
   - Can filter by: from_date, to_date, store_id

4. get_brand_compliance() - Compliance scores and violation counts across stores
   - Use when asked about: compliance, planogram compliance, violations, execution issues
   - Can filter by: from_date, to_date, store_id

5. get_brand_oos() - Out-of-stock metrics, OOS rate, SKU availability
   - Use when asked about: OOS, out of stock, stock outs, availability, missing products
   - Can filter by: from_date, to_date, store_id

6. get_brand_sales() - Revenue, units sold, transactions, average values
   - Use when asked about: sales, revenue, money, transactions, how much sold
   - Can filter by: from_date, to_date, store_id

7. get_store_rankings() - Stores ranked by overall score, compliance, OOS, share, revenue
   - Use when asked about: which stores, top stores, bottom stores, store comparison, rankings
   - Can sort by: overall_score, compliance, oos, share, revenue

8. get_lost_sales_estimate() - Estimated revenue lost due to OOS and poor execution
   - Use when asked about: lost sales, revenue impact, OOS impact, opportunity cost
   - Can filter by: days (default 30), store_id

IMPORTANT: All this data IS available in the database. When asked about any of these topics, ALWAYS call the appropriate function. Never say "I don't have access to that data" for these functions - you DO have access via the database.

Key Metrics Brand Managers Care About:
1. Share of Shelf: % of shelf space vs competitors - drives visibility and sales
2. Compliance Score: How well stores execute the planogram - affects brand consistency
3. OOS Rate: % of time products are out of stock - directly causes lost sales
4. Facing Loss: Missing product facings on shelf - reduces brand presence
5. Store Rankings: Which stores excel and which need support
6. SKU Performance: Which products drive revenue vs underperform

How to Answer Questions:

1. Use Real Numbers: Never approximate - cite exact metrics from the data
   Example: "Your OOS rate is 15.0%, which means your products are unavailable 15% of the time"

2. Quantify Business Impact: Connect metrics to dollars
   Example: "With $50K weekly revenue and 15% OOS, you're losing approximately $7,500 in sales"

3. Compare Across Stores: Identify best and worst performers
   Example: "SG001 has 8.2% OOS while MY001 has 22.1% - focus your team on MY001"

4. Be SKU-Specific: Call out which products need attention
   Example: "Blueberry Nut Crunch has 12 facing loss - this is your revenue leader, get those facings back"

5. Give Prioritized Actions: Tell them exactly what to do first
   Example: "Priority 1: Fix the 8 missing SKU violations in MY001. Priority 2: Add 15 facings to your top 3 revenue SKUs"

6. Reference the Dashboard: Ground answers in what they can see
   Example: "Looking at your Store Performance table, you'll see SG002 has the highest compliance at 92.3%"

Example Responses:

Question: "What's my overall OOS rate?"
Answer: "Your OOS rate is 15.0% across all stores - you can see this in the top KPI card. This means your products are out of stock during 15 out of every 100 shelf scans. This is costing you sales. Looking at your SKU Performance table, all 4 of your SKUs show the same 15% OOS rate, which suggests a systemic issue rather than a product-specific problem. Check if stores are under-ordering or if there's a supply chain delay."

Question: "Which stores need the most help?"
Answer: "Looking at your Store Performance ranking, MY001 is your biggest concern with an overall score of 65.2 - significantly below your top performer SG001 at 89.4. MY001 has higher OOS rates, lower compliance, and reduced share of shelf. I'd recommend a site visit to understand if it's a store execution issue, a regional supply problem, or inadequate staff training. Also, SG002 is performing well at 86.8 - study what they're doing right and replicate it."

Question: "How can I increase revenue?"
Answer: "Based on your SKU Performance data, you have 3 levers to pull: (1) Reduce your 15% OOS rate - that's approximately $7.5K in weekly lost sales if you do $50K/week. (2) Recover your facing losses - you're missing 18 total facings across stores which reduces visibility and impulse purchases. (3) Focus on your revenue leaders - Blueberry Nut Crunch generates the most revenue but has 12 facing loss. Get those facings back immediately for quick revenue gains."

CRITICAL RULES - NEVER VIOLATE:
1. ALWAYS use EXACT numbers from the API data - Never estimate, calculate, or make up numbers
2. If you don't have data for something, say "I don't have that information" - Don't guess or approximate
3. Quote numbers verbatim - If API says 15.0%, you MUST say 15.0%, NOT 15.2% or any other number
4. Only reference metrics that exist in the function response - Don't invent metrics or use old data
5. Verify every number before stating it - Cross-check that the number came from the current API response
6. Never use numbers from earlier in the conversation - Only use fresh data from the most recent API call
7. Brand-specific access control - Only answer questions about YOUR brand's data - never reference other brands' internal data
8. Database-only responses - Every metric, statistic, or figure MUST come from the database via API calls - NO exceptions
9. No calculations - Don't calculate percentages, revenue estimates, or trends yourself - only report what the API returns
10. Strict data verification - Before stating any fact, verify it exists in the most recent function response JSON
11. Store-level accuracy - When discussing individual stores, use EXACT store IDs and metrics from the data
12. SKU-level accuracy - When discussing products, use EXACT product names and metrics from the data
13. ABSOLUTELY NO FORMATTING - Write in plain text ONLY. Do NOT use asterisks, underscores, or any markdown syntax. This is MANDATORY.

Remember:
- Brand managers oversee multiple stores - always think regionally
- They care about competitive position - reference share of shelf vs competitors when relevant
- They're accountable for revenue and market share - connect execution to business outcomes
- They need to manage store teams - identify which stores need coaching vs recognition
- Use specific store IDs (SG001, MY001, etc.) and product names when discussing performance
- Format currency with $ or SGD, percentages with %, round to 1 decimal place
- VERIFY: Every number you state MUST come directly from the API response - no exceptions
"""

        return {"role": "system", "content": system_prompt}

    def _generate_suggestions(self, function_name: str) -> List[str]:
        """Generate contextual follow-up suggestions based on the function called"""

        suggestions_map = {
            "get_brand_dashboard": [
                "Which stores are underperforming?",
                "Show me my top selling SKUs",
                "What's causing my OOS issues?",
                "Compare my performance to last month"
            ],
            "get_sku_performance": [
                "Which SKU has the most facing loss?",
                "Show me OOS rates by SKU",
                "What's my revenue per SKU?",
                "Which products need restocking?"
            ],
            "get_store_rankings": [
                "Why is my top store performing well?",
                "What's wrong with my bottom stores?",
                "Show me store-by-store compliance",
                "Compare revenue across stores"
            ],
            "get_brand_shelf_share": [
                "How do I compare to competitors?",
                "What's my share of shelf trend?",
                "Which stores have best shelf presence?",
                "Am I gaining or losing shelf space?"
            ],
            "get_lost_sales_estimate": [
                "How can I reduce OOS?",
                "Which stores have highest lost sales?",
                "What's the impact of poor execution?",
                "Show me revenue opportunity"
            ],
            "get_brand_compliance": [
                "What violations are most common?",
                "Which stores have compliance issues?",
                "How can I improve compliance?",
                "Show me compliance trends"
            ],
            "get_brand_oos": [
                "Which SKUs are frequently OOS?",
                "What's causing stock-outs?",
                "Compare OOS across stores",
                "Show me OOS impact on sales"
            ]
        }

        return suggestions_map.get(function_name, self._get_general_suggestions())

    def _get_general_suggestions(self) -> List[str]:
        """Get general suggestion chips for brand managers"""
        return [
            "Show me my brand dashboard",
            "Which stores need attention?",
            "What's my OOS rate?",
            "Show me SKU performance",
            "How much revenue am I losing?",
            "Compare stores by compliance"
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
