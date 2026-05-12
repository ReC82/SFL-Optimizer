"""
Base game data for Sunflower Land items.

Prices are approximate base values from the in-game market.
They may be affected by skills/buffs. Source: SFL game mechanics (2024-2025).

Real-time P2P prices come from SFL.world (services/sflworld_api.py).

Restock costs (in gems):
  - Seeds-only restock  : 15 gems
  - Tools+shovels restock: 20 gems
"""

# ── Restock costs (gems) ──────────────────────────────────────────────────────
# Source: https://wiki.sfl.world/en/beginners/stock-limits
RESTOCK_GEMS_SEEDS   = 15   # Market restock – seeds, fruits, flowers, greenhouse
RESTOCK_GEMS_TOOLS   = 10   # Workbench restock – axes, pickaxes, rods
RESTOCK_GEMS_DIGGING =  5   # Digging restock – sand shovels + drills
RESTOCK_GEMS_FULL    = 20   # Full restock (all 3 shops) – best value when both low

# Default gem-to-SFL conversion rate for cost calculations.
GEM_VALUE_SFL_DEFAULT = None   # override via config

# ── Daily free restock (the free ship that arrives every day) ─────────────────
# Source: https://wiki.sfl.world/en/beginners/stock-limits  "Free Restock" section
# Amounts added cannot exceed the farm's total shop limit.
FREE_DAILY_SEEDS: dict[str, int] = {
    "Sunflower Seed":   100,
    "Potato Seed":       50,
    "Rhubarb Seed":      50,
    "Pumpkin Seed":      30,
    "Zucchini Seed":     30,
    "Carrot Seed":       20,
    "Yam Seed":          20,
    "Cabbage Seed":      20,
    "Broccoli Seed":     20,
    "Soybean Seed":      20,
    "Beetroot Seed":     20,
    "Pepper Seed":       20,
    "Cauliflower Seed":  20,
    "Parsnip Seed":      10,
}

FREE_DAILY_TOOLS: dict[str, int] = {
    "Axe":            50,
    "Pickaxe":        15,
    "Stone Pickaxe":   5,
    "Iron Pickaxe":    1,
    "Rod":            10,
    "Sand Shovel":     5,
}

# ── Chest keys (items in inventory that unlock chests) ────────────────────────
CHEST_KEYS = {
    "Treasure Key": {
        "chest":    "Basic Chest",
        "color":    "bronze",
        "sources":  ["Betty (livraisons)", "Pumpkin Pete (livraisons)",
                     "Blacksmith (livraisons)", "Jester (livraisons)",
                     "Mark Shop (1 000 Marks/j)", "Megastore (250 tickets, 24h cd)",
                     "Marketplace (1 200 Trade Points)"],
    },
    "Rare Key": {
        "chest":    "Rare Chest",
        "color":    "silver",
        "sources":  ["Bert / Raven / Finn / Cornwell / Tywin / Victoria / Jester (livraisons)",
                     "Mark Shop (3 000 Marks/j)", "Megastore (500 tickets, 24h cd)",
                     "Marketplace (3 600 Trade Points)"],
    },
    "Luxury Key": {
        "chest":    "Luxury Chest",
        "color":    "gold",
        "sources":  ["Cornwell / Tywin (livraisons)",
                     "Mark Shop (10 000 Marks/j)", "Megastore (1 000 tickets, 24h cd)",
                     "Marketplace (6 000 Trade Points)"],
    },
}

# ── Daily Chest bonuses ───────────────────────────────────────────────────────
DAILY_CHEST_BONUSES = [
    {"name": "Power Hour",    "desc": "−50% durée de pousse + +0.2 rendement pendant 1h (après claim)"},
    {"name": "Mega Reward",   "desc": "Toutes les 7 connexions consécutives — gems (VIP) ou coins/lures"},
    {"name": "XP Reward",     "desc": "XP proportionnel à votre niveau"},
    {"name": "Coins Reward",  "desc": "Coins gratuits"},
    {"name": "Fishing Reward","desc": "Cannes, vers de terre et grubs"},
    {"name": "Tool Box",      "desc": "Bronze Tool Box gratuite"},
    {"name": "Love Box",      "desc": "Bronze Love Box — peut contenir gems, coins, outils ou nourriture"},
]

# ── Crop data ─────────────────────────────────────────────────────────────────
# seed_cost_sfl : SFL cost per seed in-game shop
# grow_time_s   : seconds per harvest
# sell_sfl      : base sell price per unit at in-game market
# yield         : items per harvest
# xp            : XP per harvest
# restock_qty   : seeds you receive per full seeds restock (≈ max shop stock)

CROPS: dict[str, dict] = {
    "Sunflower":  {"seed": "Sunflower Seed",   "seed_cost_sfl": 0.01, "grow_time_s": 60,     "sell_sfl": 0.008, "yield": 1, "xp": 0.1,  "restock_qty": 400},
    "Potato":     {"seed": "Potato Seed",      "seed_cost_sfl": 0.1,  "grow_time_s": 300,    "sell_sfl": 0.14,  "yield": 1, "xp": 1.1,  "restock_qty": 200},
    "Pumpkin":    {"seed": "Pumpkin Seed",     "seed_cost_sfl": 0.2,  "grow_time_s": 3600,   "sell_sfl": 0.4,   "yield": 1, "xp": 1.4,  "restock_qty": 100},
    "Carrot":     {"seed": "Carrot Seed",      "seed_cost_sfl": 0.5,  "grow_time_s": 14400,  "sell_sfl": 0.8,   "yield": 1, "xp": 2.8,  "restock_qty": 100},
    "Cabbage":    {"seed": "Cabbage Seed",     "seed_cost_sfl": 1.0,  "grow_time_s": 21600,  "sell_sfl": 1.5,   "yield": 1, "xp": 4.9,  "restock_qty": 100},
    "Beetroot":   {"seed": "Beetroot Seed",    "seed_cost_sfl": 2.0,  "grow_time_s": 28800,  "sell_sfl": 2.4,   "yield": 1, "xp": 7.0,  "restock_qty": 80},
    "Cauliflower":{"seed": "Cauliflower Seed", "seed_cost_sfl": 3.0,  "grow_time_s": 57600,  "sell_sfl": 3.6,   "yield": 1, "xp": 8.5,  "restock_qty": 60},
    "Parsnip":    {"seed": "Parsnip Seed",     "seed_cost_sfl": 3.0,  "grow_time_s": 43200,  "sell_sfl": 4.5,   "yield": 1, "xp": 10.5, "restock_qty": 60},
    "Eggplant":   {"seed": "Eggplant Seed",    "seed_cost_sfl": 5.0,  "grow_time_s": 57600,  "sell_sfl": 6.0,   "yield": 1, "xp": 8.5,  "restock_qty": 50},
    "Corn":       {"seed": "Corn Seed",        "seed_cost_sfl": 3.0,  "grow_time_s": 28800,  "sell_sfl": 6.0,   "yield": 1, "xp": 9.0,  "restock_qty": 80},
    "Radish":     {"seed": "Radish Seed",      "seed_cost_sfl": 4.0,  "grow_time_s": 72000,  "sell_sfl": 4.8,   "yield": 1, "xp": 9.5,  "restock_qty": 60},
    "Wheat":      {"seed": "Wheat Seed",       "seed_cost_sfl": 5.0,  "grow_time_s": 86400,  "sell_sfl": 1.5,   "yield": 5, "xp": 3.0,  "restock_qty": 50},
    "Kale":       {"seed": "Kale Seed",        "seed_cost_sfl": 7.0,  "grow_time_s": 129600, "sell_sfl": 10.5,  "yield": 1, "xp": 12.0, "restock_qty": 40},
    "Soybean":    {"seed": "Soybean Seed",     "seed_cost_sfl": 5.0,  "grow_time_s": 21600,  "sell_sfl": 9.0,   "yield": 1, "xp": 6.0,  "restock_qty": 80},
    "Artichoke":  {"seed": "Artichoke Seed",   "seed_cost_sfl": 5.0,  "grow_time_s": 28800,  "sell_sfl": 8.0,   "yield": 1, "xp": 7.0,  "restock_qty": 72},
    "Turnip":     {"seed": "Turnip Seed",      "seed_cost_sfl": 2.0,  "grow_time_s": 10800,  "sell_sfl": 3.0,   "yield": 1, "xp": 4.0,  "restock_qty": 96},
    "Onion":      {"seed": "Onion Seed",       "seed_cost_sfl": 1.5,  "grow_time_s": 14400,  "sell_sfl": 2.5,   "yield": 1, "xp": 3.5,  "restock_qty": 120},
    "Zucchini":   {"seed": "Zucchini Seed",    "seed_cost_sfl": 3.0,  "grow_time_s": 21600,  "sell_sfl": 4.5,   "yield": 1, "xp": 5.0,  "restock_qty": 80},
    "Barley":     {"seed": "Barley Seed",      "seed_cost_sfl": 4.0,  "grow_time_s": 43200,  "sell_sfl": 6.0,   "yield": 1, "xp": 7.0,  "restock_qty": 72},
    "Broccoli":   {"seed": "Broccoli Seed",    "seed_cost_sfl": 2.5,  "grow_time_s": 18000,  "sell_sfl": 3.5,   "yield": 1, "xp": 4.5,  "restock_qty": 120},
    "Rice":       {"seed": "Rice Seed",        "seed_cost_sfl": 6.0,  "grow_time_s": 36000,  "sell_sfl": 9.0,   "yield": 1, "xp": 8.0,  "restock_qty": 48},
    "Rhubarb":    {"seed": "Rhubarb Seed",     "seed_cost_sfl": 1.0,  "grow_time_s": 7200,   "sell_sfl": 1.5,   "yield": 1, "xp": 3.0,  "restock_qty": 120},
    "Yam":        {"seed": "Yam Seed",         "seed_cost_sfl": 3.0,  "grow_time_s": 21600,  "sell_sfl": 5.0,   "yield": 1, "xp": 5.0,  "restock_qty": 80},
    "Pepper":     {"seed": "Pepper Seed",      "seed_cost_sfl": 4.0,  "grow_time_s": 28800,  "sell_sfl": 6.5,   "yield": 1, "xp": 6.0,  "restock_qty": 72},
}

FRUITS: dict[str, dict] = {
    "Blueberry": {"seed": "Blueberry Seed", "seed_cost_sfl": 1.5, "grow_time_s": 7200,  "sell_sfl": 0.9, "yield": 3, "xp": 3.0, "restock_qty": 24},
    "Orange":    {"seed": "Orange Seed",    "seed_cost_sfl": 2.5, "grow_time_s": 21600, "sell_sfl": 1.5, "yield": 3, "xp": 4.0, "restock_qty": 24},
    "Apple":     {"seed": "Apple Seed",     "seed_cost_sfl": 3.0, "grow_time_s": 43200, "sell_sfl": 2.0, "yield": 3, "xp": 5.0, "restock_qty": 24},
    "Banana":    {"seed": "Banana Plant",   "seed_cost_sfl": 1.5, "grow_time_s": 3600,  "sell_sfl": 0.5, "yield": 3, "xp": 2.0, "restock_qty": 24},
    "Grape":     {"seed": "Grape Seed",     "seed_cost_sfl": 5.0, "grow_time_s": 28800, "sell_sfl": 3.0, "yield": 3, "xp": 6.0, "restock_qty": 12},
    "Olive":     {"seed": "Olive Seed",     "seed_cost_sfl": 4.0, "grow_time_s": 36000, "sell_sfl": 2.5, "yield": 3, "xp": 5.5, "restock_qty": 12},
    "Lemon":     {"seed": "Lemon Seed",     "seed_cost_sfl": 3.5, "grow_time_s": 28800, "sell_sfl": 2.2, "yield": 3, "xp": 5.0, "restock_qty": 24},
    "Tomato":    {"seed": "Tomato Seed",    "seed_cost_sfl": 2.0, "grow_time_s": 14400, "sell_sfl": 1.0, "yield": 3, "xp": 3.0, "restock_qty": 24},
}

RESOURCES: dict[str, dict] = {
    "Wood":      {"tool": "Axe",            "tool_cost_sfl": 0.5, "avg_yield": 3, "sell_sfl": 0.0, "restock_tool": True},
    "Stone":     {"tool": "Pickaxe",        "tool_cost_sfl": 0.5, "avg_yield": 5, "sell_sfl": 0.0, "restock_tool": True},
    "Iron":      {"tool": "Stone Pickaxe",  "tool_cost_sfl": 1.0, "avg_yield": 3, "sell_sfl": 0.0, "restock_tool": True},
    "Gold":      {"tool": "Iron Pickaxe",   "tool_cost_sfl": 2.0, "avg_yield": 2, "sell_sfl": 0.0, "restock_tool": True},
    "Crimstone": {"tool": "Gold Pickaxe",   "tool_cost_sfl": 5.0, "avg_yield": 2, "sell_sfl": 0.0, "restock_tool": True},
    "Sunstone":  {"tool": "Gold Pickaxe",   "tool_cost_sfl": 5.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": True},
    "Egg":       {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
    "Honey":     {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
    "Milk":      {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
    "Wool":      {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
    "Leather":   {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
    "Feather":   {"tool": "—",              "tool_cost_sfl": 0.0, "avg_yield": 1, "sell_sfl": 0.0, "restock_tool": False},
}

# Items that appear in SFL.world P2P prices but are not crops/resources above
# (emblems, baits, rare items…) — tracked for price history only
EXTRA_TRADEABLE = [
    "Obsidian", "Salt", "Crimstone", "Duskberry", "Lunara", "Celestine",
    "Goblin Emblem", "Bumpkin Emblem", "Sunflorian Emblem", "Nightshade Emblem",
    "Moonfur", "Ruffroot", "Chewed Bone", "Heart Leaf", "Ribbon",
    "Dewberry", "Wild Grass", "Frost Pebble",
    "Capsule Bait", "Umbrella Bait", "Crimson Baitfish",
]


def get_all_items() -> dict[str, dict]:
    result = {}
    for name, data in CROPS.items():
        result[name] = {**data, "category": "crop"}
    for name, data in FRUITS.items():
        result[name] = {**data, "category": "fruit"}
    for name, data in RESOURCES.items():
        result[name] = {**data, "category": "resource"}
    return result
