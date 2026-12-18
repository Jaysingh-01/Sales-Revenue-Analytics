"""Plotly figure builders.

Figures are rendered with ``st.plotly_chart(fig, theme="streamlit")`` so they
pick up fonts, background and categorical colours from the active Streamlit
theme (light or dark). Only semantic colours (positive/negative) are fixed.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

POSITIVE = "#16A34A"
NEGATIVE = "#DC2626"
PRIMARY = "#2563EB"
SECONDARY = "#0EA5E9"
MUTED = "#94A3B8"
CURRENCY_HOVER = "$%{y:,.0f}"


def _base_layout(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=16, b=8),
        hovermode="x unified",
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
        xaxis_title=None,
        yaxis_title=None,
    )
    return fig


def revenue_profit_trend(ts: pd.DataFrame, show_ma: bool = False, height: int = 360) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ts["Period"], y=ts["Revenue"], name="Revenue", mode="lines",
        line=dict(color=PRIMARY, width=2.5), fill="tozeroy", fillcolor="rgba(37,99,235,0.08)",
        hovertemplate="$%{y:,.0f}",
    ))
    fig.add_trace(go.Scatter(
        x=ts["Period"], y=ts["Profit"], name="Profit", mode="lines",
        line=dict(color=POSITIVE, width=2), hovertemplate="$%{y:,.0f}",
    ))
    if show_ma and len(ts) >= 3:
        window = 7 if len(ts) > 60 else 3
        fig.add_trace(go.Scatter(
            x=ts["Period"], y=ts["Revenue"].rolling(window).mean(),
            name=f"{window}-period moving avg", mode="lines",
            line=dict(color=MUTED, width=1.5, dash="dot"), hovertemplate="$%{y:,.0f}",
        ))
    fig.update_yaxes(tickprefix="$", tickformat="~s", rangemode="tozero")
    return _base_layout(fig, height)


def growth_bars(ts: pd.DataFrame, height: int = 320) -> go.Figure:
    d = ts.dropna(subset=["Growth"])
    colors = [POSITIVE if g >= 0 else NEGATIVE for g in d["Growth"]]
    fig = go.Figure(go.Bar(
        x=d["Period"], y=d["Growth"], marker_color=colors,
        hovertemplate="%{y:+.1f}%<extra></extra>", name="Growth",
    ))
    fig.add_hline(y=0, line_width=1, line_color=MUTED)
    fig.update_yaxes(ticksuffix="%")
    return _base_layout(fig, height, legend=False)


def yearly_lines(yoy: pd.DataFrame, height: int = 360) -> go.Figure:
    fig = px.line(yoy, x="Month", y="Revenue", color="Year", markers=True,
                  category_orders={"Month": list(pd.date_range("2000-01", periods=12, freq="MS").strftime("%b"))})
    fig.update_traces(hovertemplate="$%{y:,.0f}")
    fig.update_yaxes(tickprefix="$", tickformat="~s", rangemode="tozero")
    return _base_layout(fig, height)


def yearly_bars(summary: pd.DataFrame, height: int = 360) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=summary["Year"], y=summary["Revenue"], name="Revenue",
                         marker_color=PRIMARY, hovertemplate="$%{y:,.0f}",
                         text=summary["Revenue"], texttemplate="$%{text:.3s}", textposition="outside"))
    fig.add_trace(go.Bar(x=summary["Year"], y=summary["Profit"], name="Profit",
                         marker_color=POSITIVE, hovertemplate="$%{y:,.0f}"))
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", tickformat="~s")
    fig.update_xaxes(type="category")
    return _base_layout(fig, height)


def horizontal_bar(df: pd.DataFrame, x: str, y: str, height: int = 360,
                   money: bool = True, color: str | None = None, signed: bool = False) -> go.Figure:
    d = df.sort_values(x, ascending=True)
    if signed:
        marker = [POSITIVE if v >= 0 else NEGATIVE for v in d[x]]
    else:
        marker = color or PRIMARY
    fmt = "$%{x:,.0f}" if money else "%{x:,.1f}"
    fig = go.Figure(go.Bar(
        x=d[x], y=d[y], orientation="h", marker_color=marker,
        hovertemplate=f"%{{y}}: {fmt}<extra></extra>",
        text=d[x], texttemplate="$%{text:.3s}" if money else "%{text:.1f}", textposition="auto",
    ))
    if money:
        fig.update_xaxes(tickprefix="$", tickformat="~s")
    fig = _base_layout(fig, height, legend=False)
    fig.update_layout(hovermode="closest")
    return fig


def donut(df: pd.DataFrame, names: str, values: str, height: int = 320) -> go.Figure:
    fig = px.pie(df, names=names, values=values, hole=0.6)
    fig.update_traces(textinfo="percent", hovertemplate="%{label}: $%{value:,.0f} (%{percent})<extra></extra>",
                      sort=True)
    total = df[values].sum()
    fig.add_annotation(text=f"<b>${total / 1e6:.2f}M</b><br>total" if total >= 1e6 else f"<b>${total:,.0f}</b>",
                       showarrow=False, font_size=14)
    fig = _base_layout(fig, height)
    fig.update_layout(hovermode="closest", legend=dict(orientation="v", x=1, y=0.5, yanchor="middle"))
    return fig


def treemap(df: pd.DataFrame, height: int = 420) -> go.Figure:
    d = df[df["Revenue"] > 0]
    fig = px.treemap(d, path=[px.Constant("All products"), "Category", "Product_Name"],
                     values="Revenue", color="Margin", color_continuous_scale="RdYlGn",
                     color_continuous_midpoint=float(d["Margin"].median()) if len(d) else 0)
    fig.update_traces(hovertemplate="<b>%{label}</b><br>Revenue: $%{value:,.0f}<br>"
                                    "Margin: %{color:.1f}%<extra></extra>",
                      root_color="rgba(0,0,0,0)")
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=8, b=0),
                      coloraxis_colorbar=dict(title="Margin %", ticksuffix="%"))
    return fig


def profit_scatter(df: pd.DataFrame, height: int = 420) -> go.Figure:
    fig = px.scatter(
        df, x="Revenue", y="Margin", size="Units", color="Category", hover_name="Product_Name",
        size_max=40, custom_data=["Profit", "Units"],
    )
    fig.update_traces(hovertemplate="<b>%{hovertext}</b><br>Revenue: $%{x:,.0f}<br>"
                                    "Margin: %{y:.1f}%<br>Profit: $%{customdata[0]:,.0f}<br>"
                                    "Units: %{customdata[1]:,}<extra></extra>")
    fig.add_hline(y=float(df["Margin"].median()) if len(df) else 0, line_dash="dot",
                  line_color=MUTED, annotation_text="median margin", annotation_position="bottom right")
    fig.update_xaxes(tickprefix="$", tickformat="~s", title="Revenue")
    fig.update_yaxes(ticksuffix="%", title="Profit margin")
    fig = _base_layout(fig, height)
    fig.update_layout(hovermode="closest", xaxis_title="Revenue", yaxis_title="Profit margin")
    return fig


def pareto_chart(df: pd.DataFrame, dim: str, height: int = 380) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df[dim], y=df["Revenue"], name="Revenue", marker_color=PRIMARY,
                         hovertemplate="$%{y:,.0f}"))
    fig.add_trace(go.Scatter(x=df[dim], y=df["Cumulative share"], name="Cumulative share",
                             yaxis="y2", mode="lines+markers", line=dict(color="#F59E0B", width=2),
                             hovertemplate="%{y:.1f}%"))
    fig.add_hline(y=80, line_dash="dot", line_color=MUTED, yref="y2")
    fig.update_layout(
        yaxis=dict(tickprefix="$", tickformat="~s"),
        yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%", showgrid=False),
    )
    fig.update_xaxes(tickangle=-40)
    return _base_layout(fig, height)


def heatmap(pivot: pd.DataFrame, height: int = 320) -> go.Figure:
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=list(pivot.columns), y=list(pivot.index), colorscale="Blues",
        hovertemplate="%{y} in %{x}: $%{z:,.0f} avg/day<extra></extra>",
        colorbar=dict(tickprefix="$", tickformat="~s"),
    ))
    fig.update_yaxes(autorange="reversed")
    fig = _base_layout(fig, height, legend=False)
    fig.update_layout(hovermode="closest")
    return fig


def stacked_bars(df: pd.DataFrame, x: str, y: str, color: str, height: int = 340,
                 money: bool = False) -> go.Figure:
    fig = px.bar(df, x=x, y=y, color=color)
    if money:
        fig.update_traces(hovertemplate="$%{y:,.0f}")
        fig.update_yaxes(tickprefix="$", tickformat="~s")
    else:
        fig.update_traces(hovertemplate="%{y:,}")
    return _base_layout(fig, height)


def grouped_bars(df: pd.DataFrame, x: str, y: list[str], names: list[str],
                 height: int = 340) -> go.Figure:
    fig = go.Figure()
    colors = [MUTED, PRIMARY]
    for col, name, c in zip(y, names, colors):
        fig.add_trace(go.Bar(x=df[x], y=df[col], name=name, marker_color=c,
                             hovertemplate="$%{y:,.0f}"))
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", tickformat="~s")
    return _base_layout(fig, height)


def histogram(series: pd.Series, title: str, height: int = 320, nbins: int = 30) -> go.Figure:
    fig = px.histogram(series, nbins=nbins)
    fig.update_traces(marker_color=PRIMARY, hovertemplate="%{x}: %{y} customers<extra></extra>")
    fig.update_xaxes(tickprefix="$", tickformat="~s", title=title)
    fig.update_yaxes(title="Customers")
    fig = _base_layout(fig, height, legend=False)
    fig.update_layout(xaxis_title=title, yaxis_title="Customers", hovermode="closest")
    return fig


def period_overlay(a: pd.DataFrame, b: pd.DataFrame, label_a: str, label_b: str,
                   height: int = 340) -> go.Figure:
    """Revenue of two periods aligned on 'day N of the period'."""
    fig = go.Figure()
    for d, label, color, dash in ((b, label_b, MUTED, "dot"), (a, label_a, PRIMARY, "solid")):
        fig.add_trace(go.Scatter(x=d["Index"], y=d["Cumulative"], name=label, mode="lines",
                                 line=dict(color=color, width=2.5, dash=dash),
                                 hovertemplate="$%{y:,.0f}"))
    fig.update_xaxes(title="Day of period")
    fig.update_yaxes(tickprefix="$", tickformat="~s")
    fig = _base_layout(fig, height)
    fig.update_layout(xaxis_title="Day of period")
    return fig
