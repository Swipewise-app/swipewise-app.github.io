#!/usr/bin/env python3
"""Build docs/courses.json (the unique-number lookup for the class schedule setup) from a CSV.

Usage:
    python3 scripts/build_courses.py courses.csv docs/courses.json "Spring 2027"
    python3 scripts/build_courses.py schedule.json docs/courses.json "Spring 2027"
      (a UT Registration Plus "Save as .json" export; run once per export to merge several)

CSV columns (header row required; extra columns are ignored):
    unique, course, days, start, end, building, room, instructor

- unique: the 5-digit UT unique number.
- days: UT style letters, e.g. MWF, TTH or TR (TH and R both mean Thursday).
- start / end: 9:30, 9:30a, 2:00 PM or 14:00.
- A section that meets at two different times (lecture + lab) gets one row per meeting,
  with the same unique number on each row.

Building locations: put an optional "bldgs" object in the existing courses.json, e.g.
    "bldgs": {"GDC": {"name": "Gates Dell Complex", "lat": 30.2862, "lon": -97.7365}}
It is kept when you rebuild. Buildings without a location count as an 8-minute walk in the app.
"""
import csv, json, re, sys, os


def norm_time(t):
    t = (t or '').strip().lower().replace('.', '').replace(' ', '')
    m = re.fullmatch(r'(\d{1,2})(?::(\d{2}))?(a|am|p|pm)?', t)
    if not m:
        raise ValueError(f'bad time {t!r}')
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap and ap.startswith('p') and h < 12:
        h += 12
    if ap and ap.startswith('a') and h == 12:
        h = 0
    if not (0 <= h < 24 and 0 <= mi < 60):
        raise ValueError(f'bad time {t!r}')
    return f'{h}:{mi:02d}'


def norm_days(d):
    d = (d or '').upper().replace('TH', 'R').replace(' ', '')
    if not d or re.search(r'[^MTWRF]', d):
        raise ValueError(f'bad days {d!r}')
    return ''.join(x for x in 'MTWRF' if x in d)


def mins(t):
    h, m = t.split(':')
    return int(h) * 60 + int(m)


def main(src, dst, term):
    old = {}
    if os.path.exists(dst):
        with open(dst, encoding='utf-8') as f:
            old = json.load(f)
    sections, errors = {}, []
    if src.lower().endswith('.json'):
        return main_utrp(src, dst, term, old)
    with open(src, newline='', encoding='utf-8-sig') as f:
        rows = csv.DictReader(f)
        rows.fieldnames = [h.strip().lower() for h in rows.fieldnames or []]
        for n, r in enumerate(rows, start=2):
            try:
                u = re.sub(r'\D', '', r.get('unique') or '')
                if len(u) != 5:
                    raise ValueError(f'unique number should be 5 digits, got {r.get("unique")!r}')
                meet = {'days': norm_days(r.get('days')), 'start': norm_time(r.get('start')),
                        'end': norm_time(r.get('end')),
                        'bldg': (r.get('building') or '').strip().upper()[:6],
                        'room': (r.get('room') or '').strip()[:12]}
                if mins(meet['end']) <= mins(meet['start']):
                    raise ValueError('end time is not after start time')
                sec = sections.setdefault(u, {'course': ' '.join((r.get('course') or '').split())[:20],
                                              'who': (r.get('instructor') or '').strip()[:30], 'meets': []})
                sec['meets'].append(meet)
            except ValueError as e:
                errors.append(f'line {n}: {e}')
    if errors:
        sys.exit('Not written. Fix these rows:\n' + '\n'.join(errors))
    if not sections:
        sys.exit('Not written: no sections found.')
    out = {'term': term, 'bldgs': old.get('bldgs', {}), 'sections': dict(sorted(sections.items()))}
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))
    print(f'OK {len(sections)} sections for {term} -> {dst}')


UTRP_DAY = {'Monday': 'M', 'Tuesday': 'T', 'Wednesday': 'W', 'Thursday': 'R', 'Friday': 'F'}


def main_utrp(src, dst, term, old):
    """Merge a UT Registration Plus 'Save as .json' export into the course list (keeps sections already there)."""
    with open(src, encoding='utf-8') as f:
        j = json.load(f)
    sched = j[0] if isinstance(j, list) else j
    sections = dict(old.get('sections', {})) if old.get('term') == term else {}
    added = 0
    for c in sched.get('courses', []):
        u = str(c.get('uniqueId', '')).zfill(5)
        meets = []
        for m in (c.get('schedule') or {}).get('meetings', []):
            days = ''.join(UTRP_DAY.get(d, '') for d in m.get('days', []))
            s, e = m.get('startTime'), m.get('endTime')
            if not days or not isinstance(s, (int, float)) or not isinstance(e, (int, float)) or e <= s:
                continue
            loc = m.get('location') or {}
            meets.append({'days': days, 'start': f'{int(s)//60}:{int(s)%60:02d}', 'end': f'{int(e)//60}:{int(e)%60:02d}',
                          'bldg': str(loc.get('building', '')).upper()[:6], 'room': str(loc.get('room', ''))[:12]})
        if len(u) != 5 or not u.isdigit() or not meets:
            continue
        ins = (c.get('instructors') or [{}])[0]
        sections[u] = {'course': f"{c.get('department', '')} {c.get('number', '')}".strip()[:20],
                       'who': str(ins.get('lastName') or ins.get('fullName') or '')[:30], 'meets': meets}
        added += 1
    if not sections:
        sys.exit('Not written: no sections with set days and times found.')
    out = {'term': term, 'bldgs': old.get('bldgs', {}), 'sections': dict(sorted(sections.items()))}
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))
    print(f'OK added {added}, {len(sections)} sections for {term} -> {dst}')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
