"""
Function definitions for Brand Manager AI Chatbot.
These functions map to brand analytics endpoints in the RetailShelf API.
"""

import httpx
from typing import Dict, Any

# Tool definitions for Brand Manager chatbot
BRAND_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_brand_dashboard",
            "description": "Get comprehensive brand dashboard metrics including share of shelf, compliance, OOS rate, revenue, and store performance rankings",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to analyze. Defaults to 7"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store. Omit for all stores"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_sku_performance",
            "description": "Get SKU-level performance metrics showing expected facings, actual facings, facing loss, OOS percentage, and revenue for each product SKU",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days for revenue calculation. Defaults to 7"
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": ["revenue", "facing_loss", "oos_pct"],
                        "description": "Sort results by revenue, facing_loss, or oos_pct. Defaults to revenue"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_brand_shelf_share",
            "description": "Get brand share of shelf metrics showing facings and shelf space compared to competitors",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format. Optional, defaults to 30 days ago"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format. Optional, defaults to today"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_brand_compliance",
            "description": "Get brand compliance metrics showing compliance scores and violation counts across stores",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format. Optional"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format. Optional"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_brand_oos",
            "description": "Get out-of-stock metrics for the brand including OOS rate, SKU counts, and trends",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format. Optional"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format. Optional"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_brand_sales",
            "description": "Get sales metrics for the brand including revenue, units sold, transactions, and average values",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format. Optional"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format. Optional"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_store_rankings",
            "description": "Get stores ranked by various brand performance metrics like overall score, compliance, OOS rate, share of shelf, and revenue",
            "parameters": {
                "type": "object",
                "properties": {
                    "sort_by": {
                        "type": "string",
                        "enum": ["overall_score", "compliance", "oos", "share", "revenue"],
                        "description": "Sort stores by the specified metric. Defaults to overall_score"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_lost_sales_estimate",
            "description": "Estimate lost sales revenue due to out-of-stock events and poor shelf execution",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to analyze. Defaults to 30"
                    },
                    "store_id": {
                        "type": "string",
                        "description": "Optional filter by specific store"
                    }
                }
            }
        }
    }
]


async def execute_brand_function(
    function_name: str,
    args: Dict[str, Any],
    brand_id: str,
    access_token: str
) -> Dict[str, Any]:
    """
    Execute brand analytics function by calling brand API endpoints.

    Args:
        function_name: Name of the function to execute
        args: Arguments provided by GPT
        brand_id: Brand ID from the request
        access_token: JWT token for authentication

    Returns:
        Data from the brand analytics endpoint
    """

    base_url = "http://localhost:8000"
    headers = {"Authorization": f"Bearer {access_token}"}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:

            if function_name == "get_brand_dashboard":
                params = {}
                if "days" in args:
                    params["days"] = args["days"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/dashboard",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_sku_performance":
                params = {}
                if "days" in args:
                    params["days"] = args["days"]
                if "sort_by" in args:
                    params["sort_by"] = args["sort_by"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/sku-performance",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_brand_shelf_share":
                params = {}
                if "from_date" in args:
                    params["from_date"] = args["from_date"]
                if "to_date" in args:
                    params["to_date"] = args["to_date"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/shelf-share",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_brand_compliance":
                params = {}
                if "from_date" in args:
                    params["from_date"] = args["from_date"]
                if "to_date" in args:
                    params["to_date"] = args["to_date"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/compliance",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_brand_oos":
                params = {}
                if "from_date" in args:
                    params["from_date"] = args["from_date"]
                if "to_date" in args:
                    params["to_date"] = args["to_date"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/oos",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_brand_sales":
                params = {}
                if "from_date" in args:
                    params["from_date"] = args["from_date"]
                if "to_date" in args:
                    params["to_date"] = args["to_date"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/sales",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_store_rankings":
                params = {}
                if "sort_by" in args:
                    params["sort_by"] = args["sort_by"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/store-ranking",
                    params=params,
                    headers=headers
                )
                return response.json()

            elif function_name == "get_lost_sales_estimate":
                params = {}
                if "days" in args:
                    params["days"] = args["days"]
                if "store_id" in args:
                    params["store_id"] = args["store_id"]

                response = await client.get(
                    f"{base_url}/brand/{brand_id}/lost-sales",
                    params=params,
                    headers=headers
                )
                return response.json()

            else:
                return {"error": f"Unknown function: {function_name}"}

    except httpx.TimeoutException:
        return {"error": "Request timed out"}
    except Exception as e:
        print(f"[BRAND CHATBOT ERROR] Function execution failed: {str(e)}")
        return {"error": str(e)}
