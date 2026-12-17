#Roles=Access
# Category: Metric Dashboard
# Script: KidsMinistryHome.py
# Purpose: Faith Kids home page. Attendance for Faith Littles and Faith
#   Kids from Meetings: recorded attends, or head count when that number
#   is entered. This week, this month, and last month, at 9:00 AM and
#   11:00 AM. Each number opens the meetings behind it. Config edits the
#   class Org#s and the header logo.
# Author: Jake Pierson
# Date: 2026-12-16
#
# Perf: not measured on fcchudson yet. GET runs no SQL. The attendance
#   tile is one Meetings read from the start of last month through tomorrow.
#
# Install: Special Content -> Python Scripts.
#   Paste over KidsMinistryCentral so /PyScriptForm/KidsMinistryCentral
#   runs this file.
# Config: Special Content -> Text -> KidsMinistryCentralConfig
#   Saving updates class Org#s, week start, and the header logo URL.
#   Other saved settings stay.
# Brand: Special Content -> Text -> FccBrandStyle
#
# IronPython 2.7: print without parentheses; except Exception, ex
#   model.Form on GET. No f-strings. No Attend reads.

import datetime
import json

try:
    import sys
    reload(sys)
    sys.setdefaultencoding('latin-1')
except:
    pass

APP_TITLE = 'Kids Ministry Central'
CONFIG_NAME = 'KidsMinistryCentralConfig'
SCRIPT_FALLBACK = 'KidsMinistryHome'
HEADER_LOGO_URL = (
    'https://irp.cdn-website.com/395ab2a8/dms3rep/multi/White+Kids+Ministries+Logo.png'
)
ROLES = ['Access']

# Used only when Special Content text FccBrandStyle cannot be read.
_BRAND_FALLBACK = (
    '--fcc-black-pearl:#001429;'
    '--fcc-downriver:#012B58;'
    '--fcc-azure:#019CFF;'
    '--fcc-hawkes:#CCEBFF;'
    '--fcc-linen:#F5F4E8;'
    '--fcc-light-gray:#F5F5F5;'
    '--fcc-forest:#005C3B;'
    '--fcc-deep-copper:#801D13;'
    '--fcc-vermillion:#E52300;'
    '--fcc-crusta:#FF7941;'
    '--fcc-white:#ffffff;'
    '--fcc-ink:var(--fcc-black-pearl);'
    '--fcc-header:var(--fcc-downriver);'
    '--fcc-link:var(--fcc-azure);'
    '--fcc-fill:var(--fcc-light-gray);'
    '--fcc-chip:var(--fcc-hawkes);'
    '--fcc-ok:var(--fcc-forest);'
    '--fcc-alert:var(--fcc-vermillion);'
    '--fcc-warm:var(--fcc-crusta);'
)

# key, roster Org# field, previous Org# field, label
GRADE_SPECS = (
    ('fl', 'grade_fl_orgid', 'grade_fl_prior_orgid', 'Faith Littles'),
    ('k', 'grade_k_orgid', 'grade_k_prior_orgid', 'Kindergarten'),
    ('1', 'grade_1_orgid', 'grade_1_prior_orgid', '1st Grade'),
    ('2', 'grade_2_orgid', 'grade_2_prior_orgid', '2nd Grade'),
    ('3', 'grade_3_orgid', 'grade_3_prior_orgid', '3rd Grade'),
    ('4', 'grade_4_orgid', 'grade_4_prior_orgid', 'Crew 45: 4th Grade'),
    ('5', 'grade_5_orgid', 'grade_5_prior_orgid', 'Crew 45: 5th Grade'),
    ('6', 'grade_6_orgid', 'grade_6_prior_orgid', 'Refuge 6'),
)


def _is_null(val):
    if val is None:
        return True
    try:
        from System import DBNull
        if val is DBNull.Value:
            return True
    except:
        pass
    return False


def _s(val, default=''):
    if _is_null(val):
        return default
    try:
        s = unicode(val).strip()
    except:
        try:
            s = str(val).strip()
        except:
            return default
    if s == '' or s == 'None' or s == 'null':
        return default
    return s


def _i(val, default=0):
    s = _s(val)
    if not s:
        return default
    try:
        return int(s)
    except:
        try:
            return int(float(s))
        except:
            return default


def _safe_text(val):
    """Text that cannot throw. IronPython unicode() rejects raw UTF-8 bytes."""
    if _is_null(val):
        return u''
    try:
        if isinstance(val, unicode):
            return val
    except:
        pass
    try:
        return unicode(val)
    except:
        try:
            return unicode(str(val), 'utf-8', 'replace')
        except:
            return u''


def _html(val):
    s = _safe_text(val)
    s = s.replace(u'&', u'&amp;').replace(u'<', u'&lt;').replace(u'>', u'&gt;')
    return s.replace(u'"', u'&quot;')


def _ex_msg(ex):
    try:
        return _s(ex.ToString()) or str(ex)
    except:
        try:
            return str(ex)
        except:
            return 'Unknown error'


def _dd():
    return model.DynamicData()


def _form_val(name, default=''):
    try:
        if model.DataHas(name):
            return _s(model.Dictionary(name), default)
    except:
        pass
    try:
        from System.Web import HttpContext
        req = HttpContext.Current.Request
        if req.Form is not None and req.Form[name] is not None:
            return _s(req.Form[name], default)
        if req.QueryString is not None and req.QueryString[name] is not None:
            return _s(req.QueryString[name], default)
    except:
        pass
    return default


def _script_path():
    name = ''
    try:
        name = _s(model.ScriptName)
    except:
        name = ''
    if not name:
        name = SCRIPT_FALLBACK
    return '/PyScriptForm/' + name


def _show(html):
    if model.HttpMethod == 'get':
        model.Form = html
    else:
        print html


def _redirect(msg, view):
    url = _script_path() + '?view=' + view
    if msg:
        url += '&msg=' + model.UrlEncode(msg)
    print 'REDIRECT=' + url


def _today():
    return datetime.date.today()


def _ymd(d):
    return d.strftime('%Y-%m-%d')


def _add_days(d, n):
    return d + datetime.timedelta(days=n)


def _week_start(d, dow):
    dow = _i(dow, 6)
    if dow < 0 or dow > 6:
        dow = 6
    delta = (d.weekday() - dow) % 7
    return d - datetime.timedelta(days=delta)


def _month_bounds(year, month):
    first = datetime.date(year, month, 1)
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    return first, nxt


def _round_half_up(n):
    try:
        x = float(n)
    except:
        return 0
    if x >= 0:
        return int(x + 0.5)
    return int(x - 0.5)


def _is_admin():
    try:
        return bool(model.UserIsInRole('Admin'))
    except:
        return False


def _in_role(name):
    try:
        return bool(model.UserIsInRole(name))
    except:
        return False


def _can_access():
    """Same any-of set as the #Roles= line. Config is Admin inside the script."""
    for name in ROLES:
        if _in_role(name):
            return True
    return False


def _content_text(name):
    try:
        body = model.TextContent(name)
        text = _s(body)
        if text:
            return text
    except:
        pass
    sql = """
SELECT TOP 1 c.Body
FROM dbo.Content c
WHERE LTRIM(RTRIM(c.Name)) = @name
ORDER BY CASE c.TypeID WHEN 1 THEN 0 WHEN 2 THEN 1 ELSE 2 END, c.Id DESC
"""
    p = _dd()
    p.AddValue('name', name)
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _s(rows[0].Body)
    except:
        pass
    return ''


def _parse_config(raw):
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except:
        pass
    try:
        import clr
        clr.AddReference('System.Web.Extensions')
        from System.Web.Script.Serialization import JavaScriptSerializer
        parsed = JavaScriptSerializer().DeserializeObject(raw)
        if parsed is not None:
            out = {}
            for k in parsed.Keys:
                out[_s(k)] = parsed[k]
            return out
    except:
        pass
    return None


def _cfg_i(cfg, key):
    return _i((cfg or {}).get(key), 0)


def _grade_rows(cfg):
    rows = []
    for key, org_key, prior_key, label in GRADE_SPECS:
        org_id = _cfg_i(cfg, org_key)
        prior_id = _cfg_i(cfg, prior_key)
        rows.append({
            'key': key,
            'org_key': org_key,
            'prior_key': prior_key,
            'label': label,
            'org_id': org_id,
            'prior_id': prior_id,
        })
    return rows


def _owned_keys():
    keys = ['week_start_dow']
    for _key, org_key, prior_key, _label in GRADE_SPECS:
        keys.append(org_key)
        keys.append(prior_key)
    return keys


def _logo_url(cfg):
    """http(s) logo address. Empty config uses the Kids Ministries image."""
    url = _s((cfg or {}).get('header_logo_url')) or HEADER_LOGO_URL
    low = url.lower()
    if low.startswith('https://') or low.startswith('http://'):
        return url
    return ''


def _save_owned(existing):
    """Update class Org#s, week start, and logo URL. Leave every other saved key in place."""
    cfg = {}
    if existing:
        for k in existing:
            cfg[k] = existing[k]
    cfg['header_logo_url'] = _s(_form_val('header_logo_url'))
    cfg['week_start_dow'] = _i(_form_val('week_start_dow', '6'), 6)
    if cfg['week_start_dow'] < 0 or cfg['week_start_dow'] > 6:
        cfg['week_start_dow'] = 6
    for _key, org_key, prior_key, _label in GRADE_SPECS:
        cfg[org_key] = _i(_form_val(org_key, '0'), 0)
        cfg[prior_key] = _i(_form_val(prior_key, '0'), 0)
    model.WriteContentText(CONFIG_NAME, json.dumps(cfg, indent=2))


def _meeting_rows(org_ids, start, end):
    """One Meetings aggregate. Date and org only, so SQL can seek.

    Hour is returned and filtered in Python. DATEPART in the WHERE makes
    SQL Server read meetings outside this list.
    """
    parts = []
    names = []
    i = 0
    for n in org_ids:
        nm = 'oid' + str(i)
        parts.append('@' + nm)
        names.append((nm, n))
        i += 1
    sql = (
        'SELECT m.OrganizationId, CAST(m.MeetingDate AS date) AS MeetDay, '
        'DATEPART(hour, m.MeetingDate) AS Hr, '
        'SUM(CASE WHEN ISNULL(m.HeadCount, 0) > 0 THEN m.HeadCount '
        'ELSE ISNULL(m.NumPresent, 0) END) AS Cnt '
        'FROM dbo.Meetings m '
        'WHERE m.OrganizationId IN (' + ','.join(parts) + ') '
        'AND ISNULL(m.DidNotMeet, 0) = 0 '
        'AND m.MeetingDate >= @d1 AND m.MeetingDate < @d2 '
        'GROUP BY m.OrganizationId, CAST(m.MeetingDate AS date), '
        'DATEPART(hour, m.MeetingDate)'
    )
    p = _dd()
    for nm, val in names:
        p.AddValue(nm, val)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    return list(q.QuerySql(sql, p))


def _index_meetings(rows):
    """(org, day, hour) -> head count. Hours other than 9 and 11 are dropped."""
    out = {}
    for r in rows or []:
        hour = _i(r.Hr, -1)
        if hour != 9 and hour != 11:
            continue
        day = r.MeetDay
        try:
            day = datetime.date(day.Year, day.Month, day.Day)
        except:
            try:
                day = datetime.date(day.year, day.month, day.day)
            except:
                continue
        n = _i(r.Cnt)
        if n <= 0:
            continue
        out[(_i(r.OrganizationId), day, hour)] = n
    return out


def _grade_slots(grades, raw):
    """Per grade, (day, hour) -> count. Roster org wins when it met."""
    out = {}
    for g in grades:
        slot = {}
        days = {}
        primary = _i(g.get('org_id'))
        prior = _i(g.get('prior_id'))
        for key, n in raw.items():
            oid, day, hour = key
            if oid != primary and oid != prior:
                continue
            mark = days.get((day, hour))
            if mark is None:
                mark = {}
                days[(day, hour)] = mark
            mark[oid] = n
        for day_hour, by_org in days.items():
            chosen = 0
            if primary > 0 and _i(by_org.get(primary)) > 0:
                chosen = _i(by_org.get(primary))
            elif prior > 0:
                chosen = _i(by_org.get(prior))
            if chosen > 0:
                slot[day_hour] = chosen
        out[g['key']] = slot
    return out


def _pool_slots(grade_slots, keys):
    """Sum the selected grades. 9:00 and 11:00 stay separate."""
    out = {}
    for key in keys:
        for day_hour, n in (grade_slots.get(key) or {}).items():
            out[day_hour] = out.get(day_hour, 0) + n
    return out


def _sum_window(slots, start, end, hour):
    total = 0
    any_row = False
    for day_hour, n in (slots or {}).items():
        day, hr = day_hour
        if day < start or day >= end:
            continue
        if hour is not None and hr != hour:
            continue
        total += n
        any_row = True
    if not any_row:
        return None
    return total


def _avg_weeks(slots, start, end, hour, dow):
    """Mean of week totals that have a head count. Weeks with 0 are skipped."""
    buckets = {}
    for day_hour, n in (slots or {}).items():
        day, hr = day_hour
        if day < start or day >= end:
            continue
        if hour is not None and hr != hour:
            continue
        ws = _week_start(day, dow)
        buckets[ws] = buckets.get(ws, 0) + n
    vals = []
    for n in buckets.values():
        if n > 0:
            vals.append(n)
    if not vals:
        return None, 0
    return float(sum(vals)) / float(len(vals)), len(vals)


def _fmt_count(n):
    if n is None:
        return '-'
    return str(_i(n))


def _fmt_avg(avg, weeks):
    if avg is None or _i(weeks) <= 0:
        return '-', 'No meetings'
    return str(_round_half_up(avg)), str(_i(weeks)) + ' weeks'


def _windows(today, dow):
    this_ws = _week_start(today, dow)
    tomorrow = _add_days(today, 1)
    week_end = _add_days(this_ws, 7)
    if week_end > tomorrow:
        week_end = tomorrow
    prev_m = today.month - 1
    prev_y = today.year
    if prev_m < 1:
        prev_m = 12
        prev_y -= 1
    this_first, this_next = _month_bounds(today.year, today.month)
    last_first, last_next = _month_bounds(prev_y, prev_m)
    if this_next > tomorrow:
        this_next = tomorrow
    fetch = last_first
    if this_ws < fetch:
        fetch = this_ws
    return {
        'fetch': fetch,
        'end': tomorrow,
        'week': (this_ws, week_end),
        'month': (this_first, this_next),
        'last': (last_first, last_next),
        'month_name': today.strftime('%B'),
        'last_name': datetime.date(prev_y, prev_m, 1).strftime('%B'),
    }


def _metrics(slots, windows, dow):
    week = _sum_window(slots, windows['week'][0], windows['week'][1], None)
    month_avg, month_n = _avg_weeks(slots, windows['month'][0], windows['month'][1], None, dow)
    last_avg, last_n = _avg_weeks(slots, windows['last'][0], windows['last'][1], None, dow)
    return week, month_avg, month_n, last_avg, last_n


def _service_metrics(slots, windows, dow, hour):
    filtered = {}
    for day_hour, n in (slots or {}).items():
        if day_hour[1] == hour:
            filtered[day_hour] = n
    return _metrics(filtered, windows, dow)


def _stat(el_id, label, note):
    """A count or average is a link to the meetings that make that number."""
    drill = el_id[3:] if el_id.startswith('km-') else el_id
    href = _script_path() + '?view=home&drill=' + drill + '#drill-list'
    return (
        '<a class="stat-card" id="' + el_id + '" href="' + href + '">'
        '<div class="stat-value">...</div>'
        '<div class="stat-label">' + _html(label) + '</div>'
        '<div class="stat-label km-note">' + _html(note) + '</div></a>'
    )


def _pool_shell(pool_key, on):
    prefix = 'km-' + pool_key
    parts = []
    cls = 'km-pool'
    if on:
        cls += ' is-on'
    parts.append('<div class="' + cls + '" data-pool="' + pool_key + '">')
    parts.append('<div class="stats-grid km-att-row">')
    parts.append(_stat(prefix + '-week', 'This week', 'Both services'))
    parts.append(_stat(prefix + '-month', 'This month', 'Weekly avg'))
    parts.append(_stat(prefix + '-last', 'Last month', 'Weekly avg'))
    parts.append('</div>')
    for hour, label in ((9, '9:00 AM'), (11, '11:00 AM')):
        hp = prefix + '-' + str(hour)
        parts.append('<h3 class="home-row-title">' + label + '</h3>')
        parts.append('<div class="stats-grid km-att-row">')
        parts.append(_stat(hp + '-week', 'This week', 'Attendance'))
        parts.append(_stat(hp + '-month', 'This month', 'Weekly avg'))
        parts.append(_stat(hp + '-last', 'Last month', 'Weekly avg'))
        parts.append('</div>')
    parts.append('</div>')
    return ''.join(parts)


def _parse_drill(key):
    """(pool, hour or None, window) for an allow-listed attendance card. None if unknown."""
    key = _s(key).lower()
    pool = ''
    rest = ''
    if key.startswith('littles-'):
        pool = 'littles'
        rest = key[8:]
    elif key.startswith('kids-'):
        pool = 'kids'
        rest = key[5:]
    else:
        return None
    hour = None
    if rest.startswith('9-'):
        hour = 9
        rest = rest[2:]
    elif rest.startswith('11-'):
        hour = 11
        rest = rest[3:]
    if rest not in ('week', 'month', 'last'):
        return None
    return pool, hour, rest


def _home_shell(drill_key=''):
    spec = _parse_drill(drill_key)
    littles_on = bool(spec and spec[0] == 'littles')
    parts = [
        '<div class="cover-head cover-head-center"><h2>Metrics &amp; Performance</h2>',
        '<p class="meta-line">Ministry year ' + _html(_fy_range_label()) + '</p></div>',
        _dead_nav(
            (('Attendance', True), ('Milestones', False), ('Leadership', False), ('Events', False)),
            'Home sections',
            True,
        ),
        '<div class="home-band home-band-b">',
        '<div class="km-pool-tabs">',
        '<button type="button" class="btn-col-toggle' + (' is-on' if littles_on else '') + '" data-pool="littles">Faith Littles</button>',
        '<button type="button" class="btn-col-toggle' + ('' if littles_on else ' is-on') + '" data-pool="kids">Faith Kids</button>',
        '</div>',
        '<div class="info-banner" id="km-att-note" style="display:none"></div>',
        _pool_shell('littles', littles_on),
        _pool_shell('kids', not littles_on),
    ]
    if spec:
        parts.append('<div class="vbs-card" id="drill-list"><h3>Loading...</h3></div>')
    else:
        parts.append('<div class="vbs-card" id="drill-list" style="display:none"></div>')
    parts.append('</div>')
    return ''.join(parts)


def _org_ids(grades):
    org_ids = []
    seen = {}
    for g in grades:
        for n in (g['org_id'], g['prior_id']):
            if n > 0 and n not in seen:
                seen[n] = True
                org_ids.append(n)
    return org_ids


def _pool_payload(slots, windows, dow):
    week, month_avg, month_n, last_avg, last_n = _metrics(slots, windows, dow)
    month_val, month_sub = _fmt_avg(month_avg, month_n)
    last_val, last_sub = _fmt_avg(last_avg, last_n)
    services = {}
    for hour in (9, 11):
        w, ma, mn, la, ln = _service_metrics(slots, windows, dow, hour)
        mv, ms = _fmt_avg(ma, mn)
        lv, ls = _fmt_avg(la, ln)
        services[str(hour)] = {
            'week': _fmt_count(w),
            'month': mv,
            'month_sub': ms,
            'last': lv,
            'last_sub': ls,
        }
    return {
        'week': _fmt_count(week),
        'month': month_val,
        'month_sub': month_sub + ' weekly avg',
        'last': last_val,
        'last_sub': last_sub + ' weekly avg',
        'month_name': _s(windows.get('month_name')),
        'last_name': _s(windows.get('last_name')),
        'services': services,
    }


def _title_map(windows):
    titles = {}
    for pool in ('littles', 'kids'):
        for hour in (None, 9, 11):
            for window in ('week', 'month', 'last'):
                key = pool
                if hour is not None:
                    key += '-' + str(hour)
                key += '-' + window
                titles[key] = _drill_title(pool, hour, window, windows)
    return titles


def _window_names(day, windows):
    names = []
    for name in ('week', 'month', 'last'):
        start, end = windows[name]
        if day >= start and day < end:
            names.append(name)
    return names


def _attendance_payload(cfg):
    """One Meetings read for the cards and the rows behind them. No Attend scan."""
    grades = _grade_rows(cfg)
    org_ids = _org_ids(grades)
    dow = _cfg_i(cfg, 'week_start_dow')
    if dow < 0 or dow > 6:
        dow = 6
    windows = _windows(_today(), dow)
    titles = _title_map(windows)
    if not org_ids:
        return {'warn': 'Set the class Org#s on Config.', 'titles': titles, 'meetings': []}
    raw = _detail_index(_meeting_details(org_ids, windows['fetch'], windows['end']))
    chosen = _chosen_meetings(grades, raw)
    slots = {}
    meetings = []
    for m in chosen:
        gkey = m.get('grade')
        slot = slots.get(gkey)
        if slot is None:
            slot = {}
            slots[gkey] = slot
        day_hour = (m['day'], m['hour'])
        slot[day_hour] = slot.get(day_hour, 0) + _i(m.get('used'))
        names = _window_names(m['day'], windows)
        if not names:
            continue
        meetings.append({
            'meeting_id': m['meeting_id'],
            'org_id': m['org_id'],
            'org_name': m['org_name'],
            'when': m['when'],
            'hour': m['hour'],
            'head': m['head'],
            'recorded': m['recorded'],
            'used': m['used'],
            'pool': 'littles' if gkey == 'fl' else 'kids',
            'windows': names,
        })
    meetings.sort(key=lambda m: (m['when'], m['hour'], m['org_name'], m['meeting_id']))
    kid_keys = []
    for g in grades:
        if g['key'] != 'fl':
            kid_keys.append(g['key'])
    return {
        'warn': '',
        'titles': titles,
        'meetings': meetings,
        'littles': _pool_payload(_pool_slots(slots, ('fl',)), windows, dow),
        'kids': _pool_payload(_pool_slots(slots, kid_keys), windows, dow),
    }


def _as_date(val):
    try:
        return datetime.date(val.Year, val.Month, val.Day)
    except:
        pass
    try:
        return datetime.date(val.year, val.month, val.day)
    except:
        return None


def _when_label(day, hour):
    return (
        _s(day.strftime('%b')) + ' ' + str(day.day) + ', ' + str(day.year)
        + ' ' + str(hour) + ':00 AM'
    )


def _meeting_details(org_ids, start, end):
    """One Meetings read of the rows behind a card. Same date window as the totals."""
    parts = []
    names = []
    i = 0
    for n in org_ids:
        nm = 'oid' + str(i)
        parts.append('@' + nm)
        names.append((nm, n))
        i += 1
    sql = (
        'SELECT m.MeetingId, m.OrganizationId, o.OrganizationName, m.MeetingDate, '
        'DATEPART(hour, m.MeetingDate) AS Hr, '
        'ISNULL(m.HeadCount, 0) AS HeadCount, ISNULL(m.NumPresent, 0) AS NumPresent '
        'FROM dbo.Meetings m '
        'INNER JOIN dbo.Organizations o ON o.OrganizationId = m.OrganizationId '
        'WHERE m.OrganizationId IN (' + ','.join(parts) + ') '
        'AND ISNULL(m.DidNotMeet, 0) = 0 '
        'AND m.MeetingDate >= @d1 AND m.MeetingDate < @d2'
    )
    p = _dd()
    for nm, val in names:
        p.AddValue(nm, val)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    return list(q.QuerySql(sql, p))


def _detail_index(rows):
    """(org, day, hour) -> meetings that have a count. Hours other than 9 and 11 drop."""
    out = {}
    for r in rows or []:
        hour = _i(r.Hr, -1)
        if hour != 9 and hour != 11:
            continue
        day = _as_date(r.MeetingDate)
        if day is None:
            continue
        head = _i(r.HeadCount)
        recorded = _i(r.NumPresent)
        used = head if head > 0 else recorded
        if used <= 0:
            continue
        item = {
            'meeting_id': _i(r.MeetingId),
            'org_id': _i(r.OrganizationId),
            'org_name': _s(r.OrganizationName),
            'day': day,
            'hour': hour,
            'when': _when_label(day, hour),
            'head': head,
            'recorded': recorded,
            'used': used,
        }
        key = (item['org_id'], day, hour)
        bucket = out.get(key)
        if bucket is None:
            bucket = []
            out[key] = bucket
        bucket.append(item)
    return out


def _used_sum(meetings):
    total = 0
    for m in meetings or []:
        total += _i(m.get('used'))
    return total


def _chosen_meetings(grades, by_key):
    """Same roster-wins rule as the cards, then the meetings on the winning org."""
    chosen = []
    for g in grades:
        primary = _i(g.get('org_id'))
        prior = _i(g.get('prior_id'))
        days = {}
        for key, meetings in by_key.items():
            oid, day, hour = key
            if oid != primary and oid != prior:
                continue
            mark = days.get((day, hour))
            if mark is None:
                mark = {}
                days[(day, hour)] = mark
            mark[oid] = meetings
        for _day_hour, by_org in days.items():
            picked = None
            primary_rows = by_org.get(primary)
            if primary > 0 and _used_sum(primary_rows) > 0:
                picked = primary_rows
            elif prior > 0 and _used_sum(by_org.get(prior)) > 0:
                picked = by_org.get(prior)
            if picked:
                for m in picked:
                    item = dict(m)
                    item['grade'] = g['key']
                    chosen.append(item)
    return chosen


def _drill_title(pool, hour, window, windows):
    who = 'Faith Littles' if pool == 'littles' else 'Faith Kids'
    if window == 'week':
        period = 'This week'
    elif window == 'month':
        period = _s(windows.get('month_name')) + ' weekly avg'
    else:
        period = _s(windows.get('last_name')) + ' weekly avg'
    if hour == 9:
        return who + ' - 9:00 AM - ' + period
    if hour == 11:
        return who + ' - 11:00 AM - ' + period
    return who + ' - ' + period


def _drill_payload(cfg, pool, hour, window):
    grades = _grade_rows(cfg)
    if pool == 'littles':
        grades = [g for g in grades if g['key'] == 'fl']
    else:
        grades = [g for g in grades if g['key'] != 'fl']
    org_ids = _org_ids(grades)
    dow = _cfg_i(cfg, 'week_start_dow')
    if dow < 0 or dow > 6:
        dow = 6
    windows = _windows(_today(), dow)
    title = _drill_title(pool, hour, window, windows)
    if not org_ids:
        return {'title': title, 'rows': [], 'warn': 'Set the class Org#s on Config.'}
    span = windows.get(window)
    start, end = span
    raw = _detail_index(_meeting_details(org_ids, windows['fetch'], windows['end']))
    rows = []
    for m in _chosen_meetings(grades, raw):
        day = m['day']
        if day < start or day >= end:
            continue
        if hour is not None and m['hour'] != hour:
            continue
        rows.append(m)
    rows.sort(key=lambda m: (m['day'], m['hour'], m['org_name'], m['meeting_id']))
    out_rows = []
    for m in rows:
        out_rows.append({
            'meeting_id': m['meeting_id'],
            'org_id': m['org_id'],
            'org_name': m['org_name'],
            'when': m['when'],
            'head': m['head'],
            'recorded': m['recorded'],
            'used': m['used'],
        })
    return {'title': title, 'rows': out_rows, 'warn': ''}


def _cfg_field(cfg, key, label, hint, wide=False):
    cls = 'km-field'
    if wide:
        cls += ' km-field-wide'
    return (
        '<label class="' + cls + '">' + _html(label)
        + '<input type="text" name="' + _html(key) + '" value="' + _html(_s(cfg.get(key))) + '" />'
        + '<span>' + _html(hint) + '</span></label>'
    )


def _config_form(cfg, raw):
    logo = _logo_url(cfg)
    parts = [
        '<form method="post" action="' + _script_path() + '">',
        '<input type="hidden" name="view" value="config" />',
        '<input type="hidden" name="action" value="save_config" />',
        '<div class="vbs-card"><h3>Header logo</h3>',
        '<label class="km-field km-field-wide">Header logo URL',
        '<input type="text" name="header_logo_url" value="' + _html(logo) + '" />',
        '<span>Image address on the header. Clear it and save to use the Kids Ministries logo.</span></label>',
    ]
    if logo:
        parts.append('<div class="km-logo-preview"><img src="' + _html(logo) + '" alt="Header logo" /></div>')
    parts.append('<h3>Class involvements</h3>')
    parts.append(
        '<p class="meta-line">Org# is the roster. Previous Org# is the older involvement. '
        'Leave previous at 0 when there is not one. A date uses the roster org when that org met.</p>'
    )
    rows = []
    for _key, org_key, prior_key, label in GRADE_SPECS:
        rows.append(
            '<div class="km-grade-row"><div class="km-grade-name">' + _html(label) + '</div>'
            + _cfg_field(cfg, org_key, 'Org#', 'Roster involvement')
            + _cfg_field(cfg, prior_key, 'Previous Org#', 'Older involvement, or 0')
            + '</div>'
        )
    parts.append(''.join(rows))
    parts.append(_cfg_field(
        cfg, 'week_start_dow', 'Week starts on',
        '0 = Monday through 6 = Sunday. FCC default is 6.',
    ))
    parts.append('<button type="submit" class="btn-primary">Save config</button>')
    parts.append('</div></form>')
    parts.append(_raw_config_block(CONFIG_NAME, raw))
    return ''.join(parts)


def _raw_config_block(name, raw):
    """Read-only copy of the config file as stored. Config is already Admin-only."""
    html = '<div class="vbs-card"><h3>Raw file contents</h3>'
    html += '<p class="meta-line">Readonly view of Special Content Text <code>' + _html(name) + '</code>'
    if raw:
        html += ' · ' + str(len(raw)) + ' characters. The file as stored. Edit with the form above.</p>'
        shown = raw.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        html += '<textarea readonly rows="18" style="width:100%;box-sizing:border-box;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;padding:10px;border:1px solid #e4e2d6;border-radius:8px;background:#0f172a;color:#e2e8f0">' + shown + '</textarea>'
    else:
        html += '.</p><p class="meta-line">No body found. Save the form above to create the file.</p>'
    html += '</div>'
    return html


def _brand_decls(css):
    """Pull --fcc-* declarations out of FccBrandStyle. Skip anything that is not a token."""
    decls = []
    i = 0
    n = len(css)
    while i < n:
        j = css.find('--fcc-', i)
        if j < 0:
            break
        k = css.find(';', j)
        if k < 0:
            break
        piece = css[j:k + 1]
        name, _, value = piece.partition(':')
        name = name.strip()
        if (not value) or ('<' in piece) or ('{' in piece) or ('}' in piece) or ('\n' in piece) or ('\r' in piece) or (' ' in name) or ('(' in name):
            i = j + 6
            continue
        decls.append(piece.strip())
        i = k + 1
    return decls


def _brand_css():
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    css = _s(css)
    extracted = ''.join(_brand_decls(css))
    tokens = ':root,.fcc{' + _BRAND_FALLBACK + extracted + '}'
    raw = ''
    if css and '<' not in css:
        raw = css
    return '<style type="text/css">' + tokens + raw + '</style>'


def _css():
    # Metrics Dashboard palette. Navy and Artisan are that standard, not a second FCC navy.
    return (
        '.sm-root{display:block!important;visibility:visible!important;max-width:1400px;margin:0 auto;'
        'padding:20px;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'
        'background:#FFFFFF!important;color:#14283C!important;min-height:240px;'
        'padding-left:max(20px, env(safe-area-inset-left));'
        'padding-right:max(20px, env(safe-area-inset-right))}'
        '.sm-root .dashboard-header{background:#14283C;color:#FFFFFF!important;padding:18px 24px 16px;'
        'border-radius:12px;margin:0 auto 12px;box-shadow:0 4px 15px rgba(20,40,60,.25);'
        'text-align:center;max-width:960px}'
        '.sm-header-hero{text-align:center;margin:0 0 8px;line-height:0}'
        '.sm-header-hero img{display:block;margin:0 auto;max-height:110px;max-width:min(92%,720px);'
        'width:auto;height:auto;object-fit:contain}'
        '.sm-root h2,.sm-root h3{color:#14283C}'
        '.sm-root .dashboard-header h1{margin:0;font-size:18px;font-weight:600;color:#FFFFFF!important}'
        '.hdr-actions{display:flex;align-items:center;justify-content:center;gap:10px;margin-top:8px;flex-wrap:wrap}'
        '.role-pill{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:600;'
        'background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.35);color:#FFFFFF}'
        '.btn-refresh{display:inline-block;padding:4px 12px;border-radius:12px;font-size:12px;font-weight:700;'
        'background:#FFFFFF;color:#14283C!important;text-decoration:none!important;'
        'border:1px solid rgba(255,255,255,.55)}'
        '.dash-nav{text-align:center;margin:0 0 14px;background:#FFFFFF;border:1px solid #EEF0F2;'
        'border-radius:10px;padding:8px 10px;box-shadow:0 1px 4px rgba(20,40,60,.06);position:relative}'
        '.dash-nav-caret{position:absolute;top:4px;right:6px;width:24px;height:24px;padding:0;'
        'display:inline-flex;align-items:center;justify-content:center;border:1px solid #14283C;'
        'background:#FFFFFF;border-radius:4px;color:#14283C;cursor:pointer}'
        '.dash-nav.is-collapsed .dash-nav-body{display:none!important}'
        '.dash-nav-segment{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 6px;margin:0 0 4px}'
        '.sm-root .dash-tab{display:inline-block;border:1px solid #EEF0F2;background:#FFFFFF;'
        'color:#14283C!important;padding:4px 10px;border-radius:6px;font-weight:600;font-size:12px;'
        'text-decoration:none!important;margin:1px 2px;font-family:inherit;cursor:default}'
        '.sm-root a.dash-tab{cursor:pointer}'
        '.sm-root .dash-tab.active{border-color:#14283C;background:#14283C;color:#FFFFFF!important}'
        '.cover-head-center,.cover-head-center h2,.cover-head-center .meta-line{text-align:center}'
        '.cover-head h2{margin:8px 0 4px;color:#14283C;font-weight:500;font-size:28px}'
        '.meta-line{color:#14283C;opacity:.7;font-size:13px;margin:4px 0 10px}'
        '.demo-subnav{text-align:center;padding:8px 10px 10px;margin:0 0 14px;'
        'border:1px solid #DD5B58;border-radius:10px}'
        '.demo-subnav .dash-tab{margin:3px;border-color:#DD5B58}'
        '.home-band{padding:16px 16px 10px;border-radius:12px;margin:0 0 14px}'
        '.home-band-b{background:#EEF0F2}'
        '.home-row-title{margin:8px 0;color:#14283C;font-size:16px}'
        '.stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:0 0 16px}'
        '.stats-grid>:only-child{max-width:50%}'
        '.km-att-row{grid-template-columns:1fr 1fr 1fr}'
        '.km-att-row>:only-child{max-width:none}'
        '.km-att-row .stat-card{min-width:0;box-sizing:border-box}'
        '.sm-root .stat-card,.sm-root a.stat-card{background:#FFFFFF;border:1px solid #E2E5E8;border-radius:10px;'
        'padding:12px 14px;box-shadow:0 1px 4px rgba(20,40,60,.04);display:block;'
        'color:inherit!important;text-decoration:none!important}'
        '.sm-root .stat-card:hover,.sm-root a.stat-card.is-on{border-color:#DD5B58;box-shadow:0 0 0 3px #DD5B58}'
        '.stat-value{font-size:28px;font-weight:700;color:#14283C;line-height:1.1}'
        '.stat-label{font-size:12px;font-weight:600;color:#14283C;margin-top:4px}'
        '.km-note{font-weight:600;opacity:.7}'
        '.km-pool{display:none}'
        '.km-pool.is-on{display:block}'
        '.km-pool-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}'
        '.sm-root .btn-col-toggle{border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;font-size:13px;'
        'background:#FFFFFF;color:#14283C!important;border:1px solid #E2E5E8}'
        '.sm-root .btn-col-toggle.is-on{background:#14283C;color:#FFFFFF!important;border-color:#14283C}'
        '.info-banner{background:#EEF0F2;border:1px solid #E2E5E8;color:#14283C;padding:10px 12px;'
        'border-radius:8px;margin:0 0 12px}'
        '.info-banner.danger{background:#FFFFFF;border-color:#DD5B58;color:#DD5B58}'
        '.vbs-card{background:#FFFFFF;border:1px solid #E2E5E8;border-radius:12px;padding:16px;margin:0 0 16px;'
        'box-shadow:0 1px 4px rgba(20,40,60,.04)}'
        '.vbs-card h3{margin:0 0 8px;color:#14283C;font-size:18px}'
        '.sm-root .btn-primary{border:none;border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;'
        'font-size:13px;background:#14283C;color:#FFFFFF!important}'
        '.km-field{display:block;margin:0 0 12px;min-width:0;font-size:13px;font-weight:700;color:#14283C}'
        '.km-field input{display:block;width:100%;max-width:220px;margin-top:4px;padding:8px 10px;'
        'font:inherit;font-weight:400;font-size:13px;color:#14283C;background:#FFFFFF;'
        'border:1px solid #E2E5E8;border-radius:8px}'
        '.km-field-wide input{max-width:none}'
        '.km-field span{display:block;margin-top:2px;font-weight:400;font-size:12px;color:#565E66}'
        '.km-grade-row{display:grid;grid-template-columns:190px minmax(0,1fr) minmax(0,1fr);'
        'gap:12px;align-items:start;margin:0 0 14px}'
        '.km-grade-name{font-weight:700;color:#14283C;padding-top:28px}'
        '.km-grade-row .km-field{margin:0}'
        '.km-logo-preview{background:#14283C;border-radius:8px;padding:12px;margin:0 0 16px;text-align:center}'
        '.km-logo-preview img{max-height:80px;max-width:100%;width:auto;height:auto}'
        '.list-actions{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 8px}'
        '.list-actions p{margin:0}'
        '.table-scroll{overflow-x:auto}'
        '.people-table{width:100%;border-collapse:collapse;font-size:13px}'
        '.people-table th,.people-table td{padding:7px 8px;border-bottom:1px solid #EEF0F2;text-align:left}'
        '.people-table th{background:#EEF0F2;color:#14283C;font-size:12px}'
        '.people-table .num{text-align:right}'
        '.people-table a{color:#14283C!important;font-weight:600;text-decoration:none}'
        '.people-table a:hover{text-decoration:underline}'
        '.col-sort{cursor:pointer}'
        '.col-sort[data-dir="asc"]::after{content:" \\2191"}'
        '.col-sort[data-dir="desc"]::after{content:" \\2193"}'
        '.empty-state{padding:16px;color:#14283C;opacity:.65;text-align:center}'
        '@media (max-width:720px){'
        '.sm-root{padding:10px;padding-left:max(10px, env(safe-area-inset-left));'
        'padding-right:max(10px, env(safe-area-inset-right))}'
        '.sm-root .dashboard-header{padding:14px 12px;max-width:100%}'
        '.sm-header-hero img{max-height:72px}'
        '.sm-root .dashboard-header h1{font-size:15px}'
        '.hdr-actions{flex-direction:column;align-items:center}'
        '.dash-nav{padding:36px 8px 10px;width:100%}'
        '.dash-nav-caret{left:50%;right:auto;transform:translateX(-50%)}'
        '.dash-nav-segment,.demo-subnav{width:100%;text-align:center}'
        '.sm-root .dash-tab{margin:3px}'
        '.cover-head h2{font-size:22px}'
        '.stats-grid,.km-att-row{grid-template-columns:1fr}'
        '.stats-grid>:only-child,.km-att-row>:only-child{max-width:none}'
        '.stat-card.stat-hero{padding:20px 12px}'
        '.stat-card.stat-hero .stat-value{font-size:40px}'
        '.km-pool-tabs{flex-direction:column}'
        '.km-pool-tabs .btn-col-toggle{width:100%;box-sizing:border-box}'
        '.list-actions{flex-direction:column;align-items:stretch}'
        '.people-table{font-size:12px}'
        '.table-scroll{-webkit-overflow-scrolling:touch}'
        '.km-grade-row{grid-template-columns:1fr}'
        '.km-grade-name{grid-column:auto;padding-top:0}'
        '.km-field input{max-width:none;width:100%;box-sizing:border-box;font-size:16px}'
        '.sm-root .btn-primary{width:100%;box-sizing:border-box}'
        '}'
    )


def _page_script():
    # Starts with <script> so PyScriptForm emits it as-is. jQuery is already on the page.
    return (
        '<script>'
        '$(function(){'
        'var caret=document.getElementById("km-nav-caret");'
        'if(caret){caret.onclick=function(){'
        'var nav=document.getElementById("km-dash-nav");if(!nav)return;'
        'var collapsed=nav.className.indexOf("is-collapsed")>=0;'
        'nav.className=collapsed?"dash-nav":"dash-nav is-collapsed";'
        'caret.setAttribute("aria-expanded",collapsed?"true":"false");'
        'var icon=caret.getElementsByTagName("i")[0];'
        'if(icon){icon.className=collapsed?"fa fa-caret-up":"fa fa-caret-down";}'
        '};}'
        'var root=document.querySelector(".sm-root");'
        'var tabs=root?root.querySelectorAll(".btn-col-toggle"):[];'
        'function show(pool){'
        'var i,p,panels,on;'
        'for(i=0;i<tabs.length;i++){'
        'on=tabs[i].getAttribute("data-pool")===pool;'
        'tabs[i].className=on?"btn-col-toggle is-on":"btn-col-toggle";}'
        'panels=root?root.querySelectorAll(".km-pool"):[];'
        'for(p=0;p<panels.length;p++){'
        'panels[p].className=panels[p].getAttribute("data-pool")===pool?"km-pool is-on":"km-pool";}}'
        'for(i=0;i<tabs.length;i++){tabs[i].onclick=function(){show(this.getAttribute("data-pool"));};}'
        'var note=document.getElementById("km-att-note");'
        'if(!note)return;'
        'function setText(el, sel, text){var n=el?el.querySelector(sel):null;if(n)n.textContent=text;}'
        'function setCard(id, value, label, sub){'
        'var el=document.getElementById(id);if(!el)return;'
        'setText(el,".stat-value",value);'
        'if(label)setText(el,".stat-label",label);'
        'if(sub)setText(el,".km-note",sub);}'
        'function fill(prefix, block){'
        'if(!block)return;'
        'setCard(prefix+"-week",block.week,"This week","Both services");'
        'setCard(prefix+"-month",block.month,block.month_name,block.month_sub);'
        'setCard(prefix+"-last",block.last,block.last_name,block.last_sub);'
        'var hours=block.services||{};'
        'var list=["9","11"];'
        'for(var h=0;h<list.length;h++){'
        'var row=hours[list[h]];if(!row)continue;'
        'var hp=prefix+"-"+list[h];'
        'setCard(hp+"-week",row.week,"This week",row.week==="-"?"No meetings":"Attendance");'
        'setCard(hp+"-month",row.month,block.month_name,row.month_sub);'
        'setCard(hp+"-last",row.last,block.last_name,row.last_sub);}}'
        'function unavailable(){'
        'var vals=root?root.querySelectorAll(".km-pool .stat-value"):[];'
        'for(var i=0;i<vals.length;i++)vals[i].textContent="Unavailable";}'
        'function attendanceFailed(){unavailable();'
        'cache={titles:{},meetings:[],warn:"Unavailable"};'
        'if(pending)openDrill(pending);}'
        'var cache=null;var pending="";'
        '$.post(window.location.pathname,{tile:"attendance"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){return attendanceFailed();}'
        'if(!r||r.error)return attendanceFailed();'
        'cache=r;'
        'if(r.warn){note.style.display="block";note.textContent=r.warn;}'
        'if(!r.littles&&!r.kids){'
        'var blanks=root?root.querySelectorAll(".km-pool .stat-value"):[];'
        'for(var b=0;b<blanks.length;b++)blanks[b].textContent="-";}'
        'else{fill("km-littles",r.littles);fill("km-kids",r.kids);}'
        'if(pending)openDrill(pending);})'
        '.fail(function(){attendanceFailed();});'
        'function closest(el, cls){while(el&&el!==document){'
        'if(el.className&&(" "+el.className+" ").indexOf(" "+cls+" ")>=0)return el;el=el.parentNode;}return null;}'
        'function sortTable(th){var table=th;while(table&&table.tagName!=="TABLE")table=table.parentNode;'
        'if(!table||!table.tBodies||!table.tBodies[0])return;'
        'var idx=th.cellIndex;var kind=th.getAttribute("data-sort")||"text";'
        'var dir=th.getAttribute("data-dir")==="asc"?"desc":"asc";'
        'var heads=table.tHead?table.tHead.rows[0].cells:[];var i;'
        'for(i=0;i<heads.length;i++)heads[i].removeAttribute("data-dir");'
        'th.setAttribute("data-dir",dir);'
        'var rows=Array.prototype.slice.call(table.tBodies[0].rows);'
        'rows.sort(function(a,b){'
        'var ta=(a.cells[idx]?a.cells[idx].textContent:"").replace(/^\\s+|\\s+$/g,"");'
        'var tb=(b.cells[idx]?b.cells[idx].textContent:"").replace(/^\\s+|\\s+$/g,"");'
        'if(kind==="num"){var na=parseFloat(ta)||0,nb=parseFloat(tb)||0;return dir==="asc"?na-nb:nb-na;}'
        'ta=ta.toLowerCase();tb=tb.toLowerCase();'
        'if(ta<tb)return dir==="asc"?-1:1;if(ta>tb)return dir==="asc"?1:-1;return 0;});'
        'var body=table.tBodies[0];for(i=0;i<rows.length;i++)body.appendChild(rows[i]);}'
        'function parseDrill(key){var pool="",rest=key||"";'
        'if(rest.indexOf("littles-")===0){pool="littles";rest=rest.substring(8);}'
        'else if(rest.indexOf("kids-")===0){pool="kids";rest=rest.substring(5);}'
        'else return null;var hour=0;'
        'if(rest.indexOf("9-")===0){hour=9;rest=rest.substring(2);}'
        'else if(rest.indexOf("11-")===0){hour=11;rest=rest.substring(3);}'
        'if(rest!=="week"&&rest!=="month"&&rest!=="last")return null;'
        'return {pool:pool,hour:hour,window:rest};}'
        'function markCard(key){if(!root)return;'
        'var cards=root.querySelectorAll("a.stat-card");var i;'
        'for(i=0;i<cards.length;i++){'
        'var on=String(cards[i].getAttribute("href")||"").indexOf("drill="+key)>=0;'
        'var cls=cards[i].className.replace(" is-on","");'
        'cards[i].className=on?cls+" is-on":cls;}}'
        'function openDrill(key){pending=key||"";'
        'var spec=parseDrill(pending);'
        'if(spec&&spec.pool==="littles")show("littles");'
        'if(spec&&spec.pool==="kids")show("kids");'
        'var box=document.getElementById("drill-list");if(!box)return;'
        'box.style.display="block";'
        'if(!cache){while(box.firstChild)box.removeChild(box.firstChild);'
        'var wait=document.createElement("h3");wait.textContent="Loading...";box.appendChild(wait);'
        'box.scrollIntoView(true);return;}'
        'var title=(cache.titles&&cache.titles[pending])||"Meetings";'
        'var all=cache.meetings||[];var rows=[];var i,w,row,wins,hit;'
        'if(spec){for(i=0;i<all.length;i++){row=all[i];'
        'if(row.pool!==spec.pool)continue;'
        'if(spec.hour&&row.hour!==spec.hour)continue;'
        'wins=row.windows||[];hit=false;'
        'for(w=0;w<wins.length;w++)if(wins[w]===spec.window)hit=true;'
        'if(hit)rows.push(row);}}'
        'renderDrill({title:title,rows:rows,warn:cache.warn||""});markCard(pending);}'
        'document.addEventListener("click",function(e){'
        'var th=closest(e.target,"col-sort");'
        'if(th){e.preventDefault();sortTable(th);return;}'
        'var card=closest(e.target,"stat-card");'
        'if(!card||!card.getAttribute("href"))return;'
        'if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.which===2)return;'
        'e.preventDefault();'
        'var href=card.getAttribute("href");'
        'var m=String(href).match(/drill=([^&#]+)/);'
        'var key=m?decodeURIComponent(m[1]):"";'
        'if(window.history&&history.pushState)history.pushState(null,"",href);'
        'openDrill(key);});'
        'function cell(tr, value, num){var td=document.createElement("td");'
        'if(num)td.className="num";td.textContent=value;tr.appendChild(td);}'
        'function linkCell(tr, href, value){var td=document.createElement("td");'
        'var a=document.createElement("a");a.href=href;a.target="_blank";a.rel="noopener";'
        'a.textContent=value;td.appendChild(a);tr.appendChild(td);}'
        'function renderDrill(r){var box=document.getElementById("drill-list");if(!box)return;'
        'box.style.display="block";while(box.firstChild)box.removeChild(box.firstChild);'
        'var h=document.createElement("h3");h.textContent=r.title||"Meetings";box.appendChild(h);'
        'if(r.warn){var ban=document.createElement("div");ban.className="info-banner";'
        'ban.textContent=r.warn;box.appendChild(ban);}'
        'var rows=r.rows||[];'
        'var actions=document.createElement("div");actions.className="list-actions";'
        'var count=document.createElement("p");'
        'count.appendChild(document.createElement("strong")).textContent=String(rows.length);'
        'count.appendChild(document.createTextNode(" meetings - click a header to sort"));'
        'actions.appendChild(count);box.appendChild(actions);'
        'if(!rows.length){var empty=document.createElement("p");empty.className="empty-state";'
        'empty.textContent="No meetings in this range.";box.appendChild(empty);'
        'box.scrollIntoView(true);return;}'
        'var wrap=document.createElement("div");wrap.className="table-scroll";'
        'var table=document.createElement("table");table.className="people-table";'
        'var thead=document.createElement("thead");var hr=document.createElement("tr");'
        'var headers=[["Meeting","text",0],["Involvement","text",0],["Head count","num",1],'
        '["Recorded attendance","num",1],["Used","num",1]];'
        'for(var c=0;c<headers.length;c++){var th=document.createElement("th");'
        'th.className="col-sort"+(headers[c][2]?" num":"");th.setAttribute("data-sort",headers[c][1]);'
        'th.textContent=headers[c][0];hr.appendChild(th);}'
        'thead.appendChild(hr);table.appendChild(thead);'
        'var tb=document.createElement("tbody");'
        'for(var n=0;n<rows.length;n++){var row=rows[n];var tr=document.createElement("tr");'
        'if(row.meeting_id>0)linkCell(tr,"/Meeting/"+row.meeting_id,row.when);else cell(tr,row.when,0);'
        'if(row.org_id>0)linkCell(tr,"/Org/"+row.org_id,row.org_name);else cell(tr,row.org_name,0);'
        'cell(tr,String(row.head),1);cell(tr,String(row.recorded),1);cell(tr,String(row.used),1);'
        'tb.appendChild(tr);}'
        'table.appendChild(tb);wrap.appendChild(table);box.appendChild(wrap);box.scrollIntoView(true);}'
        'function drillKey(){var m=(window.location.search||"").match(/[?&]drill=([^&#]+)/);'
        'if(!m)return "";try{return decodeURIComponent(m[1]);}catch(e){return m[1];}}'
        'var drill=drillKey();if(drill)openDrill(drill);'
        '});'
        '</script>'
    )


def _fy_range_label():
    today = _today()
    year = today.year if today.month >= 7 else today.year - 1
    start = datetime.date(year, 7, 1)
    end = datetime.date(year + 1, 6, 30)

    def _fmt_day(d):
        return _safe_text(d.strftime('%B')) + u' ' + _safe_text(d.day) + u', ' + _safe_text(d.year)

    return _fmt_day(start) + u' - ' + _fmt_day(end)


def _dead_tab(label, active):
    cls = 'dash-tab'
    if active:
        cls += ' active'
    return '<button type="button" class="' + cls + '">' + _html(label) + '</button>'


def _dead_nav(items, aria, section):
    cls = 'demo-subnav'
    if not section:
        cls = 'dash-nav-segment'
    parts = ['<div class="' + cls + '" aria-label="' + _html(aria) + '">']
    for label, active in items:
        parts.append(_dead_tab(label, active))
    parts.append('</div>')
    return ''.join(parts)


def _posted(name):
    """Form or query value. Data is untrusted and is never concatenated into SQL."""
    try:
        v = _s(getattr(Data, name))
    except:
        v = ''
    if v:
        return v
    return _form_val(name)


def _shell(view, body, msg, is_admin, cfg):
    path = _script_path()
    logo = _logo_url(cfg)
    role = 'Admin' if is_admin else 'Access'
    refresh = path if view != 'config' else path + '?view=config'
    drill_key = _posted('drill')
    if view != 'config' and _parse_drill(drill_key):
        refresh = path + '?view=home&drill=' + _html(drill_key)
    parts = [
        _brand_css(),
        '<style type="text/css">' + _css() + '</style>',
        '<div class="fcc fcc-dash sm-root">',
        '<div class="dashboard-header">',
    ]
    if logo:
        parts.append('<div class="sm-header-hero"><img src="' + _html(logo) + '" alt="" /></div>')
    parts.append('<h1>' + _html(APP_TITLE) + '</h1>')
    parts.append(
        '<div class="hdr-actions"><span class="role-pill">' + role + '</span>'
        '<a class="btn-refresh" href="' + refresh + '"><i class="fa fa-refresh" aria-hidden="true"></i> Refresh</a>'
        '</div></div>'
    )
    parts.append('<nav class="dash-nav" id="km-dash-nav" aria-label="' + _html(APP_TITLE) + '">')
    parts.append(
        '<button type="button" class="dash-nav-caret" id="km-nav-caret" aria-expanded="true" title="Collapse menu">'
        '<i class="fa fa-caret-up" aria-hidden="true"></i></button>'
    )
    parts.append('<div class="dash-nav-body"><div class="dash-nav-segment">')
    home_cls = 'dash-tab' + (' active' if view == 'home' else '')
    parts.append('<a class="' + home_cls + '" href="' + path + '">Home</a>')
    if is_admin:
        cfg_cls = 'dash-tab' + (' active' if view == 'config' else '')
        parts.append('<a class="' + cfg_cls + '" href="' + path + '?view=config">Config</a>')
    parts.append('</div>')
    parts.append(_dead_nav(
        (('Volunteers', False), ('Demographics', False), ('Ministry', False), ('Small Groups', False)),
        'More sections',
        False,
    ))
    parts.append('</div></nav>')
    if msg:
        parts.append('<div class="info-banner">' + _html(msg) + '</div>')
    parts.append(body)
    parts.append('</div>')
    try:
        model.Script = _page_script()
    except:
        pass
    return ''.join(parts)


def _json_error(msg):
    print json.dumps({'error': msg})


def tile_attendance():
    raw = _content_text(CONFIG_NAME)
    cfg = _parse_config(raw)
    if cfg is None:
        cfg = {}
    try:
        print json.dumps(_attendance_payload(cfg))
    except Exception, ex:
        if _posted('debug') == '1' and _is_admin():
            print json.dumps({'error': 'tile failed', 'detail': _s(_ex_msg(ex))})
        else:
            print '{"error": "tile failed"}'


def tile_drill():
    spec = _parse_drill(_posted('drill'))
    if not spec:
        _json_error('unknown drill')
        return
    raw = _content_text(CONFIG_NAME)
    cfg = _parse_config(raw)
    if cfg is None:
        cfg = {}
    pool, hour, window = spec
    try:
        print json.dumps(_drill_payload(cfg, pool, hour, window))
    except Exception, ex:
        if _posted('debug') == '1' and _is_admin():
            print json.dumps({'error': 'tile failed', 'detail': _s(_ex_msg(ex))})
        else:
            print '{"error": "tile failed"}'


TILES = {'attendance': tile_attendance, 'drill': tile_drill}


def main():
    model.Title = APP_TITLE
    model.Header = APP_TITLE
    model.Styles = ''
    is_post = model.HttpMethod == 'post'
    if not _can_access():
        if is_post:
            _json_error('not authorized')
        else:
            _show(_shell(
                'home',
                '<div class="info-banner danger">Not authorized.</div>',
                '', False, None,
            ))
        return
    if is_post and _posted('action') == 'save_config':
        if not _is_admin():
            _json_error('not authorized')
            return
        raw = _content_text(CONFIG_NAME)
        cfg = _parse_config(raw)
        if cfg is None and raw:
            _redirect('Config text could not be read, so it was not overwritten.', 'config')
            return
        if cfg is None:
            cfg = {}
        try:
            _save_owned(cfg)
        except Exception, ex:
            _redirect('Save failed: ' + _ex_msg(ex), 'config')
            return
        _redirect('Config saved.', 'config')
        return
    if is_post:
        fn = TILES.get(_posted('tile'))
        if not fn:
            _json_error('unknown tile')
            return
        fn()
        return
    raw = _content_text(CONFIG_NAME)
    cfg = _parse_config(raw)
    if cfg is None:
        cfg = {}
    is_admin = _is_admin()
    view = _posted('view').lower()
    if view != 'config' or not is_admin:
        view = 'home'
    msg = _posted('msg')
    if view == 'config':
        body = _config_form(cfg, raw)
    else:
        body = _home_shell(_posted('drill'))
    _show(_shell(view, body, msg, is_admin, cfg))


try:
    main()
except Exception, ex:
    try:
        msg = _safe_text(_ex_msg(ex))
        if _is_admin():
            import traceback
            msg = msg + u'\n' + _safe_text(traceback.format_exc())
        _show(
            u'<div style="padding:16px;color:#E52300"><strong>Kids Ministry Home failed.</strong><pre>'
            + _html(msg) + u'</pre></div>'
        )
    except:
        model.Form = (
            '<div style="padding:16px;color:#E52300">'
            '<strong>Kids Ministry Home failed.</strong></div>'
        )
