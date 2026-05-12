"""
Transforms the raw farm API response into structured, display-ready data.
"""

import time
from decimal import Decimal, InvalidOperation


def parse_decimal(value) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return Decimal("0")


def analyze_farm(raw: dict) -> dict:
    """
    Build a normalized analysis dict from the raw API response.

    Args:
        raw: The full response from GET /community/farms/{id}

    Returns:
        A dict with keys: meta, resources, inventory_summary,
        buildings, collectibles, bumpkin, crops, animals
    """
    farm_id = raw.get("id")
    nft_id = raw.get("nft_id")
    farm = raw.get("farm", {})

    balance = parse_decimal(farm.get("balance", "0"))
    coins = farm.get("coins", 0)
    island = farm.get("island", {}).get("type", "basic")

    meta = {
        "farm_id": farm_id,
        "nft_id": nft_id,
        "sfl_balance": float(balance),
        "coins": coins,
        "island_type": island,
    }

    # --- Resources (harvestable raw materials) ---
    RESOURCE_KEYS = [
        "trees", "stones", "iron", "gold", "crimstones", "sunstones",
        "fruitPatches", "flowers", "beehives", "mushrooms",
    ]
    resources = {}
    for key in RESOURCE_KEYS:
        items = farm.get(key, {})
        if isinstance(items, dict):
            resources[key] = len(items)

    # --- Inventory (flat item → amount mapping) ---
    inventory_raw = farm.get("inventory", {})
    inventory = {}
    for item, amount in inventory_raw.items():
        qty = parse_decimal(amount)
        if qty > 0:
            inventory[item] = float(qty)

    # Group inventory into categories for display
    inventory_summary = _group_inventory(inventory)

    # --- Buildings ---
    buildings_raw = farm.get("buildings", {})
    buildings = {}
    for name, instances in buildings_raw.items():
        if isinstance(instances, list):
            buildings[name] = len(instances)
        elif isinstance(instances, dict):
            buildings[name] = len(instances)

    # --- Collectibles (placed NFTs) ---
    collectibles_raw = farm.get("collectibles", {})
    collectibles = {}
    for name, instances in collectibles_raw.items():
        if isinstance(instances, list):
            collectibles[name] = len(instances)

    # --- Bumpkin ---
    bumpkin = farm.get("bumpkin")
    bumpkin_summary = None
    if bumpkin:
        bumpkin_summary = {
            "id": bumpkin.get("id"),
            "experience": bumpkin.get("experience", 0),
            "equipped": bumpkin.get("equipped", {}),
            "skills": bumpkin.get("skills", {}),
            "activity": _top_activities(bumpkin.get("activity", {})),
        }

    # --- Crops ---
    crops_raw = farm.get("crops", {})
    crops_summary = _summarize_crops(crops_raw)

    # --- Animals ---
    # Real structure: farm.henHouse.animals and farm.barn.animals (not top-level)
    animals = _parse_animals(farm)

    # --- Deliveries ---
    deliveries = _parse_deliveries(farm, inventory)

    return {
        "meta": meta,
        "resources": resources,
        "inventory_summary": inventory_summary,
        "buildings": buildings,
        "collectibles": collectibles,
        "bumpkin": bumpkin_summary,
        "crops": crops_summary,
        "animals": animals,
        "deliveries": deliveries,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

# Rough categorization – items are grouped by common game categories.
_SEEDS = {
    "Sunflower Seed", "Potato Seed", "Pumpkin Seed", "Carrot Seed",
    "Cabbage Seed", "Soybean Seed", "Beetroot Seed", "Cauliflower Seed",
    "Parsnip Seed", "Eggplant Seed", "Corn Seed", "Radish Seed",
    "Wheat Seed", "Kale Seed", "Blueberry Seed", "Orange Seed",
    "Apple Seed", "Banana Plant", "Tomato Seed", "Lemon Seed",
    "Grape Seed", "Olive Seed", "Pepper Seed",
}
_CROPS = {
    "Sunflower", "Potato", "Pumpkin", "Carrot", "Cabbage", "Soybean",
    "Beetroot", "Cauliflower", "Parsnip", "Eggplant", "Corn", "Radish",
    "Wheat", "Kale", "Blueberry", "Orange", "Apple", "Banana", "Tomato",
    "Lemon", "Grape", "Olive", "Pepper",
}
_RAW_MATERIALS = {
    "Wood", "Stone", "Iron", "Gold", "Crimstone", "Sunstone",
    "Oil", "Seaweed", "Coral", "Kelp",
}
_FOODS = {
    "Pumpkin Soup", "Sauerkraut", "Roasted Cauliflower", "Mushroom Soup",
    "Boiled Eggs", "Kale Stew", "Mushroom Jacket Potatoes",
    "Kale & Mushroom Pie", "Fermented Carrots", "Bumpkin Broth",
    "Chowder", "Pancakes", "Bumpkin Salad", "Cauliflower Burger",
    "Goblin Brunch", "Fruit Salad", "Bumpkin Roast", "Pirate Cake",
    "Club Sandwich", "Sunflower Crunch",
}


def _group_inventory(inventory: dict) -> dict:
    """Split flat inventory into display categories."""
    groups = {
        "SFL / Tokens": {},
        "Crops": {},
        "Seeds": {},
        "Raw Materials": {},
        "Food": {},
        "Other": {},
    }
    for item, qty in inventory.items():
        if item == "SFL":
            groups["SFL / Tokens"][item] = qty
        elif item in _CROPS:
            groups["Crops"][item] = qty
        elif item in _SEEDS:
            groups["Seeds"][item] = qty
        elif item in _RAW_MATERIALS:
            groups["Raw Materials"][item] = qty
        elif item in _FOODS:
            groups["Food"][item] = qty
        else:
            groups["Other"][item] = qty

    # Remove empty groups
    return {k: v for k, v in groups.items() if v}


def _top_activities(activity: dict, n: int = 5) -> list[dict]:
    """Return the top-n bumpkin activities by count."""
    sorted_acts = sorted(activity.items(), key=lambda x: x[1], reverse=True)
    return [{"name": name, "count": count} for name, count in sorted_acts[:n]]


def _summarize_crops(crops_raw: dict) -> dict:
    """Count ready-to-harvest vs growing crops."""
    ready = 0
    growing = 0
    empty = 0
    for plot in crops_raw.values():
        if not isinstance(plot, dict):
            continue
        crop = plot.get("crop")
        if crop is None:
            empty += 1
        elif crop.get("plantedAt") and not crop.get("harvestedAt"):
            growing += 1
        else:
            ready += 1
    return {"ready": ready, "growing": growing, "empty": empty}


def _parse_deliveries(farm: dict, inventory: dict) -> list[dict]:
    """
    Parse delivery orders from farm.delivery.orders.

    Each order includes the NPC, required items, reward (SFL or coins),
    and a flag indicating whether the player can fulfill it right now.
    """
    orders = farm.get("delivery", {}).get("orders", [])
    if not orders:
        return []

    now_ms = time.time() * 1000
    result = []
    for order in orders:
        if not isinstance(order, dict):
            continue
        reward    = order.get("reward", {})
        items     = order.get("items", {})
        ready_at  = order.get("readyAt", 0)
        is_ready  = ready_at <= now_ms

        required: dict[str, int] = {}
        for item, qty in items.items():
            try:
                required[item] = int(float(qty))
            except (ValueError, TypeError):
                pass

        can_fulfill = is_ready and all(
            inventory.get(item, 0) >= qty
            for item, qty in required.items()
        )

        result.append({
            "from":          order.get("from", "unknown"),
            "reward_sfl":    float(reward.get("sfl", 0)),
            "reward_coins":  int(reward.get("coins", 0)),
            "required":      required,
            "ready_at_ms":   ready_at,
            "is_ready":      is_ready,
            "can_fulfill":   can_fulfill,
        })

    # Sort: fulfillable first, then ready, then by reward value desc
    result.sort(key=lambda o: (
        not o["can_fulfill"],
        not o["is_ready"],
        -(o["reward_sfl"] + o["reward_coins"] / 160),
    ))
    return result


def _parse_animals(farm: dict) -> dict:
    """
    Parse animals from their real API locations:
      - farm.henHouse.animals  → Chickens
      - farm.barn.animals      → Cows, Sheep, …

    Returns a dict keyed by animal type, each with count + state breakdown.
    """
    from collections import Counter

    all_groups = {
        "henHouse": farm.get("henHouse", {}).get("animals", {}),
        "barn":     farm.get("barn", {}).get("animals", {}),
    }

    result = {}
    for source, animals in all_groups.items():
        if not isinstance(animals, dict):
            continue
        by_type: dict[str, list] = {}
        for a in animals.values():
            atype = a.get("type", "Unknown")
            by_type.setdefault(atype, []).append(a)

        for atype, members in by_type.items():
            states = Counter(a.get("state", "unknown") for a in members)
            result[atype] = {
                "count": len(members),
                "states": dict(states),
                # henHouse level / barn level for info
                "source": source,
                "level": farm.get(source, {}).get("level", 1),
            }

    return result
