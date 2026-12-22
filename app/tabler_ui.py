"""Dash projections of Tabler's MIT CrmStats and PageHeader components.

Only presentation belongs here. The existing callbacks own every value,
comparison, locale and empty state. See docs/TABLER_PROVENANCE.md.
"""
from __future__ import annotations

from dash import html


def stat_card(title, value, trend_node, detail, icon_src=None):
    """Render a comparable KPI or a stand-alone measure without a delta."""
    children = []
    if icon_src:
        children.append(html.Div(
            html.Span(html.Img(src=icon_src, alt="", className="kpi-icon"),
                      className="kpi-glyph"),
            className="col-auto",
        ))
    children.append(html.Div([
        html.Div(title, className="subheader kpi-label"),
        html.Div(value, className="h3 m-0 kpi-value",
                 style={"fontVariantNumeric": "tabular-nums"}),
    ], className="col"))
    meta = [node for node in (trend_node, html.Span(detail) if detail else None)
            if node is not None]
    body = [html.Div(children, className="row align-items-center kpi-heading")]
    if meta:
        body.append(html.Div(meta, className="kpi-context"))
    return html.Div(html.Div(body, className="card-body"), className="card card-sm kpi-card")


def workspace_heading_copy(pretitle, initial_title, initial_subtitle):
    """Project the PageHeader pretitle/title hierarchy into the persistent page h1."""
    return html.Div([
        html.Div(pretitle, className="page-pretitle workspace-kicker"),
        html.H1(initial_title, id="workspace-title", className="page-title"),
        html.P(initial_subtitle, id="workspace-subtitle"),
    ], className="workspace-heading-copy col")
