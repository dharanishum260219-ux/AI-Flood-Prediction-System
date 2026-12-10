"""Small timeout-bound client for the public Open-Meteo endpoints."""
import httpx
import ssl
import truststore
from fastapi import HTTPException

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

async def fetch_json(url: str, params: dict) -> dict:
    try:
        ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        async with httpx.AsyncClient(timeout=8.0, verify=ssl_context) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
    except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"Open-Meteo is unavailable ({type(exc).__name__}).") from exc
    if not isinstance(data, dict) or data.get("error"):
        raise HTTPException(status_code=503, detail="Open-Meteo returned an unavailable response.")
    return data
