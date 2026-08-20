import sqlite3
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_FILE = ROOT_DIR / "database" / "scanner.db"


def main():

    conn = sqlite3.connect(DB_FILE)

    df = pd.read_sql_query(
        """
        SELECT *
        FROM supply_zones
        """,
        conn
    )

    conn.close()

    if df.empty:
        print("No supply zones found.")
        return

    print()
    print("=" * 60)
    print("FRESH DAILY SUPPLY ZONE ANALYSIS")
    print("=" * 60)

    print(f"Total zones : {len(df):,}")

    # --------------------------------------------------
    # FRESH
    # --------------------------------------------------

    fresh = df[
        df["freshness"] == "FRESH"
    ].copy()

    print()
    print(f"Fresh zones : {len(fresh):,}")

    # --------------------------------------------------
    # SUPPLY / DEMAND
    # --------------------------------------------------

    # zone_type is not currently stored separately in
    # the optimized table, so use the zone_id pattern
    # only if available.
    #
    # If not available, skip this section.

    # --------------------------------------------------
    # STATUS
    # --------------------------------------------------

    print()
    print("STATUS")
    print("-" * 60)

    print(
        df["status"]
        .value_counts()
        .to_string()
    )

    # --------------------------------------------------
    # QUALITY
    # --------------------------------------------------

    print()
    print("QUALITY")
    print("-" * 60)

    print(
        df["quality_class"]
        .value_counts()
        .to_string()
    )

    # --------------------------------------------------
    # FRESH QUALITY
    # --------------------------------------------------

    if not fresh.empty:

        print()
        print("FRESH QUALITY")
        print("-" * 60)

        print(
            fresh["quality_class"]
            .value_counts()
            .to_string()
        )

    # --------------------------------------------------
    # FRESH + STRONG
    # --------------------------------------------------

    fresh_strong = fresh[
        fresh["departure_strength"] >= 2
    ].copy()

    print()
    print(
        f"Fresh + Strong : "
        f"{len(fresh_strong):,}"
    )

    # --------------------------------------------------
    # FRESH + A / A+
    # --------------------------------------------------

    fresh_quality = fresh[
        fresh["quality_class"].isin(
            ["A+", "A"]
        )
    ].copy()

    print()
    print(
        f"Fresh + A/A+ : "
        f"{len(fresh_quality):,}"
    )

    # --------------------------------------------------
    # FRESH + NEAR
    # --------------------------------------------------

    fresh_near = fresh[
        fresh["relation"] == "NEAR"
    ].copy()

    print()
    print(
        f"Fresh + Near : "
        f"{len(fresh_near):,}"
    )

    # --------------------------------------------------
    # FRESH + APPROACHING
    # --------------------------------------------------

    fresh_approaching = fresh[
        fresh["relation"] == "APPROACHING"
    ].copy()

    print()
    print(
        f"Fresh + Approaching : "
        f"{len(fresh_approaching):,}"
    )

    # --------------------------------------------------
    # BEST CURRENT CANDIDATES
    # --------------------------------------------------

    best = fresh[
        (fresh["departure_strength"] >= 2)
        &
        (fresh["quality_class"].isin(["A+", "A"]))
        &
        (fresh["relation"].isin(
            ["NEAR", "APPROACHING"]
        ))
    ].copy()

    print()
    print("=" * 60)
    print(
        f"BEST FRESH ZONES : "
        f"{len(best):,}"
    )
    print("=" * 60)

    if not best.empty:

        display_columns = [
            "symbol",
            "base_start_date",
            "base_end_date",
            "proximal_price",
            "distal_price",
            "departure_strength",
            "departure_class",
            "departure_move_pct",
            "test_count",
            "freshness",
            "quality_score",
            "quality_class",
            "latest_close",
            "distance_pct",
            "relation"
        ]

        print(
            best[
                display_columns
            ]
            .sort_values(
                [
                    "quality_score",
                    "departure_strength"
                ],
                ascending=False
            )
            .head(30)
            .to_string(
                index=False
            )
        )

    else:

        print(
            "No zones currently meet "
            "all best-zone conditions."
        )

    print()
    print("=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()