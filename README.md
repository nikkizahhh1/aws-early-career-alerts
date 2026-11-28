# AWS Early-Career Job Alerts

A **free** GitHub Actions monitor for **US-based Amazon/AWS early-career technical roles**, with **Telegram phone notifications**.

## What it monitors

- **Priority 1:** Solutions Architect / technical solutions
- **Priority 2:** Data Science / Applied Science / AI & ML
- **Priority 3:** Cloud Engineering
- **Priority 4:** Software Development Engineering (SWE)

It searches Amazon Jobs for full-time early-career opportunities and requires US location evidence. It excludes internships and explicitly senior titles, and skips titles labeled **2026-only**. **A posting does not have to mention 2027** to qualify; many relevant new-grad listings omit a graduation year. Matches are *potentially* suitable for someone graduating in **Spring 2027**, not a verified eligibility determination.

## Setup (one time)

1. Keep this repo **public** for free GitHub-hosted Actions minutes.
2. Install Telegram and open [@BotFather](https://t.me/BotFather). Send `/newbot` and follow the prompts to create a bot. **Keep the token private.**
3. Open your new bot in Telegram, tap **Start**, and send a message.
4. In a browser, open `https://api.telegram.org/botYOUR_TOKEN/getUpdates` (replace `YOUR_TOKEN` locally). Find the numeric `chat.id` in the JSON response. If `result` is empty, message your bot and refresh.
5. In **GitHub → Settings → Secrets and variables → Actions → New repository secret**, add:
   - `TELEGRAM_BOT_TOKEN`: the bot token from BotFather
   - `TELEGRAM_CHAT_ID`: your numeric Telegram chat ID
6. Open **Actions → AWS early-career job alerts → Run workflow** to test the monitor.

> If you accidentally expose the bot token, revoke it in BotFather and replace the GitHub secret.

## Schedule and notifications

- The workflow requests a run **every five minutes** using GitHub Actions (`.github/workflows/monitor.yml`). GitHub can delay or skip scheduled runs; **instant detection is not guaranteed**.
- It runs in the cloud; your laptop does **not** need to be on.
- Newly qualifying postings are compared with IDs recorded in `seen_jobs.json`.
- The first initialization creates a baseline and does **not** notify for already-live postings.
- New matches are sorted **SA → Data/AI → Cloud → SWE**, with AWS preference within each category.
- The script sends **at most one Telegram alert per UTC day**. Further matching jobs are retained in a queue while they remain in monitored results.
- A successful workflow run **does not prove a Telegram notification was delivered**. To verify, confirm you actually receive a message on your phone. Review **Actions** logs for errors or accepted notifications.
- The schedule is only verified after **successful runs marked `schedule`** appear in Actions history; manually triggered runs are marked `workflow_dispatch`.

## Limitations

- **Telegram push notifications, not SMS:** Free Textbelt SMS did not work for this setup. Telegram is free, but alerts arrive in Telegram rather than your phone's Messages app.
- Amazon's `/en/search.json` endpoint is **unofficial** and may change, rate-limit, or block access.
- The search terms and heuristics are broad but **cannot guarantee coverage** of every US SA posting or perfect Spring 2027 eligibility.
- Listings missing recognizable US location fields or early-career wording may be missed.
- A job's presence in search does not independently verify that applications are currently open.
- This is not a substitute for checking [Amazon Jobs](https://www.amazon.jobs/) directly, especially during expected early-career recruiting windows.

## Files

- `monitor.py` — search, filter, deduplicate, prioritize, and notify.
- `.github/workflows/monitor.yml` — scheduled and manual GitHub Actions workflow.
- `seen_jobs.json` — tracked listing IDs and pending alerts, updated by the workflow.

**Cost:** $0 using a public repository, standard GitHub-hosted runners, and Telegram. No AI API or paid SMS provider required.
