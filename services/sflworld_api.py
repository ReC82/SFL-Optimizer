"""
SFL.world API client.

Endpoints used:
  GET /api/v1/prices          → P2P marketplace prices
  GET /api/v1.1/exchange      → SFL/USD + gem bundle prices
  GET /api/v1/land/{farm_id}  → Per-farm yield multipliers (min/max/avg, AOE-aware)
  GET /api/v1/nfts            → Full NFT catalog with boost descriptions

All endpoints require a browser User-Agent (otherwise HTTP 403).
Cache TTL: 15 minutes for prices/exchange, 1 hour for nft catalog.
"""

import logging
import time
import requests

logger = logging.getLogger(__name__)

_BASE = "https://sfl.world"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}
_TIMEOUT = 10

# Per-endpoint caches: {key: (timestamp, data)}
_caches: dict[str, tuple[float, object]] = {}
_TTL = {
    "prices":   900,   # 15 min
    "exchange": 900,   # 15 min
    "nfts":     3600,  # 1 hour
    "land":     600,   # 10 min
}


class SFLWorldError(Exception):
    pass


def _get(path: str, cache_key: str) -> dict:
    ttl = _TTL.get(cache_key, 900)
    if cache_key in _caches:
        ts, data = _caches[cache_key]
        if time.time() - ts < ttl:
            return data

    try:
        resp = requests.get(_BASE + path, headers=_HEADERS, timeout=_TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise SFLWorldError(f"Réseau : {exc}") from exc

    if resp.status_code == 429:
        raise SFLWorldError("Rate limit SFL.world (HTTP 429).")
    if not resp.ok:
        raise SFLWorldError(f"SFL.world HTTP {resp.status_code}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise SFLWorldError("Réponse JSON invalide") from exc

    _caches[cache_key] = (time.time(), data)
    return data


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_live_prices(force: bool = False) -> dict[str, float]:
    """
    Returns flat {item_name: price_sfl} for all items with active P2P listings.
    """
    if force:
        _caches.pop("prices", None)
    payload = _get("/api/v1/prices", "prices")
    raw = payload.get("data", {}).get("p2p", {})
    prices = {k: float(v) for k, v in raw.items() if v and float(v) > 0}
    logger.info("SFL.world prices: %d items (%s)", len(prices), payload.get("updated_text", ""))
    return prices


def fetch_exchange_rates() -> dict:
    """
    Returns exchange data including gem bundle prices.

    Key fields:
      sfl_usd            : SFL price in USD
      gem_value_sfl      : SFL per gem (100-gem bundle — standard retail price)
      gem_bundles        : list of {gems, usd, sfl_per_gem}
    """
    data = _get("/api/v1.1/exchange", "exchange")

    sfl_usd: float = data.get("sfl", {}).get("usd", 0)

    bundles = []
    for bundle in data.get("gems", {}).values():
        bundles.append({
            "gems":        bundle["gem"],
            "usd":         bundle["usd"],
            "sfl_per_gem": bundle["sfl1"],  # SFL per individual gem in this bundle
            "total_sfl":   bundle["sfl"],
        })
    bundles.sort(key=lambda b: b["gems"])

    # Use the 100-gem bundle as the reference (most common small purchase)
    gem_value_sfl = bundles[0]["sfl_per_gem"] if bundles else None

    return {
        "sfl_usd":       sfl_usd,
        "gem_value_sfl": gem_value_sfl,
        "gem_bundles":   bundles,
    }


def fetch_land_data(farm_id: int | str) -> dict:
    """
    Returns yield multipliers for a specific farm.

    Structure:
      {
        "crops":      {"sunflower": {"min": X, "max": Y, "avg": Z}, ...},
        "fruits":     {"blueberry": {...}, ...},
        "resources":  {"wood": {...}, ...},
        "greenhouse": {"grape": {...}, ...},
        "animals":    {...},
      }

    The "avg" value is the effective average yield multiplier for that farm,
    already accounting for AOE NFT placement (beds in range vs total beds).
    avg=1.0 means no boosts; avg=3.5 means 3.5× average yield.
    """
    cache_key = f"land_{farm_id}"
    _TTL[cache_key] = 600
    data = _get(f"/api/v1/land/{farm_id}", cache_key)
    logger.info("SFL.world land data for farm %s: categories=%s", farm_id, list(data.keys()))
    return data


def fetch_nft_catalog() -> dict:
    """
    Returns the full NFT catalog split by collection.

    Structure:
      {
        "collectibles": [{id, name, floor, supply, have_boost, boost_text}, ...],
        "wearables":    [{id, name, floor, supply, have_boost, boost_text}, ...],
      }

    Only items with have_boost=1 are relevant for boost analysis.
    """
    data = _get("/api/v1/nfts", "nfts")
    return {
        "collectibles": data.get("collectibles", []),
        "wearables":    data.get("wearables", []),
    }


def get_cache_age_seconds(key: str = "prices") -> float | None:
    if key not in _caches:
        return None
    return time.time() - _caches[key][0]
