# Free AWS early-career job SMS monitor

Checks Amazon Jobs approximately every 5 minutes on GitHub Actions (schedules can be delayed). Searches for early-career SA, data science, applied scientist, and related cloud roles. Uses Textbelt's **one free SMS per day**, so this is NOT unlimited SMS.

## Setup
1. Create a **public** GitHub repository `aws-early-career-alerts` with default branch `main`.
2. Upload `monitor.py` and `.github/workflows/monitor.yml` preserving the folder names. (GitHub Add file > Upload files.)
3. Open repository > Settings > Secrets and variables > Actions > New repository secret.
4. Name: `SMS_PHONE`. Value: your US phone number with country code, e.g. `+15551234567` (example only).
5. Open Actions > AWS early-career SMS monitor > Run workflow. First successful run establishes a baseline; no alert for already-listed roles.
6. Review Actions run logs for the number of matches and errors. After that, new matches can trigger SMS.

**Cautions:** Amazon's undocumented search.json endpoint may change or throttle requests. GitHub scheduled actions may be delayed; GitHub may auto-disable scheduled workflows after 60 days with no repo activity. Textbelt's shared free SMS API is limited to 1 message/day, subject to delivery and availability; it does not guarantee instant delivery. No paid services or billing required for a public repository using standard GitHub-hosted runners.

**Privacy:** Keep your number in a GitHub Actions secret, never in code or repo files.
