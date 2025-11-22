import httpx
import os
import asyncio
import logging
from typing import Dict, Any

logger = logging.getLogger("lovable-backend")

N8N_API_KEY = os.getenv("N8N_API_KEY")

async def send_to_n8n(webhook_url: str, payload: Dict[str, Any]) -> Dict[str, Any]:

    headers = {"Content-Type": "application/json"}
    if N8N_API_KEY:
        headers["x-api-key"] = N8N_API_KEY

    retries = 2
    delay = 1

    for attempt in range(retries + 1):
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(webhook_url, json=payload, headers=headers)

                # success?
                if response.status_code < 300:
                    return {
                        "success": True,
                        "status": response.status_code,
                        "response": response.text,
                    }
                else:
                    logger.error(f"[n8n] HTTP {response.status_code}: {response.text}")

        except Exception as e:
            logger.error(f"[n8n] Request error: {e}")

        # retry
        if attempt < retries:
            logger.warning(f"[n8n] Retry {attempt+1}/{retries} after {delay}s")
            await asyncio.sleep(delay)
            delay *= 2

    return {"success": False, "status": 0, "response": "All retries failed"}
