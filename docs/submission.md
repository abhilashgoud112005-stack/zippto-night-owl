# Submission checklist

## Repository

- [x] Run the full tests and check the twelve answers against the report.
- [x] Keep raw, processed and output folders, logs, credentials and virtual environments outside Git.
- [ ] In a writable checkout run `git init -b main`, then `git add README.md .gitignore .streamlit/config.toml requirements.txt pyproject.toml run_pipeline.py Start-Zippto.cmd start_zippto.py app src sql tests docs reports/final_report.pdf reports/cfo_memo.pdf reports/final_report.md reports/cfo_memo.html reports/final_report.html supabase/schema.sql`. Review `git diff --cached --stat` and the staged content for customer details. Commit only reviewed files using `git commit -m "Prepare Night Owl analysis and dashboard"`.
- [ ] Verify genuine work across five days with git log. Disclose missing history. Never backdate.
- [ ] After authorization, create an empty GitHub repository, set its URL with git remote add origin and push main. Verify access signed out.

## Hosting the judge dashboard

Use the same source repository and app/main.py on Streamlit Community Cloud with Python 3.13. The default configuration keeps the internal Supabase login. Never use test bypass flags for deployment.

1. Obtain authorization for private hosting of the derived database and public display of aggregate results. No redistribution grant appears in the supplied dataset README.
2. After the full pipeline, run `python -m src.competition`. The resulting data/processed/competition.duckdb contains individual delivery facts with reassigned identifiers. It is private even though original customer IDs, order IDs and exact order timestamps are omitted.
3. Place only this snapshot in authorized private storage. Generate a read-only signed HTTPS URL, valid through judging and any cold starts. Use `Get-FileHash data/processed/competition.duckdb -Algorithm SHA256` locally.
4. In the Cloud app secrets set top-level string values ZIPPTO_PUBLIC_DEMO = "1", ZIPPTO_SNAPSHOT_URL and ZIPPTO_SNAPSHOT_SHA256. Keep the URL out of Git, logs and chat. On a fresh instance the app verifies the checksum before loading. If replacing the snapshot, deploy to a fresh instance and rotate the URL. Custom SQL stays disabled for visitors. No Supabase credentials are needed for this mode.
5. Check the public repository and report in a signed-out window. Verify Q01 through Q12, SQL files and the embedded memo. Open the deployed dashboard signed out, test all six pages, filters, drill-down, suggested questions and PDF downloads. Record the three actual URLs only after these checks.
6. Review the three-line description in README.md. Only the participant can attest to authorship and lock the submission.
