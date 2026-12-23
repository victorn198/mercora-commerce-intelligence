from __future__ import annotations

from dash import dash_table, dcc, html

from .tabler_ui import stat_card


ICON_MAP = {"receita": "revenue.svg", "revenue": "revenue.svg", "pedidos": "orders.svg", "orders": "orders.svg", "clientes": "customers.svg", "customers": "customers.svg", "ticket": "ticket.svg", "recorrentes": "repeat.svg", "recorrente": "repeat.svg", "repeat": "repeat.svg", "entrega": "delivery.svg", "delivery": "delivery.svg", "cancel": "alert.svg", "avalia": "star.svg", "rating": "star.svg"}


def _metric_icon(title: str) -> str:
    normalized = title.casefold()
    filename = next((icon for keyword, icon in ICON_MAP.items() if keyword in normalized), "metric.svg")
    return f"/assets/icons/{filename}"


def format_currency(value: float, lang: str = "pt") -> str:
    formatted = f"{value:,.0f}"
    return f"R$ {formatted if lang == 'en' else formatted.replace(',', '.')}"


def format_number(value: float, lang: str = "pt") -> str:
    formatted = f"{value:,.0f}"
    return formatted if lang == "en" else formatted.replace(",", ".")


def format_percent(value: float, lang: str = "pt") -> str:
    formatted = f"{value:.1%}"
    return formatted if lang == "en" else formatted.replace(".", ",")


def kpi_card(title: str, value: str, delta: float | None, inverse: bool = False, subtitle: str | None = None, lang: str = "pt"):
    standalone = subtitle is not None and delta is None
    subtitle = subtitle or ("vs. previous window" if lang == "en" else "vs. janela anterior")
    if delta is None:
        direction, delta_class = "•", "neutral"
        delta_text = "No comparison" if lang == "en" else "Sem comparação"
    else:
        favorable = delta <= 0 if inverse else delta >= 0
        direction = "▲" if delta > 0 else "▼" if delta < 0 else "•"
        delta_class = "positive" if favorable else "negative"
        delta_text = f"{direction} {abs(delta):.1%}"
        if lang != "en":
            delta_text = delta_text.replace(".", ",")
    trend = None if standalone else html.Span(delta_text, className=f"delta {delta_class}")
    return stat_card(title, value, trend, subtitle, icon_src=_metric_icon(title))


def drill_toolbar(level: str = "category", enabled: bool = True, lang: str = "pt"):
    at_root = level == "category"
    return html.Div([
        html.Button("↓", id="category-drill-down", className=f"chart-tool-button{' active' if enabled and at_root else ''}", title="Enable drill down, then select a bar" if lang == "en" else "Ativar drill down e clicar em uma barra", **{"aria-label": "Enable drill down" if lang == "en" else "Ativar drill down"}, disabled=not at_root),
        html.Button("↑", id="category-drill-up", className="chart-tool-button", title="Back to categories" if lang == "en" else "Subir para categorias", **{"aria-label": "Drill up" if lang == "en" else "Subir um nível"}, disabled=at_root),
        html.Button("↺", id="category-drill-reset", className="chart-tool-button", title="Reset hierarchy" if lang == "en" else "Redefinir hierarquia", **{"aria-label": "Reset hierarchy" if lang == "en" else "Redefinir hierarquia"}, disabled=at_root),
    ], className="chart-toolbar", **{"aria-label": "Drill-down controls" if lang == "en" else "Controles de drill down"})


def panel(title: str, content, subtitle: str | None = None, class_name: str = "", actions=None, footer=None):
    heading = [html.H3(title, className="card-title")]
    if subtitle:
        heading.append(html.P(subtitle))
    content_class = getattr(content, "className", "") or ""
    panel_class = "chart-panel" if "chart" in content_class.split() else ""
    return html.Section(
        [html.Div([html.Div(heading, className="panel-heading-copy"), actions], className="panel-heading card-header"), content, footer],
        className=f"panel card {panel_class} {class_name}".strip(),
    )


def graph(graph_id: str, figure):
    return dcc.Graph(id=graph_id, figure=figure, config={"displayModeBar": False, "responsive": True}, className="chart")


def data_table(table_id: str, frame, columns: list[dict], page_size: int = 10, filterable: bool = True):
    return dash_table.DataTable(id=table_id, data=frame.to_dict("records"), columns=columns, page_size=page_size, sort_action="native", filter_action="native" if filterable else "none", style_as_list_view=True, style_table={"overflowX": "auto"}, style_header={"fontWeight": 700, "backgroundColor": "#f2f5f1", "color": "#243f36", "borderBottom": "1px solid #e2e7ef"}, style_cell={"padding": "7px 10px", "fontFamily": "system-ui, sans-serif", "fontSize": 12, "textAlign": "left", "border": "none", "borderBottom": "1px solid #edf0f5", "color": "#32473f"}, style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#f9fbf8"}])


def cohort_readout(frame, lang):
    """The same observed numerators as the heatmap, accessible without hover."""
    if frame.empty:
        return None
    en = lang == "en"
    ages = sorted(frame["month_number"].unique())
    pivot = {(row.cohort_month, row.month_number): row for row in frame.itertuples()}
    months = sorted(frame["cohort_month"].unique(), reverse=True)
    def cell(month, age):
        sample = pivot.get((month, age))
        if sample is None:
            return "—"
        return f"{format_number(sample.active_customers, lang)} / {format_number(sample.cohort_customers, lang)}"
    caption = "Active customers / cohort size. A dash is an unobserved month." if en else "Clientes ativos / tamanho da coorte. Um traço indica um mês não observado."
    return html.Details([html.Summary("Read cohort counts" if en else "Ver contagens das coortes"), html.Div([
        html.Table([html.Caption(caption), html.Thead(html.Tr([html.Th("Cohort" if en else "Coorte", scope="col")] +
        [html.Th(f"M{age}", scope="col") for age in ages])), html.Tbody([
        html.Tr([html.Th(month.strftime("%Y-%m"), scope="row")] + [html.Td(cell(month, age)) for age in ages]) for month in months])])
    ], className="matrix-scroll", role="region", tabIndex=0, **{"aria-label":caption})], className="cohort-readout")
