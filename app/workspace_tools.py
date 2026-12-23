"""Small, read-only interactions derived from the KPI results already on screen."""
from __future__ import annotations

import csv
import json
import re
from io import StringIO
from urllib.parse import quote

from dash import html

from .repository import FilterState


def selected_customer(selected_ids, rows, visible_ids):
    """Sorting/paging never makes a positional row index a customer key.

    visible_ids is None while Dash mounts; [] means a real filter matched nothing.
    """
    if not selected_ids:
        return None
    key = selected_ids[0]
    if visible_ids is not None and key not in visible_ids:
        return None
    return next((row for row in (rows or ()) if row.get("id") == key), None)


def case_route(selected_ids, visible_ids):
    """Keep case IDs in component memory, never in an external URL or raw-data lookup."""
    if not selected_ids:
        return None
    key = selected_ids[0]
    if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{12}", key) or key not in (visible_ids or ()):
        return None
    return {"page": "customers", "case": key}


def selectable_cases(table, *, select_first=False):
    table.data = [{**row, "id": row["Cliente"]} for row in table.data]
    first = select_first and bool(table.data)
    table.row_selectable = "single"
    table.selected_rows = [0] if first else []
    table.selected_row_ids = [table.data[0]["id"]] if first else []
    return table


# Keep the export independent of display language and currency rounding on KPI cards.
# Each tuple is (repository metric, stable CSV key, unit, PT label, EN label).
_METRICS = (
    ("revenue", "item_revenue", "BRL", "Receita de itens", "Item revenue"),
    ("orders", "orders", "orders", "Pedidos", "Orders"),
    ("active_customers", "active_customers", "customers", "Clientes ativos", "Active customers"),
    ("average_ticket", "average_order_value", "BRL", "Ticket médio", "Average order value"),
)
_COLUMNS = ("metric", "unit", "current", "previous", "current_start", "current_end",
            "previous_start", "previous_end", "filters")
_DIMENSIONS = ("categories", "customer_states", "seller_states", "payment_types", "statuses")


def _number(values, key: str, unit: str):
    if key == "average_ticket" and not values["orders"]:
        return ""
    return f"{values[key]:.2f}" if unit == "BRL" else str(int(values[key]))


def _display(number: str, unit: str, en: bool) -> str:
    if not number:
        return "—"
    text = f"{float(number):,.2f}" if unit == "BRL" else f"{int(number):,}"
    if not en:
        text = text.translate(str.maketrans(",.", ".,"))
    return f"R$ {text}" if unit == "BRL" else text


def period_comparison(state: FilterState, current, previous, lang="pt"):
    """Compare equal-length, adjacent purchase windows; never query DuckDB again."""
    en = lang == "en"
    scope = {k: getattr(state, k) for k in _DIMENSIONS if getattr(state, k)}
    scope_json = json.dumps(scope, ensure_ascii=False, separators=(",", ":"))
    # JSON always starts with '{' (not a spreadsheet formula) even for edited filter strings.
    output = StringIO(newline="")
    export = csv.writer(output, lineterminator="\r\n")
    export.writerow(_COLUMNS)
    body = []
    for key, canonical, unit, pt_label, en_label in _METRICS:
        a, b = _number(current, key, unit), _number(previous, key, unit)
        export.writerow((canonical, unit, a, b, state.start_date, state.as_of,
                         state.previous_start, state.previous_end, scope_json))
        body.append(html.Tr([html.Th(en_label if en else pt_label, scope="row"),
                             html.Td(_display(a, unit, en)), html.Td(_display(b, unit, en))]))
    def period(start, end):
        pattern = "%b %d, %Y" if en else "%d/%m/%Y"
        return start.strftime(pattern) if start == end else f"{start.strftime(pattern)} – {end.strftime(pattern)}"

    current_range = period(state.start_date, state.as_of)
    previous_range = period(state.previous_start, state.previous_end)
    return html.Details([
        html.Summary("Compare periods" if en else "Comparar períodos"),
        html.Table([
            html.Caption("Both windows use the same filters. Item revenue excludes freight."
                         if en else "Os dois períodos usam os mesmos filtros. A receita de itens não inclui frete."),
            html.Thead(html.Tr([html.Th("Indicator" if en else "Indicador", scope="col"),
                                html.Th(["Selected" if en else "Selecionado", html.Small(current_range)], scope="col"),
                                html.Th(["Previous" if en else "Anterior", html.Small(previous_range)], scope="col")])),
            html.Tbody(body),
        ]),
        html.A("Download comparison (CSV)" if en else "Baixar comparação (CSV)",
               href="data:text/csv;charset=utf-8," + quote("\ufeff" + output.getvalue(), safe=""),
               download=f"mercora-kpis-{state.start_date}_{state.as_of}.csv"),
    ], className="period-comparison")
