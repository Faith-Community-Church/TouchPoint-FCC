#Roles=Access,Admin,Staff,Elders,Finance
# Category: Metric Dashboard
# Runtime: Standards/RUNTIME_STANDARD.md
# Look: Standards/StyleGuides/METRICS_DASHBOARD_STANDARD.md
# Script: ExecutiveReport.py
# Purpose: Executive report with two tabs.
#   Attendance — Average Week at a Glance monthly averages. Each number
#   opens the weeks, involvements, divisions, and programs behind it.
#   Finance — giving, giving units, and REACH from Contribution.
#   Budget, expenses, and the building project are entered on Config
#   because TouchPoint does not store the operating budget.
#   Config is Admin only. Giving tiles also require the Finance role.
# Author: Jake Pierson
# Date: 2026-12-08
# Updated: 2026-12-17
#
# Declares one look: Metrics Dashboard (Student Ministry Central shell).
# Perf: not measured on fcchudson yet. GET paints the shell and does not
#   query. Attendance, each finance block, drills, and the config lists
#   each load on their own POST.
# SEC-01 roles match the header: Access, Admin, Staff, Elders, Finance.
#
# Install: Special Content -> Python Scripts -> name ExecutiveReport
# Run: /PyScriptForm/ExecutiveReport
# Config: Special Content -> Text -> ExecutiveReportConfig
#   (the Config tab writes this; Admin only)
#
# What to put on each row:
#   In Person / Online — one involvement each. FCC weekly worship widget
#     uses 35 (in person, 9:00 and 11:00) and 466 (online). Confirm those
#     are the glance-report involvements before trusting the defaults.
#   Faith Kids, Faith Littles, Awana, Students — division ids, not this
#     year's class or registration involvements. A division still counts
#     last year's involvements, which is what year-over-year needs.
#   Do not put Program 1112 (all of Next Generation) on Students. That
#     would also pull Kids and Awana.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - print without parentheses; except Exception, ex
#   - Put UI in model.Form on GET (PyScriptForm ignores Output)
#   - Prefer model.DynamicData() for SQL params
#   - No f-strings, no pathlib, no requests

import datetime
import json
import math
import traceback

try:
    import sys
    reload(sys)
    sys.setdefaultencoding('latin-1')
except:
    pass


APP_TITLE = 'Executive Report'
CONFIG_CONTENT_NAME = 'ExecutiveReportConfig'
SCRIPT_FALLBACK = 'ExecutiveReport'
# Same any-of set as the #Roles= line (SEC-01).
ROLES = ['Access', 'Admin', 'Staff', 'Elders', 'Finance']
MAX_ROWS = 16
MAX_IDS = 80

# Weekly Attendance widget defaults. Config can replace these.
DEFAULT_IN_PERSON_ORG = 35
DEFAULT_ONLINE_ORG = 466

# Metrics Dashboard palette. Navy is this standard, not a second FCC navy.
NAVY = '#14283C'
WHITE = '#FFFFFF'
GRAY = '#EEF0F2'
DARK = '#565E66'
ARTISAN = '#DD5B58'
AZURE = '#019CFF'
FOREST = '#005C3B'
VERMILLION = '#E52300'
LINE = '#E2E5E8'

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MONTHS_FULL = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

_WARNINGS = []
_NOTES = []


# ---------------------------------------------------------------------------
# Text, numbers, dates
# ---------------------------------------------------------------------------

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


def _opt_num(val):
    """Blank stays None. Zero is a real hour offset."""
    if _is_null(val):
        return None
    s = _s(val)
    if s == '':
        return None
    try:
        return float(s)
    except:
        return None


def _b(val):
    if val is True:
        return True
    if val is False or _is_null(val):
        return False
    return _s(val).lower() in ('1', 'true', 'yes', 'on')


def _flag(val):
    if val is True:
        return True
    if val is False or _is_null(val):
        return False
    return _s(val).lower() in ('1', 'true', 'yes')


def _nullable_int(val):
    if _is_null(val):
        return None
    s = _s(val)
    if s == '':
        return None
    return _i(val, 0)


def _html(val):
    s = _s(val)
    s = s.replace('&', '&amp;')
    s = s.replace('<', '&lt;')
    s = s.replace('>', '&gt;')
    s = s.replace('"', '&quot;')
    return s


def _ex_msg(ex):
    try:
        return _s(ex.ToString()) or str(ex)
    except:
        try:
            return str(ex)
        except:
            return 'Unknown error'


def _warn(msg):
    _WARNINGS.append(_s(msg))


def _note(msg):
    _NOTES.append(_s(msg))


def _round_half_up(n):
    """0.5 rounds away from zero. Returns an int."""
    try:
        x = float(n)
    except:
        return 0
    if x >= 0:
        return int(math.floor(x + 0.5))
    return int(math.ceil(x - 0.5))


def _fmt_int(n):
    n = int(n)
    sign = ''
    if n < 0:
        sign = '-'
        n = -n
    s = str(n)
    parts = []
    while len(s) > 3:
        parts.append(s[-3:])
        s = s[:-3]
    if s:
        parts.append(s)
    parts.reverse()
    return sign + ','.join(parts)


def _fmt_1(n):
    sign = ''
    try:
        x = float(n)
    except:
        return ''
    if x < 0:
        sign = '-'
        x = -x
    scaled = _round_half_up(x * 10.0)
    whole = int(scaled) // 10
    frac = int(scaled) % 10
    return sign + str(whole) + '.' + str(frac)


def _fmt_pct(pct):
    sign = ''
    try:
        x = float(pct)
    except:
        return ''
    if x > 0:
        sign = '+'
    elif x < 0:
        sign = '-'
        x = -x
    scaled = _round_half_up(x * 10.0)
    whole = int(scaled) // 10
    frac = int(scaled) % 10
    return sign + str(whole) + '.' + str(frac) + '%'


def _fmt_pct2(pct):
    """Two decimals, no plus sign. Used for fiscal giving percents."""
    try:
        x = float(pct)
    except:
        return ''
    sign = ''
    if x < 0:
        sign = '-'
        x = -x
    scaled = _round_half_up(x * 100.0)
    whole = int(scaled) // 100
    frac = int(scaled) % 100
    return sign + str(whole) + '.' + ('%02d' % frac) + '%'


def _today():
    return datetime.date.today()


def _ymd(d):
    return '%04d-%02d-%02d' % (d.year, d.month, d.day)


def _us_date(d):
    return str(d.month) + '/' + str(d.day) + '/' + str(d.year)


def _month_key(year, month):
    return '%04d-%02d' % (year, month)


def _mon_yy(year, month):
    return MONTHS[month - 1] + '-' + str(year)[2:]


def _full_month(year, month):
    return MONTHS_FULL[month - 1] + ' ' + str(year)


def _add_months(year, month, delta):
    idx = year * 12 + (month - 1) + delta
    return idx // 12, (idx % 12) + 1


def _month_bounds(year, month):
    first = datetime.date(year, month, 1)
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    last = nxt - datetime.timedelta(days=1)
    return first, nxt, last


def _sunday_on_or_before(d):
    """dbo.SundayForDate — Sunday on or before d. Monday is weekday 0."""
    return d - datetime.timedelta(days=((d.weekday() + 1) % 7))


def _sundays_in_month(first, last):
    """dbo.SundayDates for the calendar month."""
    sun = _sunday_on_or_before(first)
    out = []
    while sun <= last:
        if sun >= first:
            out.append(sun)
        sun = sun + datetime.timedelta(days=7)
    return out


def _add_hours(day, hours):
    base = datetime.datetime(day.year, day.month, day.day, 0, 0, 0)
    seconds = _round_half_up(float(hours) * 3600.0)
    return base + datetime.timedelta(seconds=seconds)


def _in_window(when, sunday, start_h, end_h):
    """ChurchAttendance2: meeting >= Sunday+start AND <= Sunday+end."""
    if when is None:
        return False
    try:
        sh = float(start_h)
        eh = float(end_h)
    except:
        return False
    if eh < sh:
        return False
    return when >= _add_hours(sunday, sh) and when <= _add_hours(sunday, eh)


def _as_dt(val):
    if _is_null(val):
        return None
    if isinstance(val, datetime.datetime):
        return val
    if isinstance(val, datetime.date):
        return datetime.datetime(val.year, val.month, val.day)
    try:
        return datetime.datetime(
            int(val.Year), int(val.Month), int(val.Day),
            int(val.Hour), int(val.Minute), int(val.Second))
    except:
        pass
    s = _s(val).replace('T', ' ')
    if not s:
        return None
    fmts = (
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%m/%d/%Y %I:%M:%S %p',
        '%m/%d/%Y %H:%M:%S',
        '%m/%d/%Y %I:%M %p',
        '%Y-%m-%d',
        '%m/%d/%Y',
    )
    for fmt in fmts:
        try:
            return datetime.datetime.strptime(s, fmt)
        except:
            pass
        if '.' in s:
            try:
                return datetime.datetime.strptime(s.split('.')[0], fmt)
            except:
                pass
    return None


def _parse_date_only(text):
    s = _s(text)
    if not s:
        return None
    fmts = ('%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y', '%m-%d-%Y', '%m-%d-%y')
    for fmt in fmts:
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except:
            pass
    return None


def _fmt_day(d):
    if d is None:
        return ''
    return MONTHS[d.month - 1] + ' ' + str(d.day) + ', ' + str(d.year)


def _fmt_when(dt):
    if dt is None:
        return ''
    hour = dt.hour
    ampm = 'AM'
    hh = hour
    if hour >= 12:
        ampm = 'PM'
    if hh > 12:
        hh = hh - 12
    if hh == 0:
        hh = 12
    return _fmt_day(dt.date()) + ' ' + str(hh) + ':' + ('%02d' % dt.minute) + ' ' + ampm


def _clock(hours):
    if hours is None:
        return 'not set'
    total = _round_half_up(float(hours) * 60.0)
    day_minutes = 24 * 60
    day_index = int(math.floor(float(total) / float(day_minutes)))
    rem = total - day_index * day_minutes
    name = DAY_NAMES[day_index % 7]
    hh24 = int(rem / 60)
    mm = rem % 60
    ampm = 'AM'
    hh = hh24
    if hh24 >= 12:
        ampm = 'PM'
    if hh > 12:
        hh = hh - 12
    if hh == 0:
        hh = 12
    return name + ' ' + str(hh) + ':' + ('%02d' % mm) + ' ' + ampm


def _window_label(start_h, end_h):
    if start_h is None and end_h is None:
        return 'not set, so Average Week at a Glance treats it as Sunday 12:00 AM only'
    sh = 0.0 if start_h is None else float(start_h)
    eh = 0.0 if end_h is None else float(end_h)
    if eh <= sh:
        return _clock(sh) + ' only. Start and end match, so almost no meeting counts'
    return _clock(sh) + ' through ' + _clock(eh)


def _selected_month():
    """Default is the previous calendar month (a finished month)."""
    today = _today()
    year, month = _add_months(today.year, today.month, -1)
    raw = _form_val('month')
    if len(raw) >= 7 and raw[4] == '-':
        yy = _i(raw[0:4], 0)
        mm = _i(raw[5:7], 0)
        if 2000 <= yy <= 2100 and 1 <= mm <= 12:
            return yy, mm
    return year, month


def _which_month(year, month, which):
    if which == 'prev':
        return _add_months(year, month, -1)
    if which == 'ly':
        return _add_months(year, month, -12)
    if which == 'lly':
        return _add_months(year, month, -24)
    return year, month


def _parse_skip(raw):
    """Any entered date snaps to that week's Sunday. Returns (set-dict, bad list)."""
    sundays = {}
    bad = []
    text = _s(raw).replace(';', ',').replace('\n', ',').replace('\r', ',')
    for part in text.split(','):
        part = part.strip()
        if not part:
            continue
        d = _parse_date_only(part)
        if not d:
            bad.append(part)
            continue
        sundays[_sunday_on_or_before(d)] = True
    return sundays, bad


def _parse_id_list(raw):
    out = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        n = _i(part, 0)
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _id_map(raw):
    found = {}
    for n in _parse_id_list(raw):
        found[n] = True
    return found


def _slug(val):
    s = _s(val).lower()
    out = []
    prev = False
    for ch in s:
        ok = ('a' <= ch <= 'z') or ('0' <= ch <= '9')
        if ok:
            out.append(ch)
            prev = False
        elif out and not prev:
            out.append('_')
            prev = True
    slug = ''.join(out).strip('_')
    if not slug or slug in ('report', 'config', 'drill'):
        return 'row'
    return slug


def _unique_keys(rows):
    seen = {}
    for row in rows:
        base = _slug(row.get('key') or row.get('label') or 'row')
        key = base
        n = 2
        while key in seen:
            key = base + '_' + str(n)
            n += 1
        seen[key] = True
        row['key'] = key


# ---------------------------------------------------------------------------
# TouchPoint request helpers
# ---------------------------------------------------------------------------

def _dd():
    return model.DynamicData()


def _script_path():
    name = ''
    try:
        name = _s(model.ScriptName)
    except:
        name = ''
    if not name:
        name = SCRIPT_FALLBACK
    try:
        enc = model.UrlEncode(name).replace('+', '%20')
    except:
        enc = name.replace(' ', '%20')
    return '/PyScriptForm/' + enc


def _url_enc(val):
    try:
        return model.UrlEncode(_s(val))
    except:
        return _s(val).replace(' ', '%20')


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
    try:
        v = Data.GetValue(name)
        if not _is_null(v):
            return _s(v, default)
    except:
        pass
    return default


def _form_flag(name):
    return _b(_form_val(name, ''))


def _show(html):
    method = ''
    try:
        method = _s(model.HttpMethod).lower()
    except:
        method = ''
    if method == 'get':
        model.Form = html
    else:
        print html


def _redirect(msg, view, month_key=''):
    qs = []
    if view:
        qs.append('view=' + view)
    if month_key:
        qs.append('month=' + month_key)
    if msg:
        try:
            qs.append('msg=' + model.UrlEncode(msg))
        except:
            qs.append('msg=' + _url_enc(msg))
    url = _script_path()
    if qs:
        url = url + '?' + '&'.join(qs)
    print 'REDIRECT=' + url


def _is_admin():
    try:
        return bool(model.UserIsInRole('Admin'))
    except:
        return False


def _in_role(name):
    name = _s(name)
    if not name:
        return False
    try:
        return bool(model.UserIsInRole(name))
    except:
        return False


def _parse_roles(raw):
    out = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        name = part.strip()
        if name and name not in seen:
            seen[name] = True
            out.append(name)
    return out


def _allowed():
    """SEC-01: any role on the header line. Checked before queries and writes."""
    for role in ROLES:
        if _in_role(role):
            return True
    return False


def _is_finance():
    """SEC-04: giving tables require this role by name."""
    return _in_role('Finance')


def _role_label():
    for role in ROLES:
        if _in_role(role):
            return role
    return 'No access'


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def _blank_row(n):
    return {
        'key': 'row_' + str(n),
        'label': 'New row',
        'scope': 'divisions',
        'ids': '',
        'enabled': True,
        'start_hour': None,
        'end_hour': None,
    }


def _default_rows():
    return [
        {
            'key': 'in_person',
            'label': 'In Person',
            'scope': 'orgs',
            'ids': str(DEFAULT_IN_PERSON_ORG),
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
        {
            'key': 'online',
            'label': 'Online',
            'scope': 'orgs',
            'ids': str(DEFAULT_ONLINE_ORG),
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
        {
            'key': 'faith_kids',
            'label': 'Faith Kids',
            'scope': 'divisions',
            'ids': '',
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
        {
            'key': 'faith_littles',
            'label': 'Faith Littles',
            'scope': 'divisions',
            'ids': '',
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
        {
            'key': 'awana',
            'label': 'Awana',
            'scope': 'divisions',
            'ids': '',
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
        {
            'key': 'students',
            'label': 'Students',
            'scope': 'divisions',
            'ids': '',
            'enabled': True,
            'start_hour': None,
            'end_hour': None,
        },
    ]


def _default_finance():
    return {
        'fy_start_month': 7,
        'general_fund_set': 'Tithes and Offerings',
        'general_fund_ids': '21',
        'operating_fund_ids': '',
        'reach_fund_ids': '4',
        'campaign_start': '',
        'monthly_budget_income': '',
        'monthly_budget_expense': '',
        'expense_lines': '',
        'project_budget': '',
        'project_expenses': '',
        'project_remaining': '',
        'loan_balance': '',
        'loan_as_of': '',
        'scenario_1_label': 'Est. 1: As Is',
        'scenario_1_amount': '',
        'scenario_2_label': 'Est. 2: 80%',
        'scenario_2_amount': '',
        'scenario_3_label': 'Est. 3: Catch up',
        'scenario_3_amount': '',
    }


def _default_config():
    return {
        'version': 1,
        'view_roles': 'Staff,Elders',
        'skip_dates': '',
        'rows': _default_rows(),
        'finance': _default_finance(),
    }


def _normalize_scope(raw):
    scope = _s(raw).lower()
    if scope in ('org', 'orgs', 'involvement', 'involvements'):
        return 'orgs'
    if scope in ('program', 'programs', 'prog'):
        return 'programs'
    return 'divisions'


def _normalize_row(raw, n):
    row = _blank_row(n)
    if not isinstance(raw, dict):
        return row
    label = _s(raw.get('label'))[:60]
    key = _slug(raw.get('key') or label or ('row_' + str(n)))
    ids = _parse_id_list(raw.get('ids'))
    if len(ids) > MAX_IDS:
        ids = ids[:MAX_IDS]
    start_h = _opt_num(raw.get('start_hour'))
    end_h = _opt_num(raw.get('end_hour'))
    enabled = raw.get('enabled')
    if enabled is None:
        enabled = True
    else:
        enabled = _b(enabled)
    row['key'] = key
    row['label'] = label or 'Row ' + str(n)
    row['scope'] = _normalize_scope(raw.get('scope'))
    row['ids'] = ', '.join([str(i) for i in ids])
    row['enabled'] = enabled
    row['start_hour'] = start_h
    row['end_hour'] = end_h
    return row


def _as_dict(val):
    if isinstance(val, dict):
        return val
    if val is None:
        return None
    try:
        out = {}
        for k in val.Keys:
            out[_s(k)] = val[k]
        return out
    except:
        pass
    return None


def _as_list(val):
    if val is None:
        return []
    if isinstance(val, list):
        return val
    try:
        return list(val)
    except:
        return []


def _content_body_as_text(val):
    if val is None:
        return ''
    try:
        from System import DBNull
        if val is DBNull.Value:
            return ''
    except:
        pass
    try:
        return unicode(val)
    except:
        try:
            return str(val)
        except:
            return ''


def _raw_content_text(name, allow_sql=False):
    name = _s(name)
    if not name:
        return ''
    try:
        body = _content_body_as_text(model.TextContent(name)).strip()
        if body:
            return body
    except:
        pass
    # PAGE-02: GET does not query. The SQL fallback is for a POST tile only.
    if not allow_sql:
        return ''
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
            body = _content_body_as_text(rows[0].Body).strip()
            if body:
                return body
    except:
        pass
    return ''


def _load_config(allow_sql=False):
    cfg = _default_config()
    raw = _raw_content_text(CONFIG_CONTENT_NAME, allow_sql)
    cfg['_raw'] = raw
    if not raw:
        return cfg
    parsed = None
    try:
        parsed = json.loads(raw)
    except:
        try:
            import clr
            clr.AddReference('System.Web.Extensions')
            from System.Web.Script.Serialization import JavaScriptSerializer
            parsed = JavaScriptSerializer().DeserializeObject(raw)
        except Exception, ex:
            _warn('Config could not be read (' + _s(ex)[:80] + '). Showing defaults.')
            parsed = None
    parsed = _as_dict(parsed)
    if not parsed:
        return cfg
    if _s(parsed.get('view_roles')):
        cfg['view_roles'] = _s(parsed.get('view_roles'))
    else:
        cfg['view_roles'] = ''
    cfg['skip_dates'] = _s(parsed.get('skip_dates'))
    rows = []
    n = 1
    for raw_row in _as_list(parsed.get('rows')):
        item = raw_row
        if not isinstance(item, dict):
            item = _as_dict(item)
        if not item:
            continue
        rows.append(_normalize_row(item, n))
        n += 1
        if len(rows) >= MAX_ROWS:
            break
    if rows:
        _unique_keys(rows)
        cfg['rows'] = rows
    fin = _default_finance()
    saved_fin = _as_dict(parsed.get('finance'))
    if saved_fin:
        for key in fin.keys():
            if key in saved_fin and saved_fin.get(key) is not None:
                fin[key] = saved_fin.get(key)
    cfg['finance'] = _normalize_finance(fin)
    return cfg


def _persist_cfg(cfg):
    clean_rows = []
    for row in (cfg or {}).get('rows') or []:
        clean_rows.append({
            'key': row.get('key'),
            'label': row.get('label'),
            'scope': row.get('scope'),
            'ids': row.get('ids'),
            'enabled': True if row.get('enabled') else False,
            'start_hour': row.get('start_hour'),
            'end_hour': row.get('end_hour'),
        })
    return {
        'version': 1,
        'view_roles': _s((cfg or {}).get('view_roles')),
        'skip_dates': _s((cfg or {}).get('skip_dates')),
        'rows': clean_rows,
        'finance': _normalize_finance((cfg or {}).get('finance')),
    }


def _save_config(cfg):
    try:
        text = json.dumps(_persist_cfg(cfg), indent=2)
    except:
        text = json.dumps(_persist_cfg(cfg))
    model.WriteContentText(CONFIG_CONTENT_NAME, text)


def _hour_pair_from_form(idx, label):
    start_h = _opt_num(_form_val('row_start_' + str(idx)))
    end_h = _opt_num(_form_val('row_end_' + str(idx)))
    note = ''
    if (start_h is None) != (end_h is None):
        note = label + ': enter both hour overrides, or leave both blank. The pair was cleared.'
        start_h = None
        end_h = None
    return start_h, end_h, note


def _row_from_form(idx):
    label = _s(_form_val('row_label_' + str(idx)))[:60]
    ids_raw = _form_val('row_ids_' + str(idx))
    ids = _parse_id_list(ids_raw)
    if not label and not ids:
        return None, ''
    if len(ids) > MAX_IDS:
        ids = ids[:MAX_IDS]
    key = _slug(_form_val('row_key_' + str(idx)) or label or ('row_' + str(idx + 1)))
    start_h, end_h, note = _hour_pair_from_form(idx, label or key)
    row = {
        'key': key,
        'label': label or ('Row ' + str(idx + 1)),
        'scope': _normalize_scope(_form_val('row_scope_' + str(idx))),
        'ids': ', '.join([str(n) for n in ids]),
        'enabled': _form_flag('row_on_' + str(idx)),
        'start_hour': start_h,
        'end_hour': end_h,
    }
    return row, note


def _rows_from_form():
    count = _i(_form_val('row_count'), 0)
    if count < 0:
        count = 0
    if count > MAX_ROWS:
        count = MAX_ROWS
    rows = []
    notes = []
    i = 0
    while i < count:
        if _form_flag('row_remove_' + str(i)):
            i += 1
            continue
        row, note = _row_from_form(i)
        if note:
            notes.append(note)
        if row:
            rows.append(row)
        i += 1
    _unique_keys(rows)
    return rows, notes


def _cfg_from_form(cfg):
    rows, notes = _rows_from_form()
    cfg = cfg or _default_config()
    # The header line is the gate. Saving the form does not change who can open it.
    cfg['skip_dates'] = _s(_form_val('skip_dates'))
    cfg['rows'] = rows
    cfg['finance'] = _finance_from_form()
    return cfg, notes


def _find_row(cfg, key):
    key = _s(key)
    for row in (cfg or {}).get('rows') or []:
        if row.get('key') == key:
            return row
    return None


def _scope_word(scope):
    if scope == 'orgs':
        return 'Involvement'
    if scope == 'programs':
        return 'Program'
    return 'Division'


def _row_configured(row):
    return bool(_parse_id_list((row or {}).get('ids')))


# ---------------------------------------------------------------------------
# SQL
# ---------------------------------------------------------------------------

def _sql_in_int(ids, prefix):
    parts = []
    names = []
    i = 0
    for n in ids or []:
        n = _i(n, 0)
        if n <= 0:
            continue
        nm = prefix + str(i)
        parts.append('@' + nm)
        names.append((nm, n))
        i += 1
    if not parts:
        return 'NULL', []
    return ','.join(parts), names


def _bind_ids(p, names):
    for nm, val in names:
        p.AddValue(nm, val)


def _query(sql, p):
    try:
        return list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('Query failed: ' + _ex_msg(ex)[:300])
        return None


def _scope_id_lists(cfg):
    org_ids = []
    div_ids = []
    prog_ids = []
    seen = {'orgs': {}, 'divisions': {}, 'programs': {}}
    buckets = {'orgs': org_ids, 'divisions': div_ids, 'programs': prog_ids}
    for row in (cfg or {}).get('rows') or []:
        scope = row.get('scope')
        if scope not in buckets:
            continue
        for n in _parse_id_list(row.get('ids')):
            if n not in seen[scope]:
                seen[scope][n] = True
                buckets[scope].append(n)
    clipped = False
    if len(org_ids) > MAX_IDS:
        del org_ids[MAX_IDS:]
        clipped = True
    if len(div_ids) > MAX_IDS:
        del div_ids[MAX_IDS:]
        clipped = True
    if len(prog_ids) > MAX_IDS:
        del prog_ids[MAX_IDS:]
        clipped = True
    if clipped:
        _warn('Only the first ' + str(MAX_IDS) + ' ids of each kind were queried.')
    return org_ids, div_ids, prog_ids


def _fetch_meetings(cfg, ranges):
    """Meetings with MaxCount > 0 in any of the month ranges, for configured rows.

    Left joins keep an involvement that is not in a division so the drilldown
    can say why it did not count. Average Week at a Glance itself only sees
    involvements that sit in a division.
    """
    org_ids, div_ids, prog_ids = _scope_id_lists(cfg)
    if not org_ids and not div_ids and not prog_ids:
        return []
    if not ranges:
        return []
    p = _dd()
    date_sql = []
    i = 0
    for start, end in ranges:
        ds = 'ds' + str(i)
        de = 'de' + str(i)
        date_sql.append('(m.MeetingDate >= @' + ds + ' AND m.MeetingDate < @' + de + ')')
        p.AddValue(ds, _ymd(start))
        p.AddValue(de, _ymd(end))
        i += 1
    scope_sql = []
    if org_ids:
        frag, names = _sql_in_int(org_ids, 'oid')
        _bind_ids(p, names)
        scope_sql.append('m.OrganizationId IN (' + frag + ')')
    if div_ids:
        frag, names = _sql_in_int(div_ids, 'divid')
        _bind_ids(p, names)
        scope_sql.append('d.Id IN (' + frag + ')')
    if prog_ids:
        frag, names = _sql_in_int(prog_ids, 'progid')
        _bind_ids(p, names)
        scope_sql.append(
            '(p.Id IN (' + frag + ')'
            " AND LEN(LTRIM(RTRIM(ISNULL(p.RptGroup, '')))) > 0"
            ' AND ISNULL(d.ReportLine, -1) >= 0)'
        )
    sql = """
SELECT
    m.MeetingId,
    m.OrganizationId,
    o.OrganizationName,
    m.MeetingDate,
    m.MaxCount,
    m.HeadCount,
    m.NumPresent,
    m.DidNotMeet,
    d.Id AS DivId,
    d.Name AS DivName,
    d.ReportLine AS ReportLine,
    p.Id AS ProgId,
    p.Name AS ProgName,
    p.RptGroup AS RptGroup,
    p.StartHoursOffset AS StartH,
    p.EndHoursOffset AS EndH
FROM dbo.Meetings m
INNER JOIN dbo.Organizations o ON o.OrganizationId = m.OrganizationId
LEFT JOIN dbo.DivOrg dd ON dd.OrgId = o.OrganizationId
LEFT JOIN dbo.Division d ON d.Id = dd.DivId
LEFT JOIN dbo.ProgDiv pd ON pd.DivId = d.Id
LEFT JOIN dbo.Program p ON p.Id = pd.ProgId
WHERE m.MaxCount > 0
AND (""" + ' OR '.join(date_sql) + """)
AND (""" + ' OR '.join(scope_sql) + """)
"""
    rows = _query(sql, p)
    if rows is None:
        return []
    by_id = {}
    order = []
    missed_dates = 0
    for r in rows:
        mid = _i(r.MeetingId)
        if mid <= 0:
            continue
        if mid not in by_id:
            when = _as_dt(r.MeetingDate)
            if when is None and not _is_null(r.MeetingDate):
                missed_dates = missed_dates + 1
            by_id[mid] = {
                'id': mid,
                'org_id': _i(r.OrganizationId),
                'org_name': _s(r.OrganizationName),
                'when': when,
                'max': _i(r.MaxCount),
                'head': _nullable_int(r.HeadCount),
                'present': _nullable_int(r.NumPresent),
                'dnm': _flag(r.DidNotMeet),
                'links': [],
            }
            order.append(mid)
        link = {
            'div_id': _i(r.DivId),
            'div_name': _s(r.DivName),
            'report_line': _i(r.ReportLine, -1),
            'prog_id': _i(r.ProgId),
            'prog_name': _s(r.ProgName),
            'rpt_group': _s(r.RptGroup),
            'start_h': _opt_num(r.StartH),
            'end_h': _opt_num(r.EndH),
        }
        if link['div_id'] <= 0 and link['prog_id'] <= 0:
            continue
        meeting = by_id[mid]
        dup = False
        for existing in meeting['links']:
            if existing['div_id'] == link['div_id'] and existing['prog_id'] == link['prog_id']:
                dup = True
                break
        if not dup:
            meeting['links'].append(link)
    out = []
    for mid in order:
        out.append(by_id[mid])
    if missed_dates:
        _warn(str(missed_dates) + ' meetings had a date this report could not read.')
    return out


def _catalog():
    """Programs and divisions that Average Week at a Glance will roll up."""
    sql = """
SELECT
    p.Id AS ProgId,
    p.Name AS ProgName,
    ISNULL(p.RptGroup, '') AS RptGroup,
    p.StartHoursOffset AS StartH,
    p.EndHoursOffset AS EndH,
    d.Id AS DivId,
    d.Name AS DivName,
    d.ReportLine AS ReportLine
FROM dbo.Program p
INNER JOIN dbo.ProgDiv pd ON pd.ProgId = p.Id
INNER JOIN dbo.Division d ON d.Id = pd.DivId
WHERE LEN(LTRIM(RTRIM(ISNULL(p.RptGroup, '')))) > 0
AND ISNULL(d.ReportLine, -1) >= 0
ORDER BY p.RptGroup, d.ReportLine, d.Name
"""
    rows = _query(sql, _dd())
    if rows is None:
        return []
    out = []
    for r in rows:
        out.append({
            'prog_id': _i(r.ProgId),
            'prog_name': _s(r.ProgName),
            'rpt_group': _s(r.RptGroup),
            'start_h': _opt_num(r.StartH),
            'end_h': _opt_num(r.EndH),
            'div_id': _i(r.DivId),
            'div_name': _s(r.DivName),
            'report_line': _i(r.ReportLine, -1),
        })
    return out


def _div_stats(since):
    org_counts = {}
    meet_counts = {}
    p = _dd()
    p.AddValue('since', _ymd(since))
    org_rows = _query("""
SELECT dd.DivId AS DivId, COUNT(*) AS Cnt
FROM dbo.DivOrg dd
GROUP BY dd.DivId
""", _dd())
    if org_rows:
        for r in org_rows:
            org_counts[_i(r.DivId)] = _i(r.Cnt)
    meet_rows = _query("""
SELECT dd.DivId AS DivId, COUNT(*) AS Cnt
FROM dbo.Meetings m
INNER JOIN dbo.DivOrg dd ON dd.OrgId = m.OrganizationId
WHERE m.MeetingDate >= @since
AND m.MaxCount > 0
GROUP BY dd.DivId
""", p)
    if meet_rows:
        for r in meet_rows:
            meet_counts[_i(r.DivId)] = _i(r.Cnt)
    return org_counts, meet_counts


def _search(qtext):
    qtext = _s(qtext).strip()
    if not qtext:
        return []
    if len(qtext) > 80:
        qtext = qtext[:80]
    numeric = _i(qtext, 0) > 0 and _s(_i(qtext)) == qtext
    if numeric:
        org_where = 'o.OrganizationId = @id'
        div_where = 'd.Id = @id'
        prog_where = 'p.Id = @id'
    else:
        if len(qtext) < 2:
            _note('Search needs at least 2 letters, or an id.')
            return []
        org_where = 'o.OrganizationName LIKE @qlike'
        div_where = 'd.Name LIKE @qlike'
        prog_where = 'p.Name LIKE @qlike'
    out = []
    org_sql = """
SELECT TOP 25
    o.OrganizationId AS ItemId,
    o.OrganizationName AS ItemName,
    d.Id AS DivId,
    d.Name AS DivName,
    d.ReportLine AS ReportLine,
    p.Id AS ProgId,
    p.Name AS ProgName,
    ISNULL(p.RptGroup, '') AS RptGroup,
    p.StartHoursOffset AS StartH,
    p.EndHoursOffset AS EndH
FROM dbo.Organizations o
LEFT JOIN dbo.DivOrg dd ON dd.OrgId = o.OrganizationId
LEFT JOIN dbo.Division d ON d.Id = dd.DivId
LEFT JOIN dbo.ProgDiv pd ON pd.DivId = d.Id
LEFT JOIN dbo.Program p ON p.Id = pd.ProgId
WHERE """ + org_where + """
ORDER BY o.OrganizationName, d.Name
"""
    div_sql = """
SELECT TOP 25
    d.Id AS DivId,
    d.Name AS DivName,
    d.ReportLine AS ReportLine,
    p.Id AS ProgId,
    p.Name AS ProgName,
    ISNULL(p.RptGroup, '') AS RptGroup,
    p.StartHoursOffset AS StartH,
    p.EndHoursOffset AS EndH
FROM dbo.Division d
LEFT JOIN dbo.ProgDiv pd ON pd.DivId = d.Id
LEFT JOIN dbo.Program p ON p.Id = pd.ProgId
WHERE """ + div_where + """
ORDER BY d.Name, p.Name
"""
    prog_sql = """
SELECT TOP 25
    p.Id AS ProgId,
    p.Name AS ProgName,
    ISNULL(p.RptGroup, '') AS RptGroup,
    p.StartHoursOffset AS StartH,
    p.EndHoursOffset AS EndH,
    d.Id AS DivId,
    d.Name AS DivName,
    d.ReportLine AS ReportLine
FROM dbo.Program p
LEFT JOIN dbo.ProgDiv pd ON pd.ProgId = p.Id
LEFT JOIN dbo.Division d ON d.Id = pd.DivId
WHERE """ + prog_where + """
ORDER BY p.Name, d.ReportLine, d.Name
"""
    for kind, sql in (('Involvement', org_sql), ('Division', div_sql), ('Program', prog_sql)):
        p = _dd()
        if numeric:
            p.AddValue('id', _i(qtext))
        else:
            safe = qtext.replace('%', '').replace('_', '').replace('[', '')
            p.AddValue('qlike', '%' + safe + '%')
        rows = _query(sql, p)
        if not rows:
            continue
        for r in rows:
            item_id = 0
            item_name = ''
            if kind == 'Involvement':
                item_id = _i(r.ItemId)
                item_name = _s(r.ItemName)
            elif kind == 'Division':
                item_id = _i(r.DivId)
                item_name = _s(r.DivName)
            else:
                item_id = _i(r.ProgId)
                item_name = _s(r.ProgName)
            if item_id <= 0:
                continue
            out.append({
                'kind': kind,
                'id': item_id,
                'name': item_name,
                'div_id': _i(r.DivId),
                'div_name': _s(r.DivName),
                'report_line': _i(r.ReportLine, -1),
                'prog_id': _i(r.ProgId),
                'prog_name': _s(r.ProgName),
                'rpt_group': _s(r.RptGroup),
                'start_h': _opt_num(r.StartH),
                'end_h': _opt_num(r.EndH),
            })
    return out


def _on_glance(rpt_group, report_line):
    return bool(_s(rpt_group)) and _i(report_line, -1) >= 0


# ---------------------------------------------------------------------------
# Average Week at a Glance math
# ---------------------------------------------------------------------------

def _link_matches(link, row, ids):
    scope = row.get('scope')
    if scope == 'orgs':
        return True
    if scope == 'divisions':
        return link.get('div_id') in ids
    if scope == 'programs':
        if link.get('prog_id') not in ids:
            return False
        if not _s(link.get('rpt_group')):
            return False
        if _i(link.get('report_line'), -1) < 0:
            return False
        return True
    return False


def _in_scope(meeting, row, ids):
    if not ids:
        return False
    scope = row.get('scope')
    if scope == 'orgs':
        return meeting.get('org_id') in ids
    for link in meeting.get('links') or []:
        if _link_matches(link, row, ids):
            return True
    return False


def _window_rank(cand):
    """Prefer a glance-report program, then the narrower window that still fits."""
    link = cand.get('link') or {}
    has = 1 if _s(link.get('rpt_group')) else 0
    span = float(cand.get('end_h')) - float(cand.get('start_h'))
    return (-has, span, _i(link.get('prog_id')), _i(link.get('div_id')))


def _candidate_windows(meeting, row, ids):
    """Hour windows that can claim this meeting. Blank program hours count as 0."""
    if row.get('start_hour') is not None and row.get('end_hour') is not None:
        return [{
            'start_h': float(row.get('start_hour')),
            'end_h': float(row.get('end_hour')),
            'source': 'row',
            'link': _display_link(meeting, row, ids),
        }]
    found = []
    glance = []
    for link in meeting.get('links') or []:
        if not _link_matches(link, row, ids):
            continue
        sh = link.get('start_h')
        eh = link.get('end_h')
        cand = {
            'start_h': 0.0 if sh is None else float(sh),
            'end_h': 0.0 if eh is None else float(eh),
            'source': 'program',
            'link': link,
        }
        found.append(cand)
        if _s(link.get('rpt_group')) and _i(link.get('report_line'), -1) >= 0:
            glance.append(cand)
    # An involvement can sit in extra divisions. For an involvement row, use the
    # glance-report windows when it has any, so a side division does not pull
    # weekday meetings into Sunday worship.
    if row.get('scope') == 'orgs' and glance:
        return glance
    if found:
        return found
    return [{
        'start_h': 0.0,
        'end_h': 0.0,
        'source': 'program',
        'link': None,
    }]


def _display_link(meeting, row, ids):
    qual = []
    for link in meeting.get('links') or []:
        if not _link_matches(link, row, ids):
            continue
        sh = link.get('start_h')
        eh = link.get('end_h')
        qual.append({
            'start_h': 0.0 if sh is None else float(sh),
            'end_h': 0.0 if eh is None else float(eh),
            'link': link,
        })
    if not qual:
        return None
    qual.sort(key=_window_rank)
    return qual[0].get('link')


def _hit_for_sunday(cands, when, sunday):
    hits = []
    for cand in cands or []:
        if _in_window(when, sunday, cand.get('start_h'), cand.get('end_h')):
            hits.append(cand)
    if not hits:
        return None
    hits.sort(key=_window_rank)
    return hits[0]


def _row_month(meetings, row, year, month, skip):
    """One cell: AWAG average for this row and calendar month."""
    first, nxt, last = _month_bounds(year, month)
    sundays = _sundays_in_month(first, last)
    ids = _id_map(row.get('ids'))
    start_dt = datetime.datetime(first.year, first.month, first.day)
    end_dt = datetime.datetime(nxt.year, nxt.month, nxt.day)
    prepared = []
    for meeting in meetings or []:
        if not _in_scope(meeting, row, ids):
            continue
        when = meeting.get('when')
        if when is None or when < start_dt or when >= end_dt:
            continue
        prepared.append((meeting, _candidate_windows(meeting, row, ids)))
    weeks = []
    used = {}
    multi = {}
    for sun in sundays:
        items = []
        for meeting, cands in prepared:
            hit = _hit_for_sunday(cands, meeting.get('when'), sun)
            if not hit:
                continue
            items.append({
                'meeting': meeting,
                'start_h': hit.get('start_h'),
                'end_h': hit.get('end_h'),
                'source': hit.get('source'),
                'link': hit.get('link'),
            })
        seen = {}
        uniq = []
        total = 0
        for item in items:
            mid = item['meeting']['id']
            if mid in seen:
                continue
            seen[mid] = True
            uniq.append(item)
            total += _i(item['meeting'].get('max'))
            if mid in used:
                multi[mid] = True
            used[mid] = True
        skipped = sun in (skip or {})
        included = (not skipped) and total > 0
        weeks.append({
            'sunday': sun,
            'total': total,
            'items': uniq,
            'skipped': skipped,
            'included': included,
        })
    included_totals = []
    zero_weeks = 0
    skipped_weeks = 0
    for week in weeks:
        if week['skipped']:
            skipped_weeks += 1
        elif week['included']:
            included_totals.append(week['total'])
        else:
            zero_weeks += 1
    avg = None
    if included_totals:
        avg = float(sum(included_totals)) / float(len(included_totals))
    excluded = []
    for meeting, cands in prepared:
        if meeting['id'] not in used:
            excluded.append(meeting)
    point_window = False
    outside_window = False
    if prepared and not included_totals and not used:
        outside_window = True
        point_window = True
        for meeting, cands in prepared:
            for cand in cands:
                if float(cand.get('end_h')) > float(cand.get('start_h')):
                    point_window = False
                    break
            if not point_window:
                break
    return {
        'year': year,
        'month': month,
        'avg': avg,
        'weeks_included': len(included_totals),
        'weeks_zero': zero_weeks,
        'weeks_skipped': skipped_weeks,
        'sum': sum(included_totals) if included_totals else 0,
        'weeks': weeks,
        'excluded': excluded,
        'scoped_count': len(prepared),
        'point_window': point_window,
        'outside_window': outside_window,
        'multi': multi,
    }


def _periods(year, month):
    return {
        'current': (year, month),
        'prev': _add_months(year, month, -1),
        'ly': _add_months(year, month, -12),
        'lly': _add_months(year, month, -24),
    }


def _bundle(cfg, year, month):
    periods = _periods(year, month)
    ranges = []
    for key in ('current', 'prev', 'ly', 'lly'):
        y, m = periods[key]
        first, nxt, last = _month_bounds(y, m)
        ranges.append((first, nxt))
    meetings = _fetch_meetings(cfg, ranges)
    skip, bad = _parse_skip((cfg or {}).get('skip_dates'))
    for item in bad:
        _note('Skip date not understood: ' + item)
    stats = {}
    for row in (cfg or {}).get('rows') or []:
        if not row.get('enabled'):
            continue
        key = row.get('key')
        stats[key] = {}
        if not _row_configured(row):
            continue
        for which in ('current', 'prev', 'ly', 'lly'):
            y, m = periods[which]
            cell = _row_month(meetings, row, y, m, skip)
            stats[key][which] = cell
            if which == 'current' and cell.get('point_window'):
                _note(
                    row.get('label') + ' has meetings in ' + _full_month(y, m)
                    + ', but the hour window is a single moment so they do not count. '
                    + 'Set the program start and end hours, or enter both hours on this row.'
                )
            elif which == 'current' and cell.get('outside_window'):
                _note(
                    row.get('label') + ' has meetings in ' + _full_month(y, m)
                    + ' that sit outside the Sunday hour window. Open the number to see them.'
                )
    return {'periods': periods, 'stats': stats, 'skip': skip}


def _cell_parts(cell):
    """Rounded average, or None when no weeks counted. Delta uses these."""
    if not cell or _i(cell.get('weeks_included')) <= 0 or cell.get('avg') is None:
        return None
    return _round_half_up(cell.get('avg'))


def _delta(a, b):
    if a is None or b is None:
        return None
    return int(a) - int(b)


def _pct_change(current, base):
    if current is None or base is None or int(base) == 0:
        return None
    return 100.0 * float(int(current) - int(base)) / float(int(base))


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def _na():
    return '<span class="er-na">&#8212;</span>'


def _signed(n, pct=False):
    if n is None:
        return _na()
    if pct:
        text = _fmt_pct(n)
        raw = float(n)
        up, down = 'census-pct-up', 'census-pct-down'
    else:
        num = int(n)
        text = _fmt_int(num)
        if num > 0:
            text = '+' + text
        raw = num
        up, down = 'delta-up', 'delta-down'
    if raw > 0:
        return '<span class="' + up + '">' + text + '</span>'
    if raw < 0:
        return '<span class="' + down + '">' + text + '</span>'
    return '<span class="delta-flat">' + text + '</span>'


def _href_report(year, month):
    return _script_path() + '?view=report&amp;month=' + _month_key(year, month)


def _href_drill(row_key, year, month, which):
    return (
        _script_path()
        + '?view=drill&amp;row=' + _url_enc(row_key)
        + '&amp;month=' + _month_key(year, month)
        + '&amp;which=' + which
        + '#drill-list'
    )


def _href_config(qtext=''):
    href = _script_path() + '?view=config'
    if qtext:
        href += '&amp;q=' + _url_enc(qtext)
    return href


def _glance_href(year, month, skip):
    first, nxt, last = _month_bounds(year, month)
    href = '/Reports/ChurchAttendance2?Dt1=' + _url_enc(_us_date(first))
    href += '&amp;Dt2=' + _url_enc(_us_date(last))
    days = []
    for sun in (skip or {}):
        if sun >= first and sun <= last:
            days.append(_us_date(sun))
    if days:
        href += '&amp;skipweeks=' + _url_enc(','.join(days))
    return href


def _num_cell(cell, href):
    shown = _cell_parts(cell)
    weeks = _i((cell or {}).get('weeks_included'))
    if shown is None:
        inner = '&#8212;'
        title = 'No weeks with attendance. Open to see what was left out.'
    else:
        inner = _fmt_int(shown)
        title = inner + ' average of ' + str(weeks) + ' week'
        if weeks != 1:
            title += 's'
    if not href:
        return '<td class="er-num" title="' + _html(title) + '">' + inner + '</td>'
    return (
        '<td class="er-num"><a href="' + href + '" title="' + _html(title) + '">'
        + inner + '</a></td>'
    )


def _month_picker(year, month, view):
    today = _today()
    opts = []
    y, m = today.year, today.month
    i = 0
    while i < 36:
        opts.append((y, m))
        y, m = _add_months(y, m, -1)
        i += 1
    have = False
    for oy, om in opts:
        if oy == year and om == month:
            have = True
    if not have:
        opts.insert(0, (year, month))
    prev_y, prev_m = _add_months(year, month, -1)
    next_y, next_m = _add_months(year, month, 1)
    html = '<form class="er-picker" method="get" action="' + _script_path() + '">'
    html += '<input type="hidden" name="view" value="' + _html(view) + '" />'
    html += '<a class="er-step" href="' + _href_tab(view, prev_y, prev_m) + '">Previous</a>'
    html += '<select name="month">'
    for oy, om in opts:
        sel = ''
        if oy == year and om == month:
            sel = ' selected'
        html += '<option value="' + _month_key(oy, om) + '"' + sel + '>'
        html += _html(_full_month(oy, om)) + '</option>'
    html += '</select>'
    html += '<button type="submit" class="er-btn">Show</button>'
    if (next_y, next_m) <= (today.year, today.month):
        html += '<a class="er-step" href="' + _href_tab(view, next_y, next_m) + '">Next</a>'
    html += '</form>'
    return html


def _href_tab(view, year, month):
    if view in ('finance', 'fdrill'):
        return _script_path() + '?view=finance&amp;month=' + _month_key(year, month)
    return _href_report(year, month)


def _tab_link(href, label, on):
    cls = 'er-tab'
    if on:
        cls += ' is-on'
    return '<a class="' + cls + '" href="' + href + '">' + label + '</a>'


def _toolbar(view, cfg, year, month, can_admin):
    picker = view
    if view == 'drill':
        picker = 'report'
    elif view == 'fdrill':
        picker = 'finance'
    elif view == 'config':
        picker = 'report'
    html = '<div class="er-tools">'
    html += _month_picker(year, month, picker)
    html += '<div class="er-tabs">'
    html += _tab_link(_href_report(year, month), 'Attendance', view in ('report', 'drill'))
    html += _tab_link(_href_tab('finance', year, month), 'Finance', view in ('finance', 'fdrill'))
    html += '</div>'
    html += '<div class="er-tools-right">'
    html += '<span class="role-pill">' + _html(_role_label()) + '</span>'
    if can_admin:
        html += _tab_link(_href_config(), 'Config', view == 'config')
    if view == 'config':
        refresh = _href_config(_form_val('q'))
    elif view == 'drill':
        refresh = _href_drill(_form_val('row'), year, month, _form_val('which') or 'current')
    elif view == 'fdrill':
        refresh = _fin_href(_form_val('metric'), year, month, _form_val('which') or 'current')
    elif view == 'finance':
        refresh = _href_tab('finance', year, month)
    else:
        refresh = _href_report(year, month)
    html += '<a class="er-tab" href="' + refresh + '&amp;refresh=1">Refresh</a>'
    html += '</div></div>'
    return html


def _banners(msg):
    html = ''
    if msg:
        html += '<div class="er-banner er-banner-ok">' + _html(msg) + '</div>'
    if _WARNINGS:
        html += '<div class="er-banner er-banner-bad"><strong>Something failed while reading the report.</strong><ul>'
        for item in _WARNINGS:
            html += '<li>' + _html(item) + '</li>'
        html += '</ul></div>'
    if _NOTES:
        html += '<div class="er-banner er-banner-note"><ul>'
        for item in _NOTES:
            html += '<li>' + _html(item) + '</li>'
        html += '</ul></div>'
    return html


def _view_denied():
    return (
        '<div class="er-banner er-banner-bad"><strong>No access.</strong> '
        'This report is for Admin, plus the roles named on Config '
        '(Staff and Elders until that list is changed).</div>'
    )


def _view_report(cfg, year, month, can_admin):
    bundle = _bundle(cfg, year, month)
    periods = bundle['periods']
    stats = bundle['stats']
    cur_y, cur_m = periods['current']
    prev_y, prev_m = periods['prev']
    ly_y, ly_m = periods['ly']
    lly_y, lly_m = periods['lly']
    html = '<header class="er-title">'
    html += '<h1>EXECUTIVE REPORT</h1>'
    html += '<p>Attendance Report for ' + _html(_full_month(year, month)) + '</p>'
    html += '</header>'
    today = _today()
    if (year, month) == (today.year, today.month):
        html += (
            '<p class="er-lead">' + _html(_full_month(year, month))
            + ' is still in progress. Sundays after today are not in the average yet.</p>'
        )
    html += '<div class="er-table-wrap"><table class="er-grid">'
    html += '<caption>Average Weekly Attendance</caption>'
    html += '<thead>'
    html += '<tr><th rowspan="2" class="er-corner"></th>'
    html += '<th colspan="3" class="er-grp er-grp-m">MONTH / MONTH</th>'
    html += '<th colspan="5" class="er-grp er-grp-y">YEAR / YEAR</th></tr>'
    html += '<tr>'
    headers = [
        (_mon_yy(cur_y, cur_m), 'This month'),
        (_mon_yy(prev_y, prev_m), 'Prior month'),
        ('&#916;LM', 'This month minus the prior month'),
        (_mon_yy(ly_y, ly_m), 'Same month last year'),
        ('&#916;LY', 'This month minus the same month last year'),
        ('%&#916;LY', 'Percent change from the same month last year. Blank when last year has no weeks.'),
        (_mon_yy(lly_y, lly_m), 'Same month two years ago'),
        ('&#916;LLY', 'This month minus the same month two years ago'),
    ]
    for label, tip in headers:
        html += '<th title="' + _html(tip) + '">' + label + '</th>'
    html += '</tr></thead><tbody>'
    any_row = False
    for row in cfg.get('rows') or []:
        if not row.get('enabled'):
            continue
        any_row = True
        key = row.get('key')
        configured = _row_configured(row)
        cells = (stats.get(key) or {}) if configured else {}
        cur = _cell_parts(cells.get('current'))
        prev = _cell_parts(cells.get('prev'))
        ly = _cell_parts(cells.get('ly'))
        lly = _cell_parts(cells.get('lly'))
        html += '<tr>'
        html += '<th class="er-label" scope="row">' + _html(row.get('label'))
        if not configured:
            html += '<span class="er-need">Needs '
            html += _html(_scope_word(row.get('scope')).lower())
            html += ' ids'
            if can_admin:
                html += ' · <a href="' + _href_config() + '">Set up</a>'
            html += '</span>'
        html += '</th>'
        if not configured:
            i = 0
            while i < 8:
                html += '<td class="er-num er-empty">' + _na() + '</td>'
                i += 1
        else:
            html += _num_cell(cells.get('current'), _href_drill(key, year, month, 'current'))
            html += _num_cell(cells.get('prev'), _href_drill(key, year, month, 'prev'))
            html += '<td class="er-num">' + _signed(_delta(cur, prev)) + '</td>'
            html += _num_cell(cells.get('ly'), _href_drill(key, year, month, 'ly'))
            html += '<td class="er-num">' + _signed(_delta(cur, ly)) + '</td>'
            html += '<td class="er-num">' + _signed(_pct_change(cur, ly), pct=True) + '</td>'
            html += _num_cell(cells.get('lly'), _href_drill(key, year, month, 'lly'))
            html += '<td class="er-num">' + _signed(_delta(cur, lly)) + '</td>'
        html += '</tr>'
    if not any_row:
        html += '<tr><td colspan="9" class="er-empty-row">No rows are turned on.</td></tr>'
    html += '</tbody></table></div>'
    html += '<p class="er-foot">Averages follow Average Week at a Glance. Each Sunday in the month '
    html += 'sums Meetings.MaxCount inside the program hour window. Weeks that sum to 0 are left out. '
    html += 'A dash means no weeks counted, not a zero, so the percent column stays blank instead of dividing by zero. '
    html += 'Open a number to see the involvements behind it. '
    html += '<a href="' + _glance_href(year, month, bundle.get('skip')) + '" target="_blank" rel="noopener">'
    html += 'Open Average Week at a Glance for ' + _html(_full_month(year, month)) + '</a>.</p>'
    return html


def _count_text(val):
    if val is None:
        return '&#8212;'
    return _html(_fmt_int(val))


def _org_rollup(cell):
    weeks_n = _i(cell.get('weeks_included'))
    if weeks_n <= 0:
        return ''
    by_org = {}
    order = []
    for week in cell.get('weeks') or []:
        if not week.get('included'):
            continue
        for item in week.get('items') or []:
            meeting = item.get('meeting') or {}
            oid = _i(meeting.get('org_id'))
            if oid not in by_org:
                by_org[oid] = {
                    'org_id': oid,
                    'org_name': meeting.get('org_name'),
                    'sum': 0,
                    'meetings': 0,
                    'weeks': {},
                    'divs': {},
                    'progs': {},
                }
                order.append(oid)
            rec = by_org[oid]
            rec['sum'] += _i(meeting.get('max'))
            rec['meetings'] += 1
            rec['weeks'][week.get('sunday')] = True
            link = item.get('link') or {}
            if _i(link.get('div_id')) > 0:
                rec['divs'][_s(link.get('div_name')) + ' (' + str(link.get('div_id')) + ')'] = True
            if _i(link.get('prog_id')) > 0:
                rec['progs'][_s(link.get('prog_name')) + ' (' + str(link.get('prog_id')) + ')'] = True
    rows = []
    for oid in order:
        rows.append(by_org[oid])
    rows.sort(key=lambda rec: -_i(rec.get('sum')))
    html = '<h3>What rolls up into the average</h3>'
    html += '<p class="er-lead">Part of average is that involvement&#8217;s MaxCount on the included weeks, divided by '
    html += str(weeks_n) + ' week'
    if weeks_n != 1:
        html += 's'
    html += '. Those parts add up to the average before rounding.</p>'
    html += '<div class="er-table-wrap"><table class="er-detail">'
    html += '<thead><tr><th>Involvement</th><th>Division</th><th>Program</th>'
    html += '<th>Weeks</th><th>Meetings</th><th>MaxCount sum</th><th>Part of average</th></tr></thead><tbody>'
    for rec in rows:
        divs = rec['divs'].keys()
        divs.sort()
        progs = rec['progs'].keys()
        progs.sort()
        share = float(rec['sum']) / float(weeks_n)
        html += '<tr>'
        html += '<td><a href="/Org/' + str(rec['org_id']) + '" target="_blank" rel="noopener">'
        html += _html(rec.get('org_name')) + '</a> <span class="er-id">#' + str(rec['org_id']) + '</span></td>'
        html += '<td>' + _html(', '.join(divs)) + '</td>'
        html += '<td>' + _html(', '.join(progs)) + '</td>'
        html += '<td class="er-num">' + str(len(rec['weeks'])) + '</td>'
        html += '<td class="er-num">' + str(rec['meetings']) + '</td>'
        html += '<td class="er-num">' + _html(_fmt_int(rec['sum'])) + '</td>'
        html += '<td class="er-num">' + _html(_fmt_1(share)) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _meeting_table(items, cap):
    html = '<table class="er-detail"><thead><tr>'
    html += '<th>When</th><th>Involvement</th><th>Division</th><th>Program</th>'
    html += '<th title="Counted by Average Week at a Glance">MaxCount</th>'
    html += '<th>Head count</th><th>Recorded</th><th>Did not meet</th></tr></thead><tbody>'
    shown = 0
    extra = 0
    for item in items:
        if shown >= cap:
            extra += 1
            continue
        shown += 1
        meeting = item.get('meeting') or item
        link = item.get('link') or {}
        if 'meeting' not in item and 'org_id' in item:
            meeting = item
            link = {}
        html += '<tr>'
        mid = _i(meeting.get('id'))
        html += '<td><a href="/Meeting/' + str(mid) + '" target="_blank" rel="noopener">'
        html += _html(_fmt_when(meeting.get('when'))) + '</a></td>'
        oid = _i(meeting.get('org_id'))
        html += '<td><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
        html += _html(meeting.get('org_name')) + '</a> <span class="er-id">#' + str(oid) + '</span></td>'
        if _i(link.get('div_id')) > 0:
            html += '<td>' + _html(link.get('div_name')) + ' <span class="er-id">#' + str(link.get('div_id')) + '</span></td>'
        else:
            html += '<td>' + _na() + '</td>'
        if _i(link.get('prog_id')) > 0:
            html += '<td>' + _html(link.get('prog_name')) + ' <span class="er-id">#' + str(link.get('prog_id')) + '</span></td>'
        else:
            html += '<td>' + _na() + '</td>'
        html += '<td class="er-num">' + _html(_fmt_int(_i(meeting.get('max')))) + '</td>'
        html += '<td class="er-num">' + _count_text(meeting.get('head')) + '</td>'
        html += '<td class="er-num">' + _count_text(meeting.get('present')) + '</td>'
        html += '<td>' + ('Yes' if meeting.get('dnm') else '') + '</td>'
        html += '</tr>'
    html += '</tbody></table>'
    if extra:
        html += '<p class="er-lead">' + str(extra) + ' more meetings are in the week total and not listed.</p>'
    return html


def _view_drill(cfg, year, month, can_admin):
    which = _s(_form_val('which')).lower()
    if which not in ('current', 'prev', 'ly', 'lly'):
        which = 'current'
    row = _find_row(cfg, _form_val('row'))
    if not row or not row.get('enabled'):
        return '<div class="er-banner er-banner-bad">That row is not on the report.</div>'
    y, m = _which_month(year, month, which)
    html = '<p class="er-back"><a href="' + _href_report(year, month) + '">&#8592; Attendance report</a></p>'
    html += '<header class="er-title"><h1>' + _html(row.get('label')) + '</h1>'
    html += '<p>' + _html(_full_month(y, m)) + '</p></header>'
    if which == 'prev':
        html += '<p class="er-lead">Prior month on the ' + _html(_full_month(year, month)) + ' report.</p>'
    elif which == 'ly':
        html += '<p class="er-lead">Same month last year, compared with ' + _html(_full_month(year, month)) + '.</p>'
    elif which == 'lly':
        html += '<p class="er-lead">Same month two years ago, compared with ' + _html(_full_month(year, month)) + '.</p>'
    if not _row_configured(row):
        html += '<div class="er-banner er-banner-note">This row has no '
        html += _html(_scope_word(row.get('scope')).lower()) + ' ids yet.'
        if can_admin:
            html += ' <a href="' + _href_config() + '">Set them on Config</a>.'
        html += '</div>'
        return html
    bundle = _bundle(cfg, year, month)
    cell = ((bundle.get('stats') or {}).get(row.get('key')) or {}).get(which)
    if not cell:
        cell = _row_month([], row, y, m, bundle.get('skip'))
    shown = _cell_parts(cell)
    weeks_n = _i(cell.get('weeks_included'))
    html += '<div class="er-stats">'
    html += '<div><span>Average</span><strong>'
    html += _fmt_int(shown) if shown is not None else '&#8212;'
    html += '</strong></div>'
    html += '<div><span>Weeks included</span><strong>' + str(weeks_n) + '</strong></div>'
    html += '<div><span>Weeks with no attendance</span><strong>' + str(_i(cell.get('weeks_zero'))) + '</strong></div>'
    html += '<div><span>Weeks skipped</span><strong>' + str(_i(cell.get('weeks_skipped'))) + '</strong></div>'
    html += '<div><span>Sum of included weeks</span><strong>' + _html(_fmt_int(_i(cell.get('sum')))) + '</strong></div>'
    html += '</div>'
    if shown is not None and weeks_n:
        html += '<p class="er-lead">Average = ' + _html(_fmt_int(_i(cell.get('sum'))))
        html += ' / ' + str(weeks_n) + ' = ' + _html(_fmt_1(cell.get('avg')))
        html += ', shown as ' + _html(_fmt_int(shown)) + '.</p>'
    html += '<p class="er-lead">Scope: ' + _html(_scope_word(row.get('scope')))
    html += ' ' + _html(row.get('ids') or 'none') + '.'
    if row.get('start_hour') is not None and row.get('end_hour') is not None:
        html += ' Hour window override: ' + _html(_window_label(row.get('start_hour'), row.get('end_hour'))) + '.'
    else:
        html += ' Hour window comes from the program, the same fields Average Week at a Glance uses.'
    html += ' MaxCount is the meeting total on that report (the greater of head count and recorded attendance).'
    html += '</p>'
    if cell.get('multi'):
        html += '<p class="er-lead">A meeting fell in two Sunday windows. It is counted in each week, which is what the glance report does when the hour windows overlap.</p>'
    html += _org_rollup(cell)
    html += '<h3>Weeks</h3>'
    for week in cell.get('weeks') or []:
        sun = week.get('sunday')
        html += '<details class="er-week"><summary>' + _html(_fmt_day(sun))
        if week.get('skipped'):
            html += ' · skipped on Config'
        elif week.get('included'):
            html += ' · ' + _html(_fmt_int(week.get('total'))) + ' · in the average'
        else:
            html += ' · no attendance · left out'
        html += ' · ' + str(len(week.get('items') or [])) + ' meetings</summary>'
        if week.get('items'):
            sample = week['items'][0]
            html += '<p class="er-lead">Window: ' + _html(_window_label(sample.get('start_h'), sample.get('end_h')))
            if sample.get('source') == 'row':
                html += ' (row override)'
            elif sample.get('link'):
                html += ' (program ' + _html((sample.get('link') or {}).get('prog_name')) + ')'
            html += '</p>'
            html += _meeting_table(week.get('items'), 300)
        html += '</details>'
    excluded = cell.get('excluded') or []
    if excluded:
        html += '<h3>Meetings in the month that did not fall in a Sunday window</h3>'
        html += '<p class="er-lead">These have a MaxCount, and they match this row, but the program hour window did not claim them. They are not in the average.</p>'
        wrapped = []
        ids = _id_map(row.get('ids'))
        for meeting in excluded:
            cands = _candidate_windows(meeting, row, ids)
            cands.sort(key=_window_rank)
            shown = cands[0]
            wrapped.append({
                'meeting': meeting,
                'link': shown.get('link'),
                'start_h': shown.get('start_h'),
                'end_h': shown.get('end_h'),
            })
        html += _meeting_table(wrapped, 100)
    elif _i(cell.get('scoped_count')) == 0:
        html += '<p class="er-lead">No meetings with a MaxCount matched this row during ' + _html(_full_month(y, m)) + '.</p>'
    html += '<p class="er-foot"><a href="' + _glance_href(y, m, bundle.get('skip')) + '" target="_blank" rel="noopener">'
    html += 'Open Average Week at a Glance for ' + _html(_full_month(y, m)) + '</a></p>'
    return html


def _hour_input(val):
    if val is None:
        return ''
    try:
        f = float(val)
    except:
        return ''
    if abs(f - int(f)) < 0.0001:
        return str(int(f))
    return str(round(f, 2))


def _used_by(cfg):
    out = {'orgs': {}, 'divisions': {}, 'programs': {}}
    for row in (cfg or {}).get('rows') or []:
        scope = row.get('scope')
        if scope not in out:
            continue
        label = row.get('label') or row.get('key')
        bucket = out[scope]
        for n in _parse_id_list(row.get('ids')):
            names = bucket.get(n)
            if names is None:
                names = []
                bucket[n] = names
            if label not in names:
                names.append(label)
    return out


def _used_text(used, scope, item_id):
    names = ((used or {}).get(scope) or {}).get(item_id) or []
    if not names:
        return ''
    return ', '.join(names)


def _view_config(cfg, qtext):
    html = '<header class="er-title"><h1>Config</h1>'
    html += '<p>Admin only. Saved as Special Content text <code>' + _html(CONFIG_CONTENT_NAME) + '</code>.</p></header>'
    html += '<div class="er-card"><h2>What to connect</h2>'
    html += '<p>Each row is one line on the report. The number is the Average Week at a Glance average for that month.</p>'
    html += '<ul>'
    html += '<li><strong>Faith Kids, Faith Littles, Awana, and Students need division ids.</strong> '
    html += 'A division keeps counting when a new involvement is created next ministry year. '
    html += 'This year&#8217;s class list, and registration involvements, will not produce last year.</li>'
    html += '<li><strong>In Person and Online need involvement ids.</strong> '
    html += 'The weekly worship widget uses <strong>35</strong> (in person, 9:00 and 11:00) and <strong>466</strong> (online). '
    html += 'Those defaults are filled in below. Confirm them against the glance report. '
    html += 'If worship is a whole division on that report, switch the row to Division and clear the involvement id.</li>'
    html += '<li><strong>Do not use volunteer or registration involvements</strong> for these rows. '
    html += 'Faith Littles volunteers (582) and Awana registration are not the attendance rollup.</li>'
    html += '<li><strong>Program 1112 is all of Next Generation.</strong> Putting it on Students also pulls Kids and Awana when those divisions are on the glance report.</li>'
    html += '<li><strong>Leave hours blank</strong> unless this row should differ from its program. '
    html += 'Blank program hours count as 0, and then only a meeting at Sunday midnight is included. '
    html += 'If one involvement sits on two glance-report divisions, a meeting counts when either window contains it. '
    html += 'The drilldown names that window. Fill in both hours here to force a single window.</li>'
    html += '</ul>'
    html += '<p>The list at the bottom is every division Average Week at a Glance already includes. Paste the division id onto the matching row.</p></div>'
    html += '<form method="post" action="' + _script_path() + '" class="er-form">'
    html += '<input type="hidden" name="view" value="config" />'
    html += '<div class="er-card"><h2>Who can open the report</h2>'
    html += '<p class="er-lead">The first line of the script is the gate: Access, Admin, Staff, Elders, or Finance. '
    html += 'Giving numbers also require Finance. Config is Admin only.</p>'
    html += '<label>Sundays to skip <input type="text" name="skip_dates" value="' + _html(cfg.get('skip_dates')) + '" placeholder="11/23/2026, 12/25/2026" /></label>'
    html += '<p class="er-lead">Any date snaps to that week&#8217;s Sunday and is left out of the average. Same idea as Skip Dates on Average Week at a Glance.</p></div>'
    html += '<div class="er-card"><h2>Rows</h2>'
    html += '<input type="hidden" name="row_count" value="' + str(len(cfg.get('rows') or [])) + '" />'
    idx = 0
    for row in cfg.get('rows') or []:
        html += '<fieldset class="er-row"><legend>' + _html(row.get('label')) + '</legend>'
        html += '<input type="hidden" name="row_key_' + str(idx) + '" value="' + _html(row.get('key')) + '" />'
        html += '<label>Name <input type="text" name="row_label_' + str(idx) + '" value="' + _html(row.get('label')) + '" /></label>'
        html += '<label>Counts by <select name="row_scope_' + str(idx) + '">'
        for scope, text in (('divisions', 'Division ids'), ('orgs', 'Involvement ids'), ('programs', 'Program ids')):
            sel = ''
            if row.get('scope') == scope:
                sel = ' selected'
            html += '<option value="' + scope + '"' + sel + '>' + text + '</option>'
        html += '</select></label>'
        html += '<label>Ids <input type="text" name="row_ids_' + str(idx) + '" value="' + _html(row.get('ids')) + '" placeholder="12, 18" /></label>'
        html += '<label>Start hour <input type="text" name="row_start_' + str(idx) + '" value="' + _html(_hour_input(row.get('start_hour'))) + '" placeholder="program" /></label>'
        html += '<label>End hour <input type="text" name="row_end_' + str(idx) + '" value="' + _html(_hour_input(row.get('end_hour'))) + '" placeholder="program" /></label>'
        on = ''
        if row.get('enabled'):
            on = ' checked'
        html += '<label class="er-check"><input type="checkbox" name="row_on_' + str(idx) + '" value="1"' + on + ' /> Show on the report</label>'
        html += '<label class="er-check"><input type="checkbox" name="row_remove_' + str(idx) + '" value="1" /> Remove on save</label>'
        html += '</fieldset>'
        idx += 1
    html += '</div>'
    html += _finance_config_html(cfg)
    html += '<div class="er-actions">'
    html += '<button type="submit" class="er-btn" name="action" value="save_config">Save config</button>'
    if len(cfg.get('rows') or []) < MAX_ROWS:
        html += '<button type="submit" class="er-btn er-btn-quiet" name="action" value="add_row">Add row</button>'
    html += '</div></form>'

    html += '<div class="er-card"><h2>Find a program, division, or involvement</h2>'
    html += '<form method="get" action="' + _script_path() + '" class="er-finder">'
    html += '<input type="hidden" name="view" value="config" />'
    html += '<input type="search" name="q" value="' + _html(qtext) + '" placeholder="Faith Kids, Awana, or 35" />'
    html += '<button type="submit" class="btn-primary">Find</button></form>'
    if qtext:
        html += '<div id="er-config-search" class="er-tile" data-tile="config_search" data-q="' + _html(qtext) + '">'
        html += '<p class="empty-state">Loading…</p></div>'
    html += '</div>'

    html += '<div id="er-config-catalog" class="er-tile" data-tile="config_catalog"><p class="empty-state">Loading the glance list…</p></div>'
    html += _raw_config_block(CONFIG_CONTENT_NAME, (cfg or {}).get('_raw') or '')
    return html


def _config_search_html(cfg, qtext):
    used = _used_by(cfg)
    found = _search(qtext)
    if not found:
        return '<p class="empty-state">Nothing matched.</p>'
    return _result_table(found, used)


def _config_catalog_html(cfg):
    used = _used_by(cfg)
    html = '<div class="vbs-card"><h3>Already on Average Week at a Glance</h3>'
    html += '<p class="meta-line">Program report group is set, and the division report line is 0 or higher. '
    html += 'Meetings are a count of MaxCount &gt; 0 over the last 15 months.</p>'
    catalog = _catalog()
    if not catalog:
        html += '<p class="empty-state">No divisions are on the glance report. Set a Report Group on the program and a Report Line on the division, or pin involvement ids on the rows above.</p></div>'
        return html
    since = _today() - datetime.timedelta(days=450)
    org_counts, meet_counts = _div_stats(since)
    html += '<div class="table-scroll"><table class="er-detail people-table"><thead><tr>'
    html += '<th>Program</th><th>Division</th><th>Report line</th><th>Report group</th>'
    html += '<th>Hour window</th><th>Involvements</th><th>Meetings</th><th>Used by</th>'
    html += '</tr></thead><tbody>'
    for item in catalog:
        html += '<tr>'
        html += '<td>' + _html(item.get('prog_name')) + ' <span class="er-id">#' + str(item.get('prog_id')) + '</span></td>'
        html += '<td>' + _html(item.get('div_name')) + ' <span class="er-id">#' + str(item.get('div_id')) + '</span></td>'
        html += '<td class="er-num">' + str(item.get('report_line')) + '</td>'
        html += '<td>' + _html(item.get('rpt_group')) + '</td>'
        html += '<td>' + _html(_window_label(item.get('start_h'), item.get('end_h'))) + '</td>'
        html += '<td class="er-num">' + str(org_counts.get(item.get('div_id'), 0)) + '</td>'
        html += '<td class="er-num">' + str(meet_counts.get(item.get('div_id'), 0)) + '</td>'
        html += '<td>' + _html(_used_text(used, 'divisions', item.get('div_id'))) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div></div>'
    return html


def _raw_config_block(name, raw):
    """Read-only copy of the config file as stored. Config is already Admin-only."""
    html = '<div class="er-card"><h2>Raw file contents</h2>'
    html += '<p class="er-lead">Readonly view of Special Content Text <code>' + _html(name) + '</code>'
    if raw:
        html += ' · ' + str(len(raw)) + ' characters. The file as stored. Edit with the form above.</p>'
        shown = raw.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        html += '<textarea readonly rows="18" style="width:100%;box-sizing:border-box;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;padding:10px;border:1px solid #e4e2d6;border-radius:8px;background:#0f172a;color:#e2e8f0">' + shown + '</textarea>'
    else:
        html += '.</p><p class="er-lead">No body found. Save the form above to create the file.</p>'
    html += '</div>'
    return html


def _result_table(found, used):
    html = '<div class="er-table-wrap"><table class="er-detail"><thead><tr>'
    html += '<th>Kind</th><th>Id</th><th>Name</th><th>Program</th><th>Division</th>'
    html += '<th>On glance report</th><th>Hour window</th><th>Used by</th>'
    html += '</tr></thead><tbody>'
    for item in found:
        kind = item.get('kind')
        scope = 'orgs'
        if kind == 'Division':
            scope = 'divisions'
        elif kind == 'Program':
            scope = 'programs'
        on = _on_glance(item.get('rpt_group'), item.get('report_line'))
        html += '<tr>'
        html += '<td>' + _html(kind) + '</td>'
        html += '<td class="er-num">' + str(item.get('id')) + '</td>'
        html += '<td>' + _html(item.get('name')) + '</td>'
        if _i(item.get('prog_id')) > 0:
            html += '<td>' + _html(item.get('prog_name')) + ' <span class="er-id">#' + str(item.get('prog_id')) + '</span></td>'
        else:
            html += '<td>' + _na() + '</td>'
        if _i(item.get('div_id')) > 0:
            line = item.get('report_line')
            html += '<td>' + _html(item.get('div_name')) + ' <span class="er-id">#' + str(item.get('div_id')) + '</span>'
            if line is not None and _i(line, -1) >= 0:
                html += ' line ' + str(_i(line))
            html += '</td>'
        else:
            html += '<td>' + _na() + '</td>'
        html += '<td>' + ('Yes' if on else 'No') + '</td>'
        html += '<td>' + _html(_window_label(item.get('start_h'), item.get('end_h'))) + '</td>'
        html += '<td>' + _html(_used_text(used, scope, item.get('id'))) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


# ---------------------------------------------------------------------------
# Finance
# Giving comes from Contribution. Budget, expenses, and the building project
# are typed on Config. TouchPoint does not store the operating budget.
# ---------------------------------------------------------------------------

_FUND_CACHE = {}

FREQ_NAME = {
    1: 'Weekly',
    2: 'Every two weeks',
    3: 'Twice a month',
    4: 'Monthly',
    5: 'Quarterly',
    6: 'Yearly',
}

FIN_METRICS = ('operating', 'general', 'reach', 'units', 'new', 'cancel')


def _monthly_equiv(amount, type_id):
    """Turn a recurring gift into an estimated monthly amount."""
    try:
        amt = float(amount)
    except:
        amt = 0.0
    kind = _i(type_id)
    if kind == 1:
        return amt * 52.0 / 12.0
    if kind == 2:
        return amt * 26.0 / 12.0
    if kind == 3:
        return amt * 2.0
    if kind == 5:
        return amt / 3.0
    if kind == 6:
        return amt / 12.0
    return amt


def _parse_money(text):
    s = _s(text).replace('$', '').replace(',', '').replace(' ', '')
    if len(s) >= 2 and s[0] == '(' and s[-1] == ')':
        s = '-' + s[1:-1]
    return _opt_num(s)


def _money_input(val):
    n = _parse_money(val)
    if n is None:
        return ''
    cents = _round_half_up(float(n) * 100.0)
    sign = ''
    if cents < 0:
        sign = '-'
        cents = -cents
    whole = int(cents) // 100
    frac = int(cents) % 100
    if frac == 0:
        return sign + str(whole)
    return sign + str(whole) + '.' + ('%02d' % frac)


def _fmt_money(n):
    if n is None:
        return ''
    try:
        x = float(n)
    except:
        return ''
    cents = _round_half_up(abs(x) * 100.0)
    neg = x < 0 and cents != 0
    whole = int(cents) // 100
    frac = int(cents) % 100
    text = '$' + _fmt_int(whole) + '.' + ('%02d' % frac)
    if neg:
        return '(' + text + ')'
    return text


def _fy_start(year, month, start_month):
    start_month = _i(start_month, 7)
    if start_month < 1 or start_month > 12:
        start_month = 7
    if month >= start_month:
        return year, start_month
    return year - 1, start_month


def _fy_label(start_year):
    return str(start_year) + '-' + ('%02d' % ((start_year + 1) % 100))


def _fy_window(year, month, start_month, years_ago):
    """Fiscal YTD: fiscal start through the same month, shifted by years_ago."""
    sy, sm = _fy_start(year, month, start_month)
    sy = sy - _i(years_ago)
    end_y, end_m = _add_months(year, month, -12 * _i(years_ago))
    nxt_y, nxt_m = _add_months(end_y, end_m, 1)
    return datetime.date(sy, sm, 1), datetime.date(nxt_y, nxt_m, 1)


def _months_elapsed(year, month, start_month):
    sy, sm = _fy_start(year, month, start_month)
    return (year - sy) * 12 + (month - sm) + 1


def _parse_year_month(text):
    s = _s(text)
    if len(s) >= 7 and s[4] == '-':
        yy = _i(s[0:4], 0)
        mm = _i(s[5:7], 0)
        if 2000 <= yy <= 2100 and 1 <= mm <= 12:
            return yy, mm
    d = _parse_date_only(s)
    if d:
        return d.year, d.month
    return None, None


def _parse_expenses(text):
    """Lines of 'YYYY-MM amount'. Returns (map, bad lines)."""
    found = {}
    bad = []
    for line in _s(text).replace('\r', '\n').split('\n'):
        line = line.strip()
        if not line or line[0] == '#':
            continue
        parts = line.split()
        if len(parts) < 2:
            bad.append(line)
            continue
        yy, mm = _parse_year_month(parts[0])
        amt = _parse_money(parts[1])
        if yy is None or amt is None:
            bad.append(line)
            continue
        found[(yy, mm)] = float(amt)
    return found, bad


def _expense_window(exp_map, start, end):
    """Sum entered months. None when any month in the window is missing."""
    total = 0.0
    missing = []
    y, m = start.year, start.month
    while datetime.date(y, m, 1) < end:
        if (y, m) in (exp_map or {}):
            total += float(exp_map[(y, m)])
        else:
            missing.append((y, m))
        y, m = _add_months(y, m, 1)
    if missing:
        return None, missing
    return total, []


def _normalize_finance(raw):
    base = _default_finance()
    raw = raw or {}
    if not isinstance(raw, dict):
        raw = _as_dict(raw) or {}
    for key in base.keys():
        if key in raw and raw.get(key) is not None:
            base[key] = raw.get(key)
    month = _i(base.get('fy_start_month'), 7)
    if month < 1 or month > 12:
        month = 7
    base['fy_start_month'] = month
    base['general_fund_set'] = _s(base.get('general_fund_set'))
    for key in ('general_fund_ids', 'operating_fund_ids', 'reach_fund_ids'):
        base[key] = ', '.join([str(n) for n in _parse_id_list(base.get(key))])
    for key in (
        'monthly_budget_income', 'monthly_budget_expense',
        'project_budget', 'project_expenses', 'project_remaining',
        'loan_balance', 'scenario_1_amount', 'scenario_2_amount', 'scenario_3_amount',
    ):
        base[key] = _money_input(base.get(key))
    base['campaign_start'] = _s(base.get('campaign_start'))
    base['loan_as_of'] = _s(base.get('loan_as_of'))
    base['expense_lines'] = _s(base.get('expense_lines'))
    labels = (
        ('scenario_1_label', 'Est. 1: As Is'),
        ('scenario_2_label', 'Est. 2: 80%'),
        ('scenario_3_label', 'Est. 3: Catch up'),
    )
    for key, fallback in labels:
        base[key] = (_s(base.get(key)) or fallback)[:40]
    return base


def _finance_from_form():
    raw = _default_finance()
    raw['fy_start_month'] = _form_val('fin_fy_start_month')
    raw['general_fund_set'] = _form_val('fin_general_fund_set')
    raw['general_fund_ids'] = _form_val('fin_general_fund_ids')
    raw['operating_fund_ids'] = _form_val('fin_operating_fund_ids')
    raw['reach_fund_ids'] = _form_val('fin_reach_fund_ids')
    raw['campaign_start'] = _form_val('fin_campaign_start')
    raw['monthly_budget_income'] = _form_val('fin_monthly_budget_income')
    raw['monthly_budget_expense'] = _form_val('fin_monthly_budget_expense')
    raw['expense_lines'] = _form_val('fin_expense_lines')
    raw['project_budget'] = _form_val('fin_project_budget')
    raw['project_expenses'] = _form_val('fin_project_expenses')
    raw['project_remaining'] = _form_val('fin_project_remaining')
    raw['loan_balance'] = _form_val('fin_loan_balance')
    raw['loan_as_of'] = _form_val('fin_loan_as_of')
    raw['scenario_1_label'] = _form_val('fin_scenario_1_label')
    raw['scenario_1_amount'] = _form_val('fin_scenario_1_amount')
    raw['scenario_2_label'] = _form_val('fin_scenario_2_label')
    raw['scenario_2_amount'] = _form_val('fin_scenario_2_amount')
    raw['scenario_3_label'] = _form_val('fin_scenario_3_label')
    raw['scenario_3_amount'] = _form_val('fin_scenario_3_amount')
    return _normalize_finance(raw)


def _same_ids(left, right):
    if len(left or []) != len(right or []):
        return False
    seen = {}
    for n in left or []:
        seen[n] = True
    for n in right or []:
        if n not in seen:
            return False
    return True


def _fund_set_ids(name):
    key = _s(name).lower()
    if not key:
        return []
    if key in _FUND_CACHE:
        return list(_FUND_CACHE[key])
    sql = """
SELECT DISTINCT fsf.FundId AS FundId
FROM dbo.FundSets fs
INNER JOIN dbo.FundSetFunds fsf ON fsf.FundSetId = fs.FundSetId
WHERE fs.Description = @name
"""
    p = _dd()
    p.AddValue('name', _s(name))
    rows = _query(sql, p)
    ids = []
    if rows:
        for r in rows:
            n = _i(r.FundId)
            if n > 0:
                ids.append(n)
    _FUND_CACHE[key] = ids
    return list(ids)


def _resolved_funds(cfg):
    fin = _normalize_finance((cfg or {}).get('finance'))
    seen = {}
    general = []
    for n in _fund_set_ids(fin.get('general_fund_set')) + _parse_id_list(fin.get('general_fund_ids')):
        if n > 0 and n not in seen:
            seen[n] = True
            general.append(n)
    operating = list(general)
    op_seen = {}
    for n in operating:
        op_seen[n] = True
    for n in _parse_id_list(fin.get('operating_fund_ids')):
        if n > 0 and n not in op_seen:
            op_seen[n] = True
            operating.append(n)
    reach = _parse_id_list(fin.get('reach_fund_ids'))
    return general, operating, reach


def _fund_names(ids):
    ids = [n for n in (ids or []) if _i(n) > 0]
    if not ids:
        return {}
    frag, names = _sql_in_int(ids, 'fn')
    p = _dd()
    _bind_ids(p, names)
    rows = _query(
        'SELECT f.FundId AS FundId, f.FundName AS FundName '
        'FROM dbo.ContributionFund f WHERE f.FundId IN (' + frag + ')',
        p,
    )
    out = {}
    for r in rows or []:
        out[_i(r.FundId)] = _s(r.FundName)
    return out


def _fund_phrase(ids, names):
    if not ids:
        return 'none yet'
    bits = []
    for n in ids:
        bits.append((_s((names or {}).get(n)) or 'Fund') + ' #' + str(n))
    return ', '.join(bits)


def _gift_filter(frag):
    return """
c.ContributionStatusId = 0
AND c.ContributionTypeId NOT IN (6, 7, 8, 99)
AND c.FundId IN (""" + frag + """)
"""


def _monthly_totals(fund_ids, start, end):
    if not fund_ids or start is None or end is None:
        return None
    frag, names = _sql_in_int(fund_ids, 'mf')
    if frag == 'NULL':
        return None
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT
    YEAR(c.ContributionDate) AS Yr,
    MONTH(c.ContributionDate) AS Mo,
    SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) AS Amt,
    COUNT(*) AS Gifts,
    COUNT(DISTINCT ISNULL(c.SoftCreditPeopleId, c.PeopleId)) AS Givers
FROM dbo.Contribution c
WHERE """ + _gift_filter(frag) + """
AND c.ContributionDate >= @d1
AND c.ContributionDate < @d2
GROUP BY YEAR(c.ContributionDate), MONTH(c.ContributionDate)
"""
    rows = _query(sql, p)
    if rows is None:
        return None
    out = {}
    for r in rows:
        out[(_i(r.Yr), _i(r.Mo))] = {
            'amt': float(_opt_num(r.Amt) or 0),
            'gifts': _i(r.Gifts),
            'givers': _i(r.Givers),
        }
    return out


def _campaign_total(fund_ids, end, start):
    if not fund_ids or end is None:
        return None
    frag, names = _sql_in_int(fund_ids, 'cf')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d2', _ymd(end))
    start_sql = ''
    if start is not None:
        start_sql = 'AND c.ContributionDate >= @d1'
        p.AddValue('d1', _ymd(start))
    sql = """
SELECT
    SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) AS Amt,
    COUNT(*) AS Gifts,
    COUNT(DISTINCT ISNULL(c.SoftCreditPeopleId, c.PeopleId)) AS Givers
FROM dbo.Contribution c
WHERE """ + _gift_filter(frag) + """
AND c.ContributionDate < @d2
""" + start_sql
    rows = _query(sql, p)
    if not rows:
        return None
    r = rows[0]
    return {
        'amt': float(_opt_num(r.Amt) or 0),
        'gifts': _i(r.Gifts),
        'givers': _i(r.Givers),
    }


def _new_giver_map(fund_ids, start, end):
    # First gift ever, so this looks at every recorded gift to these funds,
    # not only gifts inside the comparison span.
    if not fund_ids:
        return None
    frag, names = _sql_in_int(fund_ids, 'ng')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT
    ISNULL(c.SoftCreditPeopleId, c.PeopleId) AS PeopleId,
    MIN(c.ContributionDate) AS FirstGift
FROM dbo.Contribution c
WHERE """ + _gift_filter(frag) + """
AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) > 0
GROUP BY ISNULL(c.SoftCreditPeopleId, c.PeopleId)
HAVING MIN(c.ContributionDate) >= @d1 AND MIN(c.ContributionDate) < @d2
"""
    rows = _query(sql, p)
    if rows is None:
        return None
    out = {}
    for r in rows:
        when = _as_dt(r.FirstGift)
        if when is None:
            continue
        key = (when.year, when.month)
        out[key] = out.get(key, 0) + 1
    return out


def _cancelled_map(fund_ids, start, end):
    """Schedules whose EndDate falls in the span. One schedule is one unit."""
    if not fund_ids:
        return None
    frag, names = _sql_in_int(fund_ids, 'cx')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT
    sg.ScheduledGiftId AS ScheduledGiftId,
    sg.PeopleId AS PeopleId,
    sg.ScheduledGiftTypeId AS ScheduledGiftTypeId,
    sg.EndDate AS EndDate,
    sga.FundId AS FundId,
    sga.Amount AS Amount,
    f.FundName AS FundName,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName
FROM dbo.ScheduledGift sg
INNER JOIN dbo.ScheduledGiftAmount sga ON sga.ScheduledGiftId = sg.ScheduledGiftId
INNER JOIN dbo.ContributionFund f ON f.FundId = sga.FundId
LEFT JOIN dbo.People pe ON pe.PeopleId = sg.PeopleId
WHERE ISNULL(sg.IsPledge, 0) = 0
AND sg.EndDate >= @d1
AND sg.EndDate < @d2
AND sga.FundId IN (""" + frag + """)
"""
    rows = _query(sql, p)
    if rows is None:
        return None
    schedules = {}
    order = []
    for r in rows:
        sid = _s(r.ScheduledGiftId)
        if not sid:
            continue
        when = _as_dt(r.EndDate)
        if when is None:
            continue
        rec = schedules.get(sid)
        if rec is None:
            rec = {
                'id': sid,
                'people_id': _i(r.PeopleId),
                'name': _s(r.PersonName),
                'freq': _i(r.ScheduledGiftTypeId),
                'when': when,
                'monthly': 0.0,
                'funds': [],
            }
            schedules[sid] = rec
            order.append(sid)
        amt = float(_opt_num(r.Amount) or 0)
        rec['monthly'] += _monthly_equiv(amt, rec['freq'])
        label = (_s(r.FundName) or 'Fund') + ' #' + str(_i(r.FundId))
        if label not in rec['funds']:
            rec['funds'].append(label)
    out = {}
    for sid in order:
        rec = schedules[sid]
        key = (rec['when'].year, rec['when'].month)
        bucket = out.get(key)
        if bucket is None:
            bucket = {'units': 0, 'monthly': 0.0, 'rows': []}
            out[key] = bucket
        bucket['units'] += 1
        bucket['monthly'] += rec['monthly']
        bucket['rows'].append(rec)
    return out


def _month_amount(monthly, year, month):
    if monthly is None:
        return None
    rec = monthly.get((year, month))
    if not rec:
        return 0.0
    return float(rec.get('amt') or 0)


def _month_givers(monthly, year, month):
    if monthly is None:
        return None
    rec = monthly.get((year, month))
    if not rec:
        return 0
    return _i(rec.get('givers'))


def _window_amount(monthly, start, end):
    if monthly is None or start is None or end is None:
        return None
    total = 0.0
    y, m = start.year, start.month
    while datetime.date(y, m, 1) < end:
        rec = monthly.get((y, m))
        if rec:
            total += float(rec.get('amt') or 0)
        y, m = _add_months(y, m, 1)
    return total


def _wants(parts, name):
    text = _s(parts) or 'all'
    if text == 'all':
        return True
    for bit in text.split(','):
        if bit.strip() == name:
            return True
    return False


def _finance_bundle(cfg, year, month, parts='all'):
    """One tile asks for the statements that block needs. parts is a comma list."""
    fin = _normalize_finance((cfg or {}).get('finance'))
    general, operating, reach = _resolved_funds(cfg)
    start_month = fin.get('fy_start_month')
    span_start, span_end = _fy_window(year, month, start_month, 2)
    cur_start, cur_end = _fy_window(year, month, start_month, 0)
    same = _same_ids(operating, general)
    general_m = None
    operating_m = None
    reach_m = None
    if general and (_wants(parts, 'general') or (_wants(parts, 'ops') and same)):
        general_m = _monthly_totals(general, span_start, cur_end)
    if _wants(parts, 'ops'):
        if same:
            operating_m = general_m
        elif operating:
            operating_m = _monthly_totals(operating, span_start, cur_end)
    if _wants(parts, 'reach_m') and reach:
        reach_m = _monthly_totals(reach, span_start, cur_end)
    new_map = _new_giver_map(general, span_start, cur_end) if general and _wants(parts, 'new') else None
    cancel_map = _cancelled_map(general, span_start, cur_end) if general and _wants(parts, 'cancel') else None
    campaign_start = _parse_date_only(fin.get('campaign_start'))
    campaign = None
    if reach and _wants(parts, 'campaign'):
        campaign = _campaign_total(reach, cur_end, campaign_start)
    names = {}
    if _wants(parts, 'names'):
        names = _fund_names(general + operating + reach)
    expenses, bad_lines = _parse_expenses(fin.get('expense_lines'))
    for line in bad_lines:
        _note('Expense line not understood: ' + line)
    return {
        'fin': fin,
        'general_ids': general,
        'operating_ids': operating,
        'reach_ids': reach,
        'names': names,
        'general': general_m,
        'operating': operating_m,
        'reach': reach_m,
        'new': new_map,
        'cancel': cancel_map,
        'campaign': campaign,
        'expenses': expenses,
        'span_end': cur_end,
    }


def _fin_href(metric, year, month, which):
    metric = _s(metric)
    if metric not in FIN_METRICS:
        metric = 'general'
    which = _s(which) or 'current'
    if which not in ('current', 'prev', 'ly', 'lly', 'fy', 'fy1', 'fy2', 'campaign'):
        which = 'current'
    return (
        _script_path()
        + '?view=fdrill&amp;metric=' + metric
        + '&amp;month=' + _month_key(year, month)
        + '&amp;which=' + which
        + '#drill-list'
    )


def _which_window(fin, year, month, which):
    start_month = fin.get('fy_start_month')
    if which == 'prev':
        y, m = _add_months(year, month, -1)
        first, nxt, last = _month_bounds(y, m)
        return first, nxt, _full_month(y, m)
    if which == 'ly':
        y, m = _add_months(year, month, -12)
        first, nxt, last = _month_bounds(y, m)
        return first, nxt, _full_month(y, m)
    if which == 'lly':
        y, m = _add_months(year, month, -24)
        first, nxt, last = _month_bounds(y, m)
        return first, nxt, _full_month(y, m)
    if which in ('fy', 'fy1', 'fy2'):
        ago = 0
        if which == 'fy1':
            ago = 1
        elif which == 'fy2':
            ago = 2
        first, end = _fy_window(year, month, start_month, ago)
        sy, sm = _fy_start(year, month, start_month)
        return first, end, 'Fiscal YTD ' + _fy_label(sy - ago)
    if which == 'campaign':
        first, nxt, last = _month_bounds(year, month)
        typed = _parse_date_only(fin.get('campaign_start'))
        start = typed or datetime.date(1900, 1, 1)
        title = 'Campaign through ' + _full_month(year, month)
        if typed:
            title = 'Campaign since ' + _fmt_day(typed) + ' through ' + _full_month(year, month)
        return start, nxt, title
    first, nxt, last = _month_bounds(year, month)
    return first, nxt, _full_month(year, month)


def _money_delta(a, b):
    if a is None or b is None:
        return None
    return float(a) - float(b)


def _td_money(amount, href, known):
    if not known or amount is None:
        return '<td class="er-num">' + _na() + '</td>'
    text = _fmt_money(amount)
    if amount < 0:
        text = '<span class="delta-down">' + text + '</span>'
    if href:
        text = '<a href="' + href + '">' + text + '</a>'
    return '<td class="er-num">' + text + '</td>'


def _td_count(n, href, known):
    if not known or n is None:
        return '<td class="er-num">' + _na() + '</td>'
    text = _fmt_int(int(n))
    if href:
        text = '<a href="' + href + '">' + text + '</a>'
    return '<td class="er-num">' + text + '</td>'


def _td_plain_money(amount, known, tone='delta'):
    """tone delta: up is green. deficit: only a shortfall is red. gap: a shortfall is red."""
    if not known or amount is None:
        return '<td class="er-num">' + _na() + '</td>'
    text = _fmt_money(amount)
    if tone == 'gap':
        if amount > 0:
            text = '<span class="delta-down">' + text + '</span>'
        elif amount < 0:
            text = '<span class="delta-up">' + text + '</span>'
    elif tone == 'deficit':
        if amount < 0:
            text = '<span class="delta-down">' + text + '</span>'
    else:
        if amount < 0:
            text = '<span class="delta-down">' + text + '</span>'
        elif amount > 0:
            text = '<span class="delta-up">' + text + '</span>'
    return '<td class="er-num">' + text + '</td>'


def _td_plain_count(n, known):
    if not known or n is None:
        return '<td class="er-num">' + _na() + '</td>'
    text = _fmt_int(int(n))
    if n < 0:
        text = '<span class="delta-down">' + text + '</span>'
    elif n > 0:
        text = '<span class="delta-up">' + text + '</span>'
    return '<td class="er-num">' + text + '</td>'


def _pct_of(part, whole):
    if part is None or whole is None or abs(float(whole)) < 0.005:
        return None
    return _round_half_up(100.0 * float(part) / float(whole))


def _td_pct_of(part, whole):
    n = _pct_of(part, whole)
    if n is None:
        return '<td class="er-num">' + _na() + '</td>'
    return '<td class="er-num">' + str(n) + '%</td>'


def _td_pct_change(cur, base):
    # Cents stay in the percent. A missing or zero base stays blank, not -100%.
    if cur is None or base is None:
        return '<td class="er-num">' + _na() + '</td>'
    try:
        cur_f = float(cur)
        base_f = float(base)
    except:
        return '<td class="er-num">' + _na() + '</td>'
    if abs(base_f) < 0.005:
        return '<td class="er-num">' + _na() + '</td>'
    pct = 100.0 * (cur_f - base_f) / base_f
    text = _fmt_pct2(pct)
    if pct < 0:
        text = '<span class="census-pct-down">' + text + '</span>'
    elif pct > 0:
        text = '<span class="census-pct-up">' + text + '</span>'
    return '<td class="er-num">' + text + '</td>'


def _budget_table(caption, income, expense, budget_income, budget_expense, reach, reach_href, income_href):
    surplus = None
    if income is not None and expense is not None:
        surplus = float(income) - float(expense)
    html = '<div class="er-block"><div class="er-table-wrap"><table class="er-grid">'
    html += '<caption>' + caption + '</caption><thead><tr>'
    html += '<th></th><th>Actual income (all)</th><th>Actual expenses</th>'
    html += '<th>Actuals +/- (surplus/deficit)</th><th>Budgeted income</th>'
    html += '<th>Income % to budget</th><th>Budgeted expenses</th><th>Expenses % to budget</th>'
    html += '</tr></thead><tbody>'
    html += '<tr><th class="er-label" scope="row">All operating income/expenses</th>'
    html += _td_money(income, income_href, income is not None)
    html += _td_money(expense, '', expense is not None)
    html += _td_plain_money(surplus, surplus is not None, 'deficit')
    html += _td_money(budget_income, '', budget_income is not None)
    html += _td_pct_of(income, budget_income)
    html += _td_money(budget_expense, '', budget_expense is not None)
    html += _td_pct_of(expense, budget_expense)
    html += '</tr>'
    if reach is not None or reach_href:
        html += '<tr><th class="er-label" scope="row">REACH giving</th>'
        html += _td_money(reach, reach_href, reach is not None)
        html += '<td colspan="6"></td></tr>'
    html += '</tbody></table></div></div>'
    return html


def _person_link(pid, name):
    label = _html(name or ('Person ' + str(_i(pid))))
    if _i(pid) <= 0:
        return label
    return '<a href="/Person2/' + str(_i(pid)) + '" target="_blank" rel="noopener">' + label + '</a>'


def _finance_config_html(cfg):
    fin = _normalize_finance((cfg or {}).get('finance'))
    html = '<div class="er-card"><h2>Finance</h2>'
    html += '<p>General giving reads the fund set, plus any extra fund ids. '
    html += 'All operating income is those funds plus the extra operating ids. '
    html += 'With no extras, operating income and general giving are the same number. '
    html += 'The November sheet has them a little apart, so add the other operating funds when you know them.</p>'
    html += '<p>REACH is fund ids only. Recorded gifts are included. Pledges are not.</p>'
    html += '<p>Budget and expenses are typed here. TouchPoint does not store the operating budget. '
    html += 'Year-to-date budget is the monthly budget times the months elapsed in the fiscal year. '
    html += 'Year-to-date expenses need one line for every month so far.</p>'
    html += '<label>Fiscal year starts <select name="fin_fy_start_month">'
    start_m = _i(fin.get('fy_start_month'), 7)
    i = 1
    while i <= 12:
        sel = ''
        if i == start_m:
            sel = ' selected'
        html += '<option value="' + str(i) + '"' + sel + '>' + MONTHS_FULL[i - 1] + '</option>'
        i += 1
    html += '</select></label>'
    html += '<label>General giving fund set <input type="text" name="fin_general_fund_set" value="' + _html(fin.get('general_fund_set')) + '" /></label>'
    html += '<label>Extra general fund ids <input type="text" name="fin_general_fund_ids" value="' + _html(fin.get('general_fund_ids')) + '" placeholder="21" /></label>'
    html += '<label>Extra operating fund ids <input type="text" name="fin_operating_fund_ids" value="' + _html(fin.get('operating_fund_ids')) + '" placeholder="funds in operating income beyond general giving" /></label>'
    html += '<label>REACH fund ids <input type="text" name="fin_reach_fund_ids" value="' + _html(fin.get('reach_fund_ids')) + '" /></label>'
    html += '<label>Campaign start <input type="text" name="fin_campaign_start" value="' + _html(fin.get('campaign_start')) + '" placeholder="blank = all gifts to the REACH funds" /></label>'
    html += '<div id="er-resolved-funds" class="er-tile" data-tile="config_funds"><p class="empty-state">Loading funds…</p></div>'
    html += '<label>Monthly budgeted income <input type="text" name="fin_monthly_budget_income" value="' + _html(fin.get('monthly_budget_income')) + '" /></label>'
    html += '<label>Monthly budgeted expenses <input type="text" name="fin_monthly_budget_expense" value="' + _html(fin.get('monthly_budget_expense')) + '" /></label>'
    html += '<label>Actual operating expenses, one month per line'
    html += '<textarea name="fin_expense_lines" placeholder="2026-07 240000&#10;2026-11 226380">'
    html += _html(fin.get('expense_lines')) + '</textarea></label>'
    html += '<h3>REACH project</h3>'
    html += '<p class="er-lead">Estimated total project cost is expenses to date plus estimated remaining. '
    html += 'Funding gap is that cost minus the scenario estimate.</p>'
    html += '<label>Project budget <input type="text" name="fin_project_budget" value="' + _html(fin.get('project_budget')) + '" /></label>'
    html += '<label>Project expenses to date <input type="text" name="fin_project_expenses" value="' + _html(fin.get('project_expenses')) + '" /></label>'
    html += '<label>Estimated expenses remaining <input type="text" name="fin_project_remaining" value="' + _html(fin.get('project_remaining')) + '" /></label>'
    html += '<label>Loan balance <input type="text" name="fin_loan_balance" value="' + _html(fin.get('loan_balance')) + '" /></label>'
    html += '<label>Loan balance as of <input type="text" name="fin_loan_as_of" value="' + _html(fin.get('loan_as_of')) + '" placeholder="2026-12-08" /></label>'
    n = 1
    while n <= 3:
        html += '<label>' + str(n) + ' estimate label <input type="text" name="fin_scenario_' + str(n) + '_label" value="' + _html(fin.get('scenario_' + str(n) + '_label')) + '" /></label>'
        html += '<label>' + str(n) + ' estimated donations <input type="text" name="fin_scenario_' + str(n) + '_amount" value="' + _html(fin.get('scenario_' + str(n) + '_amount')) + '" /></label>'
        n += 1
    html += '</div>'
    return html


def _view_finance(cfg, year, month, can_admin, section='all'):
    part_map = {
        'budget': 'ops,reach_m,names',
        'reach': 'reach_m,campaign,names',
        'units': 'general,new,cancel,names',
        'trends': 'general,reach_m,names',
    }
    bundle = _finance_bundle(cfg, year, month, part_map.get(section, 'all'))
    fin = bundle['fin']
    start_month = fin.get('fy_start_month')
    elapsed = _months_elapsed(year, month, start_month)
    sy, sm = _fy_start(year, month, start_month)
    budget_income = _parse_money(fin.get('monthly_budget_income'))
    budget_expense = _parse_money(fin.get('monthly_budget_expense'))
    month_budget_income = None if budget_income is None else float(budget_income)
    month_budget_expense = None if budget_expense is None else float(budget_expense)
    ytd_budget_income = None if budget_income is None else float(budget_income) * float(elapsed)
    ytd_budget_expense = None if budget_expense is None else float(budget_expense) * float(elapsed)
    first, nxt, last = _month_bounds(year, month)
    exp_month, miss_month = _expense_window(bundle['expenses'], first, nxt)
    fy_first, fy_end = _fy_window(year, month, start_month, 0)
    exp_ytd, miss_ytd = _expense_window(bundle['expenses'], fy_first, fy_end)
    op = bundle['operating']
    reach = bundle['reach']
    op_now = _month_amount(op, year, month)
    prev_y, prev_m = _add_months(year, month, -1)
    ly_y, ly_m = _add_months(year, month, -12)
    lly_y, lly_m = _add_months(year, month, -24)
    reach_now = _month_amount(reach, year, month)
    show_all = section == 'all'
    html = ''
    if show_all or section == 'budget':
        if miss_ytd:
            labels = []
            for yy, mm in miss_ytd:
                labels.append(_mon_yy(yy, mm))
                if len(labels) >= 8:
                    break
            _note(
                'Fiscal year-to-date expenses stay blank until every month so far has a line on Config. Still needed: '
                + ', '.join(labels) + '.'
            )
        html += '<div class="cover-head cover-head-center"><h2>Financial Report for '
        html += _html(_full_month(year, month)) + '</h2>'
        html += '<p class="meta-line">Recorded gifts. Budget and expenses come from Config.</p></div>'
        today = _today()
        if (year, month) == (today.year, today.month):
            html += '<p class="meta-line">' + _html(_full_month(year, month)) + ' is still in progress.</p>'
        if not bundle['general_ids']:
            html += '<p class="meta-line">General giving has no funds yet.'
            if can_admin:
                html += ' <a href="' + _href_config() + '">Set the fund set on Config</a>.'
            html += '</p>'
        html += _budget_table(
            'Budget and expenses — current month',
            op_now, exp_month, month_budget_income, month_budget_expense, reach_now,
            _fin_href('reach', year, month, 'current') if bundle['reach_ids'] else '',
            _fin_href('operating', year, month, 'current') if bundle['operating_ids'] else '',
        )
        html += _budget_table(
            'Fiscal YTD — ' + _fy_label(sy) + ' through ' + _full_month(year, month),
            _window_amount(op, fy_first, fy_end),
            exp_ytd, ytd_budget_income, ytd_budget_expense, None, '',
            _fin_href('operating', year, month, 'fy') if bundle['operating_ids'] else '',
        )
    if show_all or section == 'reach':
        html += _reach_summary_html(bundle, year, month, fy_first, fy_end, can_admin)
    if show_all or section == 'units':
        html += _giving_units_html(bundle, year, month, prev_y, prev_m, ly_y, ly_m, lly_y, lly_m)
    if show_all or section == 'trends':
        html += _giving_trends_html(
            bundle, year, month, prev_y, prev_m, ly_y, ly_m, lly_y, lly_m, sy, start_month,
        )
        html += '<p class="er-foot">Income, giving units, and REACH gifts are recorded contributions '
        html += '(status recorded, excluding returned, reversed, pledge, and non-contribution). '
        html += 'A giving unit is a distinct person, using soft credit when it is set. '
        html += 'A new giving unit is someone whose first gift to the general funds falls in that month. '
        html += 'Cancelled recurring giving is a schedule whose end date falls in that month. '
        html += 'The amount is the estimated monthly income (weekly times 52/12, and so on). '
        html += 'General funds: ' + _html(_fund_phrase(bundle['general_ids'], bundle['names']))
        html += '. Operating funds: ' + _html(_fund_phrase(bundle['operating_ids'], bundle['names']))
        html += '. REACH funds: ' + _html(_fund_phrase(bundle['reach_ids'], bundle['names'])) + '.'
        if _same_ids(bundle['general_ids'], bundle['operating_ids']):
            html += ' Operating income and general giving match until extra operating fund ids are added on Config.'
        html += ' Year-to-date budget is the monthly budget times the months elapsed in the fiscal year.'
        html += '</p>'
    return html


def _reach_summary_html(bundle, year, month, fy_first, fy_end, can_admin):
    fin = bundle['fin']
    project_budget = _parse_money(fin.get('project_budget'))
    project_expenses = _parse_money(fin.get('project_expenses'))
    project_remaining = _parse_money(fin.get('project_remaining'))
    project_total = None
    if project_expenses is not None and project_remaining is not None:
        project_total = float(project_expenses) + float(project_remaining)
    loan = _parse_money(fin.get('loan_balance'))
    loan_as_of = _s(fin.get('loan_as_of'))
    fy_reach = _window_amount(bundle['reach'], fy_first, fy_end)
    campaign = bundle.get('campaign') or {}
    html = '<div class="er-block"><h2>REACH summary</h2>'
    html += '<div class="er-split">'
    html += '<div class="er-card"><h3>Project budget and expenses</h3><table class="er-detail"><tbody>'
    html += '<tr><th>Project budget</th><td class="er-num">' + (_fmt_money(project_budget) if project_budget is not None else _na()) + '</td></tr>'
    html += '<tr><th>Project expenses to date</th><td class="er-num">' + (_fmt_money(project_expenses) if project_expenses is not None else _na()) + '</td></tr>'
    html += '<tr><th>Est. expenses remaining</th><td class="er-num">' + (_fmt_money(project_remaining) if project_remaining is not None else _na()) + '</td></tr>'
    html += '<tr><th>Estimated total project cost</th><td class="er-num">' + (_fmt_money(project_total) if project_total is not None else _na()) + '</td></tr>'
    loan_label = 'Loan balance'
    if loan_as_of:
        loan_label += ' as of ' + loan_as_of
    html += '<tr><th>' + _html(loan_label) + '</th><td class="er-num">' + (_fmt_money(loan) if loan is not None else _na()) + '</td></tr>'
    html += '</tbody></table>'
    if project_budget is None and can_admin:
        html += '<p class="er-lead"><a href="' + _href_config() + '">Enter the project figures on Config</a>.</p>'
    html += '</div>'
    html += '<div class="er-card"><h3>REACH giving</h3><table class="er-detail"><tbody>'
    href_fy = _fin_href('reach', year, month, 'fy') if bundle['reach_ids'] else ''
    html += '<tr><th>FY YTD</th>' + _td_money(fy_reach, href_fy, fy_reach is not None) + '</tr>'
    camp_amt = None
    if bundle['reach_ids'] and bundle.get('campaign') is not None:
        camp_amt = campaign.get('amt')
    camp_href = ''
    if camp_amt is not None:
        camp_href = _fin_href('reach', year, month, 'campaign')
    html += '<tr><th>Total campaign</th>' + _td_money(camp_amt, camp_href, camp_amt is not None) + '</tr>'
    html += '</tbody></table>'
    html += '<p class="er-lead">Total campaign is every recorded REACH gift'
    start = _parse_date_only(fin.get('campaign_start'))
    if start:
        html += ' since ' + _html(_fmt_day(start))
    html += ' through ' + _html(_full_month(year, month)) + '.</p></div>'
    html += '<div class="er-card"><h3>Funding projections</h3>'
    html += '<table class="er-detail"><thead><tr><th></th><th>Estimated donations</th><th>Funding gap</th></tr></thead><tbody>'
    n = 1
    while n <= 3:
        label = fin.get('scenario_' + str(n) + '_label')
        estimate = _parse_money(fin.get('scenario_' + str(n) + '_amount'))
        gap = None
        if estimate is not None and project_total is not None:
            gap = float(project_total) - float(estimate)
        html += '<tr><th>' + _html(label) + '</th>'
        html += '<td class="er-num">' + (_fmt_money(estimate) if estimate is not None else _na()) + '</td>'
        html += _td_plain_money(gap, gap is not None, 'gap')
        html += '</tr>'
        n += 1
    html += '</tbody></table>'
    html += '<p class="er-lead">Funding gap is the estimated project cost minus that scenario. A negative gap means the estimate covers the cost.</p>'
    html += '</div></div></div>'
    return html


def _giving_units_html(bundle, year, month, prev_y, prev_m, ly_y, ly_m, lly_y, lly_m):
    known = bundle['general'] is not None and bool(bundle['general_ids'])
    new_known = bundle['new'] is not None and bool(bundle['general_ids'])
    cancel_known = bundle['cancel'] is not None and bool(bundle['general_ids'])
    cols = (
        ('current', year, month),
        ('prev', prev_y, prev_m),
        ('ly', ly_y, ly_m),
        ('lly', lly_y, lly_m),
    )
    html = '<div class="er-block"><div class="er-table-wrap"><table class="er-grid">'
    html += '<caption>Giving units</caption><thead>'
    html += '<tr><th rowspan="2" class="er-corner"></th>'
    html += '<th colspan="3" class="er-grp er-grp-m">MONTH / MONTH</th>'
    html += '<th colspan="4" class="er-grp er-grp-y">YEAR / YEAR</th></tr><tr>'
    headers = (
        (_mon_yy(year, month), 'This month'),
        (_mon_yy(prev_y, prev_m), 'Prior month'),
        ('&#916;LM', 'This month minus the prior month'),
        (_mon_yy(ly_y, ly_m), 'Same month last year'),
        ('&#916;LY', 'This month minus the same month last year'),
        (_mon_yy(lly_y, lly_m), 'Same month two years ago'),
        ('&#916;LLY', 'This month minus the same month two years ago'),
    )
    for label, tip in headers:
        html += '<th title="' + _html(tip) + '">' + label + '</th>'
    html += '</tr></thead><tbody>'
    html += _unit_row('Total giving units', 'units', bundle['general'], 'givers', known, year, month, cols)
    html += _cancel_row('Cancelled recurring giving units', 'units', False, cancel_known, year, month, cols, bundle['cancel'])
    html += _cancel_row('Cancelled recurring giving amounts', 'monthly', True, cancel_known, year, month, cols, bundle['cancel'])
    html += _unit_row('New giving units', 'new', bundle['new'], 'count', new_known, year, month, cols)
    html += '</tbody></table></div></div>'
    return html


def _series_values(kind, source, known, cols):
    vals = []
    for which, y, m in cols:
        if not known:
            vals.append(None)
            continue
        if kind == 'givers':
            vals.append(_month_givers(source, y, m))
        elif kind == 'count':
            if source is None:
                vals.append(None)
            else:
                vals.append(int(source.get((y, m), 0)))
        else:
            vals.append(None)
    return vals


def _count_pair(vals, left, right, known):
    if not known:
        return _td_plain_count(None, False)
    return _td_plain_count(_delta(vals[left], vals[right]), True)


def _unit_row(label, metric, source, field, known, year, month, cols):
    # cols are current, prior month, last year, two years ago.
    # Display order matches the headers: value, value, delta, value, delta, value, delta.
    vals = _series_values(field, source, known, cols)
    html = '<tr><th class="er-label" scope="row">' + _html(label) + '</th>'
    i = 0
    for which, y, m in cols:
        href = _fin_href(metric, year, month, which) if known else ''
        html += _td_count(vals[i], href, known)
        i += 1
        if i == 2 or i == 3:
            html += _count_pair(vals, 0, i - 1, known)
    html += _count_pair(vals, 0, 3, known)
    html += '</tr>'
    return html


def _cancel_row(label, field, money, known, year, month, cols, cmap):
    vals = []
    for which, y, m in cols:
        if not known or cmap is None:
            vals.append(None)
            continue
        rec = cmap.get((y, m))
        if not rec:
            vals.append(0.0 if money else 0)
        elif money:
            vals.append(float(rec.get('monthly') or 0))
        else:
            vals.append(_i(rec.get('units')))
    html = '<tr><th class="er-label" scope="row">' + _html(label) + '</th>'
    i = 0
    for which, y, m in cols:
        href = _fin_href('cancel', year, month, which) if known else ''
        if money:
            html += _td_money(vals[i], href, known and vals[i] is not None)
        else:
            html += _td_count(vals[i], href, known and vals[i] is not None)
        i += 1
        if i == 2 or i == 3:
            html += _cancel_delta(vals, 0, i - 1, money, known)
    html += _cancel_delta(vals, 0, 3, money, known)
    html += '</tr>'
    return html


def _cancel_delta(vals, left, right, money, known):
    if not known:
        if money:
            return _td_plain_money(None, False)
        return _td_plain_count(None, False)
    if money:
        return _td_plain_money(_money_delta(vals[left], vals[right]), True)
    return _td_plain_count(_delta(vals[left], vals[right]), True)


def _giving_trends_html(bundle, year, month, prev_y, prev_m, ly_y, ly_m, lly_y, lly_m, sy, start_month):
    html = '<div class="er-block"><div class="er-table-wrap"><table class="er-grid">'
    html += '<caption>Giving trends</caption><thead>'
    html += '<tr><th rowspan="2" class="er-corner"></th>'
    html += '<th class="er-grp er-grp-m">Current month</th>'
    html += '<th colspan="2" class="er-grp er-grp-m">Last month</th>'
    html += '<th colspan="2" class="er-grp er-grp-y">Last year</th>'
    html += '<th colspan="3" class="er-grp er-grp-y">Fiscal YTD (cumulative)</th>'
    html += '<th colspan="2" class="er-grp er-grp-y">&#916; FYTD</th></tr><tr>'
    fy0 = _fy_window(year, month, start_month, 0)
    fy1 = _fy_window(year, month, start_month, 1)
    fy2 = _fy_window(year, month, start_month, 2)
    headers = (
        _mon_yy(year, month),
        _mon_yy(prev_y, prev_m),
        '&#916;LM',
        _mon_yy(ly_y, ly_m),
        '&#916;LY',
        _fy_label(sy),
        _fy_label(sy - 1),
        _fy_label(sy - 2),
        '%&#916;LY',
        '%&#916;LLY',
    )
    for label in headers:
        html += '<th>' + label + '</th>'
    html += '</tr></thead><tbody>'
    html += _trend_row('General giving', 'general', bundle['general'], year, month, prev_y, prev_m, ly_y, ly_m, fy0, fy1, fy2)
    html += _trend_row('REACH giving', 'reach', bundle['reach'], year, month, prev_y, prev_m, ly_y, ly_m, fy0, fy1, fy2)
    html += '</tbody></table></div></div>'
    return html


def _trend_row(label, metric, monthly, year, month, prev_y, prev_m, ly_y, ly_m, fy0, fy1, fy2):
    known = monthly is not None
    cur = _month_amount(monthly, year, month)
    prev = _month_amount(monthly, prev_y, prev_m)
    ly = _month_amount(monthly, ly_y, ly_m)
    ytd = _window_amount(monthly, fy0[0], fy0[1])
    ytd1 = _window_amount(monthly, fy1[0], fy1[1])
    ytd2 = _window_amount(monthly, fy2[0], fy2[1])
    html = '<tr><th class="er-label" scope="row">' + _html(label) + '</th>'
    html += _td_money(cur, _fin_href(metric, year, month, 'current') if known else '', known)
    html += _td_money(prev, _fin_href(metric, year, month, 'prev') if known else '', known)
    html += _td_plain_money(_money_delta(cur, prev) if known else None, known)
    html += _td_money(ly, _fin_href(metric, year, month, 'ly') if known else '', known)
    html += _td_plain_money(_money_delta(cur, ly) if known else None, known)
    html += _td_money(ytd, _fin_href(metric, year, month, 'fy') if known else '', known)
    html += _td_money(ytd1, _fin_href(metric, year, month, 'fy1') if known else '', known)
    html += _td_money(ytd2, _fin_href(metric, year, month, 'fy2') if known else '', known)
    html += _td_pct_change(ytd, ytd1)
    html += _td_pct_change(ytd, ytd2)
    html += '</tr>'
    return html


def _fund_breakdown(fund_ids, start, end):
    if not fund_ids:
        return []
    frag, names = _sql_in_int(fund_ids, 'bd')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT
    c.FundId AS FundId,
    f.FundName AS FundName,
    SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) AS Amt,
    COUNT(*) AS Gifts,
    COUNT(DISTINCT ISNULL(c.SoftCreditPeopleId, c.PeopleId)) AS Givers
FROM dbo.Contribution c
INNER JOIN dbo.ContributionFund f ON f.FundId = c.FundId
WHERE """ + _gift_filter(frag) + """
AND c.ContributionDate >= @d1
AND c.ContributionDate < @d2
GROUP BY c.FundId, f.FundName
ORDER BY SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) DESC
"""
    rows = _query(sql, p) or []
    out = []
    for r in rows:
        out.append({
            'fund_id': _i(r.FundId),
            'name': _s(r.FundName),
            'amt': float(_opt_num(r.Amt) or 0),
            'gifts': _i(r.Gifts),
            'givers': _i(r.Givers),
        })
    return out


def _gift_people(fund_ids, start, end, limit):
    if not fund_ids:
        return []
    frag, names = _sql_in_int(fund_ids, 'gp')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT TOP """ + str(int(limit)) + """
    ISNULL(c.SoftCreditPeopleId, c.PeopleId) AS PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName,
    SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) AS Amt,
    COUNT(*) AS Gifts
FROM dbo.Contribution c
LEFT JOIN dbo.People pe ON pe.PeopleId = ISNULL(c.SoftCreditPeopleId, c.PeopleId)
WHERE """ + _gift_filter(frag) + """
AND c.ContributionDate >= @d1
AND c.ContributionDate < @d2
AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) > 0
GROUP BY ISNULL(c.SoftCreditPeopleId, c.PeopleId),
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, ''))))
ORDER BY SUM(ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0)) DESC
"""
    rows = _query(sql, p) or []
    out = []
    for r in rows:
        out.append({
            'people_id': _i(r.PeopleId),
            'name': _s(r.PersonName),
            'amt': float(_opt_num(r.Amt) or 0),
            'gifts': _i(r.Gifts),
        })
    return out


def _new_people(fund_ids, start, end):
    if not fund_ids:
        return []
    frag, names = _sql_in_int(fund_ids, 'np')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    sql = """
SELECT
    ISNULL(c.SoftCreditPeopleId, c.PeopleId) AS PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')))) AS PersonName,
    MIN(c.ContributionDate) AS FirstGift,
    SUM(CASE WHEN c.ContributionDate >= @d1 AND c.ContributionDate < @d2
        THEN ISNULL(c.ContributionAmount, 0) - ISNULL(c.ChargedFee, 0) ELSE 0 END) AS Amt
FROM dbo.Contribution c
LEFT JOIN dbo.People pe ON pe.PeopleId = ISNULL(c.SoftCreditPeopleId, c.PeopleId)
WHERE """ + _gift_filter(frag) + """
AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) > 0
GROUP BY ISNULL(c.SoftCreditPeopleId, c.PeopleId),
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, ''))))
HAVING MIN(c.ContributionDate) >= @d1 AND MIN(c.ContributionDate) < @d2
ORDER BY MIN(c.ContributionDate), PersonName
"""
    rows = _query(sql, p) or []
    out = []
    for r in rows:
        out.append({
            'people_id': _i(r.PeopleId),
            'name': _s(r.PersonName),
            'when': _as_dt(r.FirstGift),
            'amt': float(_opt_num(r.Amt) or 0),
        })
    return out


def _view_fdrill(cfg, year, month, can_admin):
    metric = _s(_form_val('metric'))
    if metric not in FIN_METRICS:
        metric = 'general'
    which = _s(_form_val('which')) or 'current'
    parts = 'names'
    if metric == 'cancel':
        parts = 'cancel,names'
    elif metric == 'operating':
        parts = 'ops,names'
    elif metric == 'reach':
        parts = 'reach_m,names'
    elif metric == 'general':
        parts = 'general,names'
    bundle = _finance_bundle(cfg, year, month, parts)
    fin = bundle['fin']
    start, end, title = _which_window(fin, year, month, which)
    labels = {
        'operating': 'All operating income',
        'general': 'General giving',
        'reach': 'REACH giving',
        'units': 'Giving units',
        'new': 'New giving units',
        'cancel': 'Cancelled recurring giving',
    }
    if metric == 'operating':
        fund_ids = bundle['operating_ids']
    elif metric == 'reach':
        fund_ids = bundle['reach_ids']
    else:
        fund_ids = bundle['general_ids']
    html = '<p class="er-back"><a href="' + _href_tab('finance', year, month) + '">&#8592; Financial report</a></p>'
    html += '<header class="er-title"><h1>' + _html(labels.get(metric)) + '</h1>'
    html += '<p>' + _html(title) + '</p></header>'
    if not fund_ids:
        html += '<div class="er-banner er-banner-note">This figure has no funds yet.'
        if can_admin:
            html += ' <a href="' + _href_config() + '">Set them on Config</a>.'
        html += '</div>'
        return html
    if metric == 'cancel':
        return html + _cancel_drill(bundle, start, end)
    if metric == 'new':
        return html + _people_table_new(_new_people(fund_ids, start, end))
    if metric == 'units':
        people = _gift_people(fund_ids, start, end, 500)
        return html + _people_table_units(people)
    funds = _fund_breakdown(fund_ids, start, end)
    total = 0.0
    gifts = 0
    for row in funds:
        total += row['amt']
        gifts += row['gifts']
    html += '<div class="er-stats"><div><span>Total</span><strong>' + _fmt_money(total) + '</strong></div>'
    html += '<div><span>Gifts</span><strong>' + _fmt_int(gifts) + '</strong></div>'
    html += '<div><span>Funds</span><strong>' + str(len(funds)) + '</strong></div></div>'
    html += '<h3>Funds</h3><div class="er-table-wrap"><table class="er-detail"><thead><tr>'
    html += '<th>Fund</th><th>Amount</th><th>Gifts</th><th>People</th></tr></thead><tbody>'
    for row in funds:
        html += '<tr><td>' + _html(row['name']) + ' <span class="er-id">#' + str(row['fund_id']) + '</span></td>'
        html += '<td class="er-num">' + _fmt_money(row['amt']) + '</td>'
        html += '<td class="er-num">' + _fmt_int(row['gifts']) + '</td>'
        html += '<td class="er-num">' + _fmt_int(row['givers']) + '</td></tr>'
    if not funds:
        html += '<tr><td colspan="4">No recorded gifts in this window.</td></tr>'
    html += '</tbody></table></div>'
    # A fiscal year-to-date window is at most a year. A campaign can span many
    # years, and the month map only covers the comparison span, so skip it.
    if (end - start).days > 40 and (end - start).days <= 400:
        html += '<h3>Months</h3><div class="er-table-wrap"><table class="er-detail"><thead><tr>'
        html += '<th>Month</th><th>Amount</th></tr></thead><tbody>'
        monthly = bundle['operating'] if metric == 'operating' else bundle['reach'] if metric == 'reach' else bundle['general']
        y, m = start.year, start.month
        while datetime.date(y, m, 1) < end:
            amt = _month_amount(monthly, y, m)
            html += '<tr><td>' + _html(_full_month(y, m)) + '</td><td class="er-num">'
            html += _fmt_money(amt) if amt is not None else _na()
            html += '</td></tr>'
            y, m = _add_months(y, m, 1)
        html += '</tbody></table></div>'
    people = _gift_people(fund_ids, start, end, 200)
    html += '<h3>Largest gifts by person</h3>'
    html += _people_table_units(people)
    if gifts > len(people):
        html += '<p class="er-lead">Showing ' + str(len(people)) + ' of the people behind ' + _fmt_int(gifts) + ' gifts.</p>'
    return html


def _list_actions(rows, id_key, label, suggest):
    ids = []
    for row in rows or []:
        n = _i(row.get(id_key))
        if n > 0:
            ids.append(str(n))
    html = '<div class="list-actions"><p><strong>' + str(len(rows or [])) + '</strong> '
    html += _html(label) + ' — click a header to sort</p>'
    if ids:
        html += '<button type="button" class="btn-tag-add" data-people-ids="' + ','.join(ids) + '" '
        html += 'data-tag-suggest="' + _html(suggest) + '">Add to Tag</button>'
    html += '</div>'
    return html


def _people_table_units(people):
    html = _list_actions(people, 'people_id', 'people', 'Executive Report')
    html += '<div class="table-scroll"><table class="er-detail people-table"><thead><tr>'
    html += '<th>Person</th><th>Gifts</th><th>Amount</th></tr></thead><tbody>'
    if not people:
        html += '<tr><td colspan="3">No people in this window.</td></tr>'
    for row in people:
        html += '<tr><td>' + _person_link(row.get('people_id'), row.get('name')) + '</td>'
        html += '<td class="er-num">' + _fmt_int(row.get('gifts')) + '</td>'
        html += '<td class="er-num">' + _fmt_money(row.get('amt')) + '</td></tr>'
    html += '</tbody></table></div>'
    return html


def _people_table_new(people):
    html = '<p class="meta-line">First recorded gift to the general funds falls in this window.</p>'
    html += _list_actions(people, 'people_id', 'people', 'New giving units')
    html += '<div class="table-scroll"><table class="er-detail people-table"><thead><tr>'
    html += '<th>Person</th><th>First gift</th><th>Amount in the window</th></tr></thead><tbody>'
    if not people:
        html += '<tr><td colspan="3">No new giving units in this window.</td></tr>'
    for row in people:
        html += '<tr><td>' + _person_link(row.get('people_id'), row.get('name')) + '</td>'
        html += '<td>' + _html(_fmt_day(row.get('when'))) + '</td>'
        html += '<td class="er-num">' + _fmt_money(row.get('amt')) + '</td></tr>'
    html += '</tbody></table></div>'
    return html


def _cancel_drill(bundle, start, end):
    html = '<p class="er-lead">A schedule counts when its end date falls in this window. '
    html += 'TouchPoint keeps that end date, not a separate cancelled-on date. '
    html += 'The amount is the estimated monthly total for the general funds on the schedule.</p>'
    cmap = bundle.get('cancel') or {}
    rows = []
    if bundle.get('cancel') is None:
        html += '<div class="er-banner er-banner-bad">Cancelled schedules could not be read.</div>'
        return html
    y, m = start.year, start.month
    while datetime.date(y, m, 1) < end:
        rec = cmap.get((y, m))
        if rec:
            for row in rec.get('rows') or []:
                rows.append(row)
        y, m = _add_months(y, m, 1)
    total = 0.0
    for row in rows:
        total += float(row.get('monthly') or 0)
    html += '<div class="er-stats"><div><span>Schedules</span><strong>' + str(len(rows)) + '</strong></div>'
    html += '<div><span>Estimated monthly</span><strong>' + _fmt_money(total) + '</strong></div></div>'
    html += _list_actions(rows, 'people_id', 'schedules', 'Cancelled recurring')
    html += '<div class="table-scroll"><table class="er-detail people-table"><thead><tr>'
    html += '<th>Person</th><th>Funds</th><th>Frequency</th><th>End date</th><th>Est. monthly</th></tr></thead><tbody>'
    if not rows:
        html += '<tr><td colspan="5">No schedules end in this window.</td></tr>'
    for row in rows:
        html += '<tr><td>' + _person_link(row.get('people_id'), row.get('name')) + '</td>'
        html += '<td>' + _html(', '.join(row.get('funds') or [])) + '</td>'
        html += '<td>' + _html(FREQ_NAME.get(_i(row.get('freq')), 'Recurring')) + '</td>'
        html += '<td>' + _html(_fmt_day(row.get('when'))) + '</td>'
        html += '<td class="er-num">' + _fmt_money(row.get('monthly')) + '</td></tr>'
    html += '</tbody></table></div>'
    return html


def _css():
    # Metrics Dashboard palette. Navy and Artisan are that standard.
    ink = NAVY
    navy = NAVY
    azure = NAVY
    hawkes = GRAY
    linen = WHITE
    forest = FOREST
    vermillion = VERMILLION
    crusta = ARTISAN
    return (
        '.sm-root{display:block!important;max-width:1400px;margin:0 auto;padding:20px;'
        'font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'
        'background:#FFFFFF!important;color:#14283C!important}'
        '.sm-root .dashboard-header{background:#14283C;color:#FFFFFF!important;padding:18px 24px 16px;'
        'border-radius:12px;margin:0 auto 12px;box-shadow:0 4px 15px rgba(20,40,60,.25);'
        'text-align:center;max-width:960px}'
        '.sm-root .dashboard-header h1{margin:0;font-size:18px;font-weight:600;color:#FFFFFF!important;'
        'letter-spacing:0}'
        '.hdr-actions{display:flex;align-items:center;justify-content:center;gap:10px;margin-top:8px;flex-wrap:wrap}'
        '.role-pill{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:600;'
        'background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.35);color:#FFFFFF}'
        '.btn-refresh{display:inline-block;padding:4px 12px;border-radius:12px;font-size:12px;font-weight:700;'
        'background:#FFFFFF;color:#14283C!important;text-decoration:none!important}'
        '.dash-nav{text-align:center;margin:0 0 14px;background:#FFFFFF;border:1px solid #EEF0F2;'
        'border-radius:10px;padding:8px 10px;position:relative}'
        '.dash-nav-caret{position:absolute;top:4px;right:6px;width:24px;height:24px;padding:0;'
        'display:inline-flex;align-items:center;justify-content:center;border:1px solid #14283C;'
        'background:#FFFFFF;border-radius:4px;color:#14283C;cursor:pointer}'
        '.dash-nav.is-collapsed .dash-nav-body{display:none!important}'
        '.dash-nav-segment{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 6px}'
        '.sm-root .dash-tab{display:inline-block;border:1px solid #EEF0F2;background:#FFFFFF;'
        'color:#14283C!important;padding:4px 10px;border-radius:6px;font-weight:600;font-size:12px;'
        'text-decoration:none!important;margin:1px 2px}'
        '.sm-root .dash-tab.active{border-color:#14283C;background:#14283C;color:#FFFFFF!important}'
        '.cover-head-center,.cover-head-center h2,.cover-head-center .meta-line{text-align:center}'
        '.sm-root .cover-head h2,.sm-root .er-title h1{margin:8px 0 4px;color:#14283C;font-weight:400;'
        'font-size:28px;letter-spacing:0}'
        '.meta-line,.sm-root .er-title p{color:#14283C;opacity:.7;font-size:13px;font-weight:400;margin:4px 0 10px}'
        '.vbs-card,.er-card{background:#FFFFFF;border:1px solid #E2E5E8;border-radius:12px;padding:16px;'
        'margin:0 0 16px}'
        '.vbs-card h3,.er-card h2,.sm-root h3{margin:0 0 8px;color:#14283C;font-size:18px;font-weight:600}'
        '.info-banner,.er-banner{background:#EEF0F2;border:1px solid #E2E5E8;color:#14283C;padding:10px 12px;'
        'border-radius:8px;margin:0 0 12px}'
        '.info-banner.danger,.er-banner-bad{background:#FFFFFF;border:1px solid #DD5B58;color:#DD5B58}'
        '.sm-root .btn-primary,.er-btn{border:none;border-radius:8px;padding:8px 14px;font-weight:700;'
        'cursor:pointer;font-size:13px;background:#14283C;color:#FFFFFF!important}'
        '.er-btn-quiet,.btn-secondary{background:#FFFFFF;color:#14283C!important;border:1px solid #E2E5E8}'
        '.btn-tag-add{background:#EEF0F2;color:#14283C!important;border:none;border-radius:8px;'
        'padding:8px 14px;font-weight:700;font-size:13px;cursor:pointer}'
        '.list-actions{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 8px}'
        '.list-actions p{margin:0}'
        '.table-scroll,.er-table-wrap{overflow-x:auto}'
        '.people-table th,.er-detail thead th{cursor:pointer}'
        '.delta-up{color:#14283C}'
        '.delta-down{color:#DD5B58}'
        '.delta-flat{color:#14283C;opacity:.7}'
        '.census-pct-up{color:#005C3B}'
        '.census-pct-down{color:#E52300}'
        '.empty-state{padding:16px;color:#14283C;opacity:.65;text-align:center}'
        '.tag-modal-overlay{display:none;position:fixed;inset:0;background:rgba(20,40,60,.45);'
        'align-items:center;justify-content:center;z-index:20}'
        '.tag-modal-overlay.visible{display:flex}'
        '.tag-modal{background:#FFFFFF;border-radius:12px;max-width:420px;width:calc(100% - 32px);'
        'overflow:hidden}'
        '.tag-modal h3{margin:0;padding:12px 14px;background:#14283C;color:#FFFFFF;font-size:16px}'
        '.tag-modal .tag-body{padding:14px}'
        '.tag-modal label{display:block;font-size:13px;font-weight:700;color:#14283C;margin:0 0 8px}'
        '.tag-modal input[type=text]{display:block;width:100%;box-sizing:border-box;margin-top:4px;'
        'padding:8px 10px;border:1px solid #E2E5E8;border-radius:8px;font:inherit}'
        '.er{max-width:1400px;margin:0 auto;padding:0 0 40px;'
        'font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'
        'color:' + ink + ';background:#fff}'
        '.er-title{text-align:center;margin:0 0 12px}'
        '.er-title h1{margin:0;font-size:28px;letter-spacing:.04em;color:' + ink + '}'
        '.er-title p{margin:4px 0 0;font-size:18px;font-weight:700}'
        '.er-tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center;'
        'justify-content:space-between;background:' + linen + ';padding:10px 12px;border-radius:10px;margin:0 0 14px}'
        '.er-tools-right,.er-tabs{display:flex;flex-wrap:wrap;gap:6px;align-items:center}'
        '.er-picker{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0}'
        '.er-picker select,.er-form select,.er-form input[type=text],.er-finder input{font:inherit;padding:6px 8px;'
        'border:1px solid ' + navy + ';border-radius:6px;color:' + ink + ';background:#fff}'
        '.er-btn{font:inherit;font-weight:700;background:' + navy + ';color:#fff;border:0;'
        'border-radius:6px;padding:7px 12px;cursor:pointer}'
        '.er-btn-quiet{background:#fff;color:' + navy + ';border:1px solid ' + navy + '}'
        '.er-step,.er-tab{color:' + navy + ';font-weight:700;text-decoration:none;padding:4px 8px}'
        '.er-tab.is-on{background:' + navy + ';color:#fff;border-radius:6px}'
        '.er-pill{background:' + hawkes + ';color:' + navy + ';border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700}'
        '.er-lead,.er-foot{font-size:14px;line-height:1.45;margin:8px 0 12px}'
        '.er-foot a,.er-lead a,.er-label a{color:' + azure + '}'
        '.er-banner{padding:10px 12px;border-radius:8px;margin:0 0 12px;background:' + linen + '}'
        '.er-banner-ok{border-left:4px solid ' + forest + '}'
        '.er-banner-bad{border-left:4px solid ' + vermillion + '}'
        '.er-banner-note{border-left:4px solid ' + crusta + '}'
        '.er-banner ul{margin:6px 0 0 18px;padding:0}'
        '.er-table-wrap{overflow-x:auto;margin:0 0 8px}'
        '.er-grid{border-collapse:collapse;width:100%;min-width:760px;background:#fff}'
        '.er-grid caption{caption-side:top;background:' + navy + ';color:#fff;font-weight:700;'
        'font-size:16px;padding:8px 10px;text-align:center}'
        '.er-grid th,.er-grid td{border:1px solid ' + navy + ';padding:8px 10px;font-size:14px}'
        '.er-grp{text-align:center;color:#fff;letter-spacing:.04em}'
        '.er-grp-m{background:' + azure + '}'
        '.er-grp-y{background:' + navy + '}'
        '.er-grid thead tr:nth-child(2) th,.er-grid thead tr:only-child th{background:' + hawkes + ';color:' + navy + ';font-size:13px}'
        '.er-corner{background:' + hawkes + '}'
        '.er-label{text-align:left;background:' + hawkes + ';color:' + navy + ';font-weight:700;white-space:nowrap}'
        '.er-need{display:block;font-weight:600;font-size:11px;color:' + ARTISAN + '}'
        '.er-num{text-align:right;font-variant-numeric:tabular-nums;font-weight:700;white-space:nowrap}'
        '.er-form textarea{display:block;width:100%;max-width:520px;min-height:88px;margin-top:4px;'
        'font:inherit;font-weight:400;padding:6px 8px;border:1px solid ' + navy + ';border-radius:6px;color:' + ink + '}'
        '.er-split{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin:0 0 8px}'
        '.er-split .er-card{margin:0}'
        '.er-split .er-detail{min-width:0}'
        '.er-block{margin:0 0 18px}'
        '.er-block > h2{margin:0 0 8px;color:' + navy + ';font-size:18px}'
        '.er-num a{color:' + azure + ';text-decoration:none;display:inline-block;min-width:2.5em}'
        '.er-num a:hover{text-decoration:underline}'
        '.er-empty{background:' + linen + '}'
        '.er-up{color:' + forest + '}'
        '.er-down{color:' + ARTISAN + '}'
        '.er-flat{color:' + ink + '}'
        '.er-na{color:' + navy + ';font-weight:600}'
        '.er-card{background:' + linen + ';border-radius:10px;padding:14px 16px;margin:0 0 14px}'
        '.er-card h2,.er h3{margin:0 0 8px;color:' + navy + ';font-size:18px}'
        '.er-card ul{margin:8px 0 0 18px;padding:0}'
        '.er-card li{margin:0 0 8px}'
        '.er-form label,.er-finder{display:block;margin:0 0 8px;font-size:13px;font-weight:700;color:' + navy + '}'
        '.er-form input[type=text]{display:block;width:100%;max-width:420px;margin-top:4px;font-weight:400}'
        '.er-finder{display:flex;gap:8px;align-items:center}'
        '.er-finder input{flex:1;max-width:420px;font-weight:400}'
        '.er-row{border:1px solid ' + navy + ';border-radius:8px;margin:0 0 12px;padding:8px 12px 4px;background:#fff}'
        '.er-row legend{font-weight:700;color:' + navy + ';padding:0 6px}'
        '.er-check{font-weight:600}'
        '.er-actions{display:flex;gap:8px;flex-wrap:wrap}'
        '.er-detail{border-collapse:collapse;width:100%;background:#fff;min-width:640px}'
        '.er-detail th,.er-detail td{border:1px solid ' + hawkes + ';padding:6px 8px;font-size:13px;text-align:left;vertical-align:top}'
        '.er-detail th{background:' + navy + ';color:#fff}'
        '.er-detail tbody th{background:' + hawkes + ';color:' + navy + ';font-weight:700}'
        '.er-detail .er-num{text-align:right}'
        '.er-id{color:' + navy + ';font-weight:600;font-size:12px}'
        '.er-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:0 0 12px}'
        '.er-stats div{background:' + linen + ';border-radius:8px;padding:8px 10px}'
        '.er-stats span{display:block;font-size:12px;color:' + navy + ';font-weight:700}'
        '.er-stats strong{font-size:22px}'
        '.er-week{background:#fff;border:1px solid ' + hawkes + ';border-radius:8px;margin:0 0 8px;padding:6px 10px}'
        '.er-week summary{cursor:pointer;font-weight:700;color:' + navy + '}'
        '.er-back{margin:0 0 8px}'
        '.er-back a{color:' + azure + ';font-weight:700;text-decoration:none}'
        '.er code{background:#fff;padding:1px 4px}'
        '.er-grp-m{background:#EEF0F2;color:#14283C}'
        '.er-num a,.er-foot a,.er-lead a,.er-back a{color:#14283C!important;font-weight:600}'
        '@media (max-width:720px){'
        '.sm-root{padding:10px}'
        '.sm-root .dashboard-header{padding:14px 12px;max-width:100%}'
        '.sm-root .dashboard-header h1{font-size:15px}'
        '.sm-root .cover-head h2,.sm-root .er-title h1{font-size:22px}'
        '.dash-nav{padding:36px 8px 10px}'
        '.er-split,.er-stats{grid-template-columns:1fr}'
        '.er-form input[type=text],.er-finder input,.sm-root .btn-primary{width:100%;max-width:none;box-sizing:border-box}'
        '.list-actions,.er-tools{flex-direction:column;align-items:stretch}'
        '.people-table,.er-detail{font-size:12px}'
        '}'
        '@media print{.dash-nav,.er-btn,.btn-refresh,.er-back{display:none!important}.sm-root{max-width:none}}'
    )


def _tile_box(box_id, tile, year, month, extra=''):
    return (
        '<div id="' + box_id + '" class="er-tile" data-tile="' + tile + '" data-month="'
        + _month_key(year, month) + '"' + extra + '><p class="empty-state">Loading…</p></div>'
    )


def _shell_body(view, cfg, year, month, qtext):
    """GET body. Placeholders only. The script fills each box with its own POST."""
    if view == 'config':
        return _view_config(cfg, qtext)
    if view == 'drill':
        extra = ' data-row="' + _html(_form_val('row')) + '" data-which="' + _html(_form_val('which') or 'current') + '"'
        return _tile_box('drill-list', 'adrill', year, month, extra)
    if view == 'fdrill':
        if not _is_finance():
            return '<div class="info-banner danger">Giving is limited to the Finance role.</div>'
        extra = ' data-metric="' + _html(_form_val('metric') or 'general') + '" data-which="' + _html(_form_val('which') or 'current') + '"'
        return _tile_box('drill-list', 'fdrill', year, month, extra)
    if view == 'finance':
        if not _is_finance():
            return '<div class="info-banner danger">Giving is limited to the Finance role.</div>'
        return (
            _tile_box('er-fin-budget', 'fin_budget', year, month)
            + _tile_box('er-fin-reach', 'fin_reach', year, month)
            + _tile_box('er-fin-units', 'fin_units', year, month)
            + _tile_box('er-fin-trends', 'fin_trends', year, month)
        )
    return _tile_box('er-attendance', 'attendance', year, month)


def _tag_modal():
    return (
        '<div class="tag-modal-overlay" id="tag-modal-overlay">'
        '<div class="tag-modal" role="dialog" aria-labelledby="tag-modal-title">'
        '<h3 id="tag-modal-title">Add to Tag</h3>'
        '<div class="tag-body">'
        '<p id="tag-modal-count" class="meta-line"></p>'
        '<label>Tag name <input type="text" id="tag-name-input" /></label>'
        '<label><input type="checkbox" id="tag-clear-first" /> Replace the people already on that tag</label>'
        '<label><input type="checkbox" id="tag-open-after" /> Open the tag when finished</label>'
        '<p><button type="button" class="btn-primary" id="tag-confirm">Add</button> '
        '<button type="button" class="btn-secondary" id="tag-cancel">Cancel</button></p>'
        '</div></div></div>'
    )


def _shell(view, body, msg, year, month):
    path = _script_path()
    picker = 'report'
    if view in ('finance', 'fdrill'):
        picker = 'finance'
    refresh = path + '?view=' + ('report' if view in ('report', 'drill') else view)
    if view != 'config':
        refresh += '&amp;month=' + _month_key(year, month)
    parts = [
        '<style type="text/css">' + _css() + '</style>',
        '<div class="sm-root">',
        '<div class="dashboard-header"><h1>' + _html(APP_TITLE) + '</h1>',
        '<div class="hdr-actions"><span class="role-pill">' + _html(_role_label()) + '</span>',
        '<a class="btn-refresh" href="' + refresh + '"><i class="fa fa-refresh" aria-hidden="true"></i> Refresh</a>',
        '</div></div>',
        '<nav class="dash-nav" id="er-dash-nav" aria-label="' + _html(APP_TITLE) + '">',
        '<button type="button" class="dash-nav-caret" id="er-nav-caret" aria-expanded="true" title="Collapse menu">',
        '<i class="fa fa-caret-up" aria-hidden="true"></i></button>',
        '<div class="dash-nav-body"><div class="dash-nav-segment">',
    ]
    tabs = (
        ('report', 'Attendance', view in ('report', 'drill')),
        ('finance', 'Finance', view in ('finance', 'fdrill')),
    )
    for key, label, on in tabs:
        cls = 'dash-tab' + (' active' if on else '')
        href = _href_report(year, month) if key == 'report' else _href_tab('finance', year, month)
        parts.append('<a class="' + cls + '" href="' + href + '">' + label + '</a>')
    if _is_admin():
        cls = 'dash-tab' + (' active' if view == 'config' else '')
        parts.append('<a class="' + cls + '" href="' + _href_config() + '">Config</a>')
    parts.append('</div></div></nav>')
    if view != 'config':
        parts.append(_month_picker(year, month, picker))
    if msg:
        parts.append('<div class="info-banner">' + _html(msg) + '</div>')
    parts.append(body or '')
    parts.append(_tag_modal())
    parts.append('</div>')
    try:
        model.Script = _page_script()
    except:
        pass
    return ''.join(parts)


def _page_script():
    # Starts with <script> so PyScriptForm emits it as-is. jQuery is already loaded.
    return (
        '<script>'
        '$(function(){'
        'var caret=document.getElementById("er-nav-caret");'
        'if(caret){caret.onclick=function(){'
        'var nav=document.getElementById("er-dash-nav");if(!nav)return;'
        'var collapsed=nav.className.indexOf("is-collapsed")>=0;'
        'nav.className=collapsed?"dash-nav":"dash-nav is-collapsed";'
        'caret.setAttribute("aria-expanded",collapsed?"true":"false");'
        'var icon=caret.getElementsByTagName("i")[0];'
        'if(icon){icon.className=collapsed?"fa fa-caret-up":"fa fa-caret-down";}'
        '};}'
        'function fail(box){box.innerHTML="";var d=document.createElement("div");'
        'd.className="info-banner danger";d.textContent="Unavailable";box.appendChild(d);}'
        'function bindSort(root){'
        'var tables=root.querySelectorAll("table.people-table");var t,h,i;'
        'for(t=0;t<tables.length;t++){'
        'if(!tables[t].tHead)continue;'
        'h=tables[t].tHead.rows[0].cells;'
        'for(i=0;i<h.length;i++){h[i].onclick=function(){sortTable(this);};}'
        '}}'
        'function sortTable(th){var table=th;while(table&&table.tagName!=="TABLE")table=table.parentNode;'
        'if(!table||!table.tBodies||!table.tBodies[0])return;'
        'var idx=th.cellIndex;var dir=th.getAttribute("data-dir")==="asc"?"desc":"asc";'
        'var heads=table.tHead.rows[0].cells;var i;'
        'for(i=0;i<heads.length;i++)heads[i].removeAttribute("data-dir");'
        'th.setAttribute("data-dir",dir);'
        'var rows=Array.prototype.slice.call(table.tBodies[0].rows);'
        'rows.sort(function(a,b){'
        'var ta=(a.cells[idx]?a.cells[idx].textContent:"").replace(/[$,()]/g,"");'
        'var tb=(b.cells[idx]?b.cells[idx].textContent:"").replace(/[$,()]/g,"");'
        'var na=parseFloat(ta),nb=parseFloat(tb);'
        'if(!isNaN(na)&&!isNaN(nb)&&ta.replace(/\\s/g,"")!=="")return dir==="asc"?na-nb:nb-na;'
        'ta=ta.toLowerCase();tb=tb.toLowerCase();'
        'if(ta<tb)return dir==="asc"?-1:1;if(ta>tb)return dir==="asc"?1:-1;return 0;});'
        'var body=table.tBodies[0];for(i=0;i<rows.length;i++)body.appendChild(rows[i]);}'
        'var boxes=document.querySelectorAll("[data-tile]");var b;'
        'for(b=0;b<boxes.length;b++){(function(box){'
        'var data={tile:box.getAttribute("data-tile")};'
        'var keys=["month","row","which","metric","q"];var k,v;'
        'for(k=0;k<keys.length;k++){v=box.getAttribute("data-"+keys[k]);if(v)data[keys[k]]=v;}'
        '$.post(window.location.pathname,data).done(function(d){'
        'var r;try{r=JSON.parse(d);}catch(e){return fail(box);}'
        'if(!r||r.error){box.innerHTML="";var ban=document.createElement("div");'
        'ban.className="info-banner danger";'
        'ban.textContent=r&&r.error==="not authorized"?"Not authorized.":"Unavailable";'
        'box.appendChild(ban);return;}'
        'box.innerHTML=r.html||"";bindSort(box);'
        '}).fail(function(){fail(box);});'
        '})(boxes[b]);}'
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
        '$(document).on("click",".btn-tag-add",function(){openTag(this);});'
        '$("#tag-cancel").on("click",closeTag);'
        '$("#tag-confirm").on("click",function(){'
        'if(!tagBtn)return;'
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
        '.fail(function(){window.alert("Tag was not saved.");});'
        '});'
        '});'
        '</script>'
    )


def _print_tile(html):
    try:
        print json.dumps({'html': _banners('') + (html or '')})
    except:
        print '{"error": "tile failed"}'


def _tile_fail(ex):
    if _form_val('debug') == '1' and _is_admin():
        try:
            print json.dumps({'error': 'tile failed', 'detail': _s(_ex_msg(ex))[:300]})
            return
        except:
            pass
    print '{"error": "tile failed"}'


def _begin_tile():
    global _WARNINGS, _NOTES, _FUND_CACHE
    _WARNINGS = []
    _NOTES = []
    _FUND_CACHE = {}


def tile_attendance():
    _begin_tile()
    cfg = _load_config(True)
    year, month = _selected_month()
    try:
        _print_tile(_view_report(cfg, year, month, _is_admin()))
    except Exception, ex:
        _tile_fail(ex)


def tile_adrill():
    _begin_tile()
    cfg = _load_config(True)
    year, month = _selected_month()
    try:
        _print_tile(_view_drill(cfg, year, month, _is_admin()))
    except Exception, ex:
        _tile_fail(ex)


def _finance_tile(section):
    if not _is_finance():
        print '{"error": "not authorized"}'
        return
    _begin_tile()
    cfg = _load_config(True)
    year, month = _selected_month()
    try:
        _print_tile(_view_finance(cfg, year, month, _is_admin(), section))
    except Exception, ex:
        _tile_fail(ex)


def tile_fin_budget():
    _finance_tile('budget')


def tile_fin_reach():
    _finance_tile('reach')


def tile_fin_units():
    _finance_tile('units')


def tile_fin_trends():
    _finance_tile('trends')


def tile_fdrill():
    if not _is_finance():
        print '{"error": "not authorized"}'
        return
    _begin_tile()
    cfg = _load_config(True)
    year, month = _selected_month()
    try:
        _print_tile(_view_fdrill(cfg, year, month, _is_admin()))
    except Exception, ex:
        _tile_fail(ex)


def tile_config_funds():
    if not _is_admin():
        print '{"error": "not authorized"}'
        return
    _begin_tile()
    cfg = _load_config(True)
    try:
        general, operating, reach = _resolved_funds(cfg)
        names = _fund_names(general + operating + reach)
        html = '<p class="meta-line">Resolved now. General: ' + _html(_fund_phrase(general, names))
        html += '. Operating: ' + _html(_fund_phrase(operating, names))
        html += '. REACH: ' + _html(_fund_phrase(reach, names)) + '.</p>'
        _print_tile(html)
    except Exception, ex:
        _tile_fail(ex)


def tile_config_search():
    if not _is_admin():
        print '{"error": "not authorized"}'
        return
    _begin_tile()
    cfg = _load_config(True)
    try:
        _print_tile(_config_search_html(cfg, _form_val('q')))
    except Exception, ex:
        _tile_fail(ex)


def tile_config_catalog():
    if not _is_admin():
        print '{"error": "not authorized"}'
        return
    _begin_tile()
    cfg = _load_config(True)
    try:
        _print_tile(_config_catalog_html(cfg))
    except Exception, ex:
        _tile_fail(ex)


TILES = {
    'attendance': tile_attendance,
    'adrill': tile_adrill,
    'fin_budget': tile_fin_budget,
    'fin_reach': tile_fin_reach,
    'fin_units': tile_fin_units,
    'fin_trends': tile_fin_trends,
    'fdrill': tile_fdrill,
    'config_funds': tile_config_funds,
    'config_search': tile_config_search,
    'config_catalog': tile_config_catalog,
}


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
    ids = []
    seen = {}
    for part in _s(people_ids_raw).replace(';', ',').split(','):
        n = _i(part)
        if n > 0 and n not in seen:
            seen[n] = True
            ids.append(n)
    if not ids:
        return {'error': 'No people to add to the tag.'}
    clear = _s(clear_first).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + ','.join([str(n) for n in ids]) + "'"
    model.AddTag(query, tag_name, int(owner_id), clear)
    try:
        import urllib
        tag_q = urllib.quote(tag_name.encode('utf-8'))
    except:
        tag_q = tag_name.replace(' ', '%20')
    return {'ok': True, 'count': len(ids), 'tag_url': '/Tags?tag=' + tag_q}


def _save_post(cfg, year, month):
    action = _form_val('action')
    if action == 'add_to_tag':
        try:
            print json.dumps(_add_people_to_tag(
                _form_val('people_ids'), _form_val('tag_name'), _form_val('clear_first'),
            ))
        except Exception, ex:
            _tile_fail(ex)
        return
    if not _is_admin():
        print '{"error": "not authorized"}'
        return
    if action not in ('save_config', 'add_row'):
        print '{"error": "unknown tile"}'
        return
    cfg, notes = _cfg_from_form(cfg)
    message = 'Config saved.'
    if action == 'add_row':
        if len(cfg.get('rows') or []) >= MAX_ROWS:
            message = 'The report already has ' + str(MAX_ROWS) + ' rows.'
        else:
            cfg['rows'].append(_blank_row(len(cfg['rows']) + 1))
            _unique_keys(cfg['rows'])
            message = 'Row added.'
    if notes:
        message = message + ' ' + ' '.join(notes)
    try:
        _save_config(cfg)
    except Exception, ex:
        _redirect('Config was not saved. ' + _ex_msg(ex)[:180], 'config', _month_key(year, month))
        return
    _redirect(message, 'config', _month_key(year, month))


def main():
    global _WARNINGS, _NOTES, _FUND_CACHE
    _WARNINGS = []
    _NOTES = []
    _FUND_CACHE = {}
    model.Title = APP_TITLE
    model.Header = APP_TITLE
    try:
        model.Styles = ''
    except:
        pass
    is_post = False
    try:
        is_post = _s(model.HttpMethod).lower() == 'post'
    except:
        is_post = False
    # SEC-01 before any query or write, on GET and POST.
    if not _allowed():
        if is_post:
            print '{"error": "not authorized"}'
        else:
            _show(_shell('report', '<div class="info-banner danger">Not authorized.</div>', '', _today().year, _today().month))
        return
    year, month = _selected_month()
    if is_post:
        action = _form_val('action')
        if action:
            cfg = _load_config(True)
            _save_post(cfg, year, month)
            return
        fn = TILES.get(_form_val('tile'))
        if not fn:
            print '{"error": "unknown tile"}'
            return
        fn()
        return
    cfg = _load_config(False)
    can_admin = _is_admin()
    view = _s(_form_val('view')).lower()
    if view not in ('report', 'drill', 'finance', 'fdrill', 'config'):
        view = 'report'
    if view == 'config' and not can_admin:
        view = 'report'
    _show(_shell(view, _shell_body(view, cfg, year, month, _form_val('q')), _form_val('msg'), year, month))


try:
    main()
except Exception, ex:
    err = (
        '<div style="background:#FFFFFF;border-left:4px solid #DD5B58;color:#14283C;'
        'padding:16px;margin:12px;font-family:sans-serif"><strong>Executive Report error</strong>'
        '<pre style="white-space:pre-wrap">' + _html(_ex_msg(ex)) + '\n' + _html(traceback.format_exc()) + '</pre></div>'
    )
    try:
        _show(err)
    except:
        print err
