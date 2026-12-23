from __future__ import annotations

from datetime import date

from dash import dcc, html

from .tabler_ui import workspace_heading_copy
from .i18n import dropdown_labels, options as localized_options


NAV_ITEMS = [("command", "Visão geral"), ("revenue", "Receita"), ("retention", "Retenção"), ("customers", "Clientes"), ("trust", "Data Trust")]


def bilingual(pt, en):
    return [html.Span(pt, className="pt-only"), html.Span(en, className="en-only", lang="en")]


def _dropdown(component_id: str, values, placeholder: str):
    return dcc.Dropdown(id=component_id, options=localized_options(values, "pt"), multi=True, searchable=True, closeOnSelect=False, optionHeight=36, maxHeight=260, labels=dropdown_labels("pt"), placeholder=placeholder, className="modern-dropdown")


def build_shell(options: dict, min_date: date, max_date: date):
    dimensions = [
        ("category", "Categoria", "categories", "Todas"),
        ("customer-state", "Estado cliente", "customer_states", "Todos"),
        ("seller-state", "Estado vendedor", "seller_states", "Todos"),
        ("payment", "Pagamento", "payment_types", "Todos"),
        ("status", "Status", "statuses", "Todos"),
    ]
    rail = html.Aside([
        html.Div([
            html.Img(src="/assets/logo.svg", alt="", className="brand-mark"),
            html.Div([html.Strong("Mercora"), html.Span("Commerce Intelligence")], className="brand-type")
        ], className="brand"),
        html.Div(bilingual("ESPAÇO DE ANÁLISE", "ANALYSIS WORKSPACE"), className="rail-eyebrow"),
        html.Nav([
            html.Button(label, id=f"nav-{key}", className="nav-button nav-link", type="button")
            for key, label in NAV_ITEMS
        ], className="top-nav nav", **{"aria-label": "Mercora"}),
        html.Div([
            html.Div("OLIST / BR", className="atlas-code"),
            html.Div([html.Span(className="archive-indicator"), html.Span("Base histórica", id="source-badge-label")], className="archive-status"),
            html.Strong("2016 — 2018", className="archive-years")
        ], className="rail-archive"),
        html.Div([html.Button("PT", id="language-pt", className="language-button active", title="Português", lang="pt-BR"),
                  html.Button("EN", id="language-en", className="language-button", title="English", lang="en")], className="language-switch"),
    ], className="navigation-rail")
    filters = html.Section([
        html.Div([html.Label("Data operacional", id="as-of-label", htmlFor="as-of"),
                  dcc.DatePickerSingle(id="as-of", min_date_allowed=min_date, max_date_allowed=max_date,
                                       date=max_date, display_format="DD/MM/YYYY")],
                 className="filter-item date-filter", role="group", **{"aria-labelledby": "as-of-label"}),
        html.Div([html.Label("Janela", id="window-label"),
                  dcc.RadioItems(id="window", options=[{"label": "Dia", "value": 1}, {"label": "7 dias", "value": 7},
                                                        {"label": "30 dias", "value": 30}],
                                 value=30, inline=True, className="window-control")],
                 className="filter-item window-filter", role="group", **{"aria-labelledby": "window-label"}),
        html.Details([
            html.Summary([html.Span("≡", **{"aria-hidden":"true"}), *bilingual("Filtros", "Filters")], className="filter-toggle"),
            html.Div([
                html.Div([html.Label(label, id=f"{key}-label", htmlFor=f"{key}-filter"),
                          _dropdown(f"{key}-filter", options[opts], placeholder)],
                         className="filter-item", role="group", **{"aria-labelledby": f"{key}-label"})
                for key, label, opts, placeholder in dimensions
            ], className="filter-dimensions"),
        ], id="filter-disclosure", className="filter-disclosure"),
        html.Button("Limpar", id="reset-filters", className="reset-button", title="Limpar filtros", type="button"),
    ], className="filter-bar", **{"aria-label":"Filtros / Filters"})
    return html.Div([
        dcc.Location(id="url", refresh=False),
        dcc.Store(id="page-store", data="command"),
        dcc.Store(id="language-store", data="pt", storage_type="local"),
        dcc.Store(id="category-drill-store", data={"level": "category", "category": None, "enabled": True}),
        html.A(bilingual("Ir para análise", "Skip to analysis"), href="#page-content", className="skip-link"),
        rail,
        html.Div([
            html.Header([
                workspace_heading_copy(["MERCORA", html.Span("/", **{"aria-hidden": "true"}),
                                        *bilingual("CADERNO DE COMÉRCIO", "COMMERCE NOTEBOOK")],
                                       "Command Center", "Visão diária de receita, clientes e operação"),
                html.Div([html.Div([html.Span("Período", id="period-label"), html.Strong("31/08/2018", id="period-value")], className="heading-meta-item"),
                          html.Div([html.Span("Fonte", id="source-label"), html.Strong("Olist · dados históricos", id="source-value")], className="heading-meta-item")], className="heading-meta"),
            ], className="workspace-heading page-header"),
            filters,
            html.Div(id="filter-context", className="filter-context"),
            html.Main(id="page-content", className="page-content", tabIndex=-1,
                      **{"aria-labelledby":"workspace-title"}),
            html.Footer([html.Span("Fonte: Olist Brazilian E-Commerce Public Dataset", id="footer-source"), html.Span("CC BY-NC-SA 4.0")], className="app-footer"),
        ], className="workspace-body"),
    ], className="app-shell", id="app-shell", lang="pt-BR")
