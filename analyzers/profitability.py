"""
Profitability calculator with real P2P prices (SFL.world) and gem restock costs.

For each item it computes:
  base_profit       = (sell_sfl × yield) - seed_cost_sfl
  p2p_profit        = (p2p_price × 0.9 × yield) - seed_cost_sfl  (−10% P2P tax)
  gem_cost_per_seed = restock_gems / restock_qty   (how many gems per seed)
  true_profit       = p2p_profit - gem_cost_sfl_per_seed  (if gem_value_sfl known)
  roi_pct           = profit / cost × 100
  effective_grow_s  = grow_time_s × (1 - speed_reduction_pct / 100)
  cycles_per_day    = 86400 / effective_grow_s
  sfl_per_day       = p2p_profit × cycles_per_day

Verdict thresholds (on p2p_roi when available, else base_roi):
  good  : ROI ≥ 40% AND sfl/h ≥ 0.05
  ok    : ROI ≥ 10%
  poor  : below ok
"""

from services.market_data import (
    CROPS, FRUITS, RESOURCES,
    RESTOCK_GEMS_SEEDS, RESTOCK_GEMS_TOOLS, RESTOCK_GEMS_FULL,
)

_ROI_GOOD  = 40
_ROI_OK    = 10
_SPH_MIN   = 0.05
_P2P_TAX   = 0.9   # 10% marketplace fee taken by the game


def _verdict(roi: float, sph: float | None) -> str:
    if roi >= _ROI_GOOD and (sph is None or sph >= _SPH_MIN):
        return "good"
    if roi >= _ROI_OK:
        return "ok"
    return "poor"


def _fmt_time(seconds: int) -> str:
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        h, m = divmod(seconds, 3600)
        return f"{h}h{m//60:02d}" if m else f"{h}h"
    d, rem = divmod(seconds, 86400)
    h = rem // 3600
    return f"{d}j{h}h" if h else f"{d}j"


def _gem_cost_per_seed(restock_qty: int, gem_value_sfl: float | None) -> tuple[float, float | None]:
    """
    Returns (gems_per_seed, sfl_per_seed_or_None).
    gems_per_seed = RESTOCK_GEMS_SEEDS / restock_qty
    sfl_per_seed  = gems_per_seed × gem_value_sfl  (None if rate unknown)
    """
    if restock_qty <= 0:
        return 0.0, None
    gems = RESTOCK_GEMS_SEEDS / restock_qty
    sfl  = gems * gem_value_sfl if gem_value_sfl is not None else None
    return gems, sfl


def _calc_crop(
    name: str,
    data: dict,
    p2p_price: float | None,
    gem_value_sfl: float | None,
    land_mult: float = 1.0,
    speed_pct: float = 0.0,
) -> dict:
    seed_cost   = data["seed_cost_sfl"]
    grow_time_s = data["grow_time_s"]
    restock_qty = data.get("restock_qty", 100)

    # Effective grow time after speed boosts
    effective_grow_s = max(1, round(grow_time_s * (1 - speed_pct / 100)))
    grow_hours_base  = grow_time_s / 3600
    grow_hours_eff   = effective_grow_s / 3600
    cycles_per_day   = 86400 / effective_grow_s

    sell_base = data["sell_sfl"] * data["yield"]
    gems_per_seed, sfl_per_seed = _gem_cost_per_seed(restock_qty, gem_value_sfl)

    # Base (in-game market, no P2P tax, base grow time)
    base_profit = sell_base - seed_cost
    base_roi    = (base_profit / seed_cost * 100) if seed_cost > 0 else 0
    base_sph    = base_profit / grow_hours_base if grow_hours_base > 0 else 0

    row: dict = {
        "name":               name,
        "category":           data.get("category", "crop"),
        "seed_cost_sfl":      seed_cost,
        "sell_base_sfl":      sell_base,
        "grow_time_s":        grow_time_s,
        "grow_time_label":    _fmt_time(grow_time_s),
        "effective_grow_s":   effective_grow_s,
        "effective_grow_label": _fmt_time(effective_grow_s) if speed_pct > 0 else None,
        "cycles_per_day":     round(cycles_per_day, 1),
        "yield":              data["yield"],
        "restock_qty":        restock_qty,
        "gems_per_seed":      round(gems_per_seed, 4),
        # Base
        "base_profit":        round(base_profit, 4),
        "base_roi_pct":       round(base_roi, 1),
        "base_sph":           round(base_sph, 4),
        "base_verdict":       _verdict(base_roi, base_sph),
        # P2P (−10% tax, effective grow time) — filled below
        "p2p_price":          None,
        "p2p_profit":         None,
        "p2p_roi_pct":        None,
        "p2p_sph":            None,
        "p2p_sfl_per_day":    None,
        "p2p_verdict":        None,
        # True profit (P2P minus gem cost in SFL)
        "true_profit":        None,
        "true_roi_pct":       None,
        # Boosted (land_mult yield, same tax + speed)
        "land_mult":          round(land_mult, 3),
        "boosted_yield":      None,
        "boosted_profit":     None,
        "boosted_roi_pct":    None,
        "boosted_sph":        None,
        "boosted_sfl_per_day": None,
        "boosted_true_profit": None,
    }

    if p2p_price is not None and p2p_price > 0:
        # P2P: apply 10% marketplace tax, use effective grow time for SFL/h
        p2p_net  = p2p_price * _P2P_TAX          # per-unit received after tax
        p2p_sell = p2p_net * data["yield"]
        p2p_profit = p2p_sell - seed_cost
        p2p_roi    = (p2p_profit / seed_cost * 100) if seed_cost > 0 else 0
        p2p_sph    = p2p_profit / grow_hours_eff if grow_hours_eff > 0 else 0
        p2p_spd    = p2p_profit * cycles_per_day

        row["p2p_price"]       = round(p2p_price, 6)
        row["p2p_profit"]      = round(p2p_profit, 4)
        row["p2p_roi_pct"]     = round(p2p_roi, 1)
        row["p2p_sph"]         = round(p2p_sph, 4)
        row["p2p_sfl_per_day"] = round(p2p_spd, 3)
        row["p2p_verdict"]     = _verdict(p2p_roi, p2p_sph)

        if sfl_per_seed is not None:
            true_profit = p2p_profit - sfl_per_seed
            true_roi    = (true_profit / (seed_cost + sfl_per_seed) * 100) if (seed_cost + sfl_per_seed) > 0 else 0
            row["true_profit"]  = round(true_profit, 4)
            row["true_roi_pct"] = round(true_roi, 1)

        # Boosted: land_mult replaces per-harvest yield (AOE-averaged)
        if land_mult > 1.0:
            b_sell   = p2p_net * land_mult
            b_profit = b_sell - seed_cost
            b_roi    = (b_profit / seed_cost * 100) if seed_cost > 0 else 0
            b_sph    = b_profit / grow_hours_eff if grow_hours_eff > 0 else 0
            b_spd    = b_profit * cycles_per_day
            row["boosted_yield"]       = round(land_mult, 3)
            row["boosted_profit"]      = round(b_profit, 4)
            row["boosted_roi_pct"]     = round(b_roi, 1)
            row["boosted_sph"]         = round(b_sph, 4)
            row["boosted_sfl_per_day"] = round(b_spd, 3)
            if sfl_per_seed is not None:
                row["boosted_true_profit"] = round(b_profit - sfl_per_seed, 4)

    # Active verdict: prefer boosted > P2P > base
    if row.get("boosted_roi_pct") is not None:
        row["verdict"] = _verdict(row["boosted_roi_pct"], row.get("boosted_sph"))
    elif row.get("p2p_verdict"):
        row["verdict"] = row["p2p_verdict"]
    else:
        row["verdict"] = row["base_verdict"]

    return row


def _calc_resource(
    name: str,
    data: dict,
    p2p_price: float | None,
    gem_value_sfl: float | None,
    land_mult: float = 1.0,
) -> dict:
    tool_cost    = data["tool_cost_sfl"]
    avg_yield    = data["avg_yield"]
    restock_tool = data.get("restock_tool", False)

    # Gem cost per tool use (restock of 20 gems ≈ 30 tool uses)
    if restock_tool:
        gems_per_tool = RESTOCK_GEMS_TOOLS / 30
        sfl_per_tool  = gems_per_tool * gem_value_sfl if gem_value_sfl is not None else None
    else:
        gems_per_tool = 0.0
        sfl_per_tool  = None

    base_profit = (data.get("sell_sfl", 0) * avg_yield) - tool_cost
    base_roi    = (base_profit / tool_cost * 100) if tool_cost > 0 else 0

    row: dict = {
        "name":            name,
        "category":        "resource",
        "tool":            data["tool"],
        "tool_cost_sfl":   tool_cost,
        "avg_yield":       avg_yield,
        "restock_tool":    restock_tool,
        "gems_per_tool":   round(gems_per_tool, 4),
        "grow_time_label": "—",
        "effective_grow_label": None,
        "cycles_per_day":  None,
        "yield":           avg_yield,
        "restock_qty":     30,
        # Base
        "base_profit":     round(base_profit, 4),
        "base_roi_pct":    round(base_roi, 1),
        "base_sph":        None,
        "base_verdict":    "ok" if base_roi >= 0 else "poor",
        # P2P (−10% tax applied)
        "p2p_price":       None,
        "p2p_profit":      None,
        "p2p_roi_pct":     None,
        "p2p_sph":         None,
        "p2p_sfl_per_day": None,
        "p2p_verdict":     None,
        "true_profit":     None,
        "true_roi_pct":    None,
        "land_mult":       round(land_mult, 3),
        "boosted_yield":   None,
        "boosted_profit":  None,
        "boosted_roi_pct": None,
        "boosted_sph":     None,
        "boosted_sfl_per_day": None,
        "boosted_true_profit": None,
    }

    if p2p_price is not None and p2p_price > 0:
        p2p_net    = p2p_price * _P2P_TAX
        p2p_sell   = p2p_net * avg_yield
        p2p_profit = p2p_sell - tool_cost
        p2p_roi    = (p2p_profit / tool_cost * 100) if tool_cost > 0 else 0

        row["p2p_price"]   = round(p2p_price, 6)
        row["p2p_profit"]  = round(p2p_profit, 4)
        row["p2p_roi_pct"] = round(p2p_roi, 1)
        row["p2p_verdict"] = "good" if p2p_roi >= _ROI_GOOD else ("ok" if p2p_roi >= 0 else "poor")

        if sfl_per_tool is not None:
            total_cost  = tool_cost + sfl_per_tool
            true_profit = p2p_sell - total_cost
            true_roi    = (true_profit / total_cost * 100) if total_cost > 0 else 0
            row["true_profit"]  = round(true_profit, 4)
            row["true_roi_pct"] = round(true_roi, 1)

        if land_mult > 1.0:
            b_sell   = p2p_net * land_mult
            b_profit = b_sell - tool_cost
            b_roi    = (b_profit / tool_cost * 100) if tool_cost > 0 else 0
            row["boosted_yield"]   = round(land_mult, 3)
            row["boosted_profit"]  = round(b_profit, 4)
            row["boosted_roi_pct"] = round(b_roi, 1)
            if sfl_per_tool is not None:
                row["boosted_true_profit"] = round(b_profit - sfl_per_tool, 4)

    row["verdict"] = row["p2p_verdict"] or row["base_verdict"]
    return row


def build_profitability_table(
    p2p_prices: dict[str, float] | None = None,
    inventory: dict[str, float] | None = None,
    stock: dict[str, int] | None = None,
    gem_value_sfl: float | None = None,
    land_multipliers: dict[str, float] | None = None,
    speed_reduction_pct: float = 0.0,
) -> dict:
    """
    Build the full profitability table.

    Args:
        p2p_prices:          flat {item_name: price_per_unit_sfl} — from SFL.world
        land_multipliers:    flat {item_lower: avg_mult} — from SFL.world land API
        inventory:           flat {item_name: qty} from farm analysis
        stock:               {seed_name: remaining_qty} from farm.stock
        gem_value_sfl:       how much 1 gem is worth in SFL (None = not configured)
        speed_reduction_pct: % grow-time reduction from boosts (0–95)

    Returns:
        {
            "crops": [...],
            "fruits": [...],
            "resources": [...],
            "gem_value_sfl": float | None,
            "restock_gems_seeds": int,
            "restock_gems_tools": int,
            "speed_reduction_pct": float,
        }
    """
    p2p   = p2p_prices or {}
    inv   = inventory or {}
    stk   = stock or {}
    lm    = land_multipliers or {}

    def _lm(name: str) -> float:
        """Get land multiplier by item name (case-insensitive lookup)."""
        return lm.get(name.lower(), 1.0)

    def enrich(row: dict) -> dict:
        name      = row["name"]
        seed_name = CROPS.get(name, FRUITS.get(name, {})).get("seed", "")
        row["in_inventory"]   = inv.get(name, 0)
        row["seed_stock"]     = stk.get(seed_name, 0)
        # Break-even: based on boosted profit if available, else P2P
        profit_ref = row.get("boosted_profit") or row.get("p2p_profit")
        if profit_ref and profit_ref > 0 and row.get("gems_per_seed", 0) > 0 and gem_value_sfl:
            gem_total = RESTOCK_GEMS_SEEDS * gem_value_sfl
            row["break_even_harvests"] = max(1, round(gem_total / profit_ref))
        else:
            row["break_even_harvests"] = None
        return row

    crops = []
    for name, data in CROPS.items():
        row = _calc_crop(name, {**data, "category": "crop"},
                         p2p.get(name), gem_value_sfl, _lm(name), speed_reduction_pct)
        crops.append(enrich(row))

    fruits = []
    for name, data in FRUITS.items():
        row = _calc_crop(name, {**data, "category": "fruit"},
                         p2p.get(name), gem_value_sfl, _lm(name), speed_reduction_pct)
        fruits.append(enrich(row))

    resources = []
    for name, data in RESOURCES.items():
        row = _calc_resource(name, data, p2p.get(name), gem_value_sfl, _lm(name))
        row["in_inventory"] = inv.get(name, 0)
        row["seed_stock"]   = 0
        row["break_even_harvests"] = None
        resources.append(row)

    # Sort by boosted SFL/day > P2P SFL/day > base SFL/h
    def _spd_key(r):
        return r.get("boosted_sfl_per_day") or r.get("p2p_sfl_per_day") or r.get("base_sph") or 0

    crops.sort(key=_spd_key, reverse=True)
    fruits.sort(key=_spd_key, reverse=True)
    resources.sort(
        key=lambda r: r.get("boosted_roi_pct") or r.get("p2p_roi_pct") or r["base_roi_pct"],
        reverse=True,
    )

    return {
        "crops":                crops,
        "fruits":               fruits,
        "resources":            resources,
        "gem_value_sfl":        gem_value_sfl,
        "restock_gems_seeds":   RESTOCK_GEMS_SEEDS,
        "restock_gems_tools":   RESTOCK_GEMS_TOOLS,
        "speed_reduction_pct":  speed_reduction_pct,
    }
