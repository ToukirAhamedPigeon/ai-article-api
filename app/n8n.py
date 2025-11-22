import httpx
import os
from typing import Dict, Any

N8N_API_KEY = os.getenv("N8N_API_KEY")

async def send_to_n8n(webhook_url: str, payload: Dict[str, Any]) -> Dict[str, Any]:

    headers = {"Content-Type": "application/json"}
    if N8N_API_KEY:
        headers["x-api-key"] = N8N_API_KEY

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(webhook_url, json=payload, headers=headers)
            return {
                "success": r.status_code < 300,
                "status": r.status_code,
                "response": r.json() if r.is_success else r.text
            }

    except Exception as e:
        return { "success": False, "status": 0, "response": str(e) }
