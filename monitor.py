"""Monitor US Amazon/AWS full-time early-career roles and notify via Telegram."""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path("seen_jobs.json")
BASE = "https://www.amazon.jobs"
SEARCHES = [
    "solutions architect", "associate solutions architect", "technical solutions",
    "cloud engineer", "data scientist", "applied scientist",
    "software development engineer", "university graduate", "early career",
    "student programs",
]
EARLY = re.compile(
    r"early[ -]career|new[ -]grad(?:uate)?|university (?:grad(?:uate)?|hire|recruit)|"
    r"recent grad(?:uate)?|entry[ -]level|graduate program|"
    r"(?:2026|2027|2028) (?:college |university )?grad(?:uate)?|"
    r"grad(?:uat(?:e|ing|ion))? (?:in|between|from|by) "
    r"(?:spring |summer |fall )?(?:2026|2027|2028)|campus (?:hire|recruit)|student programs",
    re.I,
)
EXCLUDE_TITLE = re.compile(
    r"\b(?:intern(?:ship)?|senior|principal|staff|manager|director|lead|sr\.?|phd|postdoc)\b", re.I
)
ROLE = re.compile(
    r"solutions? architect|technical solutions|cloud engineer|solutions? engineer|"
    r"data scien|applied scien|machine learning|artificial intelligence|"
    r"software (?:development |design )?engineer|software developer|\bSDE\b", re.I
)
CATEGORIES = [
    (re.compile(r"solutions? architect|technical solutions|solutions? engineer", re.I), 0),
    (re.compile(r"data scien|applied scien|machine learning|artificial intelligence", re.I), 1),
    (re.compile(r"cloud engineer|cloud", re.I), 2),
    (re.compile(r"software (?:development |design )?engineer|software developer|\bSDE\b", re.I), 3),
]
US_COUNTRIES = {"us", "usa", "united states", "united states of america"}
FOREIGN = re.compile(
    r"\b(?:Shanghai|Shenzhen|Beijing|Canada|India|China|Germany|United Kingdom|"
    r"London|France|Sweden|Mexico|Poland|Ireland|Spain|Japan|Singapore)\b|\(CAN\)", re.I
)

def is_us_job(job):
    title = str(job.get("title") or "")
    if FOREIGN.search(title):
        return False
    # Prefer structured location information, never rely on the search filter alone.
    for key in ("country_code", "country", "country_name"):
        value = job.get(key)
        if value:
            return str(value).strip().lower() in US_COUNTRIES
    location = " ".join(str(job.get(k) or "") for k in
        ("location", "location_name", "normalized_location", "city", "state"))
    if FOREIGN.search(location):
        return False
    if re.search(r"\b(?:United States|USA)\b|\bUS\b|,\s*(?:WA|CA|NY|FL|TX|VA|MA|GA|NC|OR|IL|AZ|CO)\b", location, re.I):
        return True
    return bool(re.search(r"\(US\)|\b2027 \(US\)", title, re.I))

def fetch_jobs():
    found = {}
    for term in SEARCHES:
        for offset in (0, 100):
            query = urllib.parse.urlencode({
                "base_query": term, "loc_query": "United States",
                "result_limit": 100, "offset": offset
            })
            req = urllib.request.Request(
                BASE + "/en/search.json?" + query,
                headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            items = payload.get("jobs", [])
            if not isinstance(items, list):
                raise RuntimeError("Unexpected Amazon Jobs response")
            for job in items:
                title = str(job.get("title") or "")
                desc = " ".join(str(job.get(k) or "") for k in (
                    "description", "basic_qualifications", "preferred_qualifications"
                ))
                text = title + " " + desc
                if not is_us_job(job) or EXCLUDE_TITLE.search(title):
                    continue
                # Missing a graduation year is acceptable. A title explicitly 2026-only isn't.
                if re.search(r"\b2026\b", title) and not re.search(r"\b2027\b", title):
                    continue
                if not EARLY.search(text) or not ROLE.search(text):
                    continue
                ident = str(job.get("id_icims") or job.get("id") or "")
                if not ident:
                    continue
                path = str(job.get("job_path") or "")
                url = urllib.parse.urljoin(BASE, path) if path else BASE + "/en/jobs/" + ident
                rank = min((v for pat, v in CATEGORIES if pat.search(title)), default=4)
                if rank == 4:
                    continue  # No technical match in title: avoid unrelated sales/job fairs.
                found[ident] = {
                    "id": ident, "title": title, "link": url,
                    "priority": rank, "aws": bool(re.search(r"\bAWS\b|Amazon Web Services", text, re.I))
                }
            if len(items) < 100:
                break
    return found

def send_alert(message):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID secret")
    body = urllib.parse.urlencode({
        "chat_id": chat_id, "text": message, "disable_web_page_preview": "true"
    }).encode()
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/sendMessage",
        data=body, method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if not result.get("ok"):
        raise RuntimeError("Telegram rejected alert")
    print("Telegram accepted alert.")

def main():
    jobs = fetch_jobs()  # Failure should fail workflow, never silently mark jobs seen.
    print("Eligible US early-career technical listings:", len(jobs))
    if not STATE.exists():
        STATE.write_text(json.dumps({
            "seen": sorted(jobs), "pending": [], "last_alert_date": ""
        }, indent=2) + "\n")
        print("Baseline initialized, no alert for existing jobs.")
        return
    state = json.loads(STATE.read_text())
    state["last_alert_date"] = state.get("last_alert_date", state.get("last_sms_date", ""))
    seen = set(state.get("seen", []))
    # Discard old pending items which do not pass the current updated filters.
    pending = [item for item in state.get("pending", []) if str(item.get("id")) in jobs]
    pending_ids = {str(item["id"]) for item in pending}
    for ident, job in jobs.items():
        if ident not in seen and ident not in pending_ids:
            pending.append(job)
    seen.update(jobs)
    pending.sort(key=lambda j: (j["priority"], not j["aws"]))
    print("Pending eligible new listings:", len(pending))
    today = datetime.now(timezone.utc).date().isoformat()
    if pending and state["last_alert_date"] != today:
        job = pending[0]
        send_alert("NEW US AWS/Amazon early-career role: " + job["title"] + " " + job["link"])
        pending.pop(0)
        state["last_alert_date"] = today
    state["seen"] = sorted(seen)
    state["pending"] = pending
    STATE.write_text(json.dumps(state, indent=2) + "\n")

if __name__ == "__main__":
    main()
