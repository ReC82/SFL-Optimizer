"""
Sunflower Land Offchain API client.

Official docs: https://github.com/sunflower-land/sunflower-land/blob/main/docs/OFFCHAIN_API.md
Base URL: https://api.sunflower-land.com
Rate limit: 15s between batch requests (HTTP 429 if exceeded).
"""

import logging
import requests
from config import Config

logger = logging.getLogger(__name__)


class SFLAPIError(Exception):
    """Raised when the SFL API returns an error response."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _get_headers() -> dict:
    """Build request headers with the API key from environment."""
    if not Config.API_KEY:
        raise SFLAPIError("API_KEY is not configured. Check your .env file.")
    return {"x-api-key": Config.API_KEY}


def get_farm(farm_id: int | str) -> dict:
    """
    Fetch a single farm by its ID or NFT ID.

    Endpoint: GET /community/farms/{id}

    Returns the raw farm dict:
        {
            "id": int,
            "nft_id": int | None,
            "farm": { "balance": str, "inventory": {...}, ... }
        }

    Raises SFLAPIError on any non-200 response or network failure.
    """
    url = f"{Config.SFL_API_BASE_URL}/community/farms/{farm_id}"
    logger.info("Fetching farm %s from %s", farm_id, url)

    try:
        response = requests.get(
            url,
            headers=_get_headers(),
            timeout=Config.API_TIMEOUT,
        )
    except requests.exceptions.ConnectionError as exc:
        raise SFLAPIError("Network error: could not reach the SFL API.") from exc
    except requests.exceptions.Timeout:
        raise SFLAPIError(
            f"Request timed out after {Config.API_TIMEOUT}s. The SFL API may be slow."
        )

    if response.status_code == 404:
        raise SFLAPIError(f"Farm #{farm_id} not found.", status_code=404)

    if response.status_code == 429:
        raise SFLAPIError(
            "Rate limit reached (HTTP 429). Please wait 15 seconds before retrying.",
            status_code=429,
        )

    if response.status_code == 401 or response.status_code == 403:
        raise SFLAPIError(
            "Invalid or missing API key (HTTP %d)." % response.status_code,
            status_code=response.status_code,
        )

    if not response.ok:
        raise SFLAPIError(
            f"SFL API error: HTTP {response.status_code}",
            status_code=response.status_code,
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise SFLAPIError("Invalid JSON in API response.") from exc

    logger.info("Farm %s fetched successfully.", farm_id)
    return data


def get_farms(cursor: str | None = None, limit: int = 100) -> dict:
    """
    Fetch a paginated batch of farms.

    Endpoint: GET /community/farms?cursor=...&limit=...
    Max limit: 500. Use next_cursor from the response to paginate.

    Returns:
        {
            "next_cursor": str | None,
            "farms": [ { "id": int, "nft_id": int, "farm": {...} }, ... ]
        }
    """
    params: dict = {"limit": min(limit, 500)}
    if cursor:
        params["cursor"] = cursor

    url = f"{Config.SFL_API_BASE_URL}/community/farms"
    logger.info("Fetching farms batch (cursor=%s, limit=%d)", cursor, limit)

    try:
        response = requests.get(
            url,
            headers=_get_headers(),
            params=params,
            timeout=Config.API_TIMEOUT,
        )
    except requests.exceptions.ConnectionError as exc:
        raise SFLAPIError("Network error: could not reach the SFL API.") from exc
    except requests.exceptions.Timeout:
        raise SFLAPIError(
            f"Request timed out after {Config.API_TIMEOUT}s."
        )

    if response.status_code == 429:
        raise SFLAPIError("Rate limit reached (HTTP 429). Wait 15s.", status_code=429)

    if not response.ok:
        raise SFLAPIError(
            f"SFL API error: HTTP {response.status_code}",
            status_code=response.status_code,
        )

    return response.json()
