#Roles=Access
# Category: Metrics Dashboard
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: KidsMinistryHome.py
# Purpose: Faith Kids home page and Volunteers tab. Attendance for Faith
#   Littles and Faith Kids from Meetings: recorded attends, or head count
#   when that number is entered. This week, this month, last month, and
#   ministry-year unique attends, at 9:00 AM and 11:00 AM. Each number
#   opens the rows behind it. Volunteers lists the four leader subgroups.
#   Config edits the class Org#s, leader Org#s, and the header logo.
#   Volunteer Management lists current Members on each leaders involvement.
#   Staff with Next Gen, and Admin, can set Extra Value dates there.
# Author: Jake Pierson
# Date: 2026-12-17
#
# Perf: not measured on fcchudson yet. GET runs no SQL. The attendance
#   tile is one Meetings read from the start of last month through tomorrow.
#
# Install: Special Content -> Python Scripts.
#   Paste over KidsMinistryCentral so /PyScriptForm/KidsMinistryCentral
#   runs this file.
# Config: Special Content -> Text -> KidsMinistryCentralConfig
#   Saving updates class Org#s, leader Org#s, subgroup names, the
#   volunteer program, the onboarding link, week start, and the header
#   logo URL. Prospect counts use the leader Org#s. Other saved settings
#   stay.
# Brand: Special Content -> Text -> FccBrandStyle
#
# IronPython 2.7: print without parentheses; except Exception, ex
#   model.Form on GET. No f-strings. Attendance is a Meetings read.
#   Ministry-year unique is its own Attend count. The people list is a
#   separate request, and only after a number is opened.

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
VOLUNTEER_PROGRAM_ID = 1120
ONBOARDING_URL = '/PyScriptForm/VolunteerOnboardingDashboard'
# lookup.AttendType: Member=30. Members tab, not Prospect and not Leader.
ATTEND_TYPE_MEMBER = 30
MINOR_MAX_AGE = 17
BG_REPORT_PMM = 1
BG_REPORT_MS_TRAINING = 3
BG_STATUS_COMPLETE = 3
EV_APP_REVIEWED = 'KIDS MIN Volunteer Application Reviewed'
EV_HANDBOOK_LITTLES = 'Littles Handbook Signed'
EV_HANDBOOK_KIDS = 'Kids Handbook Signed'
EV_INPERSON_KIDS = 'Kids In Person Training'
EV_MINOR_SAFETY = 'Minor_Child_Protection_Training_Date'
# key, config field, default SubGroup name, card id
ROLE_SPECS = (
    ('greeters', 'greeters_group_name', 'Greeters', 'km-vol-greeters'),
    ('supervisors', 'supervisors_group_name', 'Supervisors', 'km-vol-supervisors'),
    ('teachers', 'teachers_group_name', 'Teachers', 'km-vol-teachers'),
    ('shepherds', 'shepherds_group_name', 'Shepherds', 'km-vol-shepherds'),
)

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


def _can_manage_volunteers():
    """Admin, or both Staff and Next Gen. Same gate as the Awana staff list."""
    if _is_admin():
        return True
    return _in_role('Staff') and _in_role('Next Gen')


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


def _safe_href(url):
    """http(s) address or a site path. Anything else is dropped."""
    url = _s(url)
    low = url.lower()
    if low.startswith('https://') or low.startswith('http://') or url.startswith('/'):
        return url
    return ''


def _onboarding_url(cfg):
    url = _safe_href((cfg or {}).get('onboarding_url'))
    if url:
        return url
    return ONBOARDING_URL


def _group_name(cfg, key, fallback):
    name = _s((cfg or {}).get(key))
    return name or fallback


def _id_list(raw):
    out = []
    for part in _s(raw).replace(';', ',').split(','):
        n = _i(part)
        if n > 0 and n not in out:
            out.append(n)
    return out


def _save_owned(existing):
    """Update the fields this form owns. Leave every other saved key in place."""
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
    cfg['littles_leaders_orgid'] = _i(_form_val('littles_leaders_orgid', '0'), 0)
    cfg['leaders_orgid'] = _i(_form_val('leaders_orgid', '0'), 0)
    for _key, cfg_key, fallback, _cid in ROLE_SPECS:
        cfg[cfg_key] = _s(_form_val(cfg_key)) or fallback
    prog = _i(_form_val('volunteer_program_id', '0'), 0)
    cfg['volunteer_program_id'] = prog if prog > 0 else VOLUNTEER_PROGRAM_ID
    cfg['onboarding_url'] = _safe_href(_form_val('onboarding_url')) or ONBOARDING_URL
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
    """A count or average is a link to the rows that make that number."""
    drill = el_id[3:] if el_id.startswith('km-') else el_id
    href = _script_path() + '?view=home&drill=' + drill + '#drill-list'
    note_html = ''
    if note:
        note_html = '<div class="stat-label km-note">' + _html(note) + '</div>'
    return (
        '<a class="stat-card" id="' + el_id + '" href="' + href + '">'
        '<div class="stat-value">...</div>'
        '<div class="stat-label">' + _html(label) + '</div>'
        + note_html + '</a>'
    )


def _month_col(el_id, head, note, label, card_note, head_id=''):
    title = '<h4 class="home-month-title"'
    if head_id:
        title += ' id="' + head_id + '"'
    title += '>' + _html(head) + '</h4>'
    note_html = ''
    if note:
        note_html = '<div class="home-month-note">' + _html(note) + '</div>'
    return (
        '<div class="home-month-col"><div class="home-month-head">'
        + title + note_html + '</div>'
        + _stat(el_id, label, card_note) + '</div>'
    )


def _pool_shell(pool_key, on):
    prefix = 'km-' + pool_key
    who = 'Faith Littles' if pool_key == 'littles' else 'Faith Kids'
    parts = []
    cls = 'km-pool'
    if on:
        cls += ' is-on'
    parts.append('<div class="' + cls + '" data-pool="' + pool_key + '">')
    parts.append('<div class="stats-grid home-row-att">')
    parts.append(_month_col(prefix + '-week', 'Present Week', '', 'Both services', ''))
    parts.append(_month_col(
        prefix + '-month', 'This month', 'This Month', 'Weekly avg', '',
        prefix + '-month-head',
    ))
    parts.append(_month_col(
        prefix + '-last', 'Last month', 'Last Month', 'Weekly avg', '',
        prefix + '-last-head',
    ))
    parts.append(_month_col(prefix + '-year', 'Ministry year', '', 'Unique attends', ''))
    parts.append('</div>')
    for hour, label in ((9, '9:00 AM'), (11, '11:00 AM')):
        hp = prefix + '-' + str(hour)
        parts.append('<h3 class="home-row-title">' + label + '</h3>')
        parts.append('<div class="stats-grid km-service-row">')
        parts.append(_stat(hp + '-week', 'This week', 'Attendance'))
        parts.append(_stat(hp + '-month', 'This month', 'Weekly avg'))
        parts.append(_stat(hp + '-last', 'Last month', 'Weekly avg'))
        parts.append('</div>')
    parts.append('<p class="meta-line">' + who + ' classes. Head count when it is entered, otherwise recorded attendance.</p>')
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
    if rest not in ('week', 'month', 'last', 'year'):
        return None
    return pool, hour, rest


def _home_shell(drill_key=''):
    spec = _parse_drill(drill_key)
    littles_on = bool(spec and spec[0] == 'littles')
    parts = [
        '<div class="cover-head cover-head-center"><h2>Metrics &amp; Performance</h2>',
        '<p class="meta-line">Ministry year ' + _html(_fy_range_label()) + '</p></div>',
        '<nav class="demo-subnav" aria-label="Home sections">',
        '<a class="dash-tab" href="#km-home-attendance">Attendance</a>',
        _dead_tab('Milestones', False),
        _dead_tab('Leadership', False),
        _dead_tab('Events', False),
        '</nav>',
        '<div class="home-band home-band-b" id="km-home-attendance">',
        '<div class="home-att-head">',
        '<h3 class="home-row-title home-row-title-artisan" id="km-wayfinder">',
        'Total Faith Littles Attendance' if littles_on else 'Total Faith Kids Attendance',
        '</h3>',
        '<div class="home-att-toggles">',
        '<button type="button" class="btn-col-toggle' + (' is-on' if littles_on else '') + '" data-pool="littles">Faith Littles</button>',
        '<button type="button" class="btn-col-toggle' + ('' if littles_on else ' is-on') + '" data-pool="kids">Faith Kids</button>',
        '</div></div>',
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
    show = {}
    for k in cfg or {}:
        show[k] = cfg[k]
    if not _s(show.get('onboarding_url')):
        show['onboarding_url'] = ONBOARDING_URL
    if _cfg_i(show, 'volunteer_program_id') <= 0:
        show['volunteer_program_id'] = str(VOLUNTEER_PROGRAM_ID)
    parts.append('<h3>Volunteers</h3>')
    parts.append(
        '<p class="meta-line">Faith Littles volunteers go on their own leaders involvement. '
        'Everyone else goes on the Faith Kids leaders involvement. Create the four subgroups on each.</p>'
    )
    parts.append(_cfg_field(
        show, 'littles_leaders_orgid', 'Faith Littles leaders Org#',
        'Greeters, Supervisors, Teachers, and Shepherds for Faith Littles. Prospects are counted on this involvement.',
    ))
    parts.append(_cfg_field(
        show, 'leaders_orgid', 'Faith Kids leaders Org#',
        'The same four subgroups for Kindergarten through Refuge 6. Prospects are counted on this involvement.',
    ))
    for _key, cfg_key, fallback, _cid in ROLE_SPECS:
        if not _s(show.get(cfg_key)):
            show[cfg_key] = fallback
        parts.append(_cfg_field(show, cfg_key, fallback + ' subgroup', 'Default: ' + fallback))
    parts.append(_cfg_field(
        show, 'volunteer_program_id', 'Volunteer program id',
        'Kids enrolled in a class who also serve in this program. Default 1120.',
    ))
    parts.append(_cfg_field(
        show, 'onboarding_url', 'Onboarding page',
        'A path that starts with / or an http(s) address.',
        True,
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
        html += ' - ' + str(len(raw)) + ' characters. The file as stored. Edit with the form above.</p>'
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
        '.cover-head h2{margin:0 0 4px;color:#14283C;font-weight:400;font-size:1.5em}'
        '.meta-line{color:#14283C;opacity:.7;font-size:13px;margin:4px 0 10px}'
        '.demo-subnav{text-align:center;position:sticky;top:0;z-index:6;background:#FFFFFF;'
        'padding:8px 10px 10px;margin:0 0 14px;border:1px solid #DD5B58;border-radius:10px}'
        '.sm-root .demo-subnav .dash-tab,.sm-root .demo-subnav .dash-tab.active{'
        'margin:3px;border-color:#DD5B58;background:#FFFFFF;color:#14283C!important}'
        '.home-band{padding:16px 16px 10px;border-radius:12px;margin:0 0 14px}'
        '.home-band-b{background:#EEF0F2}'
        '.home-row-title{margin:0 0 8px;color:#14283C;font-size:16px}'
        '.sm-root h3.home-row-title-artisan{color:#DD5B58;font-weight:700}'
        '.home-att-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin:0 0 8px}'
        '.home-att-head .home-row-title{margin:0}'
        '.home-att-toggles{display:flex;align-items:center;gap:8px;flex-wrap:wrap}'
        '.home-att-toggles .btn-col-toggle{border-color:#DD5B58;border-radius:6px;font-weight:600}'
        '.stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:0 0 16px}'
        '.stats-grid>:only-child{max-width:50%}'
        '.home-row-att{grid-template-columns:1fr 1fr 1fr 1fr;align-items:stretch}'
        '.home-row-att>:only-child,.km-service-row>:only-child{max-width:none}'
        '.km-service-row{grid-template-columns:1fr 1fr 1fr;align-items:stretch}'
        '.home-month-col{display:flex;flex-direction:column;min-width:0;height:100%}'
        '.home-month-head{margin:0 0 6px;min-height:3.4em}'
        '.home-month-title{margin:0;color:#565E66;font-size:18px;font-weight:700}'
        '.home-month-note{display:block;margin-top:2px;font-size:11px;font-weight:400;font-style:italic;color:#565E66;opacity:.65}'
        '.sm-root .stat-card,.sm-root a.stat-card{background:#FFFFFF;border:1px solid #E2E5E8;border-radius:10px;'
        'padding:12px 14px;box-shadow:0 1px 4px rgba(20,40,60,.04);display:flex;flex-direction:column;'
        'justify-content:center;box-sizing:border-box;height:100%;min-width:0;'
        'color:inherit!important;text-decoration:none!important}'
        '.sm-root .home-row-att .stat-card{flex:1 1 auto;height:auto;min-height:144px}'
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
        '.sm-root .btn-primary,.sm-root a.btn-primary{border:none;border-radius:8px;padding:8px 14px;font-weight:700;'
        'cursor:pointer;font-size:13px;background:#14283C;color:#FFFFFF!important;text-decoration:none!important;'
        'display:inline-block}'
        '.km-field{display:block;margin:0 0 12px;min-width:0;font-size:13px;font-weight:700;color:#14283C}'
        '.km-field input,.km-field select{display:block;width:100%;max-width:220px;margin-top:4px;padding:8px 10px;'
        'font:inherit;font-weight:400;font-size:13px;color:#14283C;background:#FFFFFF;'
        'border:1px solid #E2E5E8;border-radius:8px}'
        '.km-vol-pool{display:none}'
        '.km-vol-pool.is-on{display:block}'
        '.km-vol-nav{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 16px;padding:6px;'
        'background:#EEF0F2;border-radius:12px}'
        '.km-vol-nav-btn{border:none;background:transparent;color:#14283C;padding:8px 12px;border-radius:8px;'
        'font-weight:600;cursor:pointer;font-size:13px;font-family:inherit}'
        '.km-vol-nav-btn.is-on{background:#FFFFFF;color:#14283C;box-shadow:0 1px 3px rgba(20,40,60,.12)}'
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
        '.cover-cta{margin:0 0 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}'
        '.vol-prospect-tile{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;'
        'min-width:72px;padding:6px 12px;background:#FFFFFF;color:#14283C!important;'
        'border:2px solid #019CFF;border-radius:8px;text-decoration:none!important;line-height:1.1}'
        '.vol-prospect-n{font-size:22px;font-weight:700;color:#14283C}'
        '.vol-prospect-l{font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;'
        'color:#14283C;margin-top:2px}'
        '.vol-prospect-tile:hover{background:#EEF0F2}'
        '.sm-root .btn-tag-add{border:none;border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;'
        'font-size:13px;background:#EEF0F2;color:#14283C}'
        '.tag-modal-overlay{display:none;position:fixed;left:0;top:0;right:0;bottom:0;'
        'background:rgba(20,40,60,.45);z-index:50;align-items:center;justify-content:center}'
        '.tag-modal-overlay.visible{display:flex}'
        '.tag-modal{background:#FFFFFF;border-radius:12px;max-width:420px;width:calc(100% - 32px);overflow:hidden}'
        '.tag-modal-header{background:#14283C;color:#FFFFFF;padding:14px 16px;font-weight:700}'
        '.tag-modal-body{padding:16px;color:#14283C}'
        '.tag-modal-body input[type=text]{width:100%;box-sizing:border-box;margin-top:8px;padding:8px;'
        'border:1px solid #E2E5E8;border-radius:8px}'
        '.tag-modal-footer{display:flex;justify-content:flex-end;gap:8px;padding:0 16px 16px}'
        '.option-row{display:flex;gap:8px;align-items:flex-start;font-size:13px;margin:8px 0}'
        '.km-manage-filter{display:block;margin:0 0 12px;font-size:13px;font-weight:700;color:#14283C}'
        '.km-manage-filter select{display:block;margin-top:4px;padding:8px 10px;font:inherit;font-weight:400;'
        'font-size:13px;color:#14283C;background:#FFFFFF;border:1px solid #E2E5E8;border-radius:8px}'
        '.km-date-input{padding:4px 6px;font:inherit;font-size:12px;color:#14283C;border:1px solid #E2E5E8;'
        'border-radius:6px;background:#FFFFFF}'
        '.km-date-done{font-weight:600}'
        '.km-date-update{margin-left:6px;border:1px solid #E2E5E8;border-radius:6px;padding:2px 8px;'
        'background:#EEF0F2;color:#14283C;font:inherit;font-size:12px;font-weight:600;cursor:pointer}'
        '.km-na{color:#565E66;font-style:italic}'
        '.km-minor{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:8px;font-size:11px;'
        'font-weight:700;background:#EEF0F2;color:#14283C}'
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
        '.stats-grid,.home-row-att,.km-service-row{grid-template-columns:1fr}'
        '.stats-grid>:only-child,.home-row-att>:only-child,.km-service-row>:only-child{max-width:none}'
        '.sm-root .home-row-att .stat-card{min-height:128px}'
        '.home-att-head,.cover-cta,.home-att-toggles{flex-direction:column;align-items:stretch}'
        '.stat-card.stat-hero{padding:20px 12px}'
        '.stat-card.stat-hero .stat-value{font-size:40px}'
        '.km-pool-tabs{flex-direction:column}'
        '.km-pool-tabs .btn-col-toggle{width:100%;box-sizing:border-box}'
        '.km-vol-nav-btn{width:100%;box-sizing:border-box;text-align:left}'
        '.list-actions{flex-direction:column;align-items:stretch}'
        '.people-table{font-size:12px}'
        '.table-scroll{-webkit-overflow-scrolling:touch}'
        '.km-grade-row{grid-template-columns:1fr}'
        '.km-grade-name{grid-column:auto;padding-top:0}'
        '.km-field input,.km-field select{max-width:none;width:100%;box-sizing:border-box;font-size:16px}'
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
        'var i,p,panels,on,title;'
        'for(i=0;i<tabs.length;i++){'
        'on=tabs[i].getAttribute("data-pool")===pool;'
        'tabs[i].className=on?"btn-col-toggle is-on":"btn-col-toggle";}'
        'panels=root?root.querySelectorAll(".km-pool"):[];'
        'for(p=0;p<panels.length;p++){'
        'panels[p].className=panels[p].getAttribute("data-pool")===pool?"km-pool is-on":"km-pool";}'
        'title=document.getElementById("km-wayfinder");'
        'if(title)title.textContent=pool==="littles"?"Total Faith Littles Attendance":"Total Faith Kids Attendance";'
        'panels=root?root.querySelectorAll(".km-vol-pool"):[];'
        'for(p=0;p<panels.length;p++){'
        'panels[p].className=panels[p].getAttribute("data-pool")===pool?"km-vol-pool is-on":"km-vol-pool";}'
        'title=document.getElementById("km-vol-wayfinder");'
        'if(title)title.textContent=pool==="littles"?"Faith Littles Volunteers":"Faith Kids Volunteers";'
        'if(typeof fillVol==="function")fillVol(pool);}'
        'for(i=0;i<tabs.length;i++){tabs[i].onclick=function(){show(this.getAttribute("data-pool"));};}'
        'var note=document.getElementById("km-att-note");'
        'function setText(el, sel, text){var n=el?el.querySelector(sel):null;if(n)n.textContent=text;}'
        'function setCard(id, value, label, sub){'
        'var el=document.getElementById(id);if(!el)return;'
        'setText(el,".stat-value",value);'
        'if(label)setText(el,".stat-label",label);'
        'if(sub)setText(el,".km-note",sub);}'
        'function setHead(id, text){var el=document.getElementById(id);if(el&&text)el.textContent=text;}'
        'function fill(prefix, block){'
        'if(!block)return;'
        'setCard(prefix+"-week",block.week,"Both services","");'
        'setHead(prefix+"-month-head",block.month_name);'
        'setCard(prefix+"-month",block.month,"Weekly avg",block.month_sub);'
        'setHead(prefix+"-last-head",block.last_name);'
        'setCard(prefix+"-last",block.last,"Weekly avg",block.last_sub);'
        'var hours=block.services||{};'
        'var list=["9","11"];'
        'for(var h=0;h<list.length;h++){'
        'var row=hours[list[h]];if(!row)continue;'
        'var hp=prefix+"-"+list[h];'
        'setCard(hp+"-week",row.week,"This week",row.week==="-"?"No meetings":"Attendance");'
        'setCard(hp+"-month",row.month,block.month_name,row.month_sub);'
        'setCard(hp+"-last",row.last,block.last_name,row.last_sub);}}'
        'function unavailable(){'
        'var vals=root?root.querySelectorAll(".km-pool .home-row-att .stat-value, .km-pool .km-service-row .stat-value"):[];'
        'if(!vals.length)vals=root?root.querySelectorAll(".km-pool .stat-value"):[];'
        'for(var i=0;i<vals.length;i++){if(vals[i].parentNode&&vals[i].parentNode.id&&vals[i].parentNode.id.indexOf("-year")>0)continue;vals[i].textContent="Unavailable";}}'
        'function yearFail(){setCard("km-littles-year","Unavailable","Unique attends","Ministry year");'
        'setCard("km-kids-year","Unavailable","Unique attends","Ministry year");}'
        'function attendanceFailed(){unavailable();'
        'cache={titles:{},meetings:[],warn:"Unavailable"};'
        'if(pending&&pending.indexOf("-year")<0)openDrill(pending);}'
        'var cache=null;var pending="";'
        'if(note){$.post(window.location.pathname,{tile:"attendance"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){return attendanceFailed();}'
        'if(!r||r.error)return attendanceFailed();'
        'cache=r;'
        'if(r.warn){note.style.display="block";note.textContent=r.warn;}'
        'if(!r.littles&&!r.kids){'
        'var blanks=root?root.querySelectorAll(".km-pool .stat-value"):[];'
        'for(var b=0;b<blanks.length;b++){if(blanks[b].parentNode&&blanks[b].parentNode.id&&blanks[b].parentNode.id.indexOf("-year")>0)continue;blanks[b].textContent="-";}}'
        'else{fill("km-littles",r.littles);fill("km-kids",r.kids);}'
        'if(pending&&pending.indexOf("-year")<0)openDrill(pending);})'
        '.fail(function(){attendanceFailed();});'
        '$.post(window.location.pathname,{tile:"year"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){return yearFail();}'
        'if(!r||r.error)return yearFail();'
        'setCard("km-littles-year",String(r.littles),"Unique attends","Ministry year");'
        'setCard("km-kids-year",String(r.kids),"Unique attends","Ministry year");})'
        '.fail(function(){yearFail();});}'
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
        'if(rest!=="week"&&rest!=="month"&&rest!=="last"&&rest!=="year")return null;'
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
        'if(spec&&spec.window==="year"){markCard(pending);'
        'while(box.firstChild)box.removeChild(box.firstChild);'
        'var waitY=document.createElement("h3");waitY.textContent="Loading...";box.appendChild(waitY);'
        'box.scrollIntoView(true);'
        '$.post(window.location.pathname,{tile:"fy-people",drill:pending})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'if(!r||r.error)r={title:"Unique attends",people:[],warn:"Unavailable"};'
        'renderPeople(box,r.title||"Unique attends",r.people||[],"Kids ministry year",r.warn||"");})'
        '.fail(function(){renderPeople(box,"Unique attends",[],"Kids ministry year","Unavailable");});'
        'return;}'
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
        'var tagBtn=null;'
        'function openTag(btn){tagBtn=btn;'
        'var ids=String(btn.getAttribute("data-people-ids")||"").split(",");'
        'var n=0,i;for(i=0;i<ids.length;i++)if(parseInt(ids[i],10)>0)n++;'
        'var c=document.getElementById("tag-modal-count");'
        'if(c)c.textContent=n+" people will be added.";'
        'var input=document.getElementById("tag-name-input");'
        'if(input)input.value=btn.getAttribute("data-tag-suggest")||"";'
        'var o=document.getElementById("tag-modal-overlay");'
        'if(o&&(" "+o.className+" ").indexOf(" visible ")<0)o.className+=" visible";}'
        'function closeTag(){var o=document.getElementById("tag-modal-overlay");if(!o)return;'
        'o.className=(" "+o.className+" ").replace(" visible "," ").replace(/^\\s+|\\s+$/g,"");}'
        'function confirmTag(){if(!tagBtn)return;'
        'var input=document.getElementById("tag-name-input");'
        'var clear=document.getElementById("tag-clear-first");'
        'var open=document.getElementById("tag-open-after");'
        '$.post(window.location.pathname,{action:"add_to_tag",'
        'people_ids:tagBtn.getAttribute("data-people-ids")||"",'
        'tag_name:input?input.value:"",'
        'clear_first:clear&&clear.checked?"1":"0"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'closeTag();'
        'if(!r||r.error){window.alert(r&&r.error?r.error:"Tag was not saved.");return;}'
        'if(open&&open.checked&&r.tag_url)window.open(r.tag_url,"_blank");})'
        '.fail(function(){window.alert("Tag was not saved.");});}'
        'function renderPeople(box, title, people, tagSuggest, warn){if(!box)return;'
        'box.style.display="block";while(box.firstChild)box.removeChild(box.firstChild);'
        'var h=document.createElement("h3");h.textContent=title||"People";box.appendChild(h);'
        'if(warn){var ban=document.createElement("div");ban.className="info-banner";ban.textContent=warn;box.appendChild(ban);}'
        'var actions=document.createElement("div");actions.className="list-actions";'
        'var count=document.createElement("p");'
        'count.appendChild(document.createElement("strong")).textContent=String(people.length);'
        'count.appendChild(document.createTextNode(" people - click a header to sort"));'
        'actions.appendChild(count);'
        'if(people.length){var btn=document.createElement("button");btn.type="button";btn.className="btn-tag-add";'
        'var ids=[],i;for(i=0;i<people.length;i++)if(people[i].id>0)ids.push(people[i].id);'
        'btn.setAttribute("data-people-ids",ids.join(","));'
        'btn.setAttribute("data-tag-suggest",tagSuggest||"Kids");'
        'btn.textContent="Add to Tag";actions.appendChild(btn);}'
        'box.appendChild(actions);'
        'if(!people.length){var empty=document.createElement("p");empty.className="empty-state";'
        'empty.textContent="No people in this list.";box.appendChild(empty);return;}'
        'var wrap=document.createElement("div");wrap.className="table-scroll";'
        'var table=document.createElement("table");table.className="people-table";'
        'var thead=document.createElement("thead");var hr=document.createElement("tr");'
        'var headers=[["Name","text",0],["Serves","text",0],["Groups","text",0]];'
        'var mode="roles";'
        'if(people[0]&&people[0].extra!==undefined){mode="extra";'
        'headers=[["Name","text",0],["Grade","text",0],["Involvements","text",0]];}'
        'else if(people[0]&&people[0].grade!==undefined){mode="grade";headers=[["Name","text",0],["Grade","text",0]];}'
        'else if(people[0]&&people[0].roster){mode="roster";headers=[["Name","text",0],["Subgroups","text",0]];}'
        'for(var c=0;c<headers.length;c++){var th=document.createElement("th");'
        'th.className="col-sort";th.setAttribute("data-sort",headers[c][1]);'
        'th.textContent=headers[c][0];hr.appendChild(th);}'
        'thead.appendChild(hr);table.appendChild(thead);'
        'var tb=document.createElement("tbody");'
        'for(var n=0;n<people.length;n++){var row=people[n];var tr=document.createElement("tr");'
        'if(row.id>0)linkCell(tr,"/Person2/"+row.id,row.name||"");else cell(tr,row.name||"",0);'
        'if(mode==="grade")cell(tr,row.grade||"",0);'
        'else if(mode==="extra"){cell(tr,row.grade||"",0);cell(tr,row.extra||"",0);}'
        'else if(mode==="roster")cell(tr,row.groups||"",0);'
        'else{cell(tr,row.serves||"",0);cell(tr,row.groups||"",0);}'
        'tb.appendChild(tr);}'
        'table.appendChild(tb);wrap.appendChild(table);box.appendChild(wrap);}'
        'var volCache=null;var manageCache=null;var manageFilter={littles:"all",kids:"all"};'
        'function volCount(block, key, pool){'
        'if(key==="manage"){var mb=manageCache&&manageCache[pool]?manageCache[pool]:null;return mb?(mb.people||[]).length:0;}'
        'if(key==="roster")return (block.roster||[]).length;'
        'if(key==="untagged")return (block.untagged||[]).length;'
        'var roles=block.roles||[],i;'
        'for(i=0;i<roles.length;i++)if(roles[i].key===key)return (roles[i].people||[]).length;'
        'return 0;}'
        'function manageMissing(p, filter){'
        'if(filter==="app")return !p.app_date;'
        'if(filter==="bg")return !p.is_minor&&!p.bg_date;'
        'if(filter==="video")return !p.video_date;'
        'if(filter==="inperson")return !!p.inperson_edit&&!p.inperson_date;'
        'if(filter==="handbook")return !p.is_minor&&!p.handbook_date;'
        'return true;}'
        'function escHtml(s){return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}'
        'function manageDateCell(p, field, iso, shown, editable){'
        'if(!editable)return escHtml(shown||"");'
        'var input="<input type=\\"date\\" class=\\"km-date-input\\" data-pid=\\""+String(p.id)+"\\" data-field=\\""+escHtml(field)+"\\" data-pool=\\""+escHtml(p.pool||"")+"\\" value=\\""+escHtml(iso||"")+"\\">";'
        'if(!shown)return input;'
        'return "<span class=\\"km-date-done\\">"+escHtml(shown)+"</span> <button type=\\"button\\" class=\\"km-date-update\\">Update date</button> <span class=\\"km-date-panel\\" style=\\"display:none\\">"+input+"</span>";}'
        'function renderManage(pool){'
        'var box=document.getElementById("km-vol-list-"+pool);if(!box)return;'
        'var who=pool==="littles"?"Faith Littles":"Faith Kids";'
        'var block=(manageCache&&manageCache[pool])||{people:[],warn:""};'
        'var people=block.people||[];var filter=manageFilter[pool]||"all";'
        'var shown=[],i;for(i=0;i<people.length;i++)if(manageMissing(people[i],filter))shown.push(people[i]);'
        'while(box.firstChild)box.removeChild(box.firstChild);'
        'var h=document.createElement("h3");h.textContent=who+" volunteer management";box.appendChild(h);'
        'if(block.warn){var ban=document.createElement("div");ban.className="info-banner";ban.textContent=block.warn;box.appendChild(ban);}'
        'var note=document.createElement("p");note.className="meta-line";'
        'note.textContent="Current Members on this leaders involvement. Background Check and adult Video Training come from the background-check record and stay read-only. Faith Littles In-Person Training has no Extra Value yet.";'
        'box.appendChild(note);'
        'var lab=document.createElement("label");lab.className="km-manage-filter";lab.appendChild(document.createTextNode("Show"));'
        'var sel=document.createElement("select");sel.setAttribute("data-pool",pool);'
        'var opts=[["all","Everyone"],["app","Missing Application Reviewed"],["bg","Missing Background Check"],["video","Missing Video / Safety Training"],["inperson","Missing In-Person Training"],["handbook","Missing Handbook"]];'
        'for(i=0;i<opts.length;i++){var op=document.createElement("option");op.value=opts[i][0];op.textContent=opts[i][1];if(opts[i][0]===filter)op.selected=true;sel.appendChild(op);}'
        'sel.onchange=function(){manageFilter[this.getAttribute("data-pool")] = this.value;renderManage(this.getAttribute("data-pool"));};'
        'lab.appendChild(sel);box.appendChild(lab);'
        'var count=document.createElement("p");count.appendChild(document.createElement("strong")).textContent=String(shown.length);'
        'count.appendChild(document.createTextNode(" people"));box.appendChild(count);'
        'if(!shown.length){var empty=document.createElement("p");empty.className="empty-state";empty.textContent="No people in this list.";box.appendChild(empty);return;}'
        'var wrap=document.createElement("div");wrap.className="table-scroll";'
        'var table=document.createElement("table");table.className="people-table";'
        'var thead=document.createElement("thead");var hr=document.createElement("tr");'
        'var headers=["Name","Age","Application Reviewed","Background Check Approved","Video / Safety Training","In-Person Training","Handbook Signed"];'
        'for(i=0;i<headers.length;i++){var th=document.createElement("th");th.textContent=headers[i];hr.appendChild(th);} '
        'thead.appendChild(hr);table.appendChild(thead);'
        'var tb=document.createElement("tbody");'
        'for(i=0;i<shown.length;i++){var p=shown[i];p.pool=pool;var tr=document.createElement("tr");'
        'var td=document.createElement("td");'
        'if(p.id>0){var a=document.createElement("a");a.href="/Person2/"+p.id;a.target="_blank";a.rel="noopener";a.textContent=p.name||"";td.appendChild(a);}'
        'else td.textContent=p.name||"";'
        'if(p.is_minor){var pill=document.createElement("span");pill.className="km-minor";pill.textContent="Minor";td.appendChild(pill);}'
        'tr.appendChild(td);'
        'cell(tr,p.age===""||p.age===null||p.age===undefined?"":String(p.age),0);'
        'var appTd=document.createElement("td");appTd.innerHTML=manageDateCell(p,"app",p.app_iso,p.app_date,true);tr.appendChild(appTd);'
        'var bgTd=document.createElement("td");'
        'if(p.is_minor){bgTd.className="km-na";bgTd.textContent="not applicable";}else bgTd.textContent=p.bg_date||"";'
        'tr.appendChild(bgTd);'
        'var vidTd=document.createElement("td");'
        'if(p.is_minor)vidTd.innerHTML=manageDateCell(p,"video",p.video_iso,p.video_date,true);else vidTd.textContent=p.video_date||"";'
        'tr.appendChild(vidTd);'
        'var ipTd=document.createElement("td");'
        'if(p.inperson_edit)ipTd.innerHTML=manageDateCell(p,"inperson",p.inperson_iso,p.inperson_date,true);'
        'tr.appendChild(ipTd);'
        'var hbTd=document.createElement("td");'
        'if(p.is_minor){hbTd.className="km-na";hbTd.textContent="not applicable";}'
        'else hbTd.innerHTML=manageDateCell(p,"handbook",p.handbook_iso,p.handbook_date,true);'
        'tr.appendChild(hbTd);tb.appendChild(tr);}'
        'table.appendChild(tb);wrap.appendChild(table);box.appendChild(wrap);}'
        'function fillVol(pool){'
        'if(!document.getElementById("km-vol-list-"+pool))return;'
        'var block=(volCache&&volCache[pool])||{};'
        'var who=pool==="littles"?"Faith Littles":"Faith Kids";'
        'var nav=document.getElementById("km-vol-nav-"+pool);'
        'var btns=nav?nav.querySelectorAll(".km-vol-nav-btn"):[];'
        'var key="roster",i,label,listKey;'
        'for(i=0;i<btns.length;i++){'
        'listKey=btns[i].getAttribute("data-vol-list")||"roster";'
        'if((" "+btns[i].className+" ").indexOf(" is-on ")>=0)key=listKey;'
        'label=btns[i].getAttribute("data-vol-label")||"";'
        'btns[i].textContent=label+" ("+volCount(block, listKey, pool)+")";}'
        'if(key==="manage"){if(!manageCache){var wait=document.getElementById("km-vol-list-"+pool);if(wait){while(wait.firstChild)wait.removeChild(wait.firstChild);var wh=document.createElement("h3");wh.textContent="Loading...";wait.appendChild(wh);}return;}renderManage(pool);return;}'
        'if(!volCache)return;'
        'var people=block.roster||[],title=who+" master roster",note=block.warn||"";'
        'if(key==="untagged"){people=block.untagged||[];title=who+" - no role yet";note=block.untagged_note||block.warn||"";}'
        'else if(key!=="roster"){var roles=block.roles||[];'
        'for(i=0;i<roles.length;i++)if(roles[i].key===key){people=roles[i].people||[];title=who+" - "+roles[i].label;note=roles[i].note||block.warn||"";}}'
        'renderPeople(document.getElementById("km-vol-list-"+pool),title,people,title,note);}'
        'function saveManageDate(inp){'
        'var pid=parseInt(inp.getAttribute("data-pid"),10)||0;'
        'var field=inp.getAttribute("data-field")||"";'
        'var pool=inp.getAttribute("data-pool")||"";'
        'var dateVal=inp.value||"";'
        'var ask=dateVal?"Save this date?":"Clear this date?";'
        'if(!window.confirm(ask)){renderManage(pool);return;}'
        'inp.disabled=true;'
        '$.post(window.location.pathname,{action:"set_volunteer_date",people_id:String(pid),pool:pool,field:field,ev_date:dateVal})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'if(!r||r.error){window.alert(r&&r.error?r.error:"Date was not saved.");renderManage(pool);return;}'
        'var block=manageCache&&manageCache[pool]?manageCache[pool]:null;var people=block?block.people||[]:[];var i;'
        'for(i=0;i<people.length;i++){if(people[i].id!==pid)continue;'
        'if(field==="app"){people[i].app_date=r.date||"";people[i].app_iso=r.iso||"";}'
        'else if(field==="video"){people[i].video_date=r.date||"";people[i].video_iso=r.iso||"";}'
        'else if(field==="inperson"){people[i].inperson_date=r.date||"";people[i].inperson_iso=r.iso||"";}'
        'else if(field==="handbook"){people[i].handbook_date=r.date||"";people[i].handbook_iso=r.iso||"";}'
        'break;}'
        'renderManage(pool);})'
        '.fail(function(){window.alert("Date was not saved.");renderManage(pool);});}'
        'function loadVolunteers(){'
        'var box=document.getElementById("km-vol-lists");if(!box)return;'
        'var navBtns=box.querySelectorAll(".km-vol-nav-btn");var s;'
        'for(s=0;s<navBtns.length;s++){navBtns[s].onclick=function(){'
        'var nav=this.parentNode;var all=nav.querySelectorAll(".km-vol-nav-btn"),j;'
        'for(j=0;j<all.length;j++)all[j].className=all[j]===this?"km-vol-nav-btn is-on":"km-vol-nav-btn";'
        'fillVol(nav.id.indexOf("littles")>=0?"littles":"kids");};}'
        'box.addEventListener("click",function(e){'
        'var t=e.target;if(!t||!t.className||(" "+t.className+" ").indexOf(" km-date-update ")<0)return;'
        'var panel=t.nextSibling;while(panel&&panel.nodeType!==1)panel=panel.nextSibling;'
        'if(panel){panel.style.display="inline";t.style.display="none";var inp=panel.querySelector("input");if(inp)inp.focus();}});'
        'box.addEventListener("change",function(e){'
        'var t=e.target;if(!t||!t.className||(" "+t.className+" ").indexOf(" km-date-input ")<0)return;'
        'saveManageDate(t);});'
        'if(box.querySelector("[data-vol-list=manage]")){'
        '$.post(window.location.pathname,{tile:"vol_management"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'if(!r||r.error)manageCache={littles:{people:[],warn:"Unavailable"},kids:{people:[],warn:"Unavailable"}};'
        'else manageCache=r;'
        'var on=box.querySelector(".btn-col-toggle.is-on");'
        'fillVol(on&&on.getAttribute("data-pool")?on.getAttribute("data-pool"):"kids");})'
        '.fail(function(){manageCache={littles:{people:[],warn:"Unavailable"},kids:{people:[],warn:"Unavailable"}};'
        'var on=box.querySelector(".btn-col-toggle.is-on");'
        'fillVol(on&&on.getAttribute("data-pool")?on.getAttribute("data-pool"):"kids");});}'
        '$.post(window.location.pathname,{tile:"volunteers"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'if(!r||r.error){var volWarn=(r&&r.detail)?r.detail:"Unavailable";'
        'volCache={littles:{roster:[],roles:[],untagged:[],warn:volWarn},kids:{roster:[],roles:[],untagged:[],warn:volWarn}};}'
        'else volCache=r;'
        'var on=box.querySelector(".btn-col-toggle.is-on");'
        'show(on&&on.getAttribute("data-pool")?on.getAttribute("data-pool"):"kids");})'
        '.fail(function(xhr){var volWarn="Unavailable";'
        'try{var failBody=JSON.parse(xhr&&xhr.responseText?xhr.responseText:"");if(failBody&&failBody.detail)volWarn=failBody.detail;}catch(e){}'
        'volCache={littles:{roster:[],roles:[],untagged:[],warn:volWarn},kids:{roster:[],roles:[],untagged:[],warn:volWarn}};'
        'show("kids");});'
        'function setProspect(id, count, orgId){var el=document.getElementById(id);if(!el)return;'
        'var n=el.querySelector(".vol-prospect-n");'
        'if(n)n.textContent=orgId?String(count):"-";'
        'if(el.tagName==="A"&&orgId)el.href="/Org/"+orgId;}'
        'function prospectFail(){var ids=["km-prospect-littles","km-prospect-kids"],i,n;'
        'for(i=0;i<ids.length;i++){n=document.querySelector("#"+ids[i]+" .vol-prospect-n");'
        'if(n)n.textContent="Unavailable";}}'
        '$.post(window.location.pathname,{tile:"prospects"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){return prospectFail();}'
        'if(!r||r.error)return prospectFail();'
        'setProspect("km-prospect-littles", r.littles, r.littles_org_id);'
        'setProspect("km-prospect-kids", r.kids, r.kids_org_id);})'
        '.fail(function(){prospectFail();});'
        '$.post(window.location.pathname,{tile:"serving"})'
        '.done(function(d){var r;try{r=JSON.parse(d);}catch(e){r=null;}'
        'var host=document.getElementById("km-vol-serving");'
        'if(!r||r.error)r={title:"Kids serving beyond Kids Ministry",people:[],warn:"Unavailable"};'
        'renderPeople(host,r.title||"Kids serving beyond Kids Ministry",r.people||[],"Kids serving",r.warn||"");})'
        '.fail(function(){renderPeople(document.getElementById("km-vol-serving"),"Kids serving beyond Kids Ministry",[],"Kids serving","Unavailable");});}'
        'document.addEventListener("click",function(e){'
        'var t=e.target;'
        'var th=closest(t,"col-sort");'
        'if(th){e.preventDefault();sortTable(th);return;}'
        'if(t&&t.id==="btn-tag-cancel"){e.preventDefault();closeTag();return;}'
        'if(t&&t.id==="btn-tag-confirm"){e.preventDefault();confirmTag();return;}'
        'if(t&&t.id==="tag-modal-overlay"){closeTag();return;}'
        'var tag=closest(e.target,"btn-tag-add");'
        'if(tag){e.preventDefault();openTag(tag);return;}'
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
        'if(note){var drill=drillKey();if(drill)openDrill(drill);}'
        'if(document.getElementById("km-vol-lists"))loadVolunteers();'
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
    if view == 'config':
        refresh = path + '?view=config'
    elif view == 'volunteers':
        refresh = path + '?view=volunteers'
    else:
        refresh = path
        drill_key = _posted('drill')
        if _parse_drill(drill_key):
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
    parts.append('<div class="dash-nav-segment">')
    vol_cls = 'dash-tab' + (' active' if view == 'volunteers' else '')
    parts.append('<a class="' + vol_cls + '" href="' + path + '?view=volunteers">Volunteers</a>')
    parts.append(_dead_tab('Demographics', False))
    parts.append(_dead_tab('Ministry', False))
    parts.append(_dead_tab('Small Groups', False))
    parts.append('</div>')
    parts.append('</div></nav>')
    if msg:
        parts.append('<div class="info-banner">' + _html(msg) + '</div>')
    parts.append(body)
    parts.append(_tag_modal())
    parts.append('</div>')
    try:
        model.Script = _page_script()
    except:
        pass
    return ''.join(parts)


def _tag_modal():
    return (
        '<div class="tag-modal-overlay" id="tag-modal-overlay">'
        '<div class="tag-modal" role="dialog" aria-labelledby="tag-modal-title">'
        '<div class="tag-modal-header" id="tag-modal-title">Add to Tag</div>'
        '<div class="tag-modal-body">'
        '<p id="tag-modal-count"></p>'
        '<label>Tag name<input type="text" id="tag-name-input" maxlength="50" /></label>'
        '<label class="option-row"><input type="checkbox" id="tag-clear-first" /> '
        'Clear the tag first, then add these people</label>'
        '<label class="option-row"><input type="checkbox" id="tag-open-after" /> '
        'Open the tag when finished</label>'
        '</div>'
        '<div class="tag-modal-footer">'
        '<button type="button" class="btn-tag-add" id="btn-tag-cancel">Cancel</button>'
        '<button type="button" class="btn-primary" id="btn-tag-confirm">Add</button>'
        '</div></div></div>'
    )


def _prospect_tile(el_id, oid, label):
    inner = (
        '<span class="vol-prospect-n">' + ('...' if oid > 0 else '-') + '</span>'
        '<span class="vol-prospect-l">' + _html(label) + '</span>'
    )
    if oid > 0:
        return (
            '<a class="vol-prospect-tile" id="' + el_id + '" href="/Org/' + str(oid)
            + '" target="_blank" rel="noopener">' + inner + '</a>'
        )
    return '<span class="vol-prospect-tile" id="' + el_id + '">' + inner + '</span>'


def _vol_nav_btn(key, label, on):
    cls = 'km-vol-nav-btn'
    if on:
        cls += ' is-on'
    return (
        '<button type="button" class="' + cls + '" data-vol-list="' + key
        + '" data-vol-label="' + _html(label) + '">' + _html(label) + '</button>'
    )


def _vol_pool_shell(pool, on, cfg):
    """One leaders involvement. The top row picks the master roster or one subgroup."""
    who = 'Faith Littles' if pool == 'littles' else 'Faith Kids'
    buttons = [_vol_nav_btn('roster', 'Master roster', True)]
    for key, cfg_key, fallback, _cid in ROLE_SPECS:
        buttons.append(_vol_nav_btn(key, _group_name(cfg, cfg_key, fallback), False))
    buttons.append(_vol_nav_btn('untagged', 'No role yet', False))
    if _can_manage_volunteers():
        buttons.append(_vol_nav_btn('manage', 'Volunteer Management', False))
    cls = 'km-vol-pool'
    if on:
        cls += ' is-on'
    return ''.join([
        '<div class="' + cls + '" data-pool="' + pool + '">',
        '<nav class="km-vol-nav" id="km-vol-nav-' + pool + '" aria-label="' + _html(who) + ' volunteer lists">',
        ''.join(buttons),
        '</nav>',
        '<div class="vbs-card" id="km-vol-list-' + pool + '"><h3>Master roster</h3>',
        '<p class="meta-line">Loading...</p></div>',
        '</div>',
    ])


def _volunteers_shell(cfg):
    """Volunteers page. Numbers and lists load after the shell, each on its own request."""
    littles_oid = _cfg_i(cfg, 'littles_leaders_orgid')
    kids_oid = _cfg_i(cfg, 'leaders_orgid')
    return ''.join([
        '<div class="cover-head cover-head-center"><h2>Volunteers</h2>',
        '<p class="meta-line">Greeters, Supervisors, Teachers, and Shepherds. '
        'A person can be in more than one. Faith Littles uses its own leaders involvement.</p></div>',
        '<div class="cover-cta">',
        _prospect_tile('km-prospect-littles', littles_oid, 'Faith Littles Prospects'),
        _prospect_tile('km-prospect-kids', kids_oid, 'Faith Kids Prospects'),
        '<a class="btn-primary" href="' + _html(_onboarding_url(cfg)) + '" target="_blank" rel="noopener">'
        'Open Volunteer Onboarding</a>',
        '</div>',
        '<div id="km-vol-lists">',
        '<div class="home-att-head">',
        '<h3 class="home-row-title home-row-title-artisan" id="km-vol-wayfinder">Faith Kids Volunteers</h3>',
        '<div class="home-att-toggles">',
        '<button type="button" class="btn-col-toggle" data-pool="littles">Faith Littles</button>',
        '<button type="button" class="btn-col-toggle is-on" data-pool="kids">Faith Kids</button>',
        '</div></div>',
        _vol_pool_shell('littles', False, cfg),
        _vol_pool_shell('kids', True, cfg),
        '</div>',
        '<div class="vbs-card" id="km-vol-serving"><h3>Kids serving beyond Kids Ministry</h3>'
        '<p class="meta-line">Loading...</p></div>',
    ])


def _cfg_now():
    cfg = _parse_config(_content_text(CONFIG_NAME))
    if cfg is None:
        return {}
    return cfg


def _json_error(msg):
    print json.dumps({'error': msg})


def _tile_fail(ex):
    if _is_admin():
        print json.dumps({'error': 'tile failed', 'detail': _s(_ex_msg(ex))})
    else:
        print '{"error": "tile failed"}'


def _json_ready(val):
    """Plain values only, so json.dumps cannot fail on a SQL row type."""
    if val is None or val is True or val is False:
        return val
    if isinstance(val, dict):
        out = {}
        for key in val:
            out[_s(key)] = _json_ready(val[key])
        return out
    if isinstance(val, (list, tuple)):
        out = []
        for item in val:
            out.append(_json_ready(item))
        return out
    if isinstance(val, (int, long, float)):
        return val
    return _s(val)


def _run(fn):
    try:
        print json.dumps(_json_ready(fn()))
    except Exception, ex:
        _tile_fail(ex)


def _bind_ids(p, names):
    for nm, val in names:
        p.AddValue(nm, val)


def _in_clause(ids, prefix):
    parts = []
    names = []
    seen = {}
    i = 0
    for n in ids or []:
        n = _i(n)
        if n <= 0 or n in seen:
            continue
        seen[n] = True
        nm = prefix + str(i)
        parts.append('@' + nm)
        names.append((nm, n))
        i += 1
    return parts, names


def _pool_orgs(cfg, include_prior=True):
    """Faith Littles is the fl roster. Every other grade is Faith Kids."""
    littles = []
    kids = []
    for key, org_key, prior_key, _label in GRADE_SPECS:
        bucket = littles if key == 'fl' else kids
        fields = (org_key, prior_key) if include_prior else (org_key,)
        for field in fields:
            n = _cfg_i(cfg, field)
            if n > 0 and n not in bucket:
                bucket.append(n)
    return littles, kids


def _class_orgs(cfg):
    littles, kids = _pool_orgs(cfg, False)
    out = []
    for n in littles + kids:
        if n not in out:
            out.append(n)
    return out


def _fy_bounds():
    today = _today()
    year = today.year if today.month >= 7 else today.year - 1
    return datetime.date(year, 7, 1), _add_days(today, 1)


def _year_payload(cfg):
    """One Attend count for both pools. 9:00 and 11:00 only, ministry year through tomorrow."""
    littles, kids = _pool_orgs(cfg, True)
    all_ids = []
    for n in littles + kids:
        if n not in all_ids:
            all_ids.append(n)
    if not all_ids:
        return {'littles': 0, 'kids': 0, 'warn': 'Set class Org#s on the Config tab.'}
    start, end = _fy_bounds()
    all_parts, all_names = _in_clause(all_ids, 'oid')
    lit_parts, lit_names = _in_clause(littles, 'lid')
    kid_parts, kid_names = _in_clause(kids, 'kid')
    lit_expr = 'NULL'
    kid_expr = 'NULL'
    if lit_parts:
        lit_expr = 'CASE WHEN a.OrganizationId IN (' + ','.join(lit_parts) + ') THEN a.PeopleId END'
    if kid_parts:
        kid_expr = 'CASE WHEN a.OrganizationId IN (' + ','.join(kid_parts) + ') THEN a.PeopleId END'
    sql = (
        'SELECT COUNT(DISTINCT ' + lit_expr + ') AS Littles, '
        'COUNT(DISTINCT ' + kid_expr + ') AS Kids '
        'FROM dbo.Attend a '
        'INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId '
        'WHERE a.OrganizationId IN (' + ','.join(all_parts) + ') '
        'AND a.AttendanceFlag = 1 '
        'AND a.MeetingDate >= @d1 AND a.MeetingDate < @d2 '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND DATEPART(hour, a.MeetingDate) IN (9, 11)'
    )
    p = _dd()
    _bind_ids(p, all_names + lit_names + kid_names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    rows = list(q.QuerySql(sql, p))
    littles_n = 0
    kids_n = 0
    if rows:
        littles_n = _i(rows[0].Littles)
        kids_n = _i(rows[0].Kids)
    return {'littles': littles_n, 'kids': kids_n, 'warn': ''}


def _fy_people_payload(cfg, pool):
    littles, kids = _pool_orgs(cfg, True)
    ids = littles if pool == 'littles' else kids
    title = 'Faith Littles unique attends' if pool == 'littles' else 'Faith Kids unique attends'
    if not ids:
        return {'title': title, 'people': [], 'warn': 'Set class Org#s on the Config tab.'}
    start, end = _fy_bounds()
    parts, names = _in_clause(ids, 'oid')
    sql = (
        'SELECT DISTINCT pe.PeopleId, '
        "ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName, "
        "ISNULL(gl.Description, '') AS GradeLabel "
        'FROM dbo.Attend a '
        'INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId '
        'LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id '
        'WHERE a.OrganizationId IN (' + ','.join(parts) + ') '
        'AND a.AttendanceFlag = 1 '
        'AND a.MeetingDate >= @d1 AND a.MeetingDate < @d2 '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND DATEPART(hour, a.MeetingDate) IN (9, 11) '
        'ORDER BY PersonName'
    )
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    rows = list(q.QuerySql(sql, p))
    people = []
    for r in rows:
        people.append({
            'id': _i(r.PeopleId),
            'name': _s(r.PersonName),
            'grade': _s(r.GradeLabel),
        })
    return {'title': title, 'people': people, 'warn': ''}


def _merge_groups(left, right):
    seen = {}
    out = []
    for src in (_s(left), _s(right)):
        for part in src.split(','):
            name = part.strip()
            key = name.lower()
            if name and key not in seen:
                seen[key] = True
                out.append(name)
    return ', '.join(out)


def _person_in_group(groups, name):
    blob = ',' + _s(groups).replace(', ', ',').lower() + ','
    return (',' + _s(name).lower() + ',') in blob


def _leader_rows(org_ids):
    parts, names = _in_clause(org_ids, 'oid')
    if not parts:
        return []
    sql = (
        'SELECT pe.PeopleId, '
        "ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName, "
        "ISNULL(pe.LastName, '') AS LastName, ISNULL(pe.FirstName, '') AS FirstName, "
        'om.OrganizationId, '
        "ISNULL(mt.Name, '') AS GroupNames "
        'FROM dbo.OrganizationMembers om '
        'INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId '
        'LEFT JOIN dbo.OrgMemMemTags omt ON omt.OrgId = om.OrganizationId AND omt.PeopleId = om.PeopleId '
        'LEFT JOIN dbo.MemberTags mt ON mt.Id = omt.MemberTagId AND mt.OrgId = omt.OrgId '
        'WHERE om.OrganizationId IN (' + ','.join(parts) + ') '
        'AND ISNULL(pe.IsDeceased, 0) = 0'
    )
    p = _dd()
    _bind_ids(p, names)
    return list(q.QuerySql(sql, p))


def _role_meta(cfg):
    roles_meta = []
    role_names = []
    for key, cfg_key, fallback, _cid in ROLE_SPECS:
        gname = _group_name(cfg, cfg_key, fallback)
        roles_meta.append((key, gname, fallback))
        role_names.append(gname)
    if len(role_names) > 1:
        listed = ', '.join(role_names[:-1]) + ', or ' + role_names[-1]
    else:
        listed = ', '.join(role_names)
    untagged_note = 'On this leaders involvement, and not in ' + listed + '.'
    return roles_meta, untagged_note


def _empty_pool(roles_meta, untagged_note, warn):
    roles = []
    for key, gname, fallback in roles_meta:
        roles.append({
            'key': key,
            'label': fallback,
            'note': 'Subgroup ' + gname + '. People in more than one subgroup appear in each list.',
            'people': [],
        })
    return {
        'roster': [],
        'roles': roles,
        'untagged': [],
        'untagged_note': untagged_note,
        'warn': warn,
    }


def _pool_roster(rows, org_id, roles_meta, untagged_note):
    """Everyone on one leaders involvement, plus each subgroup. Groups stay on that involvement."""
    if org_id <= 0:
        return _empty_pool(roles_meta, untagged_note, 'Set this leaders Org# on the Config tab.')
    by_pid = {}
    order = []
    for r in rows or []:
        if _i(r.OrganizationId) != org_id:
            continue
        pid = _i(r.PeopleId)
        if pid <= 0:
            continue
        if pid not in by_pid:
            by_pid[pid] = {
                'id': pid,
                'name': _s(r.PersonName),
                'last': _s(r.LastName),
                'first': _s(r.FirstName),
                'groups': '',
            }
            order.append(pid)
        by_pid[pid]['groups'] = _merge_groups(by_pid[pid]['groups'], _s(r.GroupNames))
    order.sort(key=lambda pid: (
        _s(by_pid[pid].get('last')).lower(),
        _s(by_pid[pid].get('first')).lower(),
        _s(by_pid[pid].get('name')).lower(),
    ))
    roster = []
    buckets = {}
    for key, _gname, _fallback in roles_meta:
        buckets[key] = []
    untagged = []
    for pid in order:
        rec = by_pid[pid]
        person = {
            'id': pid,
            'name': rec['name'],
            'groups': rec['groups'],
            'roster': True,
        }
        roster.append(person)
        matched = False
        for key, gname, _fallback in roles_meta:
            if _person_in_group(rec['groups'], gname):
                buckets[key].append(person)
                matched = True
        if not matched:
            untagged.append(person)
    roles = []
    for key, gname, fallback in roles_meta:
        roles.append({
            'key': key,
            'label': fallback,
            'note': 'Subgroup ' + gname + '. People in more than one subgroup appear in each list.',
            'people': buckets[key],
        })
    return {
        'roster': roster,
        'roles': roles,
        'untagged': untagged,
        'untagged_note': untagged_note,
        'warn': '',
    }


def _volunteers_payload(cfg):
    littles_oid = _cfg_i(cfg, 'littles_leaders_orgid')
    kids_oid = _cfg_i(cfg, 'leaders_orgid')
    roles_meta, untagged_note = _role_meta(cfg)
    org_ids = []
    if littles_oid > 0:
        org_ids.append(littles_oid)
    if kids_oid > 0 and kids_oid not in org_ids:
        org_ids.append(kids_oid)
    rows = _leader_rows(org_ids) if org_ids else []
    return {
        'littles': _pool_roster(rows, littles_oid, roles_meta, untagged_note),
        'kids': _pool_roster(rows, kids_oid, roles_meta, untagged_note),
    }


def _fmt_mdy(day):
    if not day:
        return ''
    return str(day.month) + '/' + str(day.day) + '/' + str(day.year)


def _fmt_iso_day(day):
    if not day:
        return ''
    return day.strftime('%Y-%m-%d')


def _parse_ev_day(date_val, str_val):
    """PeopleExtra date, or a date stored as text. None when the value is not a date."""
    if date_val is not None and not _is_null(date_val):
        day = _as_date(date_val)
        if day:
            return day
    raw = _s(str_val)
    if not raw:
        return None
    for fmt in ('%m/%d/%Y', '%Y-%m-%d', '%m/%d/%y'):
        try:
            return datetime.datetime.strptime(raw, fmt).date()
        except:
            pass
    return None


def _ev_pair(date_val, str_val):
    day = _parse_ev_day(date_val, str_val)
    if day:
        return _fmt_mdy(day), _fmt_iso_day(day)
    raw = _s(str_val)
    if raw:
        return raw, ''
    return '', ''


def _is_minor_age(age_val):
    if age_val is None or _is_null(age_val):
        return False, ''
    age = _i(age_val, -1)
    if age < 0:
        return False, ''
    return age <= MINOR_MAX_AGE, age


def _manage_org_ids(cfg):
    littles_oid = _cfg_i(cfg, 'littles_leaders_orgid')
    kids_oid = _cfg_i(cfg, 'leaders_orgid')
    org_ids = []
    if littles_oid > 0:
        org_ids.append(littles_oid)
    if kids_oid > 0 and kids_oid not in org_ids:
        org_ids.append(kids_oid)
    return littles_oid, kids_oid, org_ids


def _management_rows(org_ids):
    """Current Members on the leaders involvements, with compliance dates. One read."""
    parts, names = _in_clause(org_ids, 'oid')
    if not parts:
        return []
    sql = (
        'SELECT om.OrganizationId, pe.PeopleId, '
        "ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName, "
        "ISNULL(pe.LastName, '') AS LastName, ISNULL(pe.FirstName, '') AS FirstName, pe.Age, "
        'ev_app.DateValue AS AppDate, ev_app.StrValue AS AppStr, '
        'ev_hb_l.DateValue AS HbLittlesDate, ev_hb_l.StrValue AS HbLittlesStr, '
        'ev_hb_k.DateValue AS HbKidsDate, ev_hb_k.StrValue AS HbKidsStr, '
        'ev_tr.DateValue AS InPersonDate, ev_tr.StrValue AS InPersonStr, '
        'ev_min.DateValue AS MinorDate, ev_min.StrValue AS MinorStr, '
        'bg.BgDate, vid.VideoDate '
        'FROM dbo.OrganizationMembers om '
        'INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId '
        'INNER JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId '
        'LEFT JOIN dbo.PeopleExtra ev_app ON ev_app.PeopleId = pe.PeopleId AND ev_app.Field = @appField '
        'LEFT JOIN dbo.PeopleExtra ev_hb_l ON ev_hb_l.PeopleId = pe.PeopleId AND ev_hb_l.Field = @hbLittles '
        'LEFT JOIN dbo.PeopleExtra ev_hb_k ON ev_hb_k.PeopleId = pe.PeopleId AND ev_hb_k.Field = @hbKids '
        'LEFT JOIN dbo.PeopleExtra ev_tr ON ev_tr.PeopleId = pe.PeopleId AND ev_tr.Field = @inPersonField '
        'LEFT JOIN dbo.PeopleExtra ev_min ON ev_min.PeopleId = pe.PeopleId AND ev_min.Field = @minorField '
        'OUTER APPLY ('
        'SELECT TOP 1 COALESCE(b.Updated, b.Created) AS BgDate '
        'FROM dbo.BackgroundChecks b '
        'WHERE b.PeopleID = pe.PeopleId AND b.ReportTypeID = @pmmType '
        "AND LOWER(LTRIM(RTRIM(ISNULL(b.ApprovalStatus, '')))) = 'approved' "
        'ORDER BY COALESCE(b.Updated, b.Created) DESC, b.ID DESC'
        ') bg '
        'OUTER APPLY ('
        'SELECT TOP 1 COALESCE(b.Updated, b.Created) AS VideoDate '
        'FROM dbo.BackgroundChecks b '
        'WHERE b.PeopleID = pe.PeopleId AND b.ReportTypeID = @msType AND b.StatusID = @bgComplete '
        'ORDER BY COALESCE(b.Updated, b.Created) DESC, b.ID DESC'
        ') vid '
        'WHERE om.OrganizationId IN (' + ','.join(parts) + ') '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND ISNULL(mt.AttendanceTypeId, 0) <> 10 '
        "AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) <> 'PROSPECT' "
        "AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) NOT LIKE '%LEADER%' "
        'AND (ISNULL(mt.AttendanceTypeId, 0) = @memberAttend '
        "OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) LIKE '%MEMBER%')"
    )
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('appField', EV_APP_REVIEWED)
    p.AddValue('hbLittles', EV_HANDBOOK_LITTLES)
    p.AddValue('hbKids', EV_HANDBOOK_KIDS)
    p.AddValue('inPersonField', EV_INPERSON_KIDS)
    p.AddValue('minorField', EV_MINOR_SAFETY)
    p.AddValue('pmmType', BG_REPORT_PMM)
    p.AddValue('msType', BG_REPORT_MS_TRAINING)
    p.AddValue('bgComplete', BG_STATUS_COMPLETE)
    p.AddValue('memberAttend', ATTEND_TYPE_MEMBER)
    return list(q.QuerySql(sql, p))


def _manage_person(row, pool):
    is_minor, age = _is_minor_age(row.Age if hasattr(row, 'Age') else None)
    app_date, app_iso = _ev_pair(row.AppDate, row.AppStr)
    if pool == 'littles':
        hb_date, hb_iso = _ev_pair(row.HbLittlesDate, row.HbLittlesStr)
        in_date, in_iso = '', ''
        in_edit = False
    else:
        hb_date, hb_iso = _ev_pair(row.HbKidsDate, row.HbKidsStr)
        in_date, in_iso = _ev_pair(row.InPersonDate, row.InPersonStr)
        in_edit = True
    if is_minor:
        video_date, video_iso = _ev_pair(row.MinorDate, row.MinorStr)
        bg_date = ''
        hb_date, hb_iso = '', ''
    else:
        video_day = _as_date(row.VideoDate) if hasattr(row, 'VideoDate') else None
        video_date, video_iso = _fmt_mdy(video_day), ''
        bg_day = _as_date(row.BgDate) if hasattr(row, 'BgDate') else None
        bg_date = _fmt_mdy(bg_day)
    return {
        'id': _i(row.PeopleId),
        'name': _s(row.PersonName),
        'last': _s(row.LastName),
        'first': _s(row.FirstName),
        'age': age,
        'is_minor': is_minor,
        'app_date': app_date,
        'app_iso': app_iso,
        'bg_date': bg_date,
        'video_date': video_date,
        'video_iso': video_iso,
        'inperson_date': in_date,
        'inperson_iso': in_iso,
        'inperson_edit': in_edit,
        'handbook_date': hb_date,
        'handbook_iso': hb_iso,
    }


def _manage_pool(rows, org_id, pool):
    if org_id <= 0:
        return {'people': [], 'warn': 'Set this leaders Org# on the Config tab.'}
    by_pid = {}
    order = []
    for row in rows or []:
        if _i(row.OrganizationId) != org_id:
            continue
        pid = _i(row.PeopleId)
        if pid <= 0 or pid in by_pid:
            continue
        by_pid[pid] = _manage_person(row, pool)
        order.append(pid)
    order.sort(key=lambda pid: (
        _s(by_pid[pid].get('last')).lower(),
        _s(by_pid[pid].get('first')).lower(),
        _s(by_pid[pid].get('name')).lower(),
    ))
    people = []
    for pid in order:
        people.append(by_pid[pid])
    return {'people': people, 'warn': ''}


def _management_payload(cfg):
    if not _can_manage_volunteers():
        return {'error': 'not authorized'}
    littles_oid, kids_oid, org_ids = _manage_org_ids(cfg)
    rows = _management_rows(org_ids) if org_ids else []
    return {
        'littles': _manage_pool(rows, littles_oid, 'littles'),
        'kids': _manage_pool(rows, kids_oid, 'kids'),
    }


def _member_on_leaders(people_id, org_id):
    """Living Member on this leaders involvement. (found, age). Age may be blank."""
    if people_id <= 0 or org_id <= 0:
        return False, None
    sql = (
        'SELECT pe.PeopleId, pe.Age '
        'FROM dbo.OrganizationMembers om '
        'INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId '
        'INNER JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId '
        'WHERE om.OrganizationId = @oid AND om.PeopleId = @pid '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND ISNULL(mt.AttendanceTypeId, 0) <> 10 '
        "AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) <> 'PROSPECT' "
        "AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) NOT LIKE '%LEADER%' "
        'AND (ISNULL(mt.AttendanceTypeId, 0) = @memberAttend '
        "OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) LIKE '%MEMBER%')"
    )
    p = _dd()
    p.AddValue('oid', org_id)
    p.AddValue('pid', people_id)
    p.AddValue('memberAttend', ATTEND_TYPE_MEMBER)
    rows = list(q.QuerySql(sql, p))
    if not rows:
        return False, None
    return True, rows[0].Age


def _set_volunteer_date():
    """Write one Extra Value date. Background-check dates are not writable here."""
    if not _can_manage_volunteers():
        return {'error': 'not authorized'}
    people_id = _i(_posted('people_id'), 0)
    pool = _posted('pool').lower()
    field_key = _posted('field').lower()
    date_str = _posted('ev_date')
    if pool not in ('littles', 'kids'):
        return {'error': 'Unknown list'}
    cfg = _cfg_now()
    org_id = _cfg_i(cfg, 'littles_leaders_orgid' if pool == 'littles' else 'leaders_orgid')
    found, age_val = _member_on_leaders(people_id, org_id)
    if not found:
        return {'error': 'Person is not a current Member on this leaders involvement'}
    is_minor, _age = _is_minor_age(age_val)
    if field_key == 'app':
        field = EV_APP_REVIEWED
    elif field_key == 'handbook':
        if is_minor:
            return {'error': 'Handbook is not applicable for minors'}
        field = EV_HANDBOOK_LITTLES if pool == 'littles' else EV_HANDBOOK_KIDS
    elif field_key == 'inperson':
        if pool != 'kids':
            return {'error': 'Faith Littles In-Person Training has no Extra Value yet'}
        field = EV_INPERSON_KIDS
    elif field_key == 'video':
        if not is_minor:
            return {'error': 'Adult video training comes from the background-check record'}
        field = EV_MINOR_SAFETY
    else:
        return {'error': 'Invalid field'}
    if not date_str:
        try:
            model.DeleteExtraValue(people_id, field)
        except Exception, ex:
            return {'error': 'Date was not cleared'}
        return {'ok': True, 'field': field_key, 'date': '', 'iso': ''}
    try:
        from System import DateTime
        dt = DateTime.Parse(date_str)
        model.AddExtraValueDate(people_id, field, dt)
        day = datetime.date(dt.Year, dt.Month, dt.Day)
        return {
            'ok': True,
            'field': field_key,
            'date': _fmt_mdy(day),
            'iso': _fmt_iso_day(day),
        }
    except Exception, ex:
        return {'error': 'Date was not saved'}


def _prospects_payload(cfg):
    """One count for both leader involvements. Each number is living Prospects on that Org#."""
    littles = _cfg_i(cfg, 'littles_leaders_orgid')
    kids = _cfg_i(cfg, 'leaders_orgid')
    empty = {
        'littles': 0, 'kids': 0,
        'littles_org_id': littles, 'kids_org_id': kids, 'warn': '',
    }
    if littles <= 0 and kids <= 0:
        empty['warn'] = 'Set the Faith Littles and Faith Kids leaders Org#s on the Config tab.'
        return empty
    lit_sql = '0'
    kid_sql = '0'
    where_ids = []
    if littles > 0:
        lit_sql = 'SUM(CASE WHEN om.OrganizationId = @plit THEN 1 ELSE 0 END)'
        where_ids.append('@plit')
    if kids > 0:
        kid_sql = 'SUM(CASE WHEN om.OrganizationId = @pkid THEN 1 ELSE 0 END)'
        where_ids.append('@pkid')
    sql = (
        'SELECT ' + lit_sql + ' AS Littles, ' + kid_sql + ' AS Kids '
        'FROM dbo.OrganizationMembers om '
        'INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId '
        'INNER JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId '
        'WHERE om.OrganizationId IN (' + ','.join(where_ids) + ') '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        "AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) = 'PROSPECT'"
    )
    p = _dd()
    if littles > 0:
        p.AddValue('plit', littles)
    if kids > 0:
        p.AddValue('pkid', kids)
    rows = list(q.QuerySql(sql, p))
    if rows:
        empty['littles'] = _i(rows[0].Littles)
        empty['kids'] = _i(rows[0].Kids)
    return empty


def _sql_org_in_program(org_alias, div_alias, prog_param):
    """Org is under a program through DivOrg, ProgDiv, or Division.ProgId."""
    return (
        '(EXISTS (SELECT 1 FROM dbo.DivOrg do_vp '
        'INNER JOIN dbo.ProgDiv pd_vp ON pd_vp.DivId = do_vp.DivId '
        'WHERE do_vp.OrgId = ' + org_alias + '.OrganizationId '
        'AND pd_vp.ProgId = ' + prog_param + ') '
        'OR EXISTS (SELECT 1 FROM dbo.ProgDiv pd_vp2 '
        'WHERE pd_vp2.DivId = ' + org_alias + '.DivisionId '
        'AND pd_vp2.ProgId = ' + prog_param + ') '
        'OR ISNULL(' + div_alias + '.ProgId, 0) = ' + prog_param + ')'
    )


def _serving_payload(cfg):
    title = 'Kids serving beyond Kids Ministry'
    standing = _class_orgs(cfg)
    if not standing:
        return {'title': title, 'people': [], 'warn': 'Set class Org#s on the Config tab.'}
    vol_prog = _cfg_i(cfg, 'volunteer_program_id') or VOLUNTEER_PROGRAM_ID
    extra = _id_list((cfg or {}).get('volunteer_extra_orgids'))
    st_parts, st_names = _in_clause(standing, 'st')
    extra_sql = ''
    ex_names = []
    if extra:
        ex_parts, ex_names = _in_clause(extra, 'ex')
        if ex_parts:
            extra_sql = ' OR o2.OrganizationId IN (' + ','.join(ex_parts) + ') '
    prog_sql = '1=0'
    if vol_prog > 0:
        prog_sql = _sql_org_in_program('o2', 'd2', '@vprog')
    match_sql = '(' + prog_sql + extra_sql + ')'
    st_frag = ','.join(st_parts)
    sql = (
        'SELECT DISTINCT pe.PeopleId, '
        "ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName, "
        "ISNULL(gl.Description, '') AS GradeLabel, "
        "ISNULL(STUFF((SELECT ', ' + o2.OrganizationName "
        'FROM dbo.OrganizationMembers om2 '
        'INNER JOIN dbo.Organizations o2 ON o2.OrganizationId = om2.OrganizationId '
        'LEFT JOIN dbo.Division d2 ON o2.DivisionId = d2.Id '
        'WHERE om2.PeopleId = pe.PeopleId '
        'AND om2.OrganizationId NOT IN (' + st_frag + ') '
        'AND ' + match_sql + ' '
        'ORDER BY o2.OrganizationName '
        "FOR XML PATH(''), TYPE).value('.', 'nvarchar(max)'), 1, 2, ''), '') AS Extra "
        'FROM dbo.OrganizationMembers om '
        'INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId '
        'LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id '
        'WHERE om.OrganizationId IN (' + st_frag + ') '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND EXISTS (SELECT 1 FROM dbo.OrganizationMembers omx '
        'INNER JOIN dbo.Organizations o2 ON o2.OrganizationId = omx.OrganizationId '
        'LEFT JOIN dbo.Division d2 ON o2.DivisionId = d2.Id '
        'WHERE omx.PeopleId = om.PeopleId '
        'AND omx.OrganizationId NOT IN (' + st_frag + ') '
        'AND ' + match_sql + ') '
        'ORDER BY PersonName'
    )
    p = _dd()
    _bind_ids(p, st_names + ex_names)
    if vol_prog > 0:
        p.AddValue('vprog', vol_prog)
    rows = list(q.QuerySql(sql, p))
    people = []
    for r in rows:
        people.append({
            'id': _i(r.PeopleId),
            'name': _s(r.PersonName),
            'grade': _s(r.GradeLabel),
            'extra': _s(r.Extra),
        })
    return {'title': title, 'people': people, 'warn': ''}


def _parse_people_ids(raw):
    ids = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        n = _i(part)
        if n > 0 and n not in seen:
            seen[n] = True
            ids.append(n)
            if len(ids) > 2000:
                return None
    return ids


def _add_people_to_tag(people_ids_raw, tag_name, clear_first):
    owner_id = 0
    try:
        owner_id = int(model.UserPeopleId)
    except:
        owner_id = 0
    if not owner_id:
        return {'error': 'You must be signed in to add people to a tag.'}
    tag_name = _s(tag_name).replace('!', '_').strip()
    if not tag_name:
        return {'error': 'Tag name is required.'}
    if len(tag_name) > 50:
        return {'error': 'Tag name is too long (max 50 characters).'}
    people_ids = _parse_people_ids(people_ids_raw)
    if people_ids is None:
        return {'error': 'Too many people for one tag.'}
    if not people_ids:
        return {'error': 'No people to add to the tag.'}
    clear = _s(clear_first).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + ','.join([str(pid) for pid in people_ids]) + "'"
    model.AddTag(query, tag_name, int(owner_id), clear)
    try:
        import urllib
        raw_name = tag_name
        try:
            if isinstance(raw_name, unicode):
                raw_name = raw_name.encode('utf-8')
        except:
            pass
        tag_q = urllib.quote(raw_name)
    except:
        tag_q = _s(tag_name).replace(' ', '%20')
    return {
        'ok': True,
        'tag_name': tag_name,
        'count': len(people_ids),
        'cleared': clear,
        'tag_url': '/Tags?tag=' + tag_q,
    }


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


def tile_year():
    _run(lambda: _year_payload(_cfg_now()))


def tile_fy_people():
    spec = _parse_drill(_posted('drill'))
    if not spec or spec[1] is not None or spec[2] != 'year':
        _json_error('unknown drill')
        return
    pool = spec[0]
    _run(lambda: _fy_people_payload(_cfg_now(), pool))


def tile_volunteers():
    _run(lambda: _volunteers_payload(_cfg_now()))


def tile_prospects():
    _run(lambda: _prospects_payload(_cfg_now()))


def tile_serving():
    _run(lambda: _serving_payload(_cfg_now()))


def tile_vol_management():
    if not _can_manage_volunteers():
        _json_error('not authorized')
        return
    _run(lambda: _management_payload(_cfg_now()))


TILES = {
    'attendance': tile_attendance,
    'drill': tile_drill,
    'year': tile_year,
    'fy-people': tile_fy_people,
    'volunteers': tile_volunteers,
    'prospects': tile_prospects,
    'serving': tile_serving,
    'vol_management': tile_vol_management,
}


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
    if is_post and _posted('action') == 'set_volunteer_date':
        try:
            print json.dumps(_set_volunteer_date())
        except Exception, ex:
            _tile_fail(ex)
        return
    if is_post and _posted('action') == 'add_to_tag':
        try:
            print json.dumps(_add_people_to_tag(
                _posted('people_ids'), _posted('tag_name'), _posted('clear_first'),
            ))
        except Exception, ex:
            _tile_fail(ex)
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
    if view == 'config':
        if not is_admin:
            view = 'home'
    elif view != 'volunteers':
        view = 'home'
    msg = _posted('msg')
    if view == 'config':
        body = _config_form(cfg, raw)
    elif view == 'volunteers':
        body = _volunteers_shell(cfg)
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
