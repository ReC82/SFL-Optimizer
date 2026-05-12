import json
import logging
from flask import Flask, render_template, request, redirect, url_for, flash
from config import Config
from services.sfl_api import get_farm, SFLAPIError
from services.sflworld_api import (
    fetch_live_prices, fetch_exchange_rates, fetch_land_data, fetch_nft_catalog,
    SFLWorldError, get_cache_age_seconds,
)
from services.price_tracker import (
    init_db, record_price, import_from_trades,
    get_price_history, get_latest_prices, get_tracked_items, delete_record,
)
from analyzers.farm_analyzer import analyze_farm
from analyzers.recommendations import build_recommendations
from analyzers.profitability import build_profitability_table
from analyzers.boost_analyzer import analyze_boosts
from analyzers.stock_analyzer import analyze_stock

logging.basicConfig(
    level=logging.DEBUG if Config.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY
app.debug = Config.DEBUG

# Initialise the price DB on startup
init_db()


# ── Home ──────────────────────────────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# ── Farm analysis ─────────────────────────────────────────────────────────────

@app.route("/analyze", methods=["POST"])
def analyze():
    farm_id_raw = request.form.get("farm_id", "").strip()

    if not farm_id_raw or not farm_id_raw.isdigit():
        flash("Veuillez entrer un Farm ID numérique valide.", "error")
        return redirect(url_for("index"))

    farm_id = int(farm_id_raw)
    logger.info("Analysis requested for farm #%d", farm_id)

    try:
        raw = get_farm(farm_id)
    except SFLAPIError as exc:
        logger.warning("API error for farm #%d: %s", farm_id, exc)
        flash(str(exc), "error")
        return redirect(url_for("index"))

    analysis = analyze_farm(raw)
    recommendations = build_recommendations(analysis)

    # Auto-import P2P listings from this farm's trade data
    try:
        imported = import_from_trades(raw, farm_id)
        if imported:
            logger.info("Auto-imported %d new P2P price records from farm #%d", imported, farm_id)
    except Exception as exc:
        logger.warning("Price import failed: %s", exc)

    recs_by_level = {
        "warning": [r for r in recommendations if r["level"] == "warning"],
        "boost":   [r for r in recommendations if r["level"] == "boost"],
        "tip":     [r for r in recommendations if r["level"] == "tip"],
    }

    # Flat inventory for profitability enrichment
    flat_inv: dict[str, float] = {}
    for group in analysis["inventory_summary"].values():
        flat_inv.update(group)

    # Farm seed stock (for restock break-even calculation)
    farm_stock: dict[str, int] = {
        k: int(v) for k, v in raw.get("farm", {}).get("stock", {}).items()
    }

    sflworld_error: str | None = None
    sflworld_age:   float | None = None

    # ── SFL.world: live P2P prices ──
    sflworld_prices: dict[str, float] = {}
    try:
        sflworld_prices = fetch_live_prices()
        sflworld_age = get_cache_age_seconds("prices")
    except SFLWorldError as exc:
        sflworld_error = str(exc)
        logger.warning("SFL.world prices unavailable: %s", exc)
        sflworld_prices = {k: v["latest_price"] for k, v in get_latest_prices().items()}

    # ── SFL.world: exchange rates (gem price) ──
    exchange: dict = {}
    gem_value_sfl: float | None = Config.GEM_VALUE_SFL
    try:
        exchange = fetch_exchange_rates()
        if gem_value_sfl is None:
            gem_value_sfl = exchange.get("gem_value_sfl")
    except SFLWorldError as exc:
        logger.warning("SFL.world exchange unavailable: %s", exc)

    # ── SFL.world: land data (yield multipliers per item, AOE-aware) ──
    land_data: dict = {}
    land_multipliers: dict[str, float] = {}
    try:
        land_data = fetch_land_data(farm_id)
        for category, items in land_data.items():
            if isinstance(items, dict):
                for item_name, mults in items.items():
                    if isinstance(mults, dict):
                        land_multipliers[item_name.lower()] = mults.get("avg", 1.0)
    except SFLWorldError as exc:
        logger.warning("SFL.world land data unavailable for farm %d: %s", farm_id, exc)

    # ── SFL.world: NFT catalog (for boost comparison) ──
    boost_analysis: dict = {}
    try:
        nft_catalog    = fetch_nft_catalog()
        farm_obj       = raw.get("farm", {})
        collectibles   = farm_obj.get("collectibles", {})
        wardrobe       = farm_obj.get("bumpkin", {}).get("equipped", {}) if farm_obj.get("bumpkin") else {}
        bumpkin_skills = farm_obj.get("bumpkin", {}).get("skills", {}) if farm_obj.get("bumpkin") else {}
        farmhands      = farm_obj.get("farmHands", {}).get("bumpkins", {})
        boost_analysis = analyze_boosts(
            collectibles, wardrobe, nft_catalog, land_data,
            bumpkin_skills=bumpkin_skills, farmhands=farmhands,
        )
    except Exception as exc:
        logger.warning("Boost analysis failed: %s", exc)

    speed_reduction_pct: float = boost_analysis.get("speed_reduction_pct", 0.0)

    profitability = build_profitability_table(
        p2p_prices=sflworld_prices,
        inventory=flat_inv,
        stock=farm_stock,
        gem_value_sfl=gem_value_sfl,
        land_multipliers=land_multipliers,
        speed_reduction_pct=speed_reduction_pct,
    )

    stock_analysis = analyze_stock(
        farm_stock=farm_stock,
        inventory=flat_inv,
        gem_value_sfl=gem_value_sfl,
    )

    # Serialize raw API responses for the debug tab
    raw_farm_json    = json.dumps(raw,              indent=2, default=str)
    raw_prices_json  = json.dumps(sflworld_prices,  indent=2, default=str)
    raw_exchange_json = json.dumps(exchange,         indent=2, default=str)
    raw_land_json    = json.dumps(land_data,         indent=2, default=str)

    return render_template(
        "farm.html",
        analysis=analysis,
        recommendations=recommendations,
        recs_by_level=recs_by_level,
        profitability=profitability,
        boost_analysis=boost_analysis,
        exchange=exchange,
        gem_value_sfl=gem_value_sfl,
        land_data=land_data,
        sflworld_age=sflworld_age,
        sflworld_error=sflworld_error,
        farm_id=farm_id,
        speed_reduction_pct=speed_reduction_pct,
        speed_breakdown=boost_analysis.get("speed_breakdown", []),
        stock_analysis=stock_analysis,
        raw_farm_json=raw_farm_json,
        raw_prices_json=raw_prices_json,
        raw_exchange_json=raw_exchange_json,
        raw_land_json=raw_land_json,
    )


# ── P2P Price tracker ─────────────────────────────────────────────────────────

@app.route("/prices", methods=["GET"])
def prices():
    item_filter = request.args.get("item", "").strip()
    latest      = get_latest_prices()
    tracked     = get_tracked_items()
    history     = get_price_history(item_filter, days=90) if item_filter else []

    return render_template(
        "prices.html",
        latest=latest,
        tracked=tracked,
        history=history,
        item_filter=item_filter,
    )


@app.route("/prices/add", methods=["POST"])
def prices_add():
    item_name = request.form.get("item_name", "").strip()
    qty_raw   = request.form.get("quantity", "1").strip()
    sfl_raw   = request.form.get("total_sfl", "").strip()

    if not item_name:
        flash("Nom de l'item requis.", "error")
        return redirect(url_for("prices"))

    try:
        qty = float(qty_raw)
        sfl = float(sfl_raw)
        if qty <= 0 or sfl < 0:
            raise ValueError
    except (ValueError, TypeError):
        flash("Quantité et prix SFL doivent être des nombres positifs.", "error")
        return redirect(url_for("prices"))

    try:
        record_price(item_name, qty, sfl, source="manual")
        flash(f"Prix enregistré : {item_name} × {qty} = {sfl} SFL "
              f"({sfl/qty:.4f} SFL/unité)", "success")
    except Exception as exc:
        flash(f"Erreur lors de l'enregistrement : {exc}", "error")

    return redirect(url_for("prices", item=item_name))


@app.route("/prices/delete/<int:record_id>", methods=["POST"])
def prices_delete(record_id: int):
    try:
        delete_record(record_id)
        flash("Entrée supprimée.", "success")
    except Exception as exc:
        flash(f"Erreur : {exc}", "error")
    return redirect(url_for("prices"))


# ── Error handlers ────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return render_template("index.html"), 404


@app.errorhandler(500)
def server_error(e):
    logger.exception("Internal server error")
    flash("Une erreur inattendue s'est produite.", "error")
    return render_template("index.html"), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
