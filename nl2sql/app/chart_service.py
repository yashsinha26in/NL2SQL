"""
chart_service.py - Generates Plotly charts from query results.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.graph_objects import Figure
from typing import Optional

CHART_THEME = "plotly_dark"

COLOR_PALETTE = [
    "#6366f1", "#8b5cf6", "#a78bfa", "#38bdf8", "#34d399",
    "#fbbf24", "#f87171", "#fb923c", "#e879f9", "#2dd4bf",
]


def _prep_dataframe(rows: list[dict], x_col: str, y_col: str) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if x_col in df.columns and y_col in df.columns:
        try:
            df[y_col] = pd.to_numeric(df[y_col], errors="coerce")
        except Exception:
            pass
    return df


def make_bar_chart(rows: list[dict], x_col: str, y_col: str, title: str = "") -> Figure:
    df = _prep_dataframe(rows, x_col, y_col)
    fig = px.bar(
        df, x=x_col, y=y_col,
        title=title or f"{y_col} by {x_col}",
        color=x_col,
        color_discrete_sequence=COLOR_PALETTE,
        template=CHART_THEME,
    )
    fig.update_layout(showlegend=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig


def make_line_chart(rows: list[dict], x_col: str, y_col: str, title: str = "") -> Figure:
    df = _prep_dataframe(rows, x_col, y_col)
    fig = px.line(
        df, x=x_col, y=y_col,
        title=title or f"{y_col} over {x_col}",
        markers=True,
        template=CHART_THEME,
        color_discrete_sequence=COLOR_PALETTE,
    )
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig


def make_pie_chart(rows: list[dict], names_col: str, values_col: str, title: str = "") -> Figure:
    df = _prep_dataframe(rows, names_col, values_col)
    fig = px.pie(
        df, names=names_col, values=values_col,
        title=title or f"{values_col} Distribution",
        template=CHART_THEME,
        color_discrete_sequence=COLOR_PALETTE,
        hole=0.35,
    )
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)")
    return fig


def make_scatter_chart(rows: list[dict], x_col: str, y_col: str, title: str = "") -> Figure:
    df = _prep_dataframe(rows, x_col, y_col)
    fig = px.scatter(
        df, x=x_col, y=y_col,
        title=title or f"{x_col} vs {y_col}",
        template=CHART_THEME,
        color_discrete_sequence=COLOR_PALETTE,
    )
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig


def make_chart(
    chart_type: str,
    rows: list[dict],
    x_col: Optional[str],
    y_col: Optional[str],
    title: str = "",
) -> Optional[Figure]:
    """Factory function — pick chart type and build figure."""
    if not rows or chart_type == "none" or not x_col or not y_col:
        return None
    if x_col not in rows[0] or y_col not in rows[0]:
        return None

    builders = {
        "bar":     make_bar_chart,
        "line":    make_line_chart,
        "pie":     make_pie_chart,
        "scatter": make_scatter_chart,
    }
    builder = builders.get(chart_type)
    if not builder:
        return None
    return builder(rows, x_col, y_col, title)
