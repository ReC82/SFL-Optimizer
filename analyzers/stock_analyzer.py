"""
Stock & restock analysis.

Compares the farm's current shop stock against:
  - Daily free restock amounts (the free ship)
  - Paid restock options (gems)

Returns actionable data for the Stock tab.
"""

from services.market_data import (
    CROPS, FRUITS, RESOURCES,
    FREE_DAILY_SEEDS, FREE_DAILY_TOOLS,
    RESTOCK_GEMS_SEEDS, RESTOCK_GEMS_TOOLS,
    RESTOCK_GEMS_DIGGING, RESTOCK_GEMS_FULL,
    CHEST_KEYS, DAILY_CHEST_BONUSES,
)

# Tools that come from the Workbench (paid restock) — not digging tools
WORKBENCH_TOOLS = {"Axe", "Pickaxe", "Stone Pickaxe", "Iron Pickaxe",
                   "Gold Pickaxe", "Rod", "Crab Pot", "Mariner Pot"}
DIGGING_TOOLS   = {"Sand Shovel", "Sand Drill"}


def _days_covered(current: int, daily_free: int) -> float | None:
    """How many days of free restock covers the current stock (for urgency display)."""
    if daily_free <= 0:
        return None
    return round(current / daily_free, 1)


def _status(current: int, daily_free: int) -> str:
    """empty / critical / low / ok"""
    if current == 0:
        return "empty"
    if daily_free > 0 and current < daily_free:
        return "critical"   # less than 1 day's free supply
    if daily_free > 0 and current < daily_free * 3:
        return "low"        # less than 3 days
    return "ok"


def analyze_stock(
    farm_stock: dict[str, int],
    inventory: dict[str, float],
    gem_value_sfl: float | None,
) -> dict:
    """
    Build the full stock analysis.

    Args:
        farm_stock    : {item_name: qty} — from farm.stock (shop shelf counts)
        inventory     : flat {item_name: qty} — from farm.inventory (player's bag)
        gem_value_sfl : SFL per gem, or None

    Returns a dict with:
        seeds         : [{name, current, daily_free, days_covered, status, seed_for}]
        tools         : [{name, current, daily_free, days_covered, status}]
        keys          : [{name, qty, chest, color, sources}]
        restock_options : [{label, gems, sfl_cost, saves_vs_individual, note}]
        daily_bonuses : DAILY_CHEST_BONUSES list
        summary       : {empty_seeds, empty_tools, recommendation}
    """
    stk = {k: int(v) for k, v in farm_stock.items()}
    inv = inventory or {}

    # ── Seeds ──────────────────────────────────────────────────────────────────
    # Build reverse map: seed_name → crop_name
    seed_to_crop: dict[str, str] = {}
    for crop_name, data in {**CROPS, **FRUITS}.items():
        seed_to_crop[data["seed"]] = crop_name

    seeds = []
    # Include all seeds that appear in FREE_DAILY or in CROPS/FRUITS
    all_seed_names: set[str] = set(FREE_DAILY_SEEDS) | {d["seed"] for d in {**CROPS, **FRUITS}.values()}
    for seed_name in sorted(all_seed_names):
        current    = stk.get(seed_name, 0)
        daily_free = FREE_DAILY_SEEDS.get(seed_name, 0)
        seeds.append({
            "name":        seed_name,
            "crop":        seed_to_crop.get(seed_name, ""),
            "current":     current,
            "daily_free":  daily_free,
            "days_covered": _days_covered(current, daily_free),
            "status":      _status(current, daily_free),
        })
    # Sort: empty → critical → low → ok, then alphabetical
    _order = {"empty": 0, "critical": 1, "low": 2, "ok": 3}
    seeds.sort(key=lambda r: (_order[r["status"]], r["name"]))

    # ── Tools ──────────────────────────────────────────────────────────────────
    all_tool_names: set[str] = set(FREE_DAILY_TOOLS) | WORKBENCH_TOOLS | DIGGING_TOOLS
    tools = []
    for tool_name in sorted(all_tool_names):
        current    = stk.get(tool_name, 0)
        daily_free = FREE_DAILY_TOOLS.get(tool_name, 0)
        shop = ("workbench" if tool_name in WORKBENCH_TOOLS
                else "digging" if tool_name in DIGGING_TOOLS
                else "unknown")
        tools.append({
            "name":         tool_name,
            "current":      current,
            "daily_free":   daily_free,
            "days_covered": _days_covered(current, daily_free),
            "status":       _status(current, daily_free),
            "shop":         shop,
        })
    tools.sort(key=lambda r: (_order[r["status"]], r["name"]))

    # ── Keys in inventory ──────────────────────────────────────────────────────
    keys = []
    for key_name, meta in CHEST_KEYS.items():
        qty = int(inv.get(key_name, 0))
        keys.append({
            "name":    key_name,
            "qty":     qty,
            "chest":   meta["chest"],
            "color":   meta["color"],
            "sources": meta["sources"],
        })

    # ── Restock options comparison ─────────────────────────────────────────────
    def _gem_sfl(g: int) -> float | None:
        return round(g * gem_value_sfl, 4) if gem_value_sfl else None

    restock_options = [
        {
            "label":   "Seeds (Market)",
            "scope":   "seeds",
            "gems":    RESTOCK_GEMS_SEEDS,
            "sfl":     _gem_sfl(RESTOCK_GEMS_SEEDS),
            "note":    "Toutes les graines, fruits, fleurs et serre",
        },
        {
            "label":   "Outils (Workbench)",
            "scope":   "tools",
            "gems":    RESTOCK_GEMS_TOOLS,
            "sfl":     _gem_sfl(RESTOCK_GEMS_TOOLS),
            "note":    "Haches, pioches, cannes à pêche",
        },
        {
            "label":   "Fouille (Jafar)",
            "scope":   "digging",
            "gems":    RESTOCK_GEMS_DIGGING,
            "sfl":     _gem_sfl(RESTOCK_GEMS_DIGGING),
            "note":    "50 Sand Shovels + 10 Sand Drills",
        },
        {
            "label":   "Full Restock",
            "scope":   "full",
            "gems":    RESTOCK_GEMS_FULL,
            "sfl":     _gem_sfl(RESTOCK_GEMS_FULL),
            "note":    f"Les 3 shops en 1 — économise {RESTOCK_GEMS_SEEDS + RESTOCK_GEMS_TOOLS + RESTOCK_GEMS_DIGGING - RESTOCK_GEMS_FULL}💎 vs séparé",
            "best_value": True,
        },
    ]

    # ── Summary & recommendation ───────────────────────────────────────────────
    empty_seeds  = [s["name"] for s in seeds if s["status"] == "empty"]
    empty_tools  = [t["name"] for t in tools if t["status"] == "empty" and t["shop"] == "workbench"]
    empty_digging = [t["name"] for t in tools if t["status"] == "empty" and t["shop"] == "digging"]
    critical_seeds = [s["name"] for s in seeds if s["status"] in ("empty", "critical")]

    needs_seeds   = bool(empty_seeds)
    needs_tools   = bool(empty_tools)
    needs_digging = bool(empty_digging)

    if needs_seeds and needs_tools and needs_digging:
        recommendation = "full"
    elif needs_seeds and needs_tools:
        recommendation = "full"          # 20 gems vs 15+10=25, saves 5
    elif needs_seeds:
        recommendation = "seeds"
    elif needs_tools:
        recommendation = "tools"
    elif needs_digging:
        recommendation = "digging"
    else:
        recommendation = None            # free restock is enough

    summary = {
        "empty_seeds":     empty_seeds,
        "empty_tools":     empty_tools,
        "empty_digging":   empty_digging,
        "critical_seeds":  critical_seeds,
        "recommendation":  recommendation,
    }

    return {
        "seeds":           seeds,
        "tools":           tools,
        "chest_keys":      keys,
        "restock_options": restock_options,
        "daily_bonuses":   DAILY_CHEST_BONUSES,
        "summary":         summary,
    }
