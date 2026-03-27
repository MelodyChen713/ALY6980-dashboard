from __future__ import annotations

import json
import os
from typing import Any

import dash
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html
from openai import OpenAI

from analytics_utils import (
    DATA_PATH,
    DATE_COL,
    HOURS_COL,
    INDUSTRY_COL,
    MANAGER_COL,
    PRACTICE_COL,
    ROLE_COL,
    build_report_snapshot,
    build_role_context,
    build_summary_metrics,
    fallback_recommendations,
    filter_data,
    load_data,
)


APP_TITLE = "Steeves & Associates AI Decision Dashboard"
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

df = load_data(DATA_PATH)

ROLE_ALIASES = {
    "Executive / Practice Leader": [
        "executive",
        "practice leader",
        "leadership",
        "senior leader",
        "senior leadership",
    ],
    "Engagement Manager": [
        "engagement manager",
        "project manager",
        "delivery manager",
    ],
    "Resource Manager / Workforce Planner": [
        "resource manager",
        "workforce planner",
        "staffing manager",
        "resource planner",
    ],
}


def _sorted_values(column: str) -> list[str]:
    return sorted(value for value in df[column].dropna().unique() if str(value).strip())


def has_openai_key() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


def get_openai_client() -> OpenAI | None:
    if not has_openai_key():
        return None
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


def format_currency(value: float) -> str:
    return f"${value:,.0f}"


def format_hours(value: float) -> str:
    return f"{value:,.1f}"


def format_pct(value: float) -> str:
    return f"{value:.1f}%"


def metric_card(title: str, value: str, subtitle: str) -> dbc.Col:
    return dbc.Col(
        dbc.Card(
            dbc.CardBody(
                [
                    html.Div(title, className="text-muted small"),
                    html.H3(value, className="mb-1"),
                    html.Div(subtitle, className="text-muted"),
                ]
            ),
            className="shadow-sm h-100 metric-card",
        ),
        md=6,
        lg=2,
        className="mb-3",
    )


def _empty_figure(title: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        title=title,
        template="plotly_white",
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[
            {
                "text": "No data available for the selected filters",
                "xref": "paper",
                "yref": "paper",
                "showarrow": False,
                "font": {"size": 16},
            }
        ],
    )
    return fig


def build_kpi_row(subset: pd.DataFrame) -> list[dbc.Col]:
    metrics = build_summary_metrics(subset)
    return [
        metric_card("Revenue", format_currency(metrics["total_revenue"]), "Filtered total revenue"),
        metric_card("Gross Margin", format_currency(metrics["total_margin"]), "Revenue minus total cost"),
        metric_card("Margin %", format_pct(metrics["margin_pct"]), "Overall profitability"),
        metric_card("Billable %", format_pct(metrics["billable_pct"]), "Billable hours share"),
        metric_card("At-Risk Projects", f"{metrics['at_risk_projects']:.0f}", "Delayed, on hold, or at risk"),
        metric_card("Workload Gini", f"{metrics['workload_gini']:.3f}", "Higher means less balanced staffing"),
    ]


def financial_trend_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Monthly Revenue vs Cost")
    monthly = (
        subset.groupby("MonthLabel")
        .agg(revenue=("Revenue", "sum"), cost=("Total Cost", "sum"), gross_margin=("Gross Margin", "sum"))
        .reset_index()
    )
    fig = px.line(
        monthly,
        x="MonthLabel",
        y=["revenue", "cost", "gross_margin"],
        markers=True,
        title="Monthly Revenue, Cost, and Gross Margin",
    )
    fig.update_layout(template="plotly_white", legend_title_text="", title_x=0.5)
    fig.update_yaxes(title_text="USD")
    return fig


def margin_by_project_type_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Average Margin by Project Type")
    frame = (
        subset.groupby("Project Type")
        .agg(avg_margin_pct=("Margin Pct Value", "mean"), revenue=("Revenue", "sum"))
        .reset_index()
        .sort_values("avg_margin_pct", ascending=False)
    )
    fig = px.bar(
        frame,
        x="Project Type",
        y="avg_margin_pct",
        color="revenue",
        title="Average Margin by Project Type",
        labels={"avg_margin_pct": "Average Margin %", "revenue": "Revenue"},
    )
    fig.update_layout(template="plotly_white", title_x=0.5, coloraxis_showscale=False)
    return fig


def client_concentration_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Top Client Revenue Concentration")
    frame = (
        subset.groupby("Client Name")["Revenue"]
        .sum()
        .sort_values(ascending=False)
        .head(8)
        .reset_index()
    )
    fig = px.bar(
        frame,
        x="Client Name",
        y="Revenue",
        color="Revenue",
        title="Top Client Revenue Concentration",
    )
    fig.update_layout(template="plotly_white", title_x=0.5, coloraxis_showscale=False)
    return fig


def status_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Project Status Distribution")
    frame = (
        subset.groupby("Project Status")
        .agg(hours=(HOURS_COL, "sum"), revenue=("Revenue", "sum"))
        .reset_index()
        .sort_values("hours", ascending=False)
    )
    fig = px.bar(
        frame,
        x="Project Status",
        y="hours",
        color="revenue",
        title="Project Status Distribution by Hours",
        labels={"hours": "Hours"},
    )
    fig.update_layout(template="plotly_white", title_x=0.5, coloraxis_showscale=False)
    return fig


def revenue_cost_scatter_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Project Revenue vs Cost")
    frame = (
        subset.groupby(["Project Name", "Project Type", "Project Status"])
        .agg(revenue=("Revenue", "sum"), cost=("Total Cost", "sum"), margin=("Gross Margin", "sum"))
        .reset_index()
    )
    # Plotly bubble size must be non-negative, so use absolute margin to show
    # both profitable and loss-making projects while keeping status as the risk cue.
    frame["bubble_size"] = frame["margin"].abs().clip(lower=1)
    fig = px.scatter(
        frame,
        x="cost",
        y="revenue",
        color="Project Status",
        size="bubble_size",
        hover_name="Project Name",
        title="Project Revenue vs Cost",
        hover_data={"margin": ":.2f", "bubble_size": False},
        labels={"cost": "Total Cost", "revenue": "Revenue", "margin": "Gross Margin"},
    )
    fig.update_layout(template="plotly_white", title_x=0.5)
    return fig


def contract_margin_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Margin by Contract Type")
    frame = (
        subset.groupby("Contract Type")
        .agg(total_margin=("Gross Margin", "sum"), avg_margin_pct=("Margin Pct Value", "mean"))
        .reset_index()
        .sort_values("total_margin", ascending=False)
    )
    fig = px.bar(
        frame,
        x="Contract Type",
        y="total_margin",
        text="avg_margin_pct",
        title="Margin by Contract Type",
        labels={"total_margin": "Gross Margin", "avg_margin_pct": "Avg Margin %"},
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(template="plotly_white", title_x=0.5)
    return fig


def utilization_trend_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Monthly Hours and Billable Hours")
    monthly = (
        subset.groupby(["MonthLabel", "Billable Category"])[HOURS_COL]
        .sum()
        .reset_index()
    )
    fig = px.line(
        monthly,
        x="MonthLabel",
        y=HOURS_COL,
        color="Billable Category",
        markers=True,
        title="Monthly Hours by Billable Category",
    )
    fig.update_layout(template="plotly_white", title_x=0.5, legend_title_text="")
    return fig


def role_practice_heatmap(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Hours by Practice Area and Consultant Role")
    pivot = subset.pivot_table(
        index=PRACTICE_COL,
        columns=ROLE_COL,
        values=HOURS_COL,
        aggfunc="sum",
        fill_value=0,
    )
    fig = px.imshow(
        pivot,
        aspect="auto",
        color_continuous_scale="Blues",
        title="Hours by Practice Area and Consultant Role",
    )
    fig.update_layout(template="plotly_white", title_x=0.5)
    return fig


def consultant_load_figure(subset: pd.DataFrame) -> go.Figure:
    if subset.empty:
        return _empty_figure("Consultant Workload Distribution")
    consultant_hours = (
        subset.groupby("Consultant Name")[HOURS_COL]
        .sum()
        .sort_values(ascending=False)
    )
    top = consultant_hours.head(8).reset_index()
    top["Load Group"] = "Highest Load"
    bottom = consultant_hours.tail(8).sort_values().reset_index()
    bottom["Load Group"] = "Lowest Load"
    frame = pd.concat([top, bottom], ignore_index=True)
    fig = px.bar(
        frame,
        x="Consultant Name",
        y=HOURS_COL,
        color="Load Group",
        barmode="group",
        title="Consultant Workload Distribution",
        labels={HOURS_COL: "Hours"},
    )
    fig.update_layout(template="plotly_white", title_x=0.5)
    return fig


def resolve_ai_role(selected_role: str, user_question: str | None) -> tuple[str, str | None]:
    if not user_question:
        return selected_role, None

    lowered_question = user_question.lower()
    matched_roles = [
        role
        for role, aliases in ROLE_ALIASES.items()
        if any(alias in lowered_question for alias in aliases)
    ]

    if len(matched_roles) == 1 and matched_roles[0] != selected_role:
        matched_role = matched_roles[0]
        note = (
            f"Question mentions `{matched_role}`, so AI advice was aligned to that role "
            f"instead of the dropdown selection `{selected_role}`."
        )
        return matched_role, note

    return selected_role, None


def role_specific_prompt(context: dict[str, Any], user_question: str | None = None) -> str:
    role = context["business_role"]
    role_instructions = {
        "Executive / Practice Leader": (
            "Focus on business portfolio health, client concentration, margin protection, and where leadership should intervene first."
        ),
        "Engagement Manager": (
            "Focus on delivery performance, project status risk, margin leakage, staffing pressure, and short-term corrective action."
        ),
        "Resource Manager / Workforce Planner": (
            "Focus on workload balance, overutilization, underutilization, staffing coverage, and sustainable workforce allocation."
        ),
    }
    extra = (
        f"\nThe stakeholder also asked this question: {user_question}\nAddress it directly using the dashboard context.\n"
        if user_question
        else ""
    )
    return f"""
You are an AI advisor for a consulting operations dashboard.

Target role: {role}
Role focus: {role_instructions.get(role, "")}

Use only the structured context below. Do not invent missing numbers.

Context:
{json.dumps(context, indent=2)}
{extra}
Write:
1. A short role-based readout with 2 bullet findings.
2. Why this matters for the selected role in 2 sentences.
3. 3 action-oriented recommendations, each tied to the metrics shown.
Keep the tone business-like and concise.
"""


def generate_ai_response(context: dict[str, Any], user_question: str | None = None) -> str:
    client = get_openai_client()
    if client is None:
        fallback = fallback_recommendations(context)
        return (
            "OpenAI API key not detected, so the dashboard is showing a built-in advisory fallback.\n\n"
            f"{fallback}"
        )

    prompt = role_specific_prompt(context, user_question=user_question)
    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        return response.choices[0].message.content or "No AI response returned."
    except Exception as exc:
        fallback = fallback_recommendations(context)
        return (
            f"AI request failed: {exc}\n\n"
            "Fallback recommendations:\n"
            f"{fallback}"
        )


def role_guidance_text(role: str) -> str:
    guidance = {
        "Executive / Practice Leader": "Designed for leadership decisions around profitability, concentration risk, and portfolio-level performance.",
        "Engagement Manager": "Designed for day-to-day project oversight, delivery risk mitigation, and margin preservation.",
        "Resource Manager / Workforce Planner": "Designed for staffing balance, utilization sustainability, and workforce allocation decisions.",
    }
    return guidance.get(role, "")


def format_filter_summary(
    business_role: str,
    practice: str | None,
    industry: str | None,
    manager: str | None,
    start_date: str | None,
    end_date: str | None,
) -> str:
    return (
        f"Applied filters -> role: {business_role}; "
        f"practice: {practice or 'All'}; "
        f"industry: {industry or 'All'}; "
        f"manager: {manager or 'All'}; "
        f"date range: {start_date or 'Start'} to {end_date or 'End'}."
    )


def insight_card(title: str, component_id: str) -> dbc.Card:
    return dbc.Card(
        dbc.CardBody(
            [
                html.Div("AI role-based snapshot", className="insight-eyebrow"),
                html.H5(title, className="mb-2"),
                dcc.Markdown(
                    id=component_id,
                    className="insight-markdown",
                    style={
                        "marginBottom": "0",
                    },
                ),
            ]
        ),
        className="mb-3 shadow-sm insight-card",
    )


def graph_card(graph_id: str) -> dbc.Card:
    return dbc.Card(
        dbc.CardBody(
            dcc.Graph(
                id=graph_id,
                config={"displayModeBar": False},
            )
        ),
        className="shadow-sm mb-3 viz-card",
    )


def tab_insight_prompt(context: dict[str, Any], tab_name: str) -> str:
    tab_focus = {
        "Executive Overview": "Focus on leadership-level interpretation of portfolio health, concentration risk, profitability, and immediate priorities.",
        "Delivery & Margin": "Focus on delivery risk, margin leakage, weak project economics, and concrete actions for project control.",
        "Workforce Balance": "Focus on staffing balance, utilization pressure, over/under-loading, and sustainable workforce allocation.",
    }
    return f"""
You are writing a short dashboard insight panel.

Selected business role: {context["business_role"]}
Current tab: {tab_name}
Tab focus: {tab_focus[tab_name]}

Use only the structured context below.
{json.dumps(context, indent=2)}

Write:
1. A one-line headline using bold markdown.
2. Exactly 2 short bullets under 'Key signals'.
3. Exactly 2 short bullets under 'Recommended actions'.
Keep every bullet under 18 words and make the card feel concise and executive-friendly.
"""


def generate_tab_insight(context: dict[str, Any], tab_name: str) -> str:
    client = get_openai_client()
    if client is None:
        return (
            f"{tab_name} insight\n"
            f"{fallback_recommendations(context)}"
        )
    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": tab_insight_prompt(context, tab_name)}],
            temperature=0.3,
        )
        return response.choices[0].message.content or f"No {tab_name} insight returned."
    except Exception as exc:
        return (
            f"{tab_name} AI insight failed: {exc}\n\n"
            f"{fallback_recommendations(context)}"
        )


app = Dash(__name__, external_stylesheets=[dbc.themes.LUX])
server = app.server
app.title = APP_TITLE


min_date = df[DATE_COL].min().date()
max_date = df[DATE_COL].max().date()

business_roles = [
    "Executive / Practice Leader",
    "Engagement Manager",
    "Resource Manager / Workforce Planner",
]


app.layout = dbc.Container(
    [
        dbc.Row(
            dbc.Col(
                dbc.Card(
                    dbc.CardBody(
                        [
                            html.Div("Consulting Analytics Capstone", className="hero-eyebrow"),
                            html.H1(APP_TITLE, className="mt-2"),
                            html.P(
                                "A public-facing analytics solution for Steeves & Associates that combines portfolio KPIs, delivery monitoring, workforce balance, and AI-powered role-specific recommendations.",
                                className="lead hero-subtitle",
                            ),
                        ]
                    ),
                    className="hero-card mt-4 mb-4 shadow-sm",
                )
            )
        ),
        dbc.Card(
            dbc.CardBody(
                [
                    dbc.Row(
                        [
                            dbc.Col(
                                [
                                    html.Label("Business Role"),
                                    dcc.Dropdown(
                                        id="business-role-dd",
                                        options=[{"label": role, "value": role} for role in business_roles],
                                        value=business_roles[0],
                                        clearable=False,
                                    ),
                                ],
                                md=4,
                            ),
                            dbc.Col(
                                [
                                    html.Label("Practice Area"),
                                    dcc.Dropdown(
                                        id="practice-dd",
                                        options=[{"label": value, "value": value} for value in _sorted_values(PRACTICE_COL)],
                                        placeholder="All practices",
                                    ),
                                ],
                                md=2,
                            ),
                            dbc.Col(
                                [
                                    html.Label("Client Industry"),
                                    dcc.Dropdown(
                                        id="industry-dd",
                                        options=[{"label": value, "value": value} for value in _sorted_values(INDUSTRY_COL)],
                                        placeholder="All industries",
                                    ),
                                ],
                                md=2,
                            ),
                            dbc.Col(
                                [
                                    html.Label("Engagement Manager"),
                                    dcc.Dropdown(
                                        id="manager-dd",
                                        options=[{"label": value, "value": value} for value in _sorted_values(MANAGER_COL)],
                                        placeholder="All managers",
                                    ),
                                ],
                                md=2,
                            ),
                            dbc.Col(
                                [
                                    html.Label("Date Range"),
                                    dcc.DatePickerRange(
                                        id="date-range",
                                        start_date=min_date,
                                        end_date=max_date,
                                        display_format="YYYY-MM-DD",
                                        minimum_nights=0,
                                    ),
                                ],
                                md=2,
                            ),
                        ],
                        className="g-3",
                    ),
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Button(
                                    "Apply Filters",
                                    id="apply-filters-btn",
                                    color="primary",
                                    className="mt-3",
                                ),
                                md="auto",
                            )
                        ]
                    ),
                    html.Div(
                        "Change filters above, then click Apply Filters to refresh the dashboard.",
                        className="text-muted mt-3",
                    ),
                    html.Div(id="role-guidance", className="text-muted mt-2"),
                    html.Div(id="applied-filter-summary", className="text-muted small mt-1"),
                ]
            ),
            className="mb-4 shadow-sm filter-card",
        ),
        dbc.Row(id="kpi-row", className="mb-1"),
        dbc.Tabs(
            [
                dbc.Tab(
                    label="Executive Overview",
                    tab_id="overview-tab",
                    children=[
                        insight_card("AI Insights For Executive Overview", "overview-insights"),
                        dbc.Row(
                            [
                                dbc.Col(graph_card("financial-trend"), lg=6),
                                dbc.Col(graph_card("project-type-margin"), lg=6),
                            ]
                        ),
                        dbc.Row(
                            [
                                dbc.Col(graph_card("client-concentration"), lg=6),
                                dbc.Col(graph_card("project-status"), lg=6),
                            ]
                        ),
                    ],
                ),
                dbc.Tab(
                    label="Delivery & Margin",
                    tab_id="delivery-tab",
                    children=[
                        insight_card("AI Insights For Delivery & Margin", "delivery-insights"),
                        dbc.Row(
                            [
                                dbc.Col(graph_card("revenue-cost-scatter"), lg=6),
                                dbc.Col(graph_card("contract-margin"), lg=6),
                            ]
                        ),
                    ],
                ),
                dbc.Tab(
                    label="Workforce Balance",
                    tab_id="workforce-tab",
                    children=[
                        insight_card("AI Insights For Workforce Balance", "workforce-insights"),
                        dbc.Row(
                            [
                                dbc.Col(graph_card("utilization-trend"), lg=6),
                                dbc.Col(graph_card("consultant-load"), lg=6),
                            ]
                        ),
                        dbc.Row([dbc.Col(graph_card("role-practice-heatmap"), lg=12)]),
                    ],
                ),
                dbc.Tab(
                    label="AI Advisor",
                    tab_id="ai-tab",
                    children=[
                        dbc.Row(
                            [
                                dbc.Col(
                                    dbc.Card(
                                        dbc.CardBody(
                                            [
                                                html.H4("Independent AI Advisor"),
                                                html.P(
                                                    "This tab is independent from the global dashboard filters. Choose a business role below, ask a question, and get a role-aware AI response.",
                                                    className="text-muted",
                                                ),
                                                html.Label("Business Role"),
                                                dcc.Dropdown(
                                                    id="advisor-role-dd",
                                                    options=[{"label": role, "value": role} for role in business_roles],
                                                    value=business_roles[0],
                                                    clearable=False,
                                                ),
                                                dcc.Textarea(
                                                    id="advisor-question",
                                                    placeholder="Ask a focused question, such as 'What should an engagement manager fix first?'",
                                                    style={"width": "100%", "height": "100px", "marginTop": "1rem"},
                                                ),
                                                dbc.Button(
                                                    "Refresh AI Advice",
                                                    id="advisor-refresh-btn",
                                                    color="primary",
                                                    className="mt-3 advisor-button",
                                                ),
                                                dcc.Markdown(
                                                    id="advisor-output",
                                                    className="advisor-markdown",
                                                    style={
                                                        "marginTop": "1rem",
                                                    },
                                                ),
                                            ]
                                        ),
                                        className="shadow-sm advisor-card",
                                    ),
                                    lg=12,
                                )
                            ]
                        )
                    ],
                ),
            ],
            active_tab="overview-tab",
            className="mb-4 dashboard-tabs",
        ),
        dbc.Card(
            dbc.CardBody(
                [
                    html.H5("Solution Coverage"),
                    html.P(
                        "This dashboard combines three analytical angles from the project: project delivery efficiency and margin performance, client value and dependency risk, and resource utilization and workforce balance.",
                        className="mb-2",
                    ),
                    html.P(
                        f"Dataset source: {DATA_PATH}",
                        className="text-muted mb-0",
                    ),
                ]
            ),
            className="mb-4 shadow-sm coverage-card",
        ),
    ],
    fluid=True,
    className="dashboard-shell pb-4",
)


@app.callback(
    Output("role-guidance", "children"),
    Output("applied-filter-summary", "children"),
    Output("kpi-row", "children"),
    Output("overview-insights", "children"),
    Output("delivery-insights", "children"),
    Output("workforce-insights", "children"),
    Output("financial-trend", "figure"),
    Output("project-type-margin", "figure"),
    Output("client-concentration", "figure"),
    Output("project-status", "figure"),
    Output("revenue-cost-scatter", "figure"),
    Output("contract-margin", "figure"),
    Output("utilization-trend", "figure"),
    Output("consultant-load", "figure"),
    Output("role-practice-heatmap", "figure"),
    Input("apply-filters-btn", "n_clicks"),
    State("business-role-dd", "value"),
    State("practice-dd", "value"),
    State("industry-dd", "value"),
    State("manager-dd", "value"),
    State("date-range", "start_date"),
    State("date-range", "end_date"),
)
def update_dashboard(
    n_clicks: int | None,
    business_role: str,
    practice: str | None,
    industry: str | None,
    manager: str | None,
    start_date: str | None,
    end_date: str | None,
) -> tuple[Any, ...]:
    subset = filter_data(
        df,
        practice=practice,
        industry=industry,
        manager=manager,
        start_date=start_date,
        end_date=end_date,
    )
    context = build_role_context(
        subset,
        business_role,
        {
            "practice": practice,
            "industry": industry,
            "manager": manager,
            "start_date": start_date,
            "end_date": end_date,
            "snapshot": build_report_snapshot(subset),
        },
    )
    return (
        role_guidance_text(business_role),
        format_filter_summary(business_role, practice, industry, manager, start_date, end_date),
        build_kpi_row(subset),
        generate_tab_insight(context, "Executive Overview"),
        generate_tab_insight(context, "Delivery & Margin"),
        generate_tab_insight(context, "Workforce Balance"),
        financial_trend_figure(subset),
        margin_by_project_type_figure(subset),
        client_concentration_figure(subset),
        status_figure(subset),
        revenue_cost_scatter_figure(subset),
        contract_margin_figure(subset),
        utilization_trend_figure(subset),
        consultant_load_figure(subset),
        role_practice_heatmap(subset),
    )


@app.callback(
    Output("advisor-output", "children"),
    Input("advisor-refresh-btn", "n_clicks"),
    State("advisor-role-dd", "value"),
    State("advisor-question", "value"),
)
def update_ai_panel(
    n_clicks: int | None,
    advisor_role: str,
    user_question: str | None,
) -> str:
    if not n_clicks and not user_question:
        return "Choose a business role, type a question, and click Refresh AI Advice."

    subset = df.copy()
    effective_role, role_note = resolve_ai_role(advisor_role, user_question)
    context = build_role_context(
        subset,
        effective_role,
        {
            "practice": None,
            "industry": None,
            "manager": None,
            "start_date": None,
            "end_date": None,
            "snapshot": build_report_snapshot(subset),
        },
    )
    ai_text = generate_ai_response(context, user_question=user_question)
    prefix = f"Using role: {effective_role}"
    if role_note:
        prefix = f"{prefix}\n{role_note}"
    return f"{prefix}\n\n{ai_text}"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8050")), debug=False)
