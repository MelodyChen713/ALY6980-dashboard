from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from analytics_utils import build_report_snapshot, load_data


OUTPUT_PATH = Path(__file__).resolve().parent / "ALY6980_Sections_6_7.docx"


def add_bullet(document: Document, text: str) -> None:
    document.add_paragraph(text, style="List Bullet")


def main() -> None:
    df = load_data()
    snapshot = build_report_snapshot(df)
    metrics = snapshot["metrics"]

    top_client_names = list(snapshot["top_clients"].keys())
    top_project_type = next(iter(snapshot["project_type_margin"].items()))
    low_margin_region = next(iter(snapshot["low_margin_regions"].items())) if snapshot["low_margin_regions"] else ("Europe", 0)

    doc = Document()

    title = doc.add_heading("ALY6980 Final Project Report Sections 6 and 7", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle = doc.add_paragraph("Prepared for insertion into the Steeves & Associates final report.")
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("6. Demonstration of Analytics Solution", level=1)
    doc.add_paragraph(
        "The final analytics solution is delivered as an interactive web-based dashboard that can be accessed externally and used by multiple stakeholder groups within Steeves & Associates. "
        "During the live demonstration, the dashboard is introduced as a decision-support system that combines three analytical perspectives in one interface: Project Delivery Efficiency and Margin Performance, "
        "Client Value and Dependency Risk, and Resource Utilization and Workforce Balance. Users begin by selecting a business role and applying filters for date range, practice area, client industry, and engagement manager. "
        "Once filters are applied, the dashboard updates KPI cards and charts in real time, allowing the user to move from a high-level business overview to more targeted operational investigation."
    )

    doc.add_paragraph(
        "The first part of the demonstration focuses on the Executive Overview tab. This view highlights the business outcomes that senior leaders would want to monitor most closely, including total revenue, gross margin, margin percentage, billable utilization, at-risk project counts, and workload imbalance. "
        f"In the current dataset, the dashboard summarizes {metrics['active_projects']:.0f} active project combinations across {metrics['active_clients']:.0f} clients, with total revenue of ${metrics['total_revenue']:,.0f} and a gross margin of ${metrics['total_margin']:,.0f}. "
        f"This view also makes client concentration immediately visible by showing that the top three clients account for {metrics['top3_client_revenue_pct']:.1f}% of filtered revenue. "
        "From a demonstration perspective, this tab shows how the dashboard supports rapid portfolio-level assessment before a user drills into a specific problem."
    )

    doc.add_paragraph(
        "The second part of the demonstration walks through the Delivery and Margin tab. Here, the dashboard presents project-level and contract-level financial views, including revenue-versus-cost relationships, project status distributions, and margin performance by project type and contract type. "
        f"The average margin analysis shows that {top_project_type[0]} work produces the strongest average margin performance in the current dataset at approximately {top_project_type[1]:.1f}%. "
        "This section of the live walkthrough demonstrates how project managers and delivery leaders can identify which delivery models are financially stronger, which projects may be creating margin pressure, and where intervention is needed to improve project economics."
    )

    doc.add_paragraph(
        "The third part of the demonstration focuses on the Workforce Balance tab, which supports staffing and utilization decisions. The dashboard visualizes monthly billable and non-billable hours, consultant workload distribution, and a practice-by-role heatmap that reveals how labor is being deployed across the organization. "
        f"Using the current data, the dashboard reports a billable utilization level of {metrics['billable_pct']:.1f}% and a workload Gini coefficient of {metrics['workload_gini']:.3f}, indicating that consultant workload is not distributed evenly. "
        "This is especially important in a consulting environment, where persistent concentration of hours among a smaller group of consultants can create burnout risk and weaken delivery resilience over time."
    )

    doc.add_paragraph(
        "A major part of the demonstration is the AI Advisor tab. After selecting a role, the user can either review automatically generated role-specific recommendations or ask a targeted natural-language question. "
        "Unlike a generic chatbot, the AI layer is grounded in the currently filtered dashboard metrics. It uses the selected role, KPI values, client concentration patterns, status summaries, project margin results, and consultant load information to generate concise business guidance. "
        "This design makes the AI feature easier to justify in a business context because it is not presented as a separate predictive model, but as an interpretation layer that helps different users translate dashboard outputs into immediate management action."
    )

    doc.add_paragraph("The live demonstration highlights the following core functionalities:")
    add_bullet(doc, "Interactive filtering across time, practice area, client industry, and engagement manager.")
    add_bullet(doc, "Role-based workflows for executives, engagement managers, and resource planners.")
    add_bullet(doc, "KPI cards that summarize revenue, margin, utilization, at-risk project volume, and workload concentration.")
    add_bullet(doc, "Charts that connect project delivery performance, client concentration, and workforce allocation in one interface.")
    add_bullet(doc, "An AI recommendation panel that provides stakeholder-specific advice from the selected dashboard context.")

    doc.add_paragraph(
        "Overall, the demonstration shows that the solution is not limited to descriptive visualization. It provides a structured user journey in which stakeholders can first diagnose business performance, then isolate the source of the issue, and finally receive role-specific suggestions on how to respond. "
        f"For example, an executive can identify concentration risk tied to major accounts such as {', '.join(top_client_names)}, an engagement manager can focus on at-risk or low-margin project work, and a resource planner can use the workload views to rebalance consultant demand. "
        "This makes the dashboard a practical demonstration of analytics as a decision-support tool rather than a static reporting artifact."
    )

    doc.add_heading("7. Results & Impact", level=1)
    doc.add_paragraph(
        "The completed solution provides several important results for Steeves & Associates. First, it creates a more integrated view of business performance by combining financial, operational, and client-level signals in one dashboard. "
        f"Instead of treating consultant hours, project outcomes, and client value as separate reporting topics, the solution links them through shared KPIs such as ${metrics['total_revenue']:,.0f} in revenue, ${metrics['total_margin']:,.0f} in gross margin, {metrics['billable_pct']:.1f}% billable utilization, and {metrics['at_risk_projects']:.0f} projects currently classified in delayed, on-hold, or at-risk statuses. "
        "This allows decision-makers to see not only what is happening, but also how staffing pressure, project delivery, and client concentration interact."
    )

    doc.add_paragraph(
        "Second, the dashboard improves decision-making quality by making business risks easier to detect. The client concentration view shows that a relatively small number of accounts drive a large share of total revenue, which means that portfolio resilience depends heavily on those relationships. "
        f"In the current dataset, the top three clients contribute {metrics['top3_client_revenue_pct']:.1f}% of total revenue. "
        f"The regional view also highlights that low-margin exposure is more visible in {low_margin_region[0]}, where {low_margin_region[1]:.0f} lower-margin project combinations appear in the current analysis. "
        "These findings are valuable because they allow leadership to move from passive monitoring to earlier risk recognition and more deliberate account planning."
    )

    doc.add_paragraph(
        "Third, the workforce analytics component creates direct operational value. The dashboard shows that utilization is strong overall, but that the distribution of work is uneven across consultants and roles. "
        f"A workload Gini coefficient of {metrics['workload_gini']:.3f} indicates meaningful concentration of hours, while total billable time of {metrics['billable_hours']:,.1f} hours confirms that the business is operating at a high billable mix. "
        "Together, these results suggest that the company may be efficient in the short term but still exposed to staffing strain and sustainability risk. "
        "From a managerial perspective, this is important because it supports earlier intervention through workload rebalancing, staffing adjustments, and more deliberate resource planning."
    )

    doc.add_paragraph(
        "The AI-enhanced component increases the practical usefulness of these results by converting dashboard outputs into stakeholder-specific recommendations. "
        "Executives receive guidance focused on portfolio health and revenue concentration, engagement managers receive recommendations tied to delivery and margin problems, and resource planners receive staffing-oriented feedback related to overutilization and underutilization. "
        "Because the AI output is tied to the selected role and active filters, the solution supports more personalized interpretation than a standard business intelligence dashboard. "
        "This makes the dashboard more accessible for non-technical users and reduces the effort required to translate visual patterns into concrete next steps."
    )

    doc.add_paragraph("From an impact perspective, the completed solution contributes value in four ways:")
    add_bullet(doc, "It reduces the time needed for stakeholders to move from raw metrics to an actionable interpretation.")
    add_bullet(doc, "It improves transparency around low-margin work, at-risk project activity, and client dependency exposure.")
    add_bullet(doc, "It supports better staffing and capacity decisions by surfacing workload imbalance and utilization pressure.")
    add_bullet(doc, "It creates a stronger foundation for future expansion into predictive analytics or live operational monitoring.")

    doc.add_paragraph(
        "Traditional predictive model metrics such as accuracy or precision are not the best fit for this project because the AI component is used for grounded interpretation rather than classification or forecasting. "
        "Instead, the relevant performance indicators are solution-level and business-oriented. The final dashboard supports three stakeholder workflows, covers all three analytical angles defined in the project scope, and exposes a consistent set of KPIs that can be filtered dynamically in a live web interface. "
        "In that sense, the main result of the project is improved interpretability and decision support, rather than standalone predictive accuracy."
    )

    doc.add_paragraph(
        "ROI is not estimated as a precise dollar figure because the project uses simulated data and functions as an academic prototype. However, the business case is clear. If implemented with live data, the dashboard could reduce reporting effort, improve speed of managerial review, help prevent margin leakage on weak projects, and support more sustainable allocation of consultant time. "
        "These effects would likely translate into stronger delivery oversight, better resource planning, and reduced exposure to concentration and burnout-related risk. "
        "As a result, the solution demonstrates clear managerial value even without a formal production ROI calculation."
    )

    doc.save(OUTPUT_PATH)
    print(f"Created {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
