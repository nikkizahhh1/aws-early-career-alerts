"""Free AWS/Amazon early-career monitor. Python standard library only."""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path('seen_jobs.json')
BASE = 'https://www.amazon.jobs'
SEARCHES = [
    'solutions architect', 'associate solutions architect', 'technical solutions',
    'cloud engineer', 'data scientist', 'applied scientist',
    'software development engineer', 'university graduate', 'early career',
    'student programs', 'associate',
]
# Search and classify generously, but require explicit early-career language.
EARLY = re.compile(
    r'early[ -]career|new[ -]grad(?:uate)?|university (?:grad(?:uate)?|hire|recruit)|'
    r'recent grad(?:uate)?|entry[ -]level|graduate program|'
    r'(?:2026|2027|2028) (?:college |university )?grad(?:uate)?|'
    r'grad(?:uat(?:e|ing|ion))? (?:in|between|from|by) (?:spring |summer |fall )?(?:2026|2027|2028)|'
    r'campus (?:hire|recruit)|student programs', re.I)
US_COUNTRY = re.compile(r'^(?:US|USA|United States(?: of America)?)(r'\b(?:intern(?:ship)?|senior|principal|staff|manager|director|lead|sr\.?|[IVX]{2,}|phd|postdoc)\b', re.I)
ROLE = re.compile(
    r'solutions? architect|technical solutions|cloud engineer|solutions? engineer|'
    r'data scien|applied scien|machine learning|artificial intelligence|'
    r'software (?:development |design )?engineer|software developer|SDE', re.I)
# Title categories sorted in order of personal priority.
CATEGORIES = [
    (re.compile(r'solutions? architect|technical solutions|solutions? engineer', re.I), 0),
    (re.compile(r'data scien|applied scien|machine learning|artificial intelligence', re.I), 1),
    (re.compile(r'cloud engineer|cloud', re.I), 2),
    (re.compile(r'software (?:development |design )?engineer|software developer|SDE', re.I), 3),
]


def fetch_jobs():
    found = {}
    for search in SEARCHES:
        for offset in (0, 100):
            query = urllib.parse.urlencode({
                'base_query': search, 'loc_query': 'United States',
                'result_limit': 100, 'offset': offset,
            })
            req = urllib.request.Request(
                f'{BASE}/en/search.json?{query}',
                headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'},
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            items = payload.get('jobs', [])
            if not isinstance(items, list):
                raise RuntimeError('Unexpected Amazon Jobs search response.')
            for job in items:
                title = str(job.get('title') or '')
                description = ' '.join(str(job.get(k) or '') for k in (
                    'description', 'basic_qualifications', 'preferred_qualifications'))
                text = title + ' ' + description
                if not is_us_job(job):
                    continue
                # A posting may omit graduation dates; reject only explicitly 2026-only titles.
                if YEAR_2026.search(title) and not YEAR_2027.search(title):
                    continue
                if EXCLUDE_TITLE.search(title) or not EARLY.search(text):
                    continue
                # The title or description may describe a differently named early-career program.
                if not ROLE.search(title) and not ROLE.search(description):
                    continue
                identifier = str(job.get('id_icims') or job.get('id') or '')
                if not identifier:
                    continue
                path = str(job.get('job_path') or '')
                link = urllib.parse.urljoin(BASE, path) if path else f'{BASE}/en/jobs/{identifier}'
                priority = min((rank for regex, rank in CATEGORIES if regex.search(title)), default=4)
                # Prefer an explicit AWS team when multiple matching opportunities appear.
                aws = bool(re.search(r'\bAWS\b|Amazon Web Services', text))
                found[identifier] = {
                    'id': identifier, 'title': title, 'link': link,
                    'priority': priority, 'aws': aws,
                }
            if len(items) < 100:
                break
    return found


def send_alert(message):
    """Telegram push notification, free and not carrier-SMS dependent."""
    token = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
    chat_id = os.getenv('TELEGRAM_CHAT_ID', '').strip()
    if not token or not chat_id:
        raise RuntimeError('Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID repository secrets to enable phone alerts.')
    data = urllib.parse.urlencode({'chat_id': chat_id, 'text': message,
                                    'disable_web_page_preview': 'true'}).encode()
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{token}/sendMessage', data=data, method='POST')
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if not result.get('ok'):
        raise RuntimeError('Telegram did not accept the alert')
    print('Telegram alert accepted.')
    return True


def main():
    jobs = fetch_jobs()  # If retrieval fails, fail workflow rather than losing alerts.
    print('Qualifying listings in search results:', len(jobs))
    if not STATE.exists():
        STATE.write_text(json.dumps({
            'seen': sorted(jobs), 'pending': [], 'last_alert_date': '',
        }, indent=2) + '\n')
        print('Baseline created; no alert for jobs already live.')
        return

    state = json.loads(STATE.read_text())
    if 'last_alert_date' not in state:
        state['last_alert_date'] = state.pop('last_sms_date', '')
    seen = set(state.get('seen', []))
    # Existing pending items may have been queued by older, overly broad filters.
    pending = [item for item in state.get('pending', []) if item['id'] in jobs]
    # Only listings still found by the current strict filter remain eligible.
    pending_ids = {str(item['id']) for item in pending}
    for identifier, job in jobs.items():
        if identifier not in seen and identifier not in pending_ids:
            pending.append(job)
    seen.update(jobs)
    pending.sort(key=lambda j: (j['priority'], not j['aws']))
    print('Pending unnotified new listings:', len(pending))

    today = datetime.now(timezone.utc).date().isoformat()
    if pending and state.get('last_sms_date') != today:
        item = pending[0]
        message = f"AWS/Amazon NEW GRAD: {item['title']} {item['link']}"
        if send_alert(message):
            pending.pop(0)  # Remove ONLY after confirmed sending.
            state['last_sms_date'] = today
        else:
            print('Alert unsuccessful; retained for retry.')

    state['seen'] = sorted(seen)
    state['pending'] = pending
    STATE.write_text(json.dumps(state, indent=2) + '\n')


if __name__ == '__main__':
    main()
, re.I)
NON_US_TITLE = re.compile(r'\\b(?:Shanghai|Shenzhen|Beijing|Canada|\\(CAN\\)|India|China|Germany|UK|London|Sweden|France)\\b', re.I)
YEAR_2026 = re.compile(r'\\b2026\\b')
YEAR_2027 = re.compile(r'\\b2027\\b')

def is_us_job(job):
    """Reject foreign postings even if Amazon's search returns them for a US query."""
    if NON_US_TITLE.search(str(job.get('title') or '')):
        return False
    for key in ('country_code', 'country', 'country_name'):
        value = job.get(key)
        if value:
            return bool(US_COUNTRY.fullmatch(str(value).strip()))
    location = ' '.join(str(job.get(k) or '') for k in (
        'location', 'location_name', 'normalized_location', 'city', 'state'))
    if re.search(r'\\b(?:United States|USA|US,|, US\\b)\\b', location, re.I):
        return True
    if re.search(r'\\b(?:\\(US\\)|- US\\b|United States)\\b', str(job.get('title') or ''), re.I):
        return True
    return False  # Unknown country: fail closed instead of texting about foreign jobs.

EXCLUDE_TITLE = re.compile(r'\b(?:intern(?:ship)?|senior|principal|staff|manager|director|lead|sr\.?|[IVX]{2,}|phd|postdoc)\b', re.I)
ROLE = re.compile(
    r'solutions? architect|technical solutions|cloud engineer|solutions? engineer|'
    r'data scien|applied scien|machine learning|artificial intelligence|'
    r'software (?:development |design )?engineer|software developer|SDE', re.I)
# Title categories sorted in order of personal priority.
CATEGORIES = [
    (re.compile(r'solutions? architect|technical solutions|solutions? engineer', re.I), 0),
    (re.compile(r'data scien|applied scien|machine learning|artificial intelligence', re.I), 1),
    (re.compile(r'cloud engineer|cloud', re.I), 2),
    (re.compile(r'software (?:development |design )?engineer|software developer|SDE', re.I), 3),
]


def fetch_jobs():
    found = {}
    for search in SEARCHES:
        for offset in (0, 100):
            query = urllib.parse.urlencode({
                'base_query': search, 'loc_query': 'United States',
                'result_limit': 100, 'offset': offset,
            })
            req = urllib.request.Request(
                f'{BASE}/en/search.json?{query}',
                headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'},
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            items = payload.get('jobs', [])
            if not isinstance(items, list):
                raise RuntimeError('Unexpected Amazon Jobs search response.')
            for job in items:
                title = str(job.get('title') or '')
                description = ' '.join(str(job.get(k) or '') for k in (
                    'description', 'basic_qualifications', 'preferred_qualifications'))
                text = title + ' ' + description
                if EXCLUDE_TITLE.search(title) or not EARLY.search(text):
                    continue
                # The title or description may describe a differently named early-career program.
                if not ROLE.search(title) and not ROLE.search(description):
                    continue
                identifier = str(job.get('id_icims') or job.get('id') or '')
                if not identifier:
                    continue
                path = str(job.get('job_path') or '')
                link = urllib.parse.urljoin(BASE, path) if path else f'{BASE}/en/jobs/{identifier}'
                priority = min((rank for regex, rank in CATEGORIES if regex.search(title)), default=4)
                # Prefer an explicit AWS team when multiple matching opportunities appear.
                aws = bool(re.search(r'\bAWS\b|Amazon Web Services', text))
                found[identifier] = {
                    'id': identifier, 'title': title, 'link': link,
                    'priority': priority, 'aws': aws,
                }
            if len(items) < 100:
                break
    return found


def send_sms(message):
    phone = os.getenv('SMS_PHONE', '').strip()
    if not phone:
        raise RuntimeError('Missing SMS_PHONE secret. Use +1 followed by 10 digits.')
    body = urllib.parse.urlencode({
        'phone': phone, 'message': message, 'key': 'textbelt',
    }).encode()
    req = urllib.request.Request('https://textbelt.com/text', data=body, method='POST')
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    print('Textbelt:', json.dumps(result))
    return bool(result.get('success'))


def main():
    jobs = fetch_jobs()  # If retrieval fails, fail workflow rather than losing alerts.
    print('Qualifying listings in search results:', len(jobs))
    if not STATE.exists():
        STATE.write_text(json.dumps({
            'seen': sorted(jobs), 'pending': [], 'last_sms_date': '',
        }, indent=2) + '\n')
        print('Baseline created; no SMS for jobs already live.')
        return

    state = json.loads(STATE.read_text())
    seen = set(state.get('seen', []))
    pending = list(state.get('pending', []))
    pending_ids = {str(item['id']) for item in pending}
    for identifier, job in jobs.items():
        if identifier not in seen and identifier not in pending_ids:
            pending.append(job)
    seen.update(jobs)
    pending.sort(key=lambda j: (j['priority'], not j['aws']))
    print('Pending unnotified new listings:', len(pending))

    today = datetime.now(timezone.utc).date().isoformat()
    if pending and state.get('last_sms_date') != today:
        item = pending[0]
        message = f"AWS/Amazon NEW GRAD: {item['title']} {item['link']}"
        if send_sms(message):
            pending.pop(0)  # Remove ONLY after confirmed sending.
            state['last_sms_date'] = today
        else:
            print('SMS unsuccessful; retained for retry.')

    state['seen'] = sorted(seen)
    state['pending'] = pending
    STATE.write_text(json.dumps(state, indent=2) + '\n')


if __name__ == '__main__':
    main()
