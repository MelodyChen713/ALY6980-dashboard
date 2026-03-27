# ALY6980 AI Dashboard

This project contains a deployable `Dash` dashboard for the ALY6980 final project. It uses the consulting operations dataset in `file/simulated_data_w7.csv` and adds OpenAI-powered role-specific recommendations for three stakeholder groups:

- `Executive / Practice Leader`
- `Engagement Manager`
- `Resource Manager / Workforce Planner`

## Features

- Global filters for date range, practice area, client industry, and engagement manager
- Executive overview of revenue, margin, client concentration, and project status
- Delivery and margin monitoring for project and contract performance
- Workforce balance analysis using billable mix, consultant load, and a practice-by-role heatmap
- AI advisory tab that tailors recommendations to the selected business role

## Local Run

1. Create or activate a Python environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set your OpenAI key:

```bash
export OPENAI_API_KEY="your-key-here"
```

4. Start the app:

```bash
python app.py
```

5. Open `http://127.0.0.1:8050`.

## Generate The Report Sections Word File

Run:

```bash
python generate_report_sections.py
```

This creates `ALY6980_Sections_6_7.docx` in the project root.

## Public Cloud Deployment On Render

This repo includes `render.yaml` for Render deployment.

1. Put this project in a Git repository.
2. Push it to GitHub.
3. In Render, create a new Blueprint deployment from the repository.
4. Add `OPENAI_API_KEY` as an environment variable.
5. Deploy the web service.

Render will install from `requirements.txt` and start the dashboard with:

```bash
gunicorn app:server
```

## Notes

- If `OPENAI_API_KEY` is missing, the dashboard still runs and shows a rules-based advisory fallback instead of live AI output.
- The dataset is simulated, so the dashboard should be presented as a decision-support prototype rather than a production system.
