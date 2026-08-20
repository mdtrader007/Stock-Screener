import sys
import sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd


# ============================================================
# PATHS
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_FILE = ROOT_DIR / "database" / "scanner.db"


# ============================================================
# TEST SETTINGS
# ============================================================

# Start with 10.
# After verification change to:
#
# TEST_STOCK_LIMIT = None
#
TEST_STOCK_LIMIT = None

MAX_WORKERS = 8


# ============================================================
# ZONE SETTINGS
# ============================================================

MIN_BASE_CANDLES = 2
MAX_BASE_CANDLES = 4

DEPARTURE_CANDLES = 3

BASE_MAX_RANGE_PCT = 8.0

DEPARTURE_MIN_MOVE_PCT = 2.0

BASE_TO_DEPARTURE_RANGE_MULTIPLE = 1.50

DEPARTURE_MIN_BODY_MULTIPLE = 1.50

MAX_PREFERRED_TESTS = 1

NEAR_MAX_DISTANCE_PCT = 2.0
APPROACHING_MAX_DISTANCE_PCT = 5.0

NARROW_ZONE_MAX_WIDTH_PCT = 3.0


# ============================================================
# DATABASE
# ============================================================

def db():

    return sqlite3.connect(DB_FILE)


def init_table():

    with db() as conn:

        conn.execute("""
        CREATE TABLE IF NOT EXISTS supply_zones (

            zone_id TEXT PRIMARY KEY,

            symbol TEXT NOT NULL,

            base_start_date TEXT NOT NULL,
            base_end_date TEXT NOT NULL,

            proximal_price REAL NOT NULL,
            distal_price REAL NOT NULL,

            zone_width REAL NOT NULL,
            zone_width_pct REAL NOT NULL,

            departure_start_date TEXT NOT NULL,
            departure_end_date TEXT NOT NULL,

            departure_strength INTEGER NOT NULL,
            departure_class TEXT NOT NULL,

            departure_move_pct REAL NOT NULL,
            departure_range_multiple REAL NOT NULL,
            departure_body_multiple REAL NOT NULL,
            departure_directional_ratio REAL NOT NULL,
            departure_pullback_pct REAL NOT NULL,

            creation_date TEXT NOT NULL,

            test_count INTEGER NOT NULL,
            last_test_date TEXT,
            test_dates TEXT,

            freshness TEXT NOT NULL,
            status TEXT NOT NULL,

            quality_score INTEGER NOT NULL,
            quality_class TEXT NOT NULL,
            quality_reasons TEXT NOT NULL,

            invalidated INTEGER NOT NULL,
            invalidation_date TEXT,
            invalidation_price REAL,

            latest_close REAL NOT NULL,
            distance_pct REAL,
            relation TEXT,

            first_retest_date TEXT,

            max_favorable_excursion_pct REAL,
            max_adverse_excursion_pct REAL,
            first_retest_reaction_pct REAL
        )
        """)


# ============================================================
# LOAD ALL DATA
# ============================================================

def load_all_data():

    print()
    print("Loading all Daily data into memory...")

    with db() as conn:

        df = pd.read_sql_query(
            """
            SELECT
                symbol,
                date,
                open,
                high,
                low,
                close,
                volume
            FROM daily_prices
            ORDER BY symbol, date
            """,
            conn
        )

    if df.empty:

        return {}


    df["date"] = pd.to_datetime(
        df["date"]
    )

    df["symbol"] = (
        df["symbol"]
        .astype(str)
        .str.strip()
        .str.upper()
    )


    result = {}

    for symbol, g in df.groupby(
        "symbol",
        sort=False
    ):

        x = g.sort_values(
            "date"
        ).copy()

        x = x.drop_duplicates(
            "date"
        )

        x = x.set_index(
            "date"
        )

        x = x[
            [
                "open",
                "high",
                "low",
                "close",
                "volume"
            ]
        ]

        x.columns = [
            "Open",
            "High",
            "Low",
            "Close",
            "Volume"
        ]

        result[symbol] = x


    print(
        f"Loaded {len(df):,} records "
        f"for {len(result)} stocks."
    )

    return result


# ============================================================
# CANDLE FEATURES
# ============================================================

def prepare_frame(frame):

    x = frame.copy()

    x["Range"] = (
        x["High"] -
        x["Low"]
    ).clip(
        lower=0.000001
    )

    x["Body"] = (
        x["Close"] -
        x["Open"]
    ).abs()

    x["Bull"] = (
        x["Close"] >
        x["Open"]
    )

    x["Bear"] = (
        x["Close"] <
        x["Open"]
    )

    return x


# ============================================================
# PERCENT
# ============================================================

def pct(old, new):

    if old == 0:

        return 0.0

    return (
        (new - old)
        / old
        * 100
    )


# ============================================================
# DEPARTURE CHECK
# ============================================================

def departure_check(
    base,
    departure,
    direction
):

    base_range = max(
        float(
            base["Range"].mean()
        ),
        0.000001
    )

    dep_range = float(
        departure["Range"].mean()
    )

    base_body = max(
        float(
            base["Body"].mean()
        ),
        0.000001
    )

    dep_body = float(
        departure["Body"].mean()
    )

    range_multiple = (
        dep_range /
        base_range
    )

    body_multiple = (
        dep_body /
        base_body
    )

    if direction == "BEAR":

        directional_ratio = float(
            departure["Bear"].mean()
        )

    else:

        directional_ratio = float(
            departure["Bull"].mean()
        )

    start_price = float(
        base.iloc[-1]["Close"]
    )

    end_price = float(
        departure.iloc[-1]["Close"]
    )

    move_pct = abs(
        pct(
            start_price,
            end_price
        )
    )

    if direction == "BEAR":

        pullback = (
            departure["Close"]
            -
            departure["Close"].cummin()
        ).max()

    else:

        pullback = (
            departure["Close"].cummax()
            -
            departure["Close"]
        ).max()


    pullback_pct = (
        abs(
            float(pullback)
        )
        /
        max(
            abs(start_price),
            0.000001
        )
        *
        100
    )


    strong = (

        directional_ratio >= 0.66

        and

        move_pct >=
        DEPARTURE_MIN_MOVE_PCT

        and

        range_multiple >=
        BASE_TO_DEPARTURE_RANGE_MULTIPLE

        and

        body_multiple >=
        DEPARTURE_MIN_BODY_MULTIPLE
    )


    strength = 0


    if (
        move_pct >= 5
        or
        range_multiple >= 2.5
    ):

        strength += 1

    elif (
        move_pct >= 3
        or
        range_multiple >= 2
    ):

        strength += 1


    if body_multiple >= 2.5:

        strength += 1

    elif body_multiple >= DEPARTURE_MIN_BODY_MULTIPLE:

        strength += 1


    if (
        directional_ratio >= 0.85
        and
        pullback_pct <=
        move_pct * 0.35
    ):

        strength += 1


    strength = min(
        strength,
        3
    )


    classes = {

        3: "VERY STRONG",
        2: "STRONG",
        1: "MODERATE",
        0: "WEAK"
    }


    return {

        "valid":
            strong,

        "strength":
            strength,

        "strength_class":
            classes[strength],

        "move_pct":
            round(
                move_pct,
                4
            ),

        "range_multiple":
            round(
                range_multiple,
                4
            ),

        "body_multiple":
            round(
                body_multiple,
                4
            ),

        "directional_ratio":
            round(
                directional_ratio,
                4
            ),

        "pullback_pct":
            round(
                pullback_pct,
                4
            )
    }


# ============================================================
# CANDIDATE DETECTION
# ============================================================

def detect_candidates(
    symbol,
    frame
):
    """
    Build all historical Supply and Demand candidates before any
    current-price filtering.  The final reporting query selects the
    nearest qualifying Fresh Supply zone from those completed results.
    """

    x = prepare_frame(frame)

    n = len(x)

    if n < (
        MAX_BASE_CANDLES
        + DEPARTURE_CANDLES
        + 5
    ):
        return []

    candidates = []

    # --------------------------------------------------------
    # Scan the complete historical base window.  Current price is
    # deliberately not considered here: it is only relevant after
    # a zone's departure and lifecycle have been fully evaluated.
    # --------------------------------------------------------

    for start in range(
        0,
        n -
        MAX_BASE_CANDLES -
        DEPARTURE_CANDLES
    ):

        best = None

        for base_len in range(
            MIN_BASE_CANDLES,
            MAX_BASE_CANDLES + 1
        ):

            base_end = (
                start +
                base_len
            )

            base = x.iloc[
                start:
                base_end
            ]

            # ----------------------------------------------
            # Base width
            # ----------------------------------------------

            base_high = float(
                base["High"].max()
            )

            base_low = float(
                base["Low"].min()
            )

            base_average = max(
                float(
                    base["Close"].mean()
                ),
                0.000001
            )

            base_width_pct = (
                (
                    base_high -
                    base_low
                )
                /
                base_average
                *
                100
            )

            if (
                base_width_pct >
                BASE_MAX_RANGE_PCT
            ):
                continue

            # ----------------------------------------------
            # Reject directional bases
            # ----------------------------------------------

            bull_ratio = float(
                base["Bull"].mean()
            )

            bear_ratio = float(
                base["Bear"].mean()
            )

            if bull_ratio > 0.80:
                continue

            if bear_ratio > 0.80:
                continue

            # ----------------------------------------------
            # Departure
            # ----------------------------------------------

            departure = x.iloc[
                base_end:
                base_end +
                DEPARTURE_CANDLES
            ]

            if len(departure) < DEPARTURE_CANDLES:
                continue

            # ----------------------------------------------
            # SUPPLY
            # ----------------------------------------------

            supply_metrics = departure_check(
                base,
                departure,
                "BEAR"
            )

            if supply_metrics["valid"]:

                candidate = {
                "symbol":
                    symbol,

                "zone_type":
                    "SUPPLY",

                "base_start":
                    base.index[0],

                "base_end":
                    base.index[-1],

                "departure_start":
                    departure.index[0],

                "departure_end":
                    departure.index[-1],

                "proximal":
                    base_low,

                "distal":
                    base_high,

                "base_width_pct":
                    round(
                        base_width_pct,
                        4
                    ),

                "strength":
                    supply_metrics[
                        "strength"
                    ],

                "strength_class":
                    supply_metrics[
                        "strength_class"
                    ],

                "move_pct":
                    supply_metrics[
                        "move_pct"
                    ],

                "range_multiple":
                    supply_metrics[
                        "range_multiple"
                    ],

                "body_multiple":
                    supply_metrics[
                        "body_multiple"
                    ],

                "directional_ratio":
                    supply_metrics[
                        "directional_ratio"
                    ],

                "pullback_pct":
                    supply_metrics[
                        "pullback_pct"
                    ]
                }

                # Keep the strongest candidate for the same base
                # start point, regardless of whether it is Supply
                # or Demand.  This preserves the original logic.
                if (
                    best is None
                    or
                    candidate["strength"]
                    >
                    best["strength"]
                ):
                    best = candidate

            # ----------------------------------------------
            # DEMAND
            # ----------------------------------------------

            demand_metrics = departure_check(
                base,
                departure,
                "BULL"
            )

            if demand_metrics["valid"]:

                candidate = {
                    "symbol": symbol,
                    "zone_type": "DEMAND",
                    "base_start": base.index[0],
                    "base_end": base.index[-1],
                    "departure_start": departure.index[0],
                    "departure_end": departure.index[-1],
                    "proximal": base_high,
                    "distal": base_low,
                    "base_width_pct": round(base_width_pct, 4),
                    "strength": demand_metrics["strength"],
                    "strength_class": demand_metrics["strength_class"],
                    "move_pct": demand_metrics["move_pct"],
                    "range_multiple": demand_metrics["range_multiple"],
                    "body_multiple": demand_metrics["body_multiple"],
                    "directional_ratio": demand_metrics["directional_ratio"],
                    "pullback_pct": demand_metrics["pullback_pct"],
                }

                if (
                    best is None
                    or
                    candidate["strength"]
                    >
                    best["strength"]
                ):
                    best = candidate

        if best is not None:
            candidates.append(best)

    return candidates


# ============================================================
# MERGE OVERLAPPING ZONES
# ============================================================

def merge_zones(
    zones
):

    if not zones:

        return []


    # --------------------------------------------------------
    # Process newest / strongest first
    # --------------------------------------------------------

    zones = sorted(
        zones,
        key=lambda z: (
            z["base_end"],
            z["strength"]
        ),
        reverse=True
    )


    selected = []


    for candidate in zones:

        duplicate = False


        for existing in selected:

            if (
                candidate["zone_type"]
                !=
                existing["zone_type"]
            ):

                continue


            # ----------------------------------------------
            # Time overlap
            # ----------------------------------------------

            time_overlap = (

                candidate["base_start"]
                <=
                existing["departure_end"]

                and

                existing["base_start"]
                <=
                candidate["departure_end"]
            )


            if not time_overlap:

                continue


            # ----------------------------------------------
            # Price overlap
            # ----------------------------------------------

            c_low = min(
                candidate["proximal"],
                candidate["distal"]
            )

            c_high = max(
                candidate["proximal"],
                candidate["distal"]
            )

            e_low = min(
                existing["proximal"],
                existing["distal"]
            )

            e_high = max(
                existing["proximal"],
                existing["distal"]
            )


            overlap_low = max(
                c_low,
                e_low
            )

            overlap_high = min(
                c_high,
                e_high
            )


            if overlap_high < overlap_low:

                continue


            overlap = (
                overlap_high -
                overlap_low
            )


            c_width = max(
                c_high -
                c_low,
                0.000001
            )

            e_width = max(
                e_high -
                e_low,
                0.000001
            )


            overlap_ratio = (
                overlap /
                min(
                    c_width,
                    e_width
                )
            )


            if overlap_ratio >= 0.60:

                duplicate = True
                break


        if not duplicate:

            selected.append(
                candidate
            )


    return sorted(
        selected,
        key=lambda z:
        z["departure_end"]
    )


# ============================================================
# CURRENT RELATION
# ============================================================

def current_relation(
    zone_type,
    latest,
    proximal,
    distal
):

    if zone_type == "SUPPLY":

        if latest > distal:

            return (
                "BROKEN",
                0.0
            )

        if latest >= proximal:

            return (
                "INSIDE",
                0.0
            )

        distance = (
            proximal -
            latest
        ) / max(
            latest,
            0.000001
        ) * 100


    else:

        if latest < distal:

            return (
                "BROKEN",
                0.0
            )

        if latest <= proximal:

            return (
                "INSIDE",
                0.0
            )

        distance = (
            latest -
            proximal
        ) / max(
            latest,
            0.000001
        ) * 100


    if distance <= NEAR_MAX_DISTANCE_PCT:

        relation = "NEAR"

    elif (
        distance <=
        APPROACHING_MAX_DISTANCE_PCT
    ):

        relation = "APPROACHING"

    else:

        relation = "FAR"


    return (
        relation,
        round(
            distance,
            4
        )
    )


# ============================================================
# FAST LIFECYCLE
# ============================================================

def lifecycle(
    x,
    zone
):

    creation = (
        zone["departure_end"]
    )

    later = x[
        x.index >
        creation
    ]


    if later.empty:

        return {

            "test_count": 0,
            "test_dates": "",
            "last_test_date": None,
            "first_retest_date": None,

            "invalidated": 0,
            "invalidation_date": None,
            "invalidation_price": None,

            "mfe": None,
            "mae": None,
            "reaction": None
        }


    proximal = (
        zone["proximal"]
    )

    distal = (
        zone["distal"]
    )

    highs = later[
        "High"
    ].to_numpy()

    lows = later[
        "Low"
    ].to_numpy()

    closes = later[
        "Close"
    ].to_numpy()


    dates = later.index


    # --------------------------------------------------------
    # Invalidation
    # --------------------------------------------------------

    if zone["zone_type"] == "SUPPLY":

        broken_mask = (
            closes >
            distal
        )

        enter_mask = (
            highs >= proximal
        )

    else:

        broken_mask = (
            closes <
            distal
        )

        enter_mask = (
            lows <= proximal
        )


    broken_positions = np.flatnonzero(
        broken_mask
    )


    if len(broken_positions):

        stop = int(
            broken_positions[0]
        )

        invalidated = 1

        invalidation_date = (
            dates[stop].strftime(
                "%Y-%m-%d"
            )
        )

        invalidation_price = float(
            closes[stop]
        )

        enter_mask = enter_mask[
            :stop
        ]

        highs = highs[
            :stop
        ]

        lows = lows[
            :stop
        ]

        closes = closes[
            :stop
        ]

        dates = dates[
            :stop
        ]

    else:

        invalidated = 0

        invalidation_date = None

        invalidation_price = None


    # --------------------------------------------------------
    # Test visits
    # --------------------------------------------------------

    test_positions = np.flatnonzero(
        enter_mask
    )


    test_dates = []


    if len(test_positions):

        # Consecutive candles inside the zone
        # count as ONE visit.

        visit_breaks = np.r_[

            True,

            np.diff(
                test_positions
            ) > 1
        ]


        visit_positions = (
            test_positions[
                visit_breaks
            ]
        )


        for pos in visit_positions:

            test_dates.append(
                dates[
                    pos
                ].strftime(
                    "%Y-%m-%d"
                )
            )


    test_count = len(
        test_dates
    )


    first_retest_date = (
        test_dates[0]
        if test_dates
        else None
    )

    last_test_date = (
        test_dates[-1]
        if test_dates
        else None
    )


    # --------------------------------------------------------
    # First retest reaction
    # --------------------------------------------------------

    mfe = None
    mae = None
    reaction = None


    if len(test_positions):

        first_pos = int(
            test_positions[0]
        )

        after = x[
            x.index >
            dates[first_pos]
        ].iloc[
            :10
        ]


        if not after.empty:

            entry_close = float(
                x.loc[
                    dates[first_pos],
                    "Close"
                ]
            )


            if zone["zone_type"] == "SUPPLY":

                mfe = (
                    entry_close -
                    float(
                        after["Low"].min()
                    )
                ) / entry_close * 100

                mae = (
                    float(
                        after["High"].max()
                    )
                    -
                    entry_close
                ) / entry_close * 100

            else:

                mfe = (
                    float(
                        after["High"].max()
                    )
                    -
                    entry_close
                ) / entry_close * 100

                mae = (
                    entry_close -
                    float(
                        after["Low"].min()
                    )
                ) / entry_close * 100


            reaction = round(
                mfe,
                4
            )


    return {

        "test_count":
            test_count,

        "test_dates":
            ",".join(
                test_dates
            ),

        "last_test_date":
            last_test_date,

        "first_retest_date":
            first_retest_date,

        "invalidated":
            invalidated,

        "invalidation_date":
            invalidation_date,

        "invalidation_price":
            invalidation_price,

        "mfe":
            round(
                mfe,
                4
            )
            if mfe is not None
            else None,

        "mae":
            round(
                mae,
                4
            )
            if mae is not None
            else None,

        "reaction":
            reaction
    }


# ============================================================
# QUALITY
# ============================================================

def quality(
    zone,
    life,
    relation
):

    tests = (
        life["test_count"]
    )


    if tests == 0:

        freshness = 3

    elif tests == 1:

        freshness = 2

    elif tests == 2:

        freshness = 1

    else:

        freshness = 0


    departure = int(
        zone["strength"]
    )


    if (
        zone["base_width_pct"]
        <= 3
    ):

        base_points = 2

    else:

        base_points = 1


    zone_width_pct = (

        abs(
            zone["distal"] -
            zone["proximal"]
        )
        /
        max(
            abs(
                zone["proximal"]
            ),
            0.000001
        )
        *
        100
    )


    width_points = (

        1
        if
        zone_width_pct
        <=
        NARROW_ZONE_MAX_WIDTH_PCT
        else
        0
    )


    location_points = (

        1
        if relation in {
            "NEAR",
            "APPROACHING"
        }
        else
        0
    )


    score = min(
        10,
        freshness
        +
        departure
        +
        base_points
        +
        width_points
        +
        location_points
    )


    if score >= 8:

        quality_class = "A+"

    elif score >= 6:

        quality_class = "A"

    elif score >= 4:

        quality_class = "B"

    else:

        quality_class = "WEAK"


    reasons = (
        f"Freshness +{freshness}; "
        f"Departure +{departure}; "
        f"Base +{base_points}; "
        f"Width +{width_points}; "
        f"Location +{location_points}"
    )


    return (
        score,
        quality_class,
        reasons
    )


# ============================================================
# BUILD STOCK ZONES
# ============================================================

def process_stock(
    symbol,
    frame
):

    x = prepare_frame(
        frame
    )


    if x.empty:

        return (
            symbol,
            []
        )


    latest = float(
        x.iloc[-1]["Close"]
    )


    candidates = detect_candidates(
        symbol,
        x
    )


    # --------------------------------------------------------
    # MERGE overlapping zones
    # --------------------------------------------------------

    candidates = merge_zones(
        candidates
    )


    records = []


    for zone in candidates:

        life = lifecycle(
            x,
            zone
        )


        relation, distance = (
            current_relation(
                zone["zone_type"],
                latest,
                zone["proximal"],
                zone["distal"]
            )
        )


        score, quality_class, reasons = (
            quality(
                zone,
                life,
                relation
            )
        )


        zone_width = abs(
            zone["distal"] -
            zone["proximal"]
        )


        zone_width_pct = (
            zone_width
            /
            max(
                abs(
                    zone["proximal"]
                ),
                0.000001
            )
            *
            100
        )


        if life["invalidated"]:

            status = "BROKEN"

        elif life["test_count"] == 0:

            status = "FRESH"

        elif (
            life["test_count"]
            <=
            MAX_PREFERRED_TESTS
        ):

            status = "TESTED_ONCE"

        else:

            status = "WEAK"


        if life["invalidated"]:

            freshness = "BROKEN"

        elif life["test_count"] == 0:

            freshness = "FRESH"

        elif life["test_count"] == 1:

            freshness = "TESTED"

        else:

            freshness = "TESTED_MULTIPLE"


        zone_id = (

            f"{symbol}|"
            f"{zone['zone_type']}|"
            f"{zone['base_start'].strftime('%Y-%m-%d')}|"
            f"{zone['base_end'].strftime('%Y-%m-%d')}|"
            f"{zone['departure_end'].strftime('%Y-%m-%d')}|"
            f"{zone['proximal']:.4f}|"
            f"{zone['distal']:.4f}"
        )


        record = {

            "zone_id":
                zone_id,

            "symbol":
                symbol,

            "base_start_date":
                zone[
                    "base_start"
                ].strftime(
                    "%Y-%m-%d"
                ),

            "base_end_date":
                zone[
                    "base_end"
                ].strftime(
                    "%Y-%m-%d"
                ),

            "proximal_price":
                round(
                    zone["proximal"],
                    4
                ),

            "distal_price":
                round(
                    zone["distal"],
                    4
                ),

            "zone_width":
                round(
                    zone_width,
                    4
                ),

            "zone_width_pct":
                round(
                    zone_width_pct,
                    4
                ),

            "departure_start_date":
                zone[
                    "departure_start"
                ].strftime(
                    "%Y-%m-%d"
                ),

            "departure_end_date":
                zone[
                    "departure_end"
                ].strftime(
                    "%Y-%m-%d"
                ),

            "departure_strength":
                zone["strength"],

            "departure_class":
                zone[
                    "strength_class"
                ],

            "departure_move_pct":
                zone["move_pct"],

            "departure_range_multiple":
                zone[
                    "range_multiple"
                ],

            "departure_body_multiple":
                zone[
                    "body_multiple"
                ],

            "departure_directional_ratio":
                zone[
                    "directional_ratio"
                ],

            "departure_pullback_pct":
                zone[
                    "pullback_pct"
                ],

            "creation_date":
                zone[
                    "departure_end"
                ].strftime(
                    "%Y-%m-%d"
                ),

            "test_count":
                life[
                    "test_count"
                ],

            "last_test_date":
                life[
                    "last_test_date"
                ],

            "test_dates":
                life[
                    "test_dates"
                ],

            "freshness":
                freshness,

            "status":
                status,

            "quality_score":
                score,

            "quality_class":
                quality_class,

            "quality_reasons":
                reasons,

            "invalidated":
                life[
                    "invalidated"
                ],

            "invalidation_date":
                life[
                    "invalidation_date"
                ],

            "invalidation_price":
                life[
                    "invalidation_price"
                ],

            "latest_close":
                latest,

            "distance_pct":
                distance,

            "relation":
                relation,

            "first_retest_date":
                life[
                    "first_retest_date"
                ],

            "max_favorable_excursion_pct":
                life["mfe"],

            "max_adverse_excursion_pct":
                life["mae"],

            "first_retest_reaction_pct":
                life["reaction"]
        }


        records.append(
            record
        )


    return (
        symbol,
        records
    )


# ============================================================
# SAVE
# ============================================================

def save_records(
    records
):

    init_table()


    columns = [

        "zone_id",
        "symbol",

        "base_start_date",
        "base_end_date",

        "proximal_price",
        "distal_price",

        "zone_width",
        "zone_width_pct",

        "departure_start_date",
        "departure_end_date",

        "departure_strength",
        "departure_class",

        "departure_move_pct",
        "departure_range_multiple",
        "departure_body_multiple",
        "departure_directional_ratio",
        "departure_pullback_pct",

        "creation_date",

        "test_count",
        "last_test_date",
        "test_dates",

        "freshness",
        "status",

        "quality_score",
        "quality_class",
        "quality_reasons",

        "invalidated",
        "invalidation_date",
        "invalidation_price",

        "latest_close",
        "distance_pct",
        "relation",

        "first_retest_date",

        "max_favorable_excursion_pct",
        "max_adverse_excursion_pct",
        "first_retest_reaction_pct"
    ]


    if not records:

        print(
            "No zones found."
        )

        return


    df = pd.DataFrame(
        records
    )


    df = df[
        columns
    ]


    with db() as conn:

        conn.execute(
            "DELETE FROM supply_zones"
        )


        df.to_sql(
            "supply_zones",
            conn,
            if_exists="append",
            index=False
        )


        conn.commit()


    print()
    print(
        f"Saved {len(df):,} supply zones."
    )




# ============================================================
# NEAREST FRESH SUPPLY WITHIN 3%
# ============================================================

def print_nearest_fresh_supply():
    """
    Print ONLY the nearest Fresh Daily Supply Zone per stock
    when the Supply proximal price is above current price and
    within 3%.
    """

    with db() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                zone_id,
                symbol,
                proximal_price,
                distal_price,
                departure_move_pct,
                departure_class,
                quality_score,
                quality_class,
                creation_date,
                test_count,
                freshness,
                status,
                invalidated,
                latest_close
            FROM supply_zones
            WHERE zone_id LIKE '%|SUPPLY|%'
              AND freshness = 'FRESH'
              AND status = 'FRESH'
              AND invalidated = 0
            """,
            conn
        )

    if df.empty:
        print()
        print("No Fresh Supply Zones found.")
        print("# Stocks with Fresh Supply within 3% : 0")
        return

    # --------------------------------------------------------
    # Supply must be ABOVE current price.
    # Proximal is the nearest edge of Supply.
    # --------------------------------------------------------

    df = df[
        df["proximal_price"] >
        df["latest_close"]
    ].copy()

    if df.empty:
        print()
        print("No Fresh Supply Zones are above current price.")
        print("# Stocks with Fresh Supply within 3% : 0")
        return

    # --------------------------------------------------------
    # Recalculate distance using current/latest close.
    # --------------------------------------------------------

    df["distance_pct"] = (
        (
            df["proximal_price"] -
            df["latest_close"]
        )
        /
        df["latest_close"]
    ) * 100

    # --------------------------------------------------------
    # FINAL RANGE: 3% or closer.  There is no independent lower
    # distance bound; the preceding above-price filter establishes it.
    # --------------------------------------------------------

    df = df[
        df["distance_pct"] <= 3.0
    ].copy()

    if df.empty:
        print()
        print(
            "No Fresh Supply Zones within 3% "
            "of current price."
        )
        print(
            "# Stocks with Fresh Supply within 3% : 0"
        )
        return

    # --------------------------------------------------------
    # ONLY nearest qualifying zone per stock.
    #
    # If distance ties, prefer higher quality and stronger
    # departure.
    # --------------------------------------------------------

    df = df.sort_values(
        [
            "symbol",
            "distance_pct",
            "quality_score",
            "departure_move_pct"
        ],
        ascending=[
            True,
            True,
            False,
            False
        ]
    )

    nearest = (
        df.groupby(
            "symbol",
            as_index=False
        )
        .first()
    )

    nearest = nearest.sort_values(
        "distance_pct"
    )

    nearest["relation"] = "WITHIN_3%"

    print()
    print("#" * 60)
    print(
        "NEAREST FRESH DAILY SUPPLY ZONES"
    )
    print("#" * 60)
    print()

    display = nearest[
        [
            "symbol",
            "latest_close",
            "proximal_price",
            "distal_price",
            "distance_pct",
            "relation",
            "departure_move_pct",
            "departure_class",
            "quality_score",
            "quality_class",
            "creation_date",
            "test_count"
        ]
    ].copy()

    print(
        display.to_string(
            index=False,
            formatters={
                "latest_close":
                    "{:.2f}".format,

                "proximal_price":
                    "{:.2f}".format,

                "distal_price":
                    "{:.2f}".format,

                "distance_pct":
                    "{:.2f}".format,

                "departure_move_pct":
                    "{:.2f}".format,
            }
        )
    )

    print()
    print(
        f"# Stocks with Fresh Supply within 3% : "
        f"{len(nearest)}"
    )
    print(
        f"# Fresh Supply zones selected      : "
        f"{len(nearest)}"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 60)
    print("OPTIMIZED DAILY SUPPLY ZONE ENGINE")
    print("=" * 60)


    data = load_all_data()


    if not data:

        print(
            "No daily_prices data found."
        )

        return


    symbols = sorted(
        data.keys()
    )


    print(
        f"Available stocks : "
        f"{len(symbols)}"
    )


    if TEST_STOCK_LIMIT is not None:

        symbols = symbols[
            :TEST_STOCK_LIMIT
        ]

        print(
            f"TEST MODE        : "
            f"{len(symbols)} stocks"
        )

    else:

        print(
            "PRODUCTION MODE  : "
            f"{len(symbols)} stocks"
        )


    print(
        f"Workers          : "
        f"{MAX_WORKERS}"
    )

    print("=" * 60)


    start = pd.Timestamp.now()


    all_records = []


    with ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    ) as executor:


        futures = {

            executor.submit(
                process_stock,
                symbol,
                data[symbol]
            ):
            symbol

            for symbol in symbols

        }


        completed = 0


        for future in as_completed(
            futures
        ):

            symbol = futures[
                future
            ]


            try:

                name, records = (
                    future.result()
                )


                all_records.extend(
                    records
                )


                completed += 1


                print(
                    f"[{completed}/{len(symbols)}] "
                    f"{name:<15} "
                    f"Supply/Demand Zones: "
                    f"{len(records)}"
                )


            except Exception as e:

                completed += 1


                print(
                    f"[{completed}/{len(symbols)}] "
                    f"{symbol:<15} "
                    f"ERROR: {e}"
                )


    save_records(
        all_records
    )

    # Show only the nearest Fresh Supply Zone per stock
    # when it is above current price and within 3%.
    print_nearest_fresh_supply()


    elapsed = (
        pd.Timestamp.now() -
        start
    ).total_seconds()


    print()
    print("=" * 60)
    print("BUILD COMPLETE")
    print("=" * 60)

    print(
        f"Stocks processed : "
        f"{len(symbols)}"
    )

    print(
        f"Total zones      : "
        f"{len(all_records)}"
    )

    print(
        f"Processing time  : "
        f"{elapsed:.2f} seconds"
    )


    if symbols:

        print(
            f"Average/stock    : "
            f"{elapsed / len(symbols):.2f} seconds"
        )


    print("=" * 60)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()
