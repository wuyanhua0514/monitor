"""Check stored metrics on mock data and return expected results for browser tests."""

import json
import sqlite3

import duckdb

from monitor_metrics import ATOMIC, COLUMNS, METRICS, chart_metric

with sqlite3.connect("file:native/metadata.db?mode=ro", uri=True) as meta:
    (dataset,) = meta.execute(
        "SELECT id FROM tables WHERE table_name='dmcall_records_online'"
    ).fetchone()
    (example,) = meta.execute(
        "SELECT id FROM slices WHERE datasource_id=? AND slice_name='Contact Reach Rate'",
        (dataset,),
    ).fetchone()
    (speech,) = meta.execute(
        "SELECT id FROM slices WHERE datasource_id=? AND slice_name='Calls with User Speech'",
        (dataset,),
    ).fetchone()
    metrics = dict(
        meta.execute(
            "SELECT metric_name,expression FROM sql_metrics WHERE table_id=?",
            (dataset,),
        )
    )
    assert metrics == {name: METRICS[name] for name in ATOMIC}
    assert (
        dict(
            meta.execute(
                "SELECT column_name,verbose_name FROM table_columns WHERE table_id=?",
                (dataset,),
            )
        )
        == COLUMNS
    )
    assert (
        meta.execute(
            "SELECT COUNT(*) FROM slices WHERE datasource_id=?", (dataset,)
        ).fetchone()[0]
        >= 21
    )
with duckdb.connect("native/monitor.duckdb", read_only=True) as conn:
    conn.execute("CREATE TEMP VIEW calls AS SELECT * FROM dmcall_records_online")
    assert conn.execute("""SELECT COUNT(*)=COUNT(DISTINCT call_id)
       AND COUNT(DISTINCT contact_id)=12000 AND COUNT(DISTINCT call_date)=30
       AND COUNT(DISTINCT duration_bucket)=7 AND COUNT(DISTINCT intention)=7
       AND BOOL_AND(cached_input_token_total<=input_token_total AND
                    tts_cache_hit_turn_count<=tts_cache_valid_turn_count AND
                    (bill_sec IS NULL)=NOT is_connected)
       FROM calls""").fetchone()[0]

    def query(where: str) -> dict:
        return dict(
            zip(
                METRICS,
                conn.execute(
                    f"SELECT {', '.join(METRICS.values())} FROM calls WHERE {where}"
                ).fetchone(),
            )
        )

    full = query("true")
    assert (
        full["Contacts Reached"] + full["Contacts Not Reached"]
        == full["Contacts Dialed"]
    )
    live = query("intention NOT IN ('G')")
    assert (
        query("intention IN ('G')")["Connected Call Count"]
        + live["Connected Call Count"]
        == full["Connected Call Count"]
    )
    assert live["Short Call Rate (≤ 5 s)"] <= live["Short Call Rate (≤ 10 s)"]
    assert (
        live["User Speech Rate (Excluding F/G)"]
        == query("intention NOT IN ('F','G')")["Connected Call Count"]
        / live["Connected Call Count"]
    )
    assert query("NOT is_connected")["Short Call Rate (≤ 5 s)"] is None
    assert (
        full["E2E Latency P95 (ms)"]
        == conn.execute(
            "SELECT quantile_cont(ms,.95) FROM (SELECT unnest(e2e_latency_samples_ms::DOUBLE[]) ms FROM calls)"
        ).fetchone()[0]
    )
    start, end = conn.execute(
        "SELECT min(call_date),min(call_date)+7 FROM calls"
    ).fetchone()
    where = f"""robot_id=10001 AND version_code='V17' AND intention IN ('A','C') AND
                intention NOT IN ('F','G') AND bill_sec>10 AND valid_talk_round>=3
                AND call_date>='{start}' AND call_date<'{end}'"""
    subset = query(where)
    assert subset["Connected Call Count"] > 0
    print(
        json.dumps(
            {
                "dataset": dataset,
                "example": example,
                "speech": speech,
                "excluded": dict(
                    conn.execute(
                        "SELECT version_code, COUNT(*) FROM calls WHERE is_connected AND intention NOT IN ('E','F','G') GROUP BY version_code"
                    ).fetchall()
                ),
                "measures": [chart_metric(name) for name in METRICS],
                "full": full,
                "subset": subset,
                "start": str(start),
                "end": str(end),
            }
        )
    )
