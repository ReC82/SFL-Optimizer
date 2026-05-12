"""
Rule-based recommendation engine.

Each rule receives the analyzed farm dict and appends to a list of
recommendations. New rules can be added freely without touching the router.
"""

from typing import Callable

# Each rule is a function: (analysis: dict) -> list[dict]
# A recommendation dict: { "category": str, "level": "tip"|"warning"|"boost", "message": str }
_RULES: list[Callable[[dict], list[dict]]] = []


def register(fn: Callable) -> Callable:
    _RULES.append(fn)
    return fn


def build_recommendations(analysis: dict) -> list[dict]:
    """Run all registered rules and return the full recommendation list."""
    results = []
    for rule in _RULES:
        results.extend(rule(analysis))
    return results


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

@register
def rule_empty_crop_plots(analysis: dict) -> list[dict]:
    crops = analysis.get("crops", {})
    empty = crops.get("empty", 0)
    if empty >= 3:
        return [{
            "category": "Crops",
            "level": "warning",
            "message": (
                f"You have {empty} empty crop plot(s). "
                "Plant fast-growing crops like Sunflowers or Potatoes to keep SFL flowing."
            ),
        }]
    return []


@register
def rule_no_composter(analysis: dict) -> list[dict]:
    buildings = analysis.get("buildings", {})
    composters = ["Compost Bin", "Turbo Composter", "Premium Composter"]
    has_composter = any(buildings.get(c, 0) > 0 for c in composters)
    if not has_composter:
        return [{
            "category": "Buildings",
            "level": "tip",
            "message": (
                "No composter found. A Compost Bin produces free fertilizer "
                "(Sprout Mix / Fruitful Blend) that boosts crop yields significantly."
            ),
        }]
    return []


@register
def rule_no_kitchen(analysis: dict) -> list[dict]:
    buildings = analysis.get("buildings", {})
    if not buildings.get("Kitchen") and not buildings.get("Fire Pit"):
        return [{
            "category": "Buildings",
            "level": "tip",
            "message": (
                "No Kitchen or Fire Pit detected. Cooking food feeds your Bumpkin "
                "and unlocks XP bonuses that increase your earning potential."
            ),
        }]
    return []


@register
def rule_no_workbench(analysis: dict) -> list[dict]:
    buildings = analysis.get("buildings", {})
    if not buildings.get("Workbench"):
        return [{
            "category": "Buildings",
            "level": "tip",
            "message": (
                "No Workbench found. The Workbench lets you craft tools, "
                "which are needed to harvest trees, rocks, and ore nodes."
            ),
        }]
    return []


@register
def rule_low_sfl_balance(analysis: dict) -> list[dict]:
    meta = analysis.get("meta", {})
    balance = meta.get("sfl_balance", 0)
    if balance < 1:
        return [{
            "category": "Economy",
            "level": "warning",
            "message": (
                f"SFL balance is very low ({balance:.4f} SFL). "
                "Focus on harvesting crops and selling at the market to rebuild funds."
            ),
        }]
    return []


@register
def rule_unused_wood(analysis: dict) -> list[dict]:
    inv = {}
    for group in analysis.get("inventory_summary", {}).values():
        inv.update(group)
    wood = inv.get("Wood", 0)
    if wood > 200:
        return [{
            "category": "Resources",
            "level": "tip",
            "message": (
                f"You have {wood:.0f} Wood stockpiled. "
                "Consider using it to craft buildings, tools, or sell it on the marketplace."
            ),
        }]
    return []


@register
def rule_no_fruit_patches(analysis: dict) -> list[dict]:
    resources = analysis.get("resources", {})
    if resources.get("fruitPatches", 0) == 0:
        return [{
            "category": "Expansion",
            "level": "tip",
            "message": (
                "No fruit patches yet. Fruits (Blueberry, Orange, Apple…) "
                "sell for more SFL than basic crops — worth expanding to reach them."
            ),
        }]
    return []


@register
def rule_bumpkin_skills(analysis: dict) -> list[dict]:
    bumpkin = analysis.get("bumpkin")
    if not bumpkin:
        return [{
            "category": "Bumpkin",
            "level": "warning",
            "message": (
                "No Bumpkin linked to this farm. A Bumpkin is required to farm, "
                "cook food, and unlock skills that boost productivity."
            ),
        }]
    skills = bumpkin.get("skills", {})
    recs = []
    if not skills:
        recs.append({
            "category": "Bumpkin",
            "level": "tip",
            "message": (
                "Your Bumpkin has no skills allocated yet. "
                "Farming skills (e.g. Green Thumb, Cultivator) give direct crop yield boosts."
            ),
        })
    return recs


@register
def rule_chickens(analysis: dict) -> list[dict]:
    animals = analysis.get("animals", {})
    chicken_data = animals.get("Chicken", {})
    chickens = chicken_data.get("count", 0)
    sick = chicken_data.get("states", {}).get("sick", 0)
    recs = []
    if chickens == 0:
        recs.append({
            "category": "Animals",
            "level": "tip",
            "message": (
                "No chickens found. Chickens produce Eggs passively — "
                "a great source of cooking ingredients."
            ),
        })
    elif sick > 0:
        recs.append({
            "category": "Animals",
            "level": "warning",
            "message": (
                f"{sick} of your {chickens} chicken(s) are sick. "
                "Sick animals produce less. Use a Barn remedy to heal them."
            ),
        })
    return recs


@register
def rule_collectibles_boost(analysis: dict) -> list[dict]:
    collectibles = analysis.get("collectibles", {})
    if not collectibles:
        return [{
            "category": "NFTs",
            "level": "tip",
            "message": (
                "No collectibles (NFTs) placed on your farm. "
                "Many collectibles provide passive boosts to crops, animals, or resource production."
            ),
        }]
    return []
