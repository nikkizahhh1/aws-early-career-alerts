import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path('seen_jobs.json')
SEARCHES = ['solutions architect', 'data scientist', 'applied scientist', 'cloud engineer', 'technical solutions']
TITLE_MATCH = re.compile(r'solutions? architect|data scien|applied scien|cloud engineer|technical solutions|solutions? engineer', re.I)
EARLY_MATCH = re.compile(r'early career|new grad|university grad|university hire|recent grad|entry.level|graduate program|2027|2026 graduate', re.I)
EXCLUDE = re.compile(r'\b(intern|internship|senior|principal|staff|manager|director|lead|sr\.|ii+|phd)\b', re.I)


def fetch_jobs():
    jobs = {}
    for search in SEARCHES:
        for offset in (0, 100):
            params = urllib.parse.urlencode({
                'base_query': search,
                'loc_query': 'United States',
                'result_limit': 100,
                'offset': offset,
            })
            url = 'https://www.amazon.jobs/en/search.json?' + params
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; personal-job-alert/1.0)', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            for job in payload.get('jobs', []):
                title = str(job.get('title', ''))
                body = ' '.join(str(job.get(k, '')) for k in ('description', 'basic_qualifications', 'preferred_qualifications'))
                location = str(job.get('location', '') or job.get('normalized_location', ''))
                # Location can be vague; only discard explicitly non-US locations when labeled.
                if not TITLE_MATCH.search(title) or EXCLUDE.search(title):
                    continue
                if not EARLY_MATCH.search(title + ' ' + body):
                    continue
                ident = str(job.get('id_icims') or job.get('id') or '')
                if not ident:
                    continue
                raw_path = str(job.get('job_path') or '')
                link = urllib.parse.urljoin('https://www.amazon.jobs', raw_path) if raw_path else f'https://www.amazon.jobs/en/jobs/{ident}'
                jobs[ident] = {'title': title, 'link': link, 'location': location}
            if len(payload.get('jobs', [])) < 100:
                break
    return jobs


def sms(message):
    phone = os.getenv('SMS_PHONE', '').strip()
    if not phone:
        raise RuntimeError('Missing SMS_PHONE GitHub secret.')
    payload = urllib.parse.urlencode({'phone': phone, 'message': message, 'key': 'textbelt'}).encode()
    req = urllib.request.Request('https://textbelt.com/text', data=payload, method='POST')
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    print('Textbelt response:', json.dumps(result))
    return bool(result.get('success'))


def main():
    current = fetch_jobs()  # Don't overwrite previous state on retrieval error.
    print('Matching jobs found:', len(current))
    now = datetime.now(timezone.utc).date().isoformat()
    if not STATE.exists():
        STATE.write_text(json.dumps({'seen': sorted(current), 'last_sms_date': ''}, indent=2) + '\n')
        print('Initialized baseline. No texts sent for existing listings.')
        return
    state = json.loads(STATE.read_text())
    old = set(state.get('seen', []))
    new = [current[k] for k in current if k not in old]
    state['seen'] = sorted(old | set(current))
    print('New matching jobs:', len(new))
    if new and state.get('last_sms_date') != now:
        first = new[0]
        msg = f"NEW AWS JOB: {first['title']} - {first['link']}"
        if sms(msg):
            state['last_sms_date'] = now
    STATE.write_text(json.dumps(state, indent=2) + '\n')


if __name__ == '__main__':
    main()
