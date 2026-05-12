"""
Boost analyzer: cross-references the player's farm NFTs/wearables
with the SFL.world NFT catalog to identify active boosts and
high-value missing boosts.

The actual yield math uses the pre-calculated land API multipliers
(avg values). This module handles the display/recommendation layer.
"""

import re
import logging

# Bumpkin skills that reduce crop grow time.
BUMPKIN_SKILL_SPEED: dict[str, float] = {
    "Seed Specialist": 10.0,
}

# Wearables whose boost_text is missing from the sfl.world catalog.
# Values are boost_text strings in the same format parse_boost_text() expects.
HARDCODED_WEARABLE_BOOSTS: dict[str, str] = {
    # Fruit gear
    "Fruit Picker Apron":   "+0.25 Fruit",
    "Fruit Picker Shirt":   "+0.1 Fruit",
    # Crop onesies (+0.1 flat per harvest)
    "Corn Onesie":          "+0.1 Corn",
    "Soybean Onesie":       "+0.1 Soybean",
    "Sunflower Onesie":     "+0.1 Sunflower",
    "Potato Onesie":        "+0.1 Potato",
    "Pumpkin Onesie":       "+0.1 Pumpkin",
    "Radish Onesie":        "+0.1 Radish",
    "Carrot Onesie":        "+0.1 Carrot",
    "Cauliflower Onesie":   "+0.1 Cauliflower",
    "Wheat Onesie":         "+0.1 Wheat",
    "Kale Onesie":          "+0.1 Kale",
    "Eggplant Onesie":      "+0.1 Eggplant",
    "Cabbage Onesie":       "+0.1 Cabbage",
    "Beetroot Onesie":      "+0.1 Beetroot",
    "Parsnip Onesie":       "+0.1 Parsnip",
    "Red Pepper Onesie":    "+0.1 Pepper",
    # Crop amulets (+10% per harvest — shown as % in game UI)
    "Sunflower Amulet":     "+10% Sunflower",
    "Carrot Amulet":        "+10% Carrot",
    "Potato Amulet":        "+10% Potato",
    "Beetroot Amulet":      "+10% Beetroot",
    "Amber Amulet":         "+10% Kale",
    "Wheat Amulet":         "+10% Wheat",
    "Cauliflower Amulet":   "+10% Cauliflower",
    "Parsnip Amulet":       "+10% Parsnip",
    "Radish Amulet":        "+10% Radish",
    # Other crop / resource gear
    "Mushroom Sweater":     "+0.1 Mushroom",
    "Lumberjack Shirt":     "+0.1 Wood",
    "Miner Shirt":          "+0.1 Stone",
    "Farmer Pants":         "+0.1 Crops",
    "Fishing Hat":          "+1 Fish",
    "Angler Waders":        "+0.1 Fish",
    "Banana Amulet":        "+10% Banana",
    "Apple Amulet":         "+10% Apple",
    "Orange Amulet":        "+10% Orange",
    "Blueberry Amulet":     "+10% Blueberry",
}

# Collectibles whose boost_text is missing from the catalog.
HARDCODED_COLLECTIBLE_BOOSTS: dict[str, str] = {
    "Basic Scarecrow":         "+0.2 Crops",
    "Scary Mike":              "+0.2 Crops",
    "Laurie the Chuckle Crow": "+0.2 Eggplant",
}

logger = logging.getLogger(__name__)

# ── Boost text parser ─────────────────────────────────────────────────────────

_AMOUNT_RE = re.compile(
    r'([+\-])(\d+(?:\.\d+)?)\s*(%?)\s*(.*?)(?:\n|$)', re.IGNORECASE
)
_AOE_RE = re.compile(r'Affects\s+plots?\s+around\s+\((\d+)x(\d+)\)', re.IGNORECASE)
_PCT_RE  = re.compile(r'([+\-])(\d+(?:\.\d+)?)%\s*(.*?)(?:\n|$)', re.IGNORECASE)


def parse_boost_text(text: str) -> list[dict]:
    """
    Parse a boost_text string into structured boost entries.

    Returns list of:
      {type: 'yield'|'speed'|'other', sign: '+'|'-', amount: float,
       is_pct: bool, target: str, aoe: bool, aoe_dims: (w,h)|None}
    """
    if not text:
        return []

    aoe_match = _AOE_RE.search(text)
    aoe = aoe_match is not None
    aoe_dims = (int(aoe_match.group(1)), int(aoe_match.group(2))) if aoe_match else None

    results = []
    for line in text.split("\n"):
        line = line.strip()
        if not line or line.startswith("Affects") or line.startswith("Requires"):
            continue

        # Try percent first (e.g. "-25% Crop Growth Time")
        m = _PCT_RE.match(line)
        if m:
            sign, amount, target = m.group(1), float(m.group(2)), m.group(3).strip()
            btype = "speed" if any(w in target.lower() for w in ("time", "growth", "sleep", "recovery")) else "yield"
            results.append({
                "type": btype, "sign": sign, "amount": amount,
                "is_pct": True, "target": target, "aoe": aoe, "aoe_dims": aoe_dims,
            })
            continue

        # Plain amount (e.g. "+1 Corn", "+0.5 Wood")
        m = _AMOUNT_RE.match(line)
        if m:
            sign, amount, pct_flag, target = m.group(1), float(m.group(2)), m.group(3), m.group(4).strip()
            is_pct = bool(pct_flag)
            btype = "yield"
            results.append({
                "type": btype, "sign": sign, "amount": amount,
                "is_pct": is_pct, "target": target, "aoe": aoe, "aoe_dims": aoe_dims,
            })

    return results


# ── Main analyzer ─────────────────────────────────────────────────────────────

def calculate_speed_reduction(
    active_collectibles: list[dict],
    active_wearables: list[dict],
    bumpkin_skills: dict[str, int],
) -> tuple[float, list[dict]]:
    """
    Sum all grow-time speed reductions from NFTs, wearables, and bumpkin skills.

    Returns (total_pct, breakdown) where total_pct is capped at 95 to avoid
    zero grow time, and breakdown is a list of {source, name, amount} dicts.
    """
    breakdown: list[dict] = []
    total = 0.0

    for nft in active_collectibles:
        for boost in nft.get("parsed", []):
            if boost["type"] == "speed" and boost["sign"] == "-":
                amt = boost["amount"]
                total += amt
                breakdown.append({"source": "collectible", "name": nft["name"], "amount": amt})

    for w in active_wearables:
        for boost in w.get("parsed", []):
            if boost["type"] == "speed" and boost["sign"] == "-":
                amt = boost["amount"]
                total += amt
                breakdown.append({"source": "wearable", "name": w["name"], "amount": amt})

    for skill_name, level in (bumpkin_skills or {}).items():
        if skill_name in BUMPKIN_SKILL_SPEED:
            amt = BUMPKIN_SKILL_SPEED[skill_name] * max(1, level)
            total += amt
            breakdown.append({"source": "skill", "name": skill_name, "amount": amt})

    return min(total, 95.0), breakdown


def analyze_boosts(
    farm_collectibles: dict,
    farm_wardrobe: dict,
    nft_catalog: dict,
    land_data: dict,
    bumpkin_skills: dict | None = None,
    farmhands: dict | None = None,
) -> dict:
    """
    Build a complete boost analysis for the farm.

    Args:
        farm_collectibles : {name: [{id,…}]} from farm.collectibles
        farm_wardrobe     : {slot: item_name} from farm.bumpkin.equipped
        nft_catalog       : output of fetch_nft_catalog()
        land_data         : output of fetch_land_data()
        bumpkin_skills    : {skill_name: level} from farm.bumpkin.skills
        farmhands         : {id: {equipped: {slot: name}}} from farm.farmHands

    Returns:
        {
          active_collectibles  : list of {name, boost_text, parsed, count, floor}
          active_wearables     : list of {name, boost_text, parsed, slot, floor, farmhand?}
          active_farmhands     : list of {id, wearables: [{name, slot, boost_text, parsed}]}
          missing_boosts       : list of top-value NFTs the farm doesn't have
          land_multipliers     : flat {item_lower: avg_multiplier}
          speed_reduction_pct  : total grow-time speed reduction %
          speed_breakdown      : [{source, name, amount}]
          summary              : {total_active, best_crop_mult, best_resource_mult}
        }
    """
    # Build lookup dicts from catalog
    coll_by_name = {
        item["name"]: item
        for item in nft_catalog.get("collectibles", [])
        if item.get("name")
    }
    wear_by_name = {
        item["name"]: item
        for item in nft_catalog.get("wearables", [])
        if item.get("name")
    }

    # Equipped wearables set (values of the equipped dict)
    equipped_names: set[str] = set(farm_wardrobe.values()) if isinstance(farm_wardrobe, dict) else set()

    # ── Active collectibles ──
    active_collectibles = []
    for name, instances in farm_collectibles.items():
        count = len(instances) if isinstance(instances, (list, dict)) else 1
        catalog_entry = coll_by_name.get(name, {})
        boost_text = (catalog_entry.get("boost_text", "")
                      or HARDCODED_COLLECTIBLE_BOOSTS.get(name, ""))
        if not boost_text:
            continue
        active_collectibles.append({
            "name":       name,
            "count":      count,
            "boost_text": boost_text,
            "parsed":     parse_boost_text(boost_text),
            "floor":      catalog_entry.get("floor", 0),
            "collection": "collectible",
        })
    active_collectibles.sort(key=lambda x: x["floor"], reverse=True)

    # ── Active wearables (main bumpkin) ──
    active_wearables = []
    for slot, name in (farm_wardrobe.items() if isinstance(farm_wardrobe, dict) else []):
        catalog_entry = wear_by_name.get(name, {})
        boost_text = (catalog_entry.get("boost_text", "")
                      or HARDCODED_WEARABLE_BOOSTS.get(name, ""))
        if not boost_text:
            continue
        active_wearables.append({
            "name":       name,
            "slot":       slot,
            "boost_text": boost_text,
            "parsed":     parse_boost_text(boost_text),
            "floor":      catalog_entry.get("floor", 0),
            "collection": "wearable",
            "farmhand":   None,
        })
    active_wearables.sort(key=lambda x: x["floor"], reverse=True)

    # ── Farmhand wearables ──
    active_farmhands = []
    for fh_id, fh_data in sorted((farmhands or {}).items(), key=lambda t: int(t[0]) if t[0].isdigit() else 0):
        equipped = fh_data.get("equipped", {})
        fh_wearables = []
        for slot, name in equipped.items():
            catalog_entry = wear_by_name.get(name, {})
            boost_text = (catalog_entry.get("boost_text", "")
                          or HARDCODED_WEARABLE_BOOSTS.get(name, ""))
            fh_wearables.append({
                "name":       name,
                "slot":       slot,
                "boost_text": boost_text,
                "parsed":     parse_boost_text(boost_text),
                "floor":      catalog_entry.get("floor", 0),
            })
            if boost_text:
                active_wearables.append({
                    "name":       name,
                    "slot":       slot,
                    "boost_text": boost_text,
                    "parsed":     parse_boost_text(boost_text),
                    "floor":      catalog_entry.get("floor", 0),
                    "collection": "wearable",
                    "farmhand":   fh_id,
                })
        active_farmhands.append({
            "id":        fh_id,
            "wearables": sorted(fh_wearables, key=lambda w: w["slot"]),
        })

    # ── Missing boosts (top-value boosted NFTs the farm doesn't own) ──
    owned_names = set(farm_collectibles.keys()) | equipped_names
    missing = []
    for item in nft_catalog.get("collectibles", []):
        if not item.get("have_boost") or not item.get("name"):
            continue
        if item["name"] in owned_names:
            continue
        floor = item.get("floor", 0)
        if floor <= 0:
            continue
        missing.append({
            "name":       item["name"],
            "boost_text": item.get("boost_text", ""),
            "parsed":     parse_boost_text(item.get("boost_text", "")),
            "floor":      floor,
            "collection": "collectible",
        })
    # Sort by floor price descending (most impactful = expensive ones first)
    missing.sort(key=lambda x: x["floor"], reverse=True)
    # Keep only the top 20 most impactful
    missing_boosts = missing[:20]

    # ── Flatten land multipliers ──
    land_multipliers: dict[str, float] = {}
    for category, items in land_data.items():
        if not isinstance(items, dict):
            continue
        for item_name, mults in items.items():
            if isinstance(mults, dict):
                land_multipliers[item_name.lower()] = mults.get("avg", 1.0)

    # ── Summary stats ──
    crop_mults = {k: v for k, v in land_multipliers.items()
                  if k in _CROP_NAMES}
    resource_mults = {k: v for k, v in land_multipliers.items()
                      if k in _RESOURCE_NAMES}

    best_crop = max(crop_mults.values(), default=1.0)
    best_res  = max(resource_mults.values(), default=1.0)

    # ── Speed reduction ──
    speed_pct, speed_breakdown = calculate_speed_reduction(
        active_collectibles, active_wearables, bumpkin_skills or {}
    )

    # count only wearables with boosts from all sources
    boosted_wearables_count = sum(1 for w in active_wearables if w.get("boost_text"))

    summary = {
        "total_active":         len(active_collectibles) + boosted_wearables_count,
        "boosted_collectibles": len(active_collectibles),
        "boosted_wearables":    boosted_wearables_count,
        "best_crop_mult":       round(best_crop, 3),
        "best_resource_mult":   round(best_res, 3),
        "crop_multipliers":     {k: round(v, 3) for k, v in crop_mults.items()},
        "resource_multipliers": {k: round(v, 3) for k, v in resource_mults.items()},
        "speed_reduction_pct":  round(speed_pct, 1),
    }

    return {
        "active_collectibles": active_collectibles,
        "active_wearables":    active_wearables,
        "active_farmhands":    active_farmhands,
        "missing_boosts":      missing_boosts,
        "land_multipliers":    land_multipliers,
        "speed_reduction_pct": round(speed_pct, 1),
        "speed_breakdown":     speed_breakdown,
        "summary":             summary,
    }


_CROP_NAMES = {
    "sunflower", "potato", "pumpkin", "carrot", "cabbage", "beetroot",
    "cauliflower", "parsnip", "eggplant", "corn", "radish", "wheat",
    "kale", "soybean", "artichoke", "turnip", "onion", "zucchini",
    "barley", "broccoli", "rice", "rhubarb", "yam", "pepper",
    "blueberry", "orange", "apple", "banana", "grape", "olive",
    "lemon", "tomato",
}
_RESOURCE_NAMES = {"wood", "stone", "iron", "gold", "crimstone", "sunstone", "oil"}
