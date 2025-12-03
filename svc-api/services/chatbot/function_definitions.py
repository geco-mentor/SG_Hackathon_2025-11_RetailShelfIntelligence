"""
Function definitions for OpenAI function calling.
These functions map to existing analytics endpoints in the RetailShelf API.
"""

import httpx
from typing import Dict, Any
import os

# Tool definitions that GPT can call (new tools format)
AVAILABLE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_kpis",
            "description": "Get key performance indicators including total actions, pending actions, completed actions, compliance score (same as dashboard KPI card), restock compliance, and planogram compliance for a specific date range",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format. Optional, defaults to 7 days ago"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format. Optional, defaults to today"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_pending_actions",
            "description": "Get list of pending or open actions that need to be resolved, optionally filtered by priority or type",
            "parameters": {
                "type": "object",
                "properties": {
                    "priority": {
                        "type": "string",
                        "enum": ["High", "Medium", "Low"],
                        "description": "Filter by priority level. Optional"
                    },
                    "action_type": {
                        "type": "string",
                        "enum": ["RESTOCK", "REPOSITION", "REMOVE_EXCESS", "MOVE", "REORDER"],
                        "description": "Filter by action type. Optional"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_compliance_score",
            "description": "Get current compliance score (same as dashboard KPI card), restock compliance, planogram compliance, and action statistics. Returns the exact compliance percentage shown on the dashboard.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_kpis",
            "description": "Get sales metrics including total revenue, number of transactions, average transaction value, and units sold",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to analyze. Defaults to 7"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_top_products",
            "description": "Get top performing products ranked by revenue or units sold",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of products to return. Defaults to 10"
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": ["revenue", "units"],
                        "description": "Sort by revenue or units sold. Defaults to revenue"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "compare_to_regional_average",
            "description": "Compare store performance metrics to regional average including compliance score, action completion rate, and average resolution time. Defaults to last 7 days to match dashboard.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to analyze. Defaults to 7 to match dashboard"
                    }
                }
            }
        }
    }
]


async def execute_function(
    function_name: str,
    args: Dict[str, Any],
    store_id: str,
    access_token: str
) -> Dict[str, Any]:
    """
    Execute the called function by making internal HTTP requests to analytics endpoints.

    Args:
        function_name: Name of the function to execute
        args: Arguments provided by GPT
        store_id: Store ID from authenticated user
        access_token: JWT token for authentication

    Returns:
        Data from the analytics endpoint
    """

    base_url = "http://localhost:8000"  # Internal API base URL
    headers = {"Authorization": f"Bearer {access_token}"}

    try:
        async with httpx.AsyncClient() as client:

            if function_name == "get_kpis":
                # Call /analytics/kpis
                params = {"store_id": store_id}
                if "from_date" in args:
                    params["from_date"] = args["from_date"]
                if "to_date" in args:
                    params["to_date"] = args["to_date"]

                response = await client.get(
                    f"{base_url}/analytics/kpis",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_pending_actions":
                # Call /api/actions with status=OPEN
                params = {
                    "store_id": store_id,
                    "status": "OPEN"
                }
                if "priority" in args:
                    params["priority"] = args["priority"]
                if "action_type" in args:
                    params["action_type"] = args["action_type"]

                response = await client.get(
                    f"{base_url}/api/actions",
                    params=params,
                    headers=headers
                )
                data = response.json()

                # Return summary for GPT
                return {
                    "total_pending": len(data),
                    "actions": data[:10]  # Limit to first 10 for context
                }

            elif function_name == "get_compliance_score":
                # Call /actions/compliance - the single source of truth for all compliance metrics
                # Returns the SAME compliance score shown on dashboard KPI cards
                params = {"store_id": store_id}
                response = await client.get(
                    f"{base_url}/actions/compliance",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_sales_kpis":
                # Call /sales/kpis
                # The API expects start_date and end_date, not days
                # Convert days parameter to date range
                from datetime import datetime, timedelta

                params = {}
                if store_id:
                    params["store_ids"] = store_id

                # Default to 7 days to match dashboard
                days = args.get("days", 7)
                end_date = datetime.now()
                start_date = end_date - timedelta(days=days)

                params["start_date"] = start_date.strftime('%Y-%m-%d')
                params["end_date"] = end_date.strftime('%Y-%m-%d')

                response = await client.get(
                    f"{base_url}/sales/kpis",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_top_products":
                # Call /sales/product-performance
                params = {"store_id": store_id}
                if "limit" in args:
                    params["limit"] = args["limit"]
                if "sort_by" in args:
                    params["sort_by"] = args["sort_by"]

                response = await client.get(
                    f"{base_url}/sales/product-performance",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "compare_to_regional_average":
                # Call /analytics/regional-benchmarks
                # Default to 7 days to match dashboard
                from datetime import datetime, timedelta

                days = args.get("days", 7)
                end_date = datetime.now()
                start_date = end_date - timedelta(days=days)

                params = {
                    "store_id": store_id,
                    "from_date": start_date.strftime('%Y-%m-%d'),
                    "to_date": end_date.strftime('%Y-%m-%d')
                }

                response = await client.get(
                    f"{base_url}/analytics/regional-benchmarks",
                    params=params,
                    headers=headers
                )
                return response.json()

            else:
                return {"error": f"Unknown function: {function_name}"}

    except Exception as e:
        return {"error": str(e)}
