# AWS early-career SMS monitor

A free GitHub Actions job monitor for Amazon/AWS roles suitable for recent graduates. It attempts checks every five minutes, but GitHub Actions schedules may be delayed and Amazon's search endpoint is unofficial and may change or block requests. Not a guarantee of instant detection or eligibility.

## Set up

1. Create a **public** GitHub repository (standard GitHub-hosted Actions runners are free for public repos).
2. Upload `monitor.py` and `.github/workflows/monitor.yml`, preserving the folder path. GitHub's web UI can create `.github/workflows/monitor.yml` directly if dotfolders are hidden.
3. In your repo, go to **Settings → Secrets and variables → Actions → New repository secret**. Add `SMS_PHONE` with `+1XXXXXXXXXX`.
4. Go to **Actions → AWS early-career SMS monitor → Run workflow**.
5. The first successful run stores existing matches without texting you. Future new matches are queued, prioritized (SA first, then data/AI, cloud, SWE), and texted, at most **one per UTC day**. Extra matches remain queued instead of being lost.
6. Verify the run is green. A failed run can indicate the Amazon endpoint was blocked or changed. Do not expect texts until a new matching listing appears.

## Notes

- Textbelt's free `key=textbelt` is limited to one free SMS/day and may have reliability/rate restrictions; `success` confirms API acceptance, not delivery to your handset. Free SMS availability is not guaranteed indefinitely.
- If an AWS job isn't in Amazon's search results or lacks early-career wording, this monitor can miss it. It is conservative about internships, but it does **not** prove May 2027 eligibility.
- Broad search results can contain non-AWS Amazon roles. The script favors AWS descriptions when possible.
- Do not enter your phone number directly in code; keep it in the GitHub secret.
- To test SMS, you can temporarily add a new matching item to `pending` in `seen_jobs.json` (after the first run); manually run the workflow. Be aware that this consumes that day's free SMS.
