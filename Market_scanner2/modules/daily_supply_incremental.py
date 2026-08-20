"""Fast daily updater for the validated Daily Supply/Demand zone build.

Run the full ``daily_supply.py`` after changing detection rules or for a
periodic verification.  Run this file after each new daily candle to update
existing zones and build only the small recent-candle window where new zones
can become eligible.
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from modules import daily_supply as engine


STATE_FILE = engine.ROOT_DIR / "database" / "daily_supply_incremental_state.json"
TAIL_BUFFER_CANDLES = 12


def load_state():
    if not STATE_FILE.exists():
        return {}
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(data):
    state = {
        "last_processed_date": {
            symbol: frame.index[-1].strftime("%Y-%m-%d")
            for symbol, frame in data.items()
            if not frame.empty
        }
    }
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def load_records():
    with engine.db() as conn:
        return pd.read_sql_query("SELECT * FROM supply_zones", conn)


def zone_type(zone_id):
    parts = str(zone_id).split("|")
    return parts[1] if len(parts) > 1 else ""


def as_zone(row):
    return {
        "zone_type": zone_type(row["zone_id"]),
        "base_start": pd.Timestamp(row["base_start_date"]),
        "base_end": pd.Timestamp(row["base_end_date"]),
        "departure_start": pd.Timestamp(row["departure_start_date"]),
        "departure_end": pd.Timestamp(row["departure_end_date"]),
        "proximal": float(row["proximal_price"]),
        "distal": float(row["distal_price"]),
    }


def old_lifecycle(row):
    return {
        "test_count": int(row["test_count"]),
        "test_dates": row["test_dates"] or "",
        "last_test_date": row["last_test_date"],
        "first_retest_date": row["first_retest_date"],
        "invalidated": int(row["invalidated"]),
        "invalidation_date": row["invalidation_date"],
        "invalidation_price": row["invalidation_price"],
        "mfe": row["max_favorable_excursion_pct"],
        "mae": row["max_adverse_excursion_pct"],
        "reaction": row["first_retest_reaction_pct"],
    }


def was_touched_or_broken(zone, new_rows):
    if zone["zone_type"] == "SUPPLY":
        return bool(
            (new_rows["High"] >= zone["proximal"]).any()
            or (new_rows["Close"] > zone["distal"]).any()
        )
    return bool(
        (new_rows["Low"] <= zone["proximal"]).any()
        or (new_rows["Close"] < zone["distal"]).any()
    )


def freshness_and_status(life):
    if life["invalidated"]:
        return "BROKEN", "BROKEN"
    if life["test_count"] == 0:
        return "FRESH", "FRESH"
    if life["test_count"] <= engine.MAX_PREFERRED_TESTS:
        return "TESTED", "TESTED_ONCE"
    return "TESTED_MULTIPLE", "WEAK"


def quality_from_existing(row, life, relation):
    reasons = str(row["quality_reasons"])
    base_match = re.search(r"Base \+(\d+)", reasons)
    width_match = re.search(r"Width \+(\d+)", reasons)
    base_points = int(base_match.group(1)) if base_match else 1
    width_points = int(width_match.group(1)) if width_match else 0

    tests = life["test_count"]
    freshness_points = 3 if tests == 0 else 2 if tests == 1 else 1 if tests == 2 else 0
    location_points = 1 if relation in {"NEAR", "APPROACHING"} else 0
    score = min(
        10,
        freshness_points + int(row["departure_strength"]) + base_points + width_points + location_points,
    )
    quality_class = "A+" if score >= 8 else "A" if score >= 6 else "B" if score >= 4 else "WEAK"
    quality_reasons = (
        f"Freshness +{freshness_points}; Departure +{int(row['departure_strength'])}; "
        f"Base +{base_points}; Width +{width_points}; Location +{location_points}"
    )
    return score, quality_class, quality_reasons


def refresh_old_record(row, frame, new_rows):
    record = row.to_dict()
    zone = as_zone(row)
    life = old_lifecycle(row)

    # Recalculate only zones affected by the newly added candles.  This keeps
    # retest grouping, invalidation, and reaction metrics identical to the
    # reference lifecycle function without resurveying every historical zone.
    if not life["invalidated"] and was_touched_or_broken(zone, new_rows):
        life = engine.lifecycle(frame, zone)

    latest = float(frame.iloc[-1]["Close"])
    relation, distance = engine.current_relation(
        zone["zone_type"], latest, zone["proximal"], zone["distal"]
    )
    freshness, status = freshness_and_status(life)
    score, quality_class, quality_reasons = quality_from_existing(row, life, relation)

    record.update(
        test_count=life["test_count"],
        last_test_date=life["last_test_date"],
        test_dates=life["test_dates"],
        freshness=freshness,
        status=status,
        quality_score=score,
        quality_class=quality_class,
        quality_reasons=quality_reasons,
        invalidated=life["invalidated"],
        invalidation_date=life["invalidation_date"],
        invalidation_price=life["invalidation_price"],
        latest_close=latest,
        distance_pct=distance,
        relation=relation,
        first_retest_date=life["first_retest_date"],
        max_favorable_excursion_pct=life["mfe"],
        max_adverse_excursion_pct=life["mae"],
        first_retest_reaction_pct=life["reaction"],
    )
    return record


def refresh_symbol(records, symbol, frame, checkpoint):
    old_count = int(frame.index.searchsorted(checkpoint, side="right"))
    new_rows = frame.iloc[old_count:]
    if new_rows.empty:
        return records

    symbol_mask = records["symbol"] == symbol
    symbol_records = records[symbol_mask].copy()

    tail_size = len(new_rows) + TAIL_BUFFER_CANDLES
    tail = frame.iloc[-tail_size:]
    tail_start = tail.index[0].strftime("%Y-%m-%d")

    # Candidates with bases in this tail are the only ones newly eligible
    # since the checkpoint.  process_stock preserves the reference algorithm,
    # including its Supply/Demand competition and overlap merge behavior.
    _, recent_records = engine.process_stock(symbol, tail)
    old_before_tail = symbol_records[
        symbol_records["base_start_date"] < tail_start
    ]
    old_before_tail = [
        refresh_old_record(row, frame, new_rows)
        for _, row in old_before_tail.iterrows()
    ]

    other_symbols = records[~symbol_mask].to_dict("records")
    return pd.DataFrame(other_symbols + old_before_tail + recent_records)


def daily_update():
    data = engine.load_all_data()
    records = load_records()
    if records.empty:
        raise RuntimeError("No stored zones found. Run modules/daily_supply.py once first.")

    state = load_state()
    checkpoints = state.get("last_processed_date", {})
    latest_dates = {
        symbol: frame.index[-1].strftime("%Y-%m-%d")
        for symbol, frame in data.items()
        if not frame.empty
    }

    if not checkpoints:
        save_state(data)
        print("Incremental checkpoint created from the existing full rebuild.")
        engine.print_nearest_fresh_supply()
        return

    changed = [
        symbol for symbol, latest in latest_dates.items()
        if checkpoints.get(symbol, "") < latest
    ]

    if not changed:
        print("No new daily candles since the last incremental update.")
        engine.print_nearest_fresh_supply()
        return

    start = pd.Timestamp.now()
    for number, symbol in enumerate(sorted(changed), start=1):
        records = refresh_symbol(
            records,
            symbol,
            data[symbol],
            pd.Timestamp(checkpoints[symbol]),
        )
        print(f"[{number}/{len(changed)}] Updated {symbol}")

    engine.save_records(records.to_dict("records"))
    save_state(data)
    engine.print_nearest_fresh_supply()
    elapsed = (pd.Timestamp.now() - start).total_seconds()
    print(f"Incremental update complete in {elapsed:.2f} seconds.")


if __name__ == "__main__":
    if "--bootstrap" in sys.argv:
        save_state(engine.load_all_data())
        print("Incremental checkpoint reset to the latest daily data.")
    else:
        daily_update()
