from __future__ import annotations

import os
from typing import Any

import numpy as np
import pandas as pd

DATA_PATH = os.environ.get(
    "DATA_PATH",
    os.path.join(os.path.dirname(__file__), "file", "simulated_data_w7.csv"),
)

DATE_COL = "Worked Date"
HOURS_COL = "Billable Hours"
ROLE_COL = "Consultant Role"
PRACTICE_COL = "Practice Area"
INDUSTRY_COL = "Client Industry"
MANAGER_COL = "Engagement Manager"


def normalize_billable_flag(value: Any) -> str:
    text = str(value).strip().lower()
    if text in {"yes", "y", "billable", "bill"}:
        return "Billable"
    return "Non-billable"


def safe_pct(numerator: float, denominator: float) -> float:
    if not denominator:
        return 0.0
    return float(numerator) / float(denominator) * 100.0


def gini(values: Any) -> float:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    arr = arr[arr >= 0]
    if len(arr) == 0 or arr.sum() == 0:
        return 0.0
    arr = np.sort(arr)
    n = len(arr)
    cumulative = np.cumsum(arr)
    return float((n + 1 - 2 * np.sum(cumulative) / cumulative[-1]) / n)


def load_data(path: str = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [col.strip() for col in df.columns]

    string_columns = [
        "Client Name",
        INDUSTRY_COL,
        "Project Name",
        "Project Type",
        "Project Status",
        "Contract Type",
        "Consultant Name",
        ROLE_COL,
        PRACTICE_COL,
        "Task Category",
        "Client Region",
        MANAGER_COL,
        "Billable Flag",
        "Utilization Flag",
        "Margin Category",
    ]
    for column in string_columns:
        if column in df.columns:
            df[column] = df[column].fillna("Unknown").astype(str).str.strip()

    numeric_columns = [
        HOURS_COL,
        "Hourly Billing Rate",
        "Internal Cost Rate",
        "Revenue",
        "Total Cost",
        "Gross Margin",
        "Margin %",
        "Client Revenue Share %",
    ]
    for column in numeric_columns:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0.0)

    df[DATE_COL] = pd.to_datetime(df[DATE_COL], errors="coerce")
    df = df.dropna(subset=[DATE_COL]).copy()

    df["Billable Category"] = df["Billable Flag"].apply(normalize_billable_flag)
    df["MonthStart"] = df[DATE_COL].dt.to_period("M").dt.to_timestamp()
    df["MonthLabel"] = df["MonthStart"].dt.strftime("%Y-%m")
    df["Year"] = df[DATE_COL].dt.year
    df["Quarter"] = df[DATE_COL].dt.to_period("Q").astype(str)
    df["Margin Pct Value"] = np.where(
        df["Margin %"].abs() <= 1.0,
        df["Margin %"] * 100.0,
        df["Margin %"],
    )
    df["At Risk Flag"] = df["Project Status"].isin(["At Risk", "Delayed", "On Hold"])
    df["Loss Flag"] = df["Gross Margin"] < 0
    df["Project Key"] = (
        df["Client Name"].astype(str)
        + " | "
        + df["Project Name"].astype(str)
        + " | "
        + df["Project Type"].astype(str)
    )
    return df


def filter_data(
    df: pd.DataFrame,
    practice: str | None = None,
    industry: str | None = None,
    manager: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    subset = df.copy()
    if practice:
        subset = subset[subset[PRACTICE_COL] == practice]
    if industry:
        subset = subset[subset[INDUSTRY_COL] == industry]
    if manager:
        subset = subset[subset[MANAGER_COL] == manager]
    if start_date:
        subset = subset[subset[DATE_COL] >= pd.to_datetime(start_date)]
    if end_date:
        subset = subset[subset[DATE_COL] <= pd.to_datetime(end_date) + pd.Timedelta(days=1)]
    return subset.copy()


def top_bottom_consultants(subset: pd.DataFrame, n: int = 5) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if subset.empty:
        return [], []
    consultant_hours = (
        subset.groupby("Consultant Name", dropna=False)[HOURS_COL]
        .sum()
        .sort_values(ascending=False)
    )
    top = consultant_hours.head(n).reset_index().rename(columns={HOURS_COL: "hours"})
    bottom = consultant_hours.tail(n).sort_values().reset_index().rename(columns={HOURS_COL: "hours"})
    return top.to_dict("records"), bottom.to_dict("records")


def build_summary_metrics(subset: pd.DataFrame) -> dict[str, float]:
    total_revenue = float(subset["Revenue"].sum())
    total_cost = float(subset["Total Cost"].sum())
    total_margin = float(subset["Gross Margin"].sum())
    total_hours = float(subset[HOURS_COL].sum())
    billable_hours = float(
        subset.loc[subset["Billable Category"] == "Billable", HOURS_COL].sum()
    )

    consultant_hours = subset.groupby("Consultant Name")[HOURS_COL].sum() if not subset.empty else pd.Series(dtype=float)
    top_clients = (
        subset.groupby("Client Name")["Revenue"].sum().sort_values(ascending=False).head(3)
        if not subset.empty
        else pd.Series(dtype=float)
    )

    return {
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_margin": total_margin,
        "margin_pct": safe_pct(total_margin, total_revenue),
        "total_hours": total_hours,
        "billable_hours": billable_hours,
        "billable_pct": safe_pct(billable_hours, total_hours),
        "workload_gini": gini(consultant_hours.values if not consultant_hours.empty else []),
        "active_clients": float(subset["Client Name"].nunique()),
        "active_projects": float(subset["Project Key"].nunique()),
        "at_risk_projects": float(subset.loc[subset["At Risk Flag"], "Project Key"].nunique()),
        "at_risk_hours": float(subset.loc[subset["At Risk Flag"], HOURS_COL].sum()),
        "loss_rows": float(subset["Loss Flag"].sum()),
        "top3_client_revenue_pct": safe_pct(top_clients.sum(), total_revenue),
    }


def _records(frame: pd.DataFrame, sort_column: str, n: int = 5, ascending: bool = False) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    out = frame.sort_values(sort_column, ascending=ascending).head(n).copy()
    return out.round(2).to_dict("records")


def build_role_context(
    subset: pd.DataFrame,
    business_role: str,
    filters: dict[str, Any],
) -> dict[str, Any]:
    metrics = build_summary_metrics(subset)
    top_consultants, bottom_consultants = top_bottom_consultants(subset, n=5)

    project_type_margin = (
        subset.groupby("Project Type")
        .agg(avg_margin_pct=("Margin Pct Value", "mean"), revenue=("Revenue", "sum"))
        .reset_index()
    )
    contract_margin = (
        subset.groupby("Contract Type")
        .agg(total_margin=("Gross Margin", "sum"), avg_margin_pct=("Margin Pct Value", "mean"))
        .reset_index()
    )
    status_summary = (
        subset.groupby("Project Status")
        .agg(projects=("Project Key", "nunique"), revenue=("Revenue", "sum"), hours=(HOURS_COL, "sum"))
        .reset_index()
    )
    top_clients = (
        subset.groupby(["Client Name", INDUSTRY_COL])
        .agg(revenue=("Revenue", "sum"), margin=("Gross Margin", "sum"))
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    practice_mix = (
        subset.groupby(PRACTICE_COL)
        .agg(hours=(HOURS_COL, "sum"), revenue=("Revenue", "sum"))
        .reset_index()
    )

    risk_projects = (
        subset.groupby(["Project Name", "Project Status", MANAGER_COL])
        .agg(
            revenue=("Revenue", "sum"),
            gross_margin=("Gross Margin", "sum"),
            hours=(HOURS_COL, "sum"),
        )
        .reset_index()
        .sort_values(["gross_margin", "hours"], ascending=[True, False])
    )

    context = {
        "business_role": business_role,
        "filters": filters,
        "metrics": {key: round(value, 2) for key, value in metrics.items()},
        "status_summary": _records(status_summary, "hours", n=6),
        "project_type_margin": _records(project_type_margin, "revenue", n=6),
        "contract_margin": _records(contract_margin, "total_margin", n=6),
        "top_clients": _records(top_clients, "revenue", n=5),
        "practice_mix": _records(practice_mix, "hours", n=5),
        "top_consultants": top_consultants,
        "bottom_consultants": bottom_consultants,
        "risk_projects": _records(risk_projects, "gross_margin", n=5, ascending=True),
    }
    return context


def fallback_recommendations(context: dict[str, Any]) -> str:
    metrics = context["metrics"]
    role = context["business_role"]
    lines: list[str] = []

    if role == "Executive / Practice Leader":
        if metrics["top3_client_revenue_pct"] > 50:
            lines.append("- Revenue is concentrated in a small number of clients; diversify the account mix to reduce portfolio risk.")
        if metrics["margin_pct"] < 45:
            lines.append("- Margin performance is below the expected target; review low-margin projects and fixed-fee work first.")
        if metrics["at_risk_projects"] > 0:
            lines.append("- Several projects sit in at-risk statuses; leadership review should prioritize delivery intervention and margin protection.")
    elif role == "Engagement Manager":
        if metrics["at_risk_projects"] > 0:
            lines.append("- Reprioritize staffing on delayed, on-hold, or at-risk projects before expanding new work.")
        if metrics["loss_rows"] > 0:
            lines.append("- Some work is generating negative gross margin; inspect scope creep, rate mix, and non-billable leakage.")
        if metrics["billable_pct"] < 80:
            lines.append("- Billable mix is softer than expected; reduce time spent on low-value internal activity where possible.")
    else:
        if metrics["workload_gini"] > 0.3:
            lines.append("- Consultant workload is concentrated; rebalance assignments across underutilized team members.")
        if metrics["billable_pct"] > 85:
            lines.append("- Billable utilization is high; monitor burnout risk and create capacity buffers for critical roles.")
        if metrics["at_risk_hours"] > 0:
            lines.append("- A meaningful share of hours is tied to at-risk work; review whether the current staffing mix is sustainable.")

    if not lines:
        lines.append("- Current performance looks stable under the selected filters; keep monitoring KPI shifts and role-specific anomalies.")

    return "\n".join(lines)


def build_report_snapshot(df: pd.DataFrame) -> dict[str, Any]:
    metrics = build_summary_metrics(df)

    monthly = (
        df.groupby("MonthLabel")
        .agg(
            revenue=("Revenue", "sum"),
            cost=("Total Cost", "sum"),
            gross_margin=("Gross Margin", "sum"),
            hours=(HOURS_COL, "sum"),
        )
        .reset_index()
    )
    top_clients = (
        df.groupby("Client Name")["Revenue"]
        .sum()
        .sort_values(ascending=False)
        .head(3)
        .round(2)
        .to_dict()
    )
    project_type_margin = (
        df.groupby("Project Type")["Margin Pct Value"]
        .mean()
        .sort_values(ascending=False)
        .round(2)
        .to_dict()
    )
    low_margin_regions = (
        df.loc[df["Margin Pct Value"] < 40]
        .groupby("Client Region")["Project Key"]
        .nunique()
        .sort_values(ascending=False)
        .round(2)
        .to_dict()
    )
    return {
        "metrics": {key: round(value, 2) for key, value in metrics.items()},
        "top_clients": top_clients,
        "project_type_margin": project_type_margin,
        "low_margin_regions": low_margin_regions,
        "recent_months": monthly.tail(6).round(2).to_dict("records"),
    }
