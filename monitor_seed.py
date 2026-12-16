"""Add a separate Monitor database and dashboard without rewriting user edits."""

import json
from pathlib import Path

import duckdb
from superset.app import create_app

from monitor_metrics import (
    ATOMIC,
    COLUMNS,
    COUNT_FILTERS,
    EXCLUDE_G,
    METRICS,
    ROWS,
    chart_metric,
    number_format,
)

ROOT = Path(__file__).resolve().parent
PATH = ROOT / "native/monitor.duckdb"
TABLE = "dmcall_records_online"
NAME = "Monitor DuckDB"
SLUG = "monitor-demo"


def generate() -> None:
    if PATH.exists():
        return
    tmp = PATH.with_suffix(".building")
    with duckdb.connect(str(tmp)) as conn:
        conn.execute((ROOT / "monitor.sql").read_text())
        conn.execute(f"SELECT {', '.join(METRICS.values())} FROM {TABLE}").fetchone()
    tmp.rename(PATH)


def filters(dataset_id: int) -> list[dict]:
    result = []
    for key, label in [
        ("robot_id", "Bot ID"),
        ("version_code", "Version"),
        ("call_date", "Call Date"),
    ]:
        temporal = key == "call_date"
        target = {} if temporal else {"datasetId": dataset_id, "column": {"name": key}}
        result.append(
            {
                "id": f"NATIVE_FILTER-{key}",
                "type": "NATIVE_FILTER",
                "name": label,
                "filterType": "filter_time" if temporal else "filter_select",
                "targets": [target],
                "controlValues": {}
                if temporal
                else {"multiSelect": key == "version_code"},
                "defaultDataMask": {
                    "extraFormData": {},
                    "filterState": {},
                    "ownState": {},
                },
                "cascadeParentIds": [],
                "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
            }
        )
    return result


def chart_params(title: str, dataset_id: int) -> dict:
    params = {
        "datasource": f"{dataset_id}__table",
        "viz_type": "table",
        "query_mode": "aggregate",
        "groupby": ["version_code"],
        "granularity_sqla": "call_date",
        "time_range": "No filter",
        "adhoc_filters": [
            {
                "expressionType": "SIMPLE",
                "clause": "WHERE",
                "subject": "call_date",
                "operator": "TEMPORAL_RANGE",
                "operatorId": "TEMPORAL_RANGE",
                "comparator": "No filter",
            }
        ],
        "row_limit": 10000,
        "show_cell_bars": False,
    }

    def native_filter(
        field: str, operator: str, values: list[str] | None = None
    ) -> None:
        params["adhoc_filters"].append(
            {
                "expressionType": "SIMPLE",
                "clause": "WHERE",
                "subject": field,
                "operator": operator,
                "operatorId": operator.replace(" ", "_"),
                "comparator": values,
            }
        )

    if title in COUNT_FILTERS:
        native_filter("intention", *COUNT_FILTERS[title])
        title = "Connected Call Count"
    elif title in EXCLUDE_G:
        native_filter("intention", "NOT IN", ["G"])

    if title.endswith("Distribution"):
        duration = title.startswith("Call")
        field = "duration_bucket" if duration else "intention"
        native_filter(field, "IS NOT NULL")
        if duration:
            params.update(
                viz_type="echarts_timeseries_bar",
                metrics=[chart_metric("Call Duration Count")],
                x_axis=field,
                xAxisForceCategorical=True,
                x_axis_sort="name",
                x_axis_sort_asc=True,
                show_legend=True,
            )
        else:
            params.update(
                groupby=["version_code", field],
                metrics=[
                    "Label Count",
                    {
                        "expressionType": "SQL",
                        "label": "Share",
                        "hasCustomLabel": True,
                        "sqlExpression": "COUNT(intention) / NULLIF(SUM(COUNT(intention)) OVER (PARTITION BY version_code), 0)",
                    },
                ],
                column_config={"Share": {"d3NumberFormat": ".1%"}},
            )
    else:
        params.update(
            metrics=[chart_metric(title)],
            column_config={title: {"d3NumberFormat": number_format(title)}},
        )
    return params


def install() -> None:
    from superset import db, security_manager
    from superset.connectors.sqla.models import SqlaTable, SqlMetric
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    if db.session.query(Database).filter_by(database_name=NAME).first():
        print("Existing Monitor database preserved")
        return
    user = security_manager.find_user(username="admin")
    database = Database(
        database_name=NAME,
        expose_in_sqllab=True,
        extra=json.dumps(
            {
                "engine_params": {
                    "connect_args": {
                        "read_only": True,
                        "config": {
                            "enable_external_access": "false",
                            "lock_configuration": "true",
                            "threads": "2",
                        },
                    }
                }
            }
        ),
    )
    database.set_sqlalchemy_uri(f"duckdb:///{PATH}")
    db.session.add(database)
    db.session.flush()
    table = SqlaTable(database=database, table_name=TABLE, schema="main", owners=[user])
    db.session.add(table)
    db.session.flush()
    table.fetch_metadata()
    table.main_dttm_col = "call_date"
    # 只精简 Superset 元数据，DuckDB 仍保留指标 SQL 引用的全部字段。
    table.columns = [col for col in table.columns if col.column_name in COLUMNS]
    for col in table.columns:
        col.verbose_name = COLUMNS[col.column_name]
    table.metrics = [
        SqlMetric(
            metric_name=name, expression=METRICS[name], d3format=number_format(name)
        )
        for name in ATOMIC
    ]
    grid = {"id": "GRID_ID", "type": "GRID", "parents": ["ROOT_ID"], "children": []}
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": grid,
    }
    charts = []
    for i, titles in enumerate(ROWS):
        row = f"ROW-monitor-{i}"
        grid["children"].append(row)
        layout[row] = {
            "id": row,
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "children": [],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for title in titles:
            params = chart_params(title, table.id)
            item = Slice(
                slice_name=title,
                viz_type=params["viz_type"],
                params=json.dumps(params),
                datasource_id=table.id,
                datasource_type="table",
                owners=[user],
            )
            db.session.add(item)
            db.session.flush()
            charts.append(item)
            key = f"CHART-{item.id}"
            layout[row]["children"].append(key)
            layout[key] = {
                "id": key,
                "type": "CHART",
                "children": [],
                "parents": ["ROOT_ID", "GRID_ID", row],
                "meta": {
                    "chartId": item.id,
                    "sliceName": title,
                    "width": 12 // len(titles),
                    "height": 48 if title.endswith("Distribution") else 24,
                },
            }
    board = Dashboard(
        dashboard_title="Monitor · Outbound Voice (Mock)",
        slug=SLUG,
        published=True,
        owners=[user],
        slices=charts,
        position_json=json.dumps(layout),
        json_metadata=json.dumps({"native_filter_configuration": filters(table.id)}),
    )
    db.session.add(board)
    db.session.commit()
    print("Monitor dataset", table.id, "dashboard", board.id, "charts", len(charts))


if __name__ == "__main__":
    generate()
    with create_app().app_context():
        install()
