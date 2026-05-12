"""
SQLite-based P2P price tracker.

Stores observed marketplace prices over time so we can analyse trends
and decide when it's worth selling an item.
"""

import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "prices.db"


@contextmanager
def _conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    """Create tables if they don't exist. Safe to call on every startup."""
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS price_records (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name      TEXT    NOT NULL,
                quantity       REAL    NOT NULL DEFAULT 1,
                total_sfl      REAL    NOT NULL,
                price_per_unit REAL    NOT NULL,
                source         TEXT    NOT NULL DEFAULT 'manual',
                farm_id        INTEGER,
                recorded_at    TEXT    NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_item ON price_records(item_name);
            CREATE INDEX IF NOT EXISTS idx_date ON price_records(recorded_at);
        """)
    logger.info("Price DB ready at %s", DB_PATH)


def record_price(
    item_name: str,
    quantity: float,
    total_sfl: float,
    source: str = "manual",
    farm_id: int | None = None,
    recorded_at: datetime | None = None,
) -> None:
    """Insert one price observation."""
    if quantity <= 0:
        raise ValueError("quantity must be > 0")
    price_per_unit = total_sfl / quantity
    ts = (recorded_at or datetime.utcnow()).isoformat(timespec="seconds")
    with _conn() as con:
        con.execute(
            """INSERT INTO price_records
               (item_name, quantity, total_sfl, price_per_unit, source, farm_id, recorded_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (item_name, quantity, total_sfl, price_per_unit, source, farm_id, ts),
        )
    logger.info("Recorded price: %s × %.4f = %.4f SFL (%s)", item_name, quantity, total_sfl, source)


def import_from_trades(farm_data: dict, farm_id: int) -> int:
    """
    Auto-import prices from the farm's trade listings.
    Only imports listings not already in the DB (deduped by farm_id + item + date).
    Returns the number of new records inserted.
    """
    listings = farm_data.get("farm", {}).get("trades", {}).get("listings", {})
    inserted = 0
    for listing in listings.values():
        items: dict = listing.get("items", {})
        total_sfl: float = listing.get("sfl", 0)
        created_ms: int = listing.get("createdAt", 0)
        if not items or total_sfl <= 0:
            continue
        # A listing can bundle multiple items; record each separately (prorated)
        for item_name, qty in items.items():
            if qty <= 0:
                continue
            # Prorate SFL if multiple item types in one listing (rare but possible)
            item_sfl = total_sfl * (qty / sum(items.values()))
            ts = datetime.utcfromtimestamp(created_ms / 1000) if created_ms else datetime.utcnow()

            # Dedupe: skip if we already have this exact listing
            with _conn() as con:
                existing = con.execute(
                    """SELECT id FROM price_records
                       WHERE item_name=? AND source='p2p_import' AND farm_id=?
                         AND ABS(total_sfl - ?) < 0.0001
                         AND DATE(recorded_at) = DATE(?)""",
                    (item_name, farm_id, item_sfl, ts.isoformat()),
                ).fetchone()
                if existing:
                    continue

            record_price(item_name, float(qty), item_sfl, source="p2p_import",
                         farm_id=farm_id, recorded_at=ts)
            inserted += 1

    return inserted


def get_price_history(item_name: str, days: int = 90) -> list[dict]:
    """Return chronological price records for one item, newest first."""
    since = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
    with _conn() as con:
        rows = con.execute(
            """SELECT * FROM price_records
               WHERE item_name=? AND recorded_at >= ?
               ORDER BY recorded_at DESC""",
            (item_name, since),
        ).fetchall()
    return [dict(r) for r in rows]


def get_latest_prices() -> dict[str, dict]:
    """
    Return the most recent price_per_unit for every tracked item.
    Also includes 7-day min/max/avg for trend context.
    """
    since_7d = (datetime.utcnow() - timedelta(days=7)).isoformat(timespec="seconds")
    with _conn() as con:
        # Latest price per item
        latest_rows = con.execute(
            """SELECT item_name,
                      price_per_unit,
                      recorded_at,
                      source
               FROM price_records p1
               WHERE recorded_at = (
                   SELECT MAX(recorded_at) FROM price_records p2
                   WHERE p2.item_name = p1.item_name
               )
               GROUP BY item_name"""
        ).fetchall()

        # 7-day stats
        stats_rows = con.execute(
            """SELECT item_name,
                      COUNT(*)        AS observations,
                      MIN(price_per_unit) AS min_7d,
                      MAX(price_per_unit) AS max_7d,
                      AVG(price_per_unit) AS avg_7d
               FROM price_records
               WHERE recorded_at >= ?
               GROUP BY item_name""",
            (since_7d,),
        ).fetchall()

    stats_by_item = {r["item_name"]: dict(r) for r in stats_rows}

    result = {}
    for row in latest_rows:
        name = row["item_name"]
        result[name] = {
            "latest_price": row["price_per_unit"],
            "last_seen": row["recorded_at"],
            "source": row["source"],
            **stats_by_item.get(name, {}),
        }
    return result


def get_tracked_items() -> list[str]:
    """Return all distinct item names that have at least one price record."""
    with _conn() as con:
        rows = con.execute(
            "SELECT DISTINCT item_name FROM price_records ORDER BY item_name"
        ).fetchall()
    return [r["item_name"] for r in rows]


def delete_record(record_id: int) -> None:
    with _conn() as con:
        con.execute("DELETE FROM price_records WHERE id=?", (record_id,))
