#Roles=Access
# Script: KidsMinistryCentral.py
# Purpose: Faith Kids Ministry Central. Same command-center shape as
#   Student Ministry: Home (class attendance, FY events, decisions,
#   baptisms, leader tiles), Volunteers, Demographics, and Ministry
#   outcomes. Faith Littles, Kindergarten through 5th, and Refuge 6 are
#   involvements, not small groups. Each class has a roster Org# and an
#   optional previous Org# so year-over-year can use both pools while
#   registration-form involvements replace the old ones (about 3 years).
#   Event detail launches Involvement Dashboard; volunteer intake launches
#   Onboarding.
# Author: Jake Pierson
# Date: 2026-12-15
#   Volunteers, Demographics, Ministry, Grades, and the Home sections
#   Milestones, Leadership, and Events are parked. Only Home and Config run.
#
# Install: Special Content -> Python Scripts -> name KidsMinistryCentral
# Run: /PyScriptForm/KidsMinistryCentral
# Config: Special Content -> Text -> KidsMinistryCentralConfig
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - print without parentheses; except Exception, ex
#   - Put UI in model.Form on GET (PyScriptForm ignores Output)
#   - Prefer model.DynamicData() for SQL params
#   - Prefer token replace / concat over .format() for large HTML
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

APP_TITLE = 'Kids Ministry Central'
CONFIG_CONTENT_NAME = 'KidsMinistryCentralConfig'
SCRIPT_FALLBACK = 'KidsMinistryCentral'
# All Next Generation involvements (Kids, Awana, Students, events) sit under this Program.
NEXT_GEN_PROGRAM_ID = 1112
# Kids event division is not Student Ministry division 46. Set it on Config.
EVENT_DIVISION_ID = 0
# Volunteer Program — serving-outside involvements. Same FCC default as Students.
VOLUNTEER_PROGRAM_ID = 1120
# Volunteer onboarding pipeline involvement (Prospect member type).
VOLUNTEER_LIST_ORGID = 85
# Weekly Sunday in-person service attendance (two meeting times, head count).
SUNDAY_ATTEND_ORGID = 35
# Ministry Win notes org. 0 until a Kids registration involvement is set on Config.
WINS_ORGID = 0
HEADER_LOGO_URL = ''

# FCC brand. Header Downriver, ink Black Pearl, accent Crusta, links Azure.
# Keys match the Student Ministry layout so the shared CSS can stay.
BRAND = {
    'navy': '#012B58',
    'white': '#FFFFFF',
    'gray': '#F5F4E8',
    'dark-gray': '#001429',
    'artisan': '#FF7941',
    'azure': '#019CFF',
    'forest': '#005C3B',
    'vermillion': '#E52300',
}

# key, current Org# field, previous Org# field, label, sort index.
# -1 = Faith Littles (not a grade). 0 = Kindergarten … 6 = Refuge 6.
# Current Org# is the roster. Previous Org# supplies dates the current org has no meeting,
# for the years while registration-form involvements replace the old ones.
GRADE_SPECS = [
    ('fl', 'grade_fl_orgid', 'grade_fl_prior_orgid', 'Faith Littles', -1),
    ('k', 'grade_k_orgid', 'grade_k_prior_orgid', 'Kindergarten', 0),
    ('1', 'grade_1_orgid', 'grade_1_prior_orgid', '1st Grade', 1),
    ('2', 'grade_2_orgid', 'grade_2_prior_orgid', '2nd Grade', 2),
    ('3', 'grade_3_orgid', 'grade_3_prior_orgid', '3rd Grade', 3),
    ('4', 'grade_4_orgid', 'grade_4_prior_orgid', 'Crew 45: 4th Grade', 4),
    ('5', 'grade_5_orgid', 'grade_5_prior_orgid', 'Crew 45: 5th Grade', 5),
    ('6', 'grade_6_orgid', 'grade_6_prior_orgid', 'Refuge 6', 6),
]

# MeetingDate hour. Same 9:00 / 11:00 split as the worship attendance widget.
ATT_SCHEDULES = (
    ('am9', 9, '9:00 AM'),
    ('am11', 11, '11:00 AM'),
)

# key, config field, default SubGroup name, card id.
# A person may be in more than one of these on the leaders involvement.
ROLE_SPECS = (
    ('greeters', 'greeters_group_name', 'Greeters', 'sm-vol-greeters'),
    ('supervisors', 'supervisors_group_name', 'Supervisors', 'sm-vol-supervisors'),
    ('teachers', 'teachers_group_name', 'Teachers', 'sm-vol-teachers'),
    ('shepherds', 'shepherds_group_name', 'Shepherds', 'sm-vol-shepherds'),
)

NAV_TABS_TOP = [
    ('home', 'Home'),
    ('config', 'Config'),
]
# Parked until Home is stable: volunteers, demographics, ministry, grades.
NAV_TABS_MAIN = []

TITLE_MAP = {
    'home': 'Home',
    'volunteers': 'Volunteers',
    'demographics': 'Demographics',
    'ministry': 'Ministry',
    'grades': 'Grades',
    'config': 'Config',
}

_CONFIG_LOAD_INFO = ''
_LOAD_WARNINGS = []
_KEYWORD_CACHE = {}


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


def _unquote(val):
    """Strip wrapping quotes from Extra Value text. Stored quotes are not needed on screen."""
    s = _s(val)
    while len(s) >= 2 and (
            (s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    if s == '' or s == 'None' or s == 'null':
        return ''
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


def _round_half_up(n):
    """0.4 and below down, 0.5 and above up. Returns an int."""
    try:
        x = float(n)
    except:
        return 0
    if x >= 0:
        return int(math.floor(x + 0.5))
    return int(math.ceil(x - 0.5))


def _avg_label(avg, weeks=None):
    if weeks is not None and _i(weeks) <= 0:
        return '—'
    if avg is None:
        return '—'
    return str(_round_half_up(avg))


def _unique_people_count(people):
    seen = {}
    n = 0
    for p in people or []:
        pid = _i(p.get('people_id'))
        if pid > 0 and pid not in seen:
            seen[pid] = True
            n += 1
    return n


def _student_body_count(cfg):
    """Kids on the grade involvements, excluding Leader member types."""
    return _unique_people_count(_kids_members(cfg))


def _body_pct_label(n, body):
    if _i(body) <= 0:
        return '—'
    pct = _round_half_up(100.0 * float(_i(n)) / float(body))
    return str(pct) + '% of kids enrolled'


def _b(val):
    return _s(val).lower() in ('1', 'true', 'yes', 'on')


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


def _dd():
    return model.DynamicData()


def _warn(msg):
    _LOAD_WARNINGS.append(_s(msg))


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


def _refresh_href(view):
    """Reload the current view, keeping list/filter/drill query params."""
    href = _script_path() + '?view=' + _s(view or 'home')
    for key in ('drill', 'att', 'list', 'grade', 'gender', 'school', 'q', 'group', 'full', 'part'):
        val = _s(_form_val(key))
        if val:
            href += '&' + key + '=' + _url_enc(val)
    href += '&refresh=1'
    if _s(_form_val('drill')):
        href += '#sm-drill-list'
    elif view == 'volunteers':
        href += _vol_list_hash(_s(_form_val('list')))
    elif _s(_form_val('section')) == 'serving':
        href += '#sm-serving-beyond'
    elif view == 'demographics' and (
            _s(_form_val('grade')) or _s(_form_val('gender'))
            or _s(_form_val('school')) or _s(_form_val('q'))):
        href += '#sm-filtered-list'
    return href


def _refresh_button(view):
    return (
        '<a class="btn-refresh" href="' + _refresh_href(view) + '" title="Reload this page">'
        '<i class="fa fa-refresh" aria-hidden="true"></i> Refresh</a>'
    )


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


def _show(html):
    if model.HttpMethod == 'get':
        model.Form = html
    else:
        print html


def _redirect(msg='', view=''):
    qs = []
    if view:
        qs.append('view=' + view)
    if msg:
        qs.append('msg=' + model.UrlEncode(msg))
    url = _script_path()
    if qs:
        url = url + '?' + '&'.join(qs)
    print 'REDIRECT=' + url


def _json_out(obj):
    print json.dumps(obj)


def _today():
    return datetime.date.today()


def _ymd(d):
    if d is None:
        return ''
    try:
        return d.strftime('%Y-%m-%d')
    except:
        return _s(d)[:10]


def _date_display(d):
    """User-facing date: July 1, 2026. Accepts date or parseable value."""
    if d is None:
        return ''
    dt = d
    if not isinstance(d, datetime.date):
        dt = _parse_date(d)
    if dt is None:
        return ''
    try:
        return dt.strftime('%B ') + str(int(dt.day)) + ', ' + str(int(dt.year))
    except:
        return _ymd(dt)


def _dt_display(val):
    """Meeting date + time, e.g. Oct 5, 2026 6:30 PM."""
    if _is_null(val):
        return _date_display(val)
    try:
        if hasattr(val, 'Year'):
            y = int(val.Year)
            mo = int(val.Month)
            d = int(val.Day)
            h = int(val.Hour) if hasattr(val, 'Hour') else 0
            mi = int(val.Minute) if hasattr(val, 'Minute') else 0
        else:
            y = int(val.year)
            mo = int(val.month)
            d = int(val.day)
            h = int(getattr(val, 'hour', 0) or 0)
            mi = int(getattr(val, 'minute', 0) or 0)
        hour = h % 12
        if hour == 0:
            hour = 12
        ampm = 'PM' if h >= 12 else 'AM'
        if mi < 10:
            mpart = '0' + str(mi)
        else:
            mpart = str(mi)
        dt = datetime.date(y, mo, d)
        return dt.strftime('%b ') + str(d) + ', ' + str(y) + ' ' + str(hour) + ':' + mpart + ' ' + ampm
    except:
        return _date_display(val)


def _md_display(month, day):
    """Birthday-style date without year: July 1."""
    try:
        dt = datetime.date(2000, _i(month), _i(day))
        return dt.strftime('%B ') + str(int(dt.day))
    except:
        return ''


def _parse_date(val):
    if _is_null(val):
        return None
    try:
        if hasattr(val, 'Year') and hasattr(val, 'Month'):
            return datetime.date(int(val.Year), int(val.Month), int(val.Day))
    except:
        pass
    s = _s(val)
    if len(s) >= 10:
        try:
            return datetime.datetime.strptime(s[:10], '%Y-%m-%d').date()
        except:
            return None
    return None


def _parse_date_loose(val):
    """Parse ISO, US, or Month Day, Year strings. Returns None if not a date."""
    dt = _parse_date(val)
    if dt:
        return dt
    s = _s(val).strip()
    if not s:
        return None
    for fmt in ('%m/%d/%Y', '%m/%d/%y', '%B %d, %Y', '%b %d, %Y', '%m-%d-%Y', '%Y/%m/%d'):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except:
            pass
    return None


def _when_display(ev):
    """When column: meeting dates. One date if same day; otherwise First – Last."""
    first = (ev or {}).get('first')
    last = (ev or {}).get('last')
    first_s = _date_display(first)
    last_s = _date_display(last)
    if first_s and last_s and first_s != last_s:
        return first_s + ' – ' + last_s
    return first_s or last_s or '—'


def _fy_bounds(d=None):
    """July 1 – June 30. End is exclusive (next July 1)."""
    if d is None:
        d = _today()
    if d.month >= 7:
        start = datetime.date(d.year, 7, 1)
    else:
        start = datetime.date(d.year - 1, 7, 1)
    end = datetime.date(start.year + 1, 7, 1)
    return start, end


def _week_start(d, dow):
    """dow: 0=Monday … 6=Sunday (datetime.weekday)."""
    dow = _i(dow, 2)
    if dow < 0 or dow > 6:
        dow = 2
    delta = (d.weekday() - dow) % 7
    return d - datetime.timedelta(days=delta)


def _add_days(d, n):
    return d + datetime.timedelta(days=_i(n))


def _academic_year_start(d=None):
    """Academic year starts September 1. Jan–Aug belongs to the prior Sept."""
    if d is None:
        d = _today()
    if d.month >= 9:
        return datetime.date(d.year, 9, 1)
    return datetime.date(d.year - 1, 9, 1)


def _academic_fq_specs(today=None):
    """id, label, subtitle, start, end-exclusive."""
    if today is None:
        today = _today()
    ay_y = _academic_year_start(today).year
    return [
        ('fq1', 'FQ1', 'September', datetime.date(ay_y, 9, 1), datetime.date(ay_y, 10, 1)),
        ('fq2', 'FQ2', 'Oct – Dec', datetime.date(ay_y, 10, 1), datetime.date(ay_y + 1, 1, 1)),
        ('fq3', 'FQ3', 'Jan – Mar', datetime.date(ay_y + 1, 1, 1), datetime.date(ay_y + 1, 4, 1)),
        ('fq4', 'FQ4', 'April – May', datetime.date(ay_y + 1, 4, 1), datetime.date(ay_y + 1, 6, 1)),
    ]


def _meeting_hour(val):
    """Hour from a SQL datetime, a Python datetime, or a YYYY-MM-DD HH string."""
    if _is_null(val):
        return -1
    try:
        if hasattr(val, 'Hour'):
            return _i(val.Hour)
    except:
        pass
    try:
        if hasattr(val, 'hour'):
            return _i(val.hour)
    except:
        pass
    s = _s(val).replace('T', ' ')
    if len(s) >= 13:
        try:
            return int(s[11:13])
        except:
            return -1
    return -1


def _schedule_for_hour(hour):
    hour = _i(hour)
    for sid, h, _label in ATT_SCHEDULES:
        if hour == h:
            return sid
    return ''


def _days_for_schedule(days, sched):
    """Day counts for one service. Drops the schedule tag so averages stay by date."""
    out = []
    sched = _s(sched)
    for row in days or []:
        if _s(row.get('sched')) == sched:
            out.append({'day': row.get('day'), 'count': row.get('count')})
    return out


def _merge_meeting_days(*lists):
    """Sum classes on the same day and the same service. 9:00 and 11:00 stay apart."""
    by_key = {}
    for days in lists:
        for row in days or []:
            d = row.get('day')
            sched = _s(row.get('sched'))
            if not d or not sched:
                continue
            key = (d, sched)
            by_key[key] = by_key.get(key, 0) + _i(row.get('count'))
    out = []
    keys = list(by_key.keys())
    try:
        keys.sort()
    except:
        pass
    for key in keys:
        n = by_key[key]
        if n > 0:
            out.append({'day': key[0], 'sched': key[1], 'count': n})
    return out


def _prefer_meeting_days(primary, fallback):
    """One count per day and service. The roster org wins when both pools met then."""
    by_key = {}
    for row in fallback or []:
        d = row.get('day')
        sched = _s(row.get('sched'))
        n = _i(row.get('count'))
        if d and sched and n > 0:
            by_key[(d, sched)] = n
    for row in primary or []:
        d = row.get('day')
        sched = _s(row.get('sched'))
        n = _i(row.get('count'))
        if d and sched and n > 0:
            by_key[(d, sched)] = n
    out = []
    keys = list(by_key.keys())
    try:
        keys.sort()
    except:
        pass
    for key in keys:
        out.append({'day': key[0], 'sched': key[1], 'count': by_key[key]})
    return out


def _add_years(d, n):
    """Same month/day n years later (or earlier). Feb 29 becomes Feb 28."""
    if d is None:
        return None
    y = d.year + _i(n)
    try:
        return datetime.date(y, d.month, d.day)
    except:
        return datetime.date(y, d.month, 28)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def _default_config():
    cfg = {
        'version': 1,
        'sunday_attendance_orgid': SUNDAY_ATTEND_ORGID,
        'week_start_dow': 6,
        'event_program_id': NEXT_GEN_PROGRAM_ID,
        'event_division_ids': '',
        'event_date_extra': 'Date',
        'leaders_orgid': 0,
        'littles_leaders_orgid': 0,
        'greeters_group_name': 'Greeters',
        'supervisors_group_name': 'Supervisors',
        'teachers_group_name': 'Teachers',
        'shepherds_group_name': 'Shepherds',
        'onboarding_url': '/PyScriptForm/VolunteerOnboardingDashboard',
        'involvement_dash_url': '/PyScriptForm/InvolvementDashboard',
        'kw_decision': 'Decision to Follow Jesus',
        'kw_stories': 'Stories of Transformation',
        'kw_wins': 'Ministry Win',
        'kw_ministry': 'Ministry: Kids',
        'wins_orgid': WINS_ORGID,
        'baptism_scope': 'enrolled',
        'next_gen_program_id': NEXT_GEN_PROGRAM_ID,
        'student_division_id': 0,
        'awana_division_id': 0,
        'volunteer_program_id': VOLUNTEER_PROGRAM_ID,
        'volunteer_list_orgid': VOLUNTEER_LIST_ORGID,
        'volunteer_extra_orgids': '',
        'view_only_role': '',
        'header_logo_url': HEADER_LOGO_URL,
    }
    for _key, cfg_key, prior_key, _label, _n in GRADE_SPECS:
        cfg[cfg_key] = 0
        cfg[prior_key] = 0
    return cfg


def _parse_id_list(raw):
    out = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        n = _i(part, 0)
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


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


def _raw_content_text(name):
    name = _s(name)
    if not name:
        return ''
    try:
        body = _content_body_as_text(model.TextContent(name)).strip()
        if body:
            return body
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
            body = _content_body_as_text(rows[0].Body).strip()
            if body:
                return body
    except:
        pass
    return ''


def _load_config():
    global _CONFIG_LOAD_INFO
    cfg = _default_config()
    raw = _raw_content_text(CONFIG_CONTENT_NAME)
    if not raw:
        _CONFIG_LOAD_INFO = 'store empty — using script defaults'
        return cfg
    parsed = None
    status = ''
    try:
        parsed = json.loads(raw)
        status = 'ok:json'
    except Exception, ex:
        status = 'json fail: ' + _s(ex)[:60]
        try:
            import clr
            clr.AddReference('System.Web.Extensions')
            from System.Web.Script.Serialization import JavaScriptSerializer
            ser = JavaScriptSerializer()
            parsed = ser.DeserializeObject(raw)
            status = 'ok:javascriptserializer'
        except Exception, ex2:
            status = status + ' / js: ' + _s(ex2)[:40]
            parsed = None
    if isinstance(parsed, dict):
        for k in cfg.keys():
            if k in parsed:
                cfg[k] = parsed[k]
        if _i(cfg.get('next_gen_program_id'), 0) <= 0:
            cfg['next_gen_program_id'] = NEXT_GEN_PROGRAM_ID
        if _i(cfg.get('event_program_id'), 0) <= 0:
            cfg['event_program_id'] = NEXT_GEN_PROGRAM_ID
        if _i(cfg.get('volunteer_program_id'), 0) <= 0:
            cfg['volunteer_program_id'] = VOLUNTEER_PROGRAM_ID
        if _i(cfg.get('sunday_attendance_orgid'), 0) <= 0:
            cfg['sunday_attendance_orgid'] = SUNDAY_ATTEND_ORGID
        if _i(cfg.get('volunteer_list_orgid'), 0) <= 0:
            cfg['volunteer_list_orgid'] = VOLUNTEER_LIST_ORGID
        if not _s(cfg.get('kw_ministry')).strip():
            cfg['kw_ministry'] = 'Ministry: Kids'
        if not _s(cfg.get('greeters_group_name')).strip():
            cfg['greeters_group_name'] = 'Greeters'
        if not _s(cfg.get('supervisors_group_name')).strip():
            cfg['supervisors_group_name'] = 'Supervisors'
        if not _s(cfg.get('teachers_group_name')).strip():
            cfg['teachers_group_name'] = 'Teachers'
        if not _s(cfg.get('shepherds_group_name')).strip():
            cfg['shepherds_group_name'] = 'Shepherds'
        _CONFIG_LOAD_INFO = status + ' · ' + str(len(raw)) + ' chars'
    else:
        _CONFIG_LOAD_INFO = status + ' · defaults only'
    return cfg


def _save_config(cfg):
    text = json.dumps(cfg, indent=2)
    model.WriteContentText(CONFIG_CONTENT_NAME, text)
    return text


def _cfg_i(cfg, key):
    return _i((cfg or {}).get(key), 0)


def _grade_rows(cfg):
    """Faith Littles, Kindergarten through 5th, and Refuge 6."""
    rows = []
    for key, cfg_key, prior_key, label, n in GRADE_SPECS:
        org_id = _cfg_i(cfg, cfg_key)
        prior_id = _cfg_i(cfg, prior_key)
        live_id = org_id if org_id > 0 else prior_id
        rows.append({
            'key': key,
            'cfg_key': cfg_key,
            'prior_key': prior_key,
            'label': label,
            'n': n,
            'org_id': org_id,
            'prior_org_id': prior_id,
            'live_org_id': live_id,
        })
    return rows


def _live_org_id(row):
    return _i((row or {}).get('live_org_id'))


def _class_prefer_pairs(cfg):
    """(roster Org#, previous Org#) for classes that have both."""
    pairs = []
    for row in _grade_rows(cfg):
        new_id = _i(row.get('org_id'))
        prior_id = _i(row.get('prior_org_id'))
        if new_id > 0 and prior_id > 0 and new_id != prior_id:
            pairs.append((new_id, prior_id))
    return pairs


def _class_org_ids(row):
    """Current registration org and the previous org, when each is set."""
    out = []
    seen = {}
    for key in ('org_id', 'prior_org_id', 'live_org_id'):
        n = _i((row or {}).get(key))
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _grade_by_n(cfg, n):
    for row in _grade_rows(cfg):
        if row['n'] == _i(n):
            return row
    return None


def _org_grade_label(cfg, org_id):
    org_id = _i(org_id)
    if org_id <= 0:
        return ''
    for row in _grade_rows(cfg):
        if org_id in _class_org_ids(row):
            return row['label']
    return ''


def _stamp_grade(cfg, people):
    """Grade label comes from which grade involvement the child is on."""
    for p in people or []:
        label = _org_grade_label(cfg, p.get('org_id'))
        if label:
            p['grade'] = label
    return people


_KIDS_MEMBER_ROWS = None


def _kids_members(cfg):
    """One roster read per request. Home does not call this."""
    global _KIDS_MEMBER_ROWS
    if _KIDS_MEMBER_ROWS is not None:
        return _KIDS_MEMBER_ROWS
    people = _org_members(_standing_orgs(cfg), exclude_leaders=True)
    people = _stamp_grade(cfg, people)
    _KIDS_MEMBER_ROWS = people
    return people


def _standing_orgs(cfg):
    """Live roster orgs: the new registration Org# when set, otherwise the previous one."""
    out = []
    seen = {}
    for row in _grade_rows(cfg):
        n = _live_org_id(row)
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _all_class_orgs(cfg):
    """Live and previous orgs. Event discovery skips both pools."""
    out = []
    seen = {}
    for row in _grade_rows(cfg):
        for n in _class_org_ids(row):
            if n not in seen:
                seen[n] = True
                out.append(n)
    return out


def _leader_orgs(cfg):
    """Faith Littles leaders, and Faith Kids / Crew 45 leaders."""
    out = []
    seen = {}
    for key in ('littles_leaders_orgid', 'leaders_orgid'):
        n = _cfg_i(cfg, key)
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _sg_assign_leader_orgs(cfg):
    return _leader_orgs(cfg)


def _exclude_orgs(cfg):
    seen = {}
    out = []
    for n in _all_class_orgs(cfg) + _leader_orgs(cfg):
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _week_dow(cfg):
    """0=Monday … 6=Sunday. Faith Kids classes default to Sunday."""
    raw = _s((cfg or {}).get('week_start_dow'))
    if raw == '':
        return 6
    dow = _i(raw, 6)
    if dow < 0 or dow > 6:
        return 6
    return dow


def _dow_name(dow):
    names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    dow = _i(dow, 6)
    if dow < 0 or dow > 6:
        dow = 6
    return names[dow]


def _named_group_list(raw, fallback=''):
    names = []
    seen = {}
    src = _s(raw)
    if not src:
        src = _s(fallback)
    for part in src.split(','):
        part = part.strip()
        if part and part.lower() not in seen:
            seen[part.lower()] = True
            names.append(part)
    return names


def _group_name_list(cfg):
    return _named_group_list((cfg or {}).get('small_group_names'))


def _campus_group_names(cfg):
    return _named_group_list(
        (cfg or {}).get('campus_group_names'),
        'YCI Leadership, FCA Leadership',
    )


def _coaches_group_name(cfg):
    names = _named_group_list(
        (cfg or {}).get('coaches_group_name'),
        'Refuge Coaches',
    )
    if names:
        return names[0]
    return 'Refuge Coaches'


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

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


def _can_access(cfg):
    if _is_admin():
        return True
    staff = _in_role('Staff') or _in_role('Elders')
    return staff and _in_role('Next Gen')


def _is_view_only(cfg):
    if _is_admin():
        return False
    role = _s(cfg.get('view_only_role'))
    return bool(role) and _in_role(role)


def _can_write(cfg):
    return _can_access(cfg) and not _is_view_only(cfg)


def _resolve_view(cfg):
    view = _s(_form_val('view', '')).lower()
    if view not in ('home', 'config'):
        view = 'home'
    if view == 'config' and not _is_admin():
        view = 'home'
    if not _can_access(cfg):
        view = 'home'
    return view


# ---------------------------------------------------------------------------
# SQL helpers
# ---------------------------------------------------------------------------

def _sql_in_int(ids, prefix):
    """Return (sql_fragment, params_dict_values already added to p). Caller adds values."""
    ids = [n for n in (ids or []) if _i(n) > 0]
    if not ids:
        return 'NULL', []
    parts = []
    names = []
    i = 0
    while i < len(ids):
        nm = prefix + str(i)
        parts.append('@' + nm)
        names.append((nm, ids[i]))
        i += 1
    return ','.join(parts), names


def _bind_ids(p, names):
    for nm, val in names:
        p.AddValue(nm, val)


def _allergy_text_meaningful(text):
    """True only when MedicalDescription looks like a real allergy note."""
    t = _s(text).lower()
    if not t:
        return False
    t = ' '.join(t.split())
    if not t:
        return False
    t_bare = t.rstrip('.,;:')
    ignore = (
        'none', 'n/a', 'na', 'n.a.', 'n.a', 'no', 'nope', '-', '--', '.',
        'none known', 'no known', 'no known allergies', 'n/a.', 'nil',
        'nothing', 'unknown', 'unk',
        'nka', 'nkda', 'n.k.a', 'n.k.a.', 'n.k.d.a', 'n.k.d.a.',
        'no allergies', 'no allergy', 'none listed', 'not applicable',
    )
    if t in ignore or t_bare in ignore:
        return False
    return True


def _fmt_phone(raw):
    """US display: (555) 123-4567. Leaves odd lengths unchanged."""
    s = _s(raw)
    if not s:
        return ''
    digits = []
    for ch in s:
        try:
            o = ord(ch)
        except:
            continue
        if 48 <= o <= 57:
            digits.append(ch)
    d = ''.join(digits)
    if len(d) == 11 and d[0] == '1':
        d = d[1:]
    if len(d) == 10:
        return '(' + d[0:3] + ') ' + d[3:6] + '-' + d[6:10]
    if len(d) == 7:
        return d[0:3] + '-' + d[3:7]
    return s


def _sql_family_phone(alias, gender_id):
    """OUTER APPLY: cell/home/work for a same-family adult (10=primary, 20=secondary)."""
    gid = str(_i(gender_id, 0))
    return """
OUTER APPLY (
    SELECT TOP 1
        COALESCE(
            NULLIF(LTRIM(RTRIM(ad.CellPhone)), ''),
            NULLIF(LTRIM(RTRIM(ad.HomePhone)), ''),
            NULLIF(LTRIM(RTRIM(ad.WorkPhone)), '')
        ) AS Phone
    FROM dbo.People ad
    WHERE ad.FamilyId = pe.FamilyId
      AND ad.PeopleId <> pe.PeopleId
      AND ISNULL(ad.IsDeceased, 0) = 0
      AND ad.PositionInFamilyId IN (10, 20)
      AND ad.GenderId = """ + gid + """
    ORDER BY ad.PositionInFamilyId
) """ + alias + """
"""


def _contact_bit(label, name, phone):
    name = _s(name)
    phone = _fmt_phone(phone)
    if not name and not phone:
        return ''
    if name and phone:
        return label + ': ' + name + ' ' + phone
    return label + ': ' + (name or phone)


def _parents_html(p):
    bits = []
    mom = _contact_bit('Mom', p.get('mother'), p.get('mother_phone'))
    dad = _contact_bit('Dad', p.get('father'), p.get('father_phone'))
    if mom:
        bits.append(_html(mom))
    if dad:
        bits.append(_html(dad))
    return '<br />'.join(bits)


def _emergency_text(p):
    em = _s(p.get('em_contact'))
    phone = _fmt_phone(p.get('em_phone'))
    if em and phone:
        return em + ' / ' + phone
    return em or phone


def _allergy_text(p):
    a = _s(p.get('allergy'))
    if not _allergy_text_meaningful(a):
        return ''
    return a


def _person_row(r):
    allergy = _s(r.AllergyText) if hasattr(r, 'AllergyText') else ''
    rec = {
        'people_id': _i(r.PeopleId),
        'name': _s(r.PersonName, '(Unknown)'),
        'first': _s(r.FirstName) if hasattr(r, 'FirstName') else '',
        'last': _s(r.LastName) if hasattr(r, 'LastName') else '',
        'age': _i(r.Age) if hasattr(r, 'Age') and not _is_null(r.Age) else '',
        'grade': _s(r.GradeLabel) if hasattr(r, 'GradeLabel') else '',
        'gender': _s(r.GenderLabel) if hasattr(r, 'GenderLabel') else '',
        'school': _unquote(r.SchoolDistrict) if hasattr(r, 'SchoolDistrict') else '',
        'groups': _s(r.GroupNames) if hasattr(r, 'GroupNames') else '',
        'member_type': _s(r.MemberTypeName) if hasattr(r, 'MemberTypeName') else '',
        'org_id': _i(r.OrganizationId) if hasattr(r, 'OrganizationId') else 0,
        'org_name': _s(r.OrganizationName) if hasattr(r, 'OrganizationName') else '',
        'extra': _s(r.Extra) if hasattr(r, 'Extra') else '',
        'allergy': allergy,
        'mother': _s(r.MotherName) if hasattr(r, 'MotherName') else '',
        'father': _s(r.FatherName) if hasattr(r, 'FatherName') else '',
        'mother_phone': _s(r.MotherPhone) if hasattr(r, 'MotherPhone') else '',
        'father_phone': _s(r.FatherPhone) if hasattr(r, 'FatherPhone') else '',
        'em_contact': _s(r.EmContact) if hasattr(r, 'EmContact') else '',
        'em_phone': _s(r.EmPhone) if hasattr(r, 'EmPhone') else '',
    }
    return rec


def _sql_school_expr():
    """People Extra Value 'School District' (text or code)."""
    return """COALESCE(
        NULLIF(LTRIM(RTRIM(ISNULL(sx.StrValue,''))), ''),
        NULLIF(LTRIM(RTRIM(ISNULL(sx.Data,''))), ''),
        ''
    )"""


def _sql_school_select():
    return _sql_school_expr() + ' AS SchoolDistrict'


def _sql_school_join(people_alias='pe'):
    """One School District Extra Value per person (avoids duplicate roster rows)."""
    return """
OUTER APPLY (
    SELECT TOP 1 sx0.StrValue, sx0.Data
    FROM dbo.PeopleExtra sx0
    WHERE sx0.PeopleId = """ + people_alias + """.PeopleId
      AND LOWER(LTRIM(RTRIM(ISNULL(sx0.Field,'')))) = 'school district'
    ORDER BY CASE
        WHEN NULLIF(LTRIM(RTRIM(ISNULL(sx0.StrValue,''))), '') IS NOT NULL THEN 0
        WHEN NULLIF(LTRIM(RTRIM(ISNULL(sx0.Data,''))), '') IS NOT NULL THEN 1
        ELSE 2
    END
) sx
"""


def _sql_person_select():
    return """
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName,
    pe.LastName,
    pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    COALESCE(
        NULLIF(LTRIM(RTRIM(gl_om.Description)), ''),
        NULLIF(LTRIM(RTRIM(gl_pe.Description)), ''),
        'Unknown'
    ) AS GradeLabel,
    ISNULL(CAST(rr.MedicalDescription AS nvarchar(max)), '') AS AllergyText,
    ISNULL(rr.emcontact, '') AS EmContact,
    ISNULL(rr.emphone, '') AS EmPhone,
    ISNULL(rr.mname, '') AS MotherName,
    ISNULL(rr.fname, '') AS FatherName,
    ISNULL(mother_ph.Phone, '') AS MotherPhone,
    ISNULL(father_ph.Phone, '') AS FatherPhone
"""


def _sql_person_joins():
    return """
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.GradeLevel gl_pe ON pe.GradeLevelId = gl_pe.Id
LEFT JOIN lookup.GradeLevel gl_om ON om.GradeLevelId = gl_om.Id
LEFT JOIN dbo.RecReg rr ON rr.PeopleId = pe.PeopleId
""" + _sql_school_join('pe') + _sql_family_phone('mother_ph', 2) + _sql_family_phone('father_ph', 1)


def _org_members(org_ids, extra_where='', exclude_leaders=False):
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    extra_join = ' LEFT JOIN lookup.MemberType lmt ON lmt.Id = om.MemberTypeId '
    if exclude_leaders:
        extra_where += """
AND ISNULL(lmt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(lmt.Description,'')))) NOT LIKE '%LEAD%'
AND UPPER(LTRIM(RTRIM(ISNULL(lmt.Code,'')))) NOT LIKE '%LEAD%'
AND NOT EXISTS (
    SELECT 1
    FROM dbo.OrganizationMembers omL
    LEFT JOIN lookup.MemberType mtL ON mtL.Id = omL.MemberTypeId
    WHERE omL.PeopleId = om.PeopleId
    AND omL.OrganizationId IN (""" + frag + """)
    AND (
        ISNULL(mtL.AttendanceTypeId, 0) = 10
        OR UPPER(LTRIM(RTRIM(ISNULL(mtL.Description,'')))) LIKE '%LEAD%'
        OR UPPER(LTRIM(RTRIM(ISNULL(mtL.Code,'')))) LIKE '%LEAD%'
    )
)
"""
    sql = """
SELECT DISTINCT
""" + _sql_person_select() + """
    , om.OrganizationId
    , o.OrganizationName
    , ISNULL(lmt.Description, '') AS MemberTypeName
    , STUFF((
        SELECT ', ' + mt.Name
        FROM dbo.OrgMemMemTags omt
        INNER JOIN dbo.MemberTags mt ON mt.Id = omt.MemberTagId AND mt.OrgId = omt.OrgId
        WHERE omt.OrgId = om.OrganizationId AND omt.PeopleId = om.PeopleId
        FOR XML PATH(''), TYPE
    ).value('.', 'nvarchar(max)'), 1, 2, '') AS GroupNames
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
""" + _sql_person_joins() + extra_join + """
WHERE om.OrganizationId IN (""" + frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
""" + extra_where + """
ORDER BY PersonName
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('org members: ' + _ex_msg(ex))
        return []
    out = [_person_row(r) for r in rows]
    if exclude_leaders:
        out = _without_leader_people(out)
    return out


def _is_leader_member_type(person):
    mt = _s(person.get('member_type')).upper()
    if not mt:
        return False
    return ('LEAD' in mt)


def _without_leader_people(people):
    """Drop Leader member-type rows and anyone who has a Leader row on these orgs."""
    leader_ids = {}
    for p in people or []:
        if _is_leader_member_type(p):
            pid = _i(p.get('people_id'))
            if pid > 0:
                leader_ids[pid] = True
    seen = {}
    out = []
    for p in people or []:
        pid = _i(p.get('people_id'))
        if pid <= 0 or pid in leader_ids or pid in seen:
            continue
        if _is_leader_member_type(p):
            continue
        seen[pid] = True
        out.append(p)
    return out


def _org_member_count(org_id):
    org_id = _i(org_id)
    if org_id <= 0:
        return 0
    sql = """
SELECT COUNT(*) AS Cnt
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE om.OrganizationId = @oid
AND ISNULL(pe.IsDeceased, 0) = 0
"""
    p = _dd()
    p.AddValue('oid', org_id)
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].Cnt)
    except Exception, ex:
        _warn('member count: ' + _ex_msg(ex))
    return 0


def _prospect_count(org_id):
    """Living people with Member Type Prospect on an involvement."""
    org_id = _i(org_id)
    if org_id <= 0:
        return 0
    sql = """
SELECT COUNT(*) AS Cnt
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
INNER JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId
WHERE om.OrganizationId = @oid
AND ISNULL(pe.IsDeceased, 0) = 0
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) = 'PROSPECT'
"""
    p = _dd()
    p.AddValue('oid', org_id)
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].Cnt)
    except Exception, ex:
        _warn('prospect count: ' + _ex_msg(ex))
    return 0


def _org_name_map(org_ids):
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return {}
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT o.OrganizationId, ISNULL(o.OrganizationName, '') AS OrganizationName
FROM dbo.Organizations o
WHERE o.OrganizationId IN (""" + frag + """)
"""
    p = _dd()
    _bind_ids(p, names)
    by_id = {}
    try:
        for r in list(q.QuerySql(sql, p)):
            by_id[_i(r.OrganizationId)] = _s(r.OrganizationName)
    except Exception, ex:
        _warn('org names: ' + _ex_msg(ex))
    return by_id


def _org_names_ordered(org_ids):
    """OrganizationName values in the same order as org_ids."""
    by_id = _org_name_map(org_ids)
    out = []
    seen = {}
    for oid in (org_ids or []):
        oid = _i(oid)
        if oid <= 0:
            continue
        label = by_id.get(oid) or ('#' + str(oid))
        key = label.lower()
        if label and key not in seen:
            seen[key] = True
            out.append(label)
    return out


def _wins_org_id(cfg):
    """Involvement that holds Ministry Win notes. 0 until Config sets one."""
    return _cfg_i(cfg, 'wins_orgid')


def _wins_orgs(cfg):
    oid = _wins_org_id(cfg)
    if oid <= 0:
        return []
    return [oid]


def _wins_org_label(cfg):
    oid = _wins_org_id(cfg)
    if oid <= 0:
        return ''
    names = _org_name_map([oid])
    name = names.get(oid) or ('Involvement #' + str(oid))
    return name + ' (#' + str(oid) + ')'


def _keyword_id(desc):
    desc = _s(desc)
    if not desc:
        return 0
    if desc in _KEYWORD_CACHE:
        return _KEYWORD_CACHE[desc]
    sql = """
SELECT TOP 1 KeywordId
FROM dbo.Keyword
WHERE LTRIM(RTRIM(Description)) = @d
AND ISNULL(IsActive, 1) = 1
"""
    p = _dd()
    p.AddValue('d', desc)
    kid = 0
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            kid = _i(rows[0].KeywordId)
    except Exception, ex:
        _warn('keyword ' + desc + ': ' + _ex_msg(ex))
    _KEYWORD_CACHE[desc] = kid
    return kid


def _ministry_kw_name(cfg):
    return _s(cfg.get('kw_ministry')) or 'Ministry: Kids'


def _refuge_kw_name(cfg):
    """Alias kept so note copy can share one ministry keyword."""
    return _ministry_kw_name(cfg)


def _decision_kw_names(cfg):
    """Decision notes: ministry keyword AND Decision to Follow Jesus. Not both outcomes."""
    return [_s(cfg.get('kw_decision')) or 'Decision to Follow Jesus', _ministry_kw_name(cfg)]


def _stories_kw_names(cfg):
    """Story notes: ministry keyword AND Stories of Transformation."""
    return [_s(cfg.get('kw_stories')) or 'Stories of Transformation', _ministry_kw_name(cfg)]


def _wins_kw_names(cfg):
    """Win notes: ministry keyword AND Ministry Win."""
    return [_s(cfg.get('kw_wins')) or 'Ministry Win', _ministry_kw_name(cfg)]


def _keyword_join_sql(ids):
    joins = ''
    i = 0
    while i < len(ids):
        joins += ' INNER JOIN dbo.TaskNoteKeyword tnk' + str(i)
        joins += ' ON tnk' + str(i) + '.TaskNoteId = tn.TaskNoteId'
        joins += ' AND tnk' + str(i) + '.KeywordId = @k' + str(i)
        i += 1
    return joins


def _bind_keyword_ids(p, ids):
    i = 0
    while i < len(ids):
        p.AddValue('k' + str(i), ids[i])
        i += 1


def _people_with_keywords(kw_names, fy_only, cfg):
    """People who have one non-archived note containing ALL listed keywords."""
    ids = []
    for name in kw_names:
        kid = _keyword_id(name)
        if kid <= 0:
            return []
        ids.append(kid)
    if not ids:
        return []
    joins = _keyword_join_sql(ids)
    fy_sql = ''
    fy_s, fy_e = _fy_bounds()
    if fy_only:
        fy_sql = ' AND tn.CreatedDate >= @fyS AND tn.CreatedDate < @fyE '
    sql = """
SELECT tn.AboutPersonId AS PeopleId,
    MAX(tn.CreatedDate) AS Extra,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel
FROM dbo.TaskNote tn
""" + joins + """
INNER JOIN dbo.People pe ON pe.PeopleId = tn.AboutPersonId
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE ISNULL(tn.IsArchived, 0) = 0
AND tn.AboutPersonId IS NOT NULL
AND ISNULL(pe.IsDeceased, 0) = 0
""" + fy_sql + """
GROUP BY tn.AboutPersonId, pe.Name2, pe.FirstName, pe.LastName, pe.Age,
        pe.GenderId, gl.Description, sx.StrValue, sx.Data
ORDER BY PersonName
"""
    p = _dd()
    _bind_keyword_ids(p, ids)
    if fy_only:
        p.AddValue('fyS', _ymd(fy_s))
        p.AddValue('fyE', _ymd(fy_e))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('notes: ' + _ex_msg(ex))
        return []
    people = []
    for r in rows:
        rec = _person_row(r)
        rec['extra'] = _date_display(r.Extra) if hasattr(r, 'Extra') else ''
        people.append(rec)
    return people


def _org_notes_with_keywords(kw_names, fy_only, org_ids):
    """Involvement notes (OrgId set, no About person) that have ALL listed keywords."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return []
    ids = []
    for name in kw_names:
        kid = _keyword_id(name)
        if kid <= 0:
            return []
        ids.append(kid)
    if not ids:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    fy_sql = ''
    fy_s, fy_e = _fy_bounds()
    if fy_only:
        fy_sql = ' AND tn.CreatedDate >= @fyS AND tn.CreatedDate < @fyE '
    sql = """
SELECT tn.TaskNoteId, tn.OrgId, tn.CreatedDate, tn.Notes,
    ISNULL(o.OrganizationName, '') AS OrganizationName
FROM dbo.TaskNote tn
""" + _keyword_join_sql(ids) + """
INNER JOIN dbo.Organizations o ON o.OrganizationId = tn.OrgId
WHERE ISNULL(tn.IsArchived, 0) = 0
AND tn.AboutPersonId IS NULL
AND tn.OrgId IN (""" + frag + """)
""" + fy_sql + """
ORDER BY tn.CreatedDate DESC, tn.TaskNoteId DESC
"""
    p = _dd()
    _bind_keyword_ids(p, ids)
    _bind_ids(p, names)
    if fy_only:
        p.AddValue('fyS', _ymd(fy_s))
        p.AddValue('fyE', _ymd(fy_e))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('org notes: ' + _ex_msg(ex))
        return []
    notes = []
    for r in rows:
        oid = _i(r.OrgId)
        notes.append({
            'task_note_id': _i(r.TaskNoteId),
            'org_id': oid,
            'org_name': _s(r.OrganizationName) or ('Involvement #' + str(oid)),
            'created': r.CreatedDate,
            'date_label': _date_display(r.CreatedDate),
            'notes': _s(r.Notes),
        })
    return notes


def _baptism_people(cfg):
    """Baptism dates this ministry year for kids enrolled on a grade involvement.

    "Standing" on the Student dashboard means the weekly involvements.
    Here that is whoever is on the live roster: Faith Littles, Kindergarten
    through 5th, and Refuge 6. Kids not on those orgs are excluded.
    """
    fy_s, fy_e = _fy_bounds()
    org_ids = _standing_orgs(cfg)
    if not org_ids:
        return []
    org_sql = ''
    frag, names = _sql_in_int(org_ids, 'oid')
    org_sql = """
AND EXISTS (
    SELECT 1 FROM dbo.OrganizationMembers om
    WHERE om.PeopleId = pe.PeopleId
        AND om.OrganizationId IN (""" + frag + """)
)
"""
    sql = """
SELECT pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel,
    pe.BaptismDate AS Extra
FROM dbo.People pe
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE pe.BaptismDate >= @fyS AND pe.BaptismDate < @fyE
AND ISNULL(pe.IsDeceased, 0) = 0
""" + org_sql + """
ORDER BY pe.BaptismDate, PersonName
"""
    p = _dd()
    p.AddValue('fyS', _ymd(fy_s))
    p.AddValue('fyE', _ymd(fy_e))
    if org_sql:
        _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('baptisms: ' + _ex_msg(ex))
        return []
    people = []
    seen = {}
    for r in rows:
        pid = _i(r.PeopleId)
        if pid > 0 and pid in seen:
            continue
        if pid > 0:
            seen[pid] = True
        rec = _person_row(r)
        rec['extra'] = _date_display(r.Extra)
        people.append(rec)
    return people


def _attend_days(org_ids, start, end):
    """Distinct present PeopleIds per meeting date in [start, end)."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT CAST(a.MeetingDate AS date) AS MeetDay,
    COUNT(DISTINCT a.PeopleId) AS Cnt
FROM dbo.Attend a
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND a.MeetingDate >= @d1
AND a.MeetingDate < @d2
GROUP BY CAST(a.MeetingDate AS date)
ORDER BY MeetDay
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('attendance: ' + _ex_msg(ex))
        return []
    out = []
    for r in rows:
        d = _parse_date(r.MeetDay)
        if d:
            out.append({'day': d, 'count': _i(r.Cnt)})
    return out


def _attend_unique_count(org_ids, start, end, max_age=None, hour=None, hours=None):
    """Distinct present people in [start, end). max_age: keep Age < max_age.

    hour limits the count to that MeetingDate hour (9 or 11).
    hours limits it to any of those hours, so 9:00 and 11:00 count once per person.
    """
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return 0
    if hours is None and hour is not None:
        hours = [hour]
    frag, names = _sql_in_int(org_ids, 'oid')
    age_sql = ''
    if max_age is not None:
        age_sql = """
AND pe.Age IS NOT NULL
AND pe.Age < @maxAge
"""
    hour_sql = ''
    hour_binds = []
    if hours:
        parts = []
        hi = 0
        for h in hours:
            nm = 'mh' + str(hi)
            parts.append('@' + nm)
            hour_binds.append((nm, _i(h)))
            hi += 1
        hour_sql = " AND DATEPART(hour, a.MeetingDate) IN (" + ",".join(parts) + ") "
    sql = """
SELECT COUNT(DISTINCT a.PeopleId) AS Cnt
FROM dbo.Attend a
INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND a.MeetingDate >= @d1
AND a.MeetingDate < @d2
AND ISNULL(pe.IsDeceased, 0) = 0
""" + age_sql + hour_sql
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    if max_age is not None:
        p.AddValue('maxAge', _i(max_age))
    for nm, h in hour_binds:
        p.AddValue(nm, h)
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].Cnt)
    except Exception, ex:
        _warn('unique attend: ' + _ex_msg(ex))
    return 0


def _attend_unique_split(org_ids, start, end, max_age):
    """One pass: all living people, and living people younger than max_age."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return 0, 0
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT COUNT(DISTINCT a.PeopleId) AS AllCnt,
    COUNT(DISTINCT CASE
        WHEN pe.Age IS NOT NULL AND pe.Age < @maxAge THEN a.PeopleId
        ELSE NULL END) AS YoungCnt
FROM dbo.Attend a
INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND a.MeetingDate >= @d1
AND a.MeetingDate < @d2
AND ISNULL(pe.IsDeceased, 0) = 0
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    p.AddValue('maxAge', _i(max_age))
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].AllCnt), _i(rows[0].YoungCnt)
    except Exception, ex:
        _warn('unique attend split: ' + _ex_msg(ex))
    return 0, 0


def _attend_presence(org_ids, start, end):
    """Present, living people at 9:00 or 11:00. Each row is org, person, day, hour."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT a.OrganizationId, a.PeopleId,
    CAST(a.MeetingDate AS date) AS MeetDay,
    DATEPART(hour, a.MeetingDate) AS MeetHour
FROM dbo.Attend a
INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND a.MeetingDate >= @d1
AND a.MeetingDate < @d2
AND ISNULL(pe.IsDeceased, 0) = 0
AND DATEPART(hour, a.MeetingDate) IN (9, 11)
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    out = []
    try:
        for r in list(q.QuerySql(sql, p)):
            day = _parse_date(r.MeetDay)
            if not day:
                continue
            out.append((_i(r.OrganizationId), _i(r.PeopleId), day, _i(r.MeetHour)))
    except Exception, ex:
        _warn('attend presence: ' + _ex_msg(ex))
    return out


def _presence_count(rows, org_ids, start, end, hours):
    """Distinct people in rows for these orgs, dates, and service hours."""
    want = {}
    for n in org_ids or []:
        i = _i(n)
        if i > 0:
            want[i] = True
    if not want or start is None or end is None:
        return 0
    hour_ok = None
    if hours:
        hour_ok = {}
        for h in hours:
            hour_ok[_i(h)] = True
    seen = {}
    for oid, pid, day, hour in rows or []:
        if oid not in want or pid <= 0 or day is None:
            continue
        if day < start or day >= end:
            continue
        if hour_ok is not None and hour not in hour_ok:
            continue
        seen[pid] = True
    return len(seen)


def _attend_counts(org_ids, start=None, end=None, unique_days=False):
    """AttendanceFlag=1 count per person on these involvements."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return {}
    frag, names = _sql_in_int(org_ids, 'oid')
    date_sql = ''
    if start is not None and end is not None:
        date_sql = ' AND a.MeetingDate >= @d1 AND a.MeetingDate < @d2 '
    if unique_days:
        cnt_expr = 'COUNT(DISTINCT CAST(a.MeetingDate AS date))'
    else:
        cnt_expr = 'COUNT(*)'
    sql = """
SELECT a.PeopleId, """ + cnt_expr + """ AS Cnt
FROM dbo.Attend a
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
""" + date_sql + """
GROUP BY a.PeopleId
"""
    p = _dd()
    _bind_ids(p, names)
    if start is not None and end is not None:
        p.AddValue('d1', _ymd(start))
        p.AddValue('d2', _ymd(end))
    out = {}
    try:
        for r in list(q.QuerySql(sql, p)):
            out[_i(r.PeopleId)] = _i(r.Cnt)
    except Exception, ex:
        _warn('attend counts: ' + _ex_msg(ex))
    return out


def _meeting_day_count(org_ids, start, end):
    """Distinct meeting dates on these involvements (DidNotMeet = 0)."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return 0
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT COUNT(DISTINCT CAST(m.MeetingDate AS date)) AS Cnt
FROM dbo.Meetings m
WHERE m.OrganizationId IN (""" + frag + """)
AND ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].Cnt)
    except Exception, ex:
        _warn('meeting day count: ' + _ex_msg(ex))
    return 0


def _sunday_headcount_average(org_id, start, end):
    """FY Sunday average for Inv#35.

    Each Sunday is the SUM of that day's meeting head counts (both service
    times added, never averaged). The mean is then taken across those Sunday
    totals in [start, end).
    """
    org_id = _i(org_id)
    if org_id <= 0 or start is None or end is None:
        return 0.0, 0
    # Do not look past today — FY window is July 1 through now (or FY end).
    today = _today()
    if end > _add_days(today, 1):
        end = _add_days(today, 1)
    sql = """
SELECT m.MeetingDate,
    ISNULL(m.HeadCount, 0) AS HeadCnt,
    ISNULL(m.NumPresent, 0) AS PresentCnt
FROM dbo.Meetings m
WHERE m.OrganizationId = @oid
AND ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
"""
    p = _dd()
    p.AddValue('oid', org_id)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('Sunday head count: ' + _ex_msg(ex))
        return 0.0, 0
    by_day = {}
    for r in rows:
        d = _parse_date(r.MeetingDate)
        if not d or d.weekday() != 6:
            continue
        hc = _i(r.HeadCnt)
        if hc <= 0:
            hc = _i(r.PresentCnt)
        by_day[d] = by_day.get(d, 0) + hc
    vals = []
    for n in by_day.values():
        if n > 0:
            vals.append(n)
    if not vals:
        return 0.0, 0
    avg = float(sum(vals)) / float(len(vals))
    return avg, len(vals)


def _month_bounds(year, month):
    first = datetime.date(year, month, 1)
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    return first, nxt


def _meeting_present(r):
    """TouchPoint Count column: HeadCount when entered, else recorded attendance.

    Meetings.MaxCount is max(HeadCount, NumPresent). Week at a Glance uses
    MaxCount; the Meetings drill (Count) prefers HeadCount. Regular meetings
    default to head count (RegularMeetingHeadCount = true).
    """
    n = _i(r.HeadCnt) if hasattr(r, 'HeadCnt') else 0
    if n <= 0:
        n = _i(r.PresentCnt) if hasattr(r, 'PresentCnt') else 0
    if n <= 0:
        n = _i(r.MaxCnt) if hasattr(r, 'MaxCnt') else 0
    return n


def _meeting_rows_to_days(rows):
    """Sum head count per day and service. Returns (rows, meetings not at 9:00 or 11:00)."""
    by_key = {}
    other_n = 0
    for r in rows or []:
        d = _parse_date(r.MeetDay) if hasattr(r, 'MeetDay') else _parse_date(r.MeetingDate)
        if not d:
            continue
        n = _meeting_present(r)
        if n <= 0:
            continue
        hour = _i(r.MeetHour) if hasattr(r, 'MeetHour') else _meeting_hour(getattr(r, 'MeetingDate', None))
        sched = _schedule_for_hour(hour)
        if not sched:
            other_n += 1
            continue
        key = (d, sched)
        by_key[key] = by_key.get(key, 0) + n
    out = []
    keys = list(by_key.keys())
    try:
        keys.sort()
    except:
        pass
    for key in keys:
        out.append({'day': key[0], 'sched': key[1], 'count': by_key[key]})
    return out, other_n


def _meeting_days_for_orgs(org_ids, start, end):
    """Meeting attendance on Config involvements (this year / month-over-month)."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return [], 0
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT CAST(m.MeetingDate AS date) AS MeetDay,
    DATEPART(hour, m.MeetingDate) AS MeetHour,
    ISNULL(m.MaxCount, 0) AS MaxCnt,
    ISNULL(m.HeadCount, 0) AS HeadCnt,
    ISNULL(m.NumPresent, 0) AS PresentCnt
FROM dbo.Meetings m
WHERE m.OrganizationId IN (""" + frag + """)
AND ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('org meetings: ' + _ex_msg(ex))
        return [], 0
    return _meeting_rows_to_days(rows)


def _meeting_days_by_org(org_ids, start, end):
    """One Meetings read for every class org. Each value is (day rows, other count)."""
    out = {}
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    for n in org_ids:
        out[_i(n)] = ([], 0)
    if not org_ids or start is None or end is None:
        return out
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT m.OrganizationId,
    CAST(m.MeetingDate AS date) AS MeetDay,
    DATEPART(hour, m.MeetingDate) AS MeetHour,
    ISNULL(m.MaxCount, 0) AS MaxCnt,
    ISNULL(m.HeadCount, 0) AS HeadCnt,
    ISNULL(m.NumPresent, 0) AS PresentCnt
FROM dbo.Meetings m
WHERE m.OrganizationId IN (""" + frag + """)
AND ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    grouped = {}
    try:
        for r in list(q.QuerySql(sql, p)):
            oid = _i(r.OrganizationId)
            bucket = grouped.get(oid)
            if bucket is None:
                bucket = []
                grouped[oid] = bucket
            bucket.append(r)
    except Exception, ex:
        _warn('org meetings: ' + _ex_msg(ex))
        return out
    for oid in grouped:
        out[oid] = _meeting_rows_to_days(grouped[oid])
    return out


def _meetings_for_orgs(org_ids, start, end):
    """Individual meetings for tile drill-down (Week at a Glance → Meetings)."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT m.MeetingId, m.OrganizationId, o.OrganizationName, m.MeetingDate,
    ISNULL(m.HeadCount, 0) AS HeadCnt,
    ISNULL(m.NumPresent, 0) AS PresentCnt,
    ISNULL(m.MaxCount, 0) AS MaxCnt
FROM dbo.Meetings m
INNER JOIN dbo.Organizations o ON o.OrganizationId = m.OrganizationId
WHERE m.OrganizationId IN (""" + frag + """)
AND ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
ORDER BY m.MeetingDate, o.OrganizationName
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('meeting drill: ' + _ex_msg(ex))
        return []
    out = []
    for r in rows:
        out.append({
            'meeting_id': _i(r.MeetingId),
            'org_id': _i(r.OrganizationId),
            'org_name': _s(r.OrganizationName),
            'when': r.MeetingDate,
            'day': _parse_date(r.MeetingDate),
            'hour': _meeting_hour(r.MeetingDate),
            'sched': _schedule_for_hour(_meeting_hour(r.MeetingDate)),
            'head': _i(r.HeadCnt),
            'recorded': _i(r.PresentCnt),
            'used': _meeting_present(r),
        })
    return out


def _days_from_meetings(meetings):
    by_day = {}
    for m in meetings or []:
        d = m.get('day')
        n = _i(m.get('used'))
        if d and n > 0:
            by_day[d] = by_day.get(d, 0) + n
    out = []
    keys = list(by_day.keys())
    try:
        keys.sort()
    except:
        pass
    for d in keys:
        out.append({'day': d, 'count': by_day[d]})
    return out


def _div_ids_for_orgs(org_ids):
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT DISTINCT dd.DivId
FROM dbo.DivOrg dd
WHERE dd.OrgId IN (""" + frag + """)
AND ISNULL(dd.DivId, 0) > 0
UNION
SELECT DISTINCT o.DivisionId
FROM dbo.Organizations o
WHERE o.OrganizationId IN (""" + frag + """)
AND ISNULL(o.DivisionId, 0) > 0
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('org divisions: ' + _ex_msg(ex))
        return []
    out = []
    seen = {}
    for r in rows:
        n = _i(r.DivId)
        if n > 0 and n not in seen:
            seen[n] = True
            out.append(n)
    return out


def _awag_div_ids(cfg):
    pinned = _parse_id_list(cfg.get('awag_division_ids'))
    if pinned:
        return pinned
    return _div_ids_for_orgs(_standing_orgs(cfg))


def _meeting_days_for_divs(div_ids, prog_id, start, end):
    """Average Week at a Glance path: Meetings on orgs in Program/Division.

    Last year's involvements still count if they sat in the same Division.
    """
    div_ids = [n for n in (div_ids or []) if _i(n) > 0]
    if not div_ids or start is None or end is None:
        return []
    frag, names = _sql_in_int(div_ids, 'div')
    prog_id = _i(prog_id)
    prog_sql = '1=1'
    p = _dd()
    _bind_ids(p, names)
    if prog_id > 0:
        prog_sql = 'EXISTS (SELECT 1 FROM dbo.ProgDiv pd WHERE pd.DivId = dd.DivId AND pd.ProgId = @prog)'
        p.AddValue('prog', prog_id)
    sql = """
SELECT CAST(m.MeetingDate AS date) AS MeetDay,
    ISNULL(m.MaxCount, 0) AS MaxCnt,
    ISNULL(m.HeadCount, 0) AS HeadCnt,
    ISNULL(m.NumPresent, 0) AS PresentCnt
FROM dbo.Meetings m
WHERE ISNULL(m.DidNotMeet, 0) = 0
AND m.MeetingDate >= @d1
AND m.MeetingDate < @d2
AND (ISNULL(m.HeadCount, 0) > 0 OR ISNULL(m.NumPresent, 0) > 0)
AND EXISTS (
    SELECT 1
    FROM dbo.DivOrg dd
    WHERE dd.OrgId = m.OrganizationId
    AND dd.DivId IN (""" + frag + """)
    AND """ + prog_sql + """
)
"""
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('division meetings: ' + _ex_msg(ex))
        return []
    return _meeting_rows_to_days(rows)


def _attend_people(org_ids, start, end):
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT DISTINCT
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel
FROM dbo.Attend a
INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND a.MeetingDate >= @d1
AND a.MeetingDate < @d2
AND ISNULL(pe.IsDeceased, 0) = 0
ORDER BY PersonName
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('attend people: ' + _ex_msg(ex))
        return []
    return [_person_row(r) for r in rows]


def _week_present_total(days, week_start, week_end):
    """Sum of daily distinct counts in the week. One meeting/week ≈ one day."""
    total = 0
    for row in days:
        d = row.get('day')
        if d and d >= week_start and d < week_end:
            total += _i(row.get('count'))
    return total


def _sunday_for_date(d):
    """dbo.SundayForDate — Sunday on or before d (Average Week at a Glance)."""
    if d is None:
        return None
    return _add_days(d, -((d.weekday() + 1) % 7))


def _awag_week_vals(days, start, end):
    """Sunday-week present totals in [start, end). Empty weeks stay in the list."""
    if not start or not end or start >= end:
        return []
    sun = _sunday_for_date(start)
    if sun < start:
        sun = _add_days(sun, 7)
    rows = []
    while sun < end:
        w1 = sun
        w2 = _add_days(sun, 7)
        if w1 < start:
            w1 = start
        if w2 > end:
            w2 = end
        n = _week_present_total(days, w1, w2)
        rows.append({'sunday': sun, 'start': w1, 'end': w2, 'count': n, 'included': n > 0})
        sun = _add_days(sun, 7)
    return rows


def _awag_average(days, start, end):
    """Average Week at a Glance (Involvement > Reports > ChurchAttendance2).

    Sundays in [start, end) from SundayForDate. Each week sums present on
    [Sunday, next Sunday), clipped to the range. Weeks with 0 present are
    skipped. Year-over-year uses this window shifted 364 days (52 weeks).
    """
    included = []
    for row in _awag_week_vals(days, start, end):
        if row.get('included'):
            included.append(_i(row.get('count')))
    if not included:
        return 0.0, 0
    return float(sum(included)) / float(len(included)), len(included)


def _avg_yoy(cur, cur_n, other, other_n):
    """Delta of two AWAG averages. None when either side has no weeks."""
    if cur is None or other is None:
        return None
    if _i(cur_n) <= 0 or _i(other_n) <= 0:
        return None
    return float(cur) - float(other)


def _month_weekly_average(days, year, month, dow):
    """Mean of weekly present totals that fall in this calendar month."""
    first, nxt = _month_bounds(year, month)
    return _awag_average(days, first, nxt)


def _window_has_days(days, start, end):
    if start is None or end is None:
        return False
    for row in days or []:
        d = row.get('day')
        if d is not None and d >= start and d < end:
            return True
    return False


def _week_count_or_none(days, start, end):
    """Present total, or None when that window has no meetings."""
    if not _window_has_days(days, start, end):
        return None
    return _week_present_total(days, start, end)


def _att_from_days(days, ctx):
    """Week, month, and FQ stats. Prior years are the same dates, shifted.

    Year-over-year does not switch involvements. A missing prior window
    stays None so the tile shows a dash instead of a fake drop to zero.
    """
    this_ws = ctx['this_ws']
    last_ws = ctx['last_ws']
    this_end = ctx['this_end']
    this_first = ctx['this_first']
    this_raw = _week_count_or_none(days, this_ws, _add_days(this_ws, 7))
    last_raw = _week_count_or_none(days, last_ws, this_ws)
    ly_c = _week_count_or_none(days, ctx['ly_ws'], _add_days(ctx['ly_ws'], 7))
    ly2_c = _week_count_or_none(days, ctx['ly2_ws'], _add_days(ctx['ly2_ws'], 7))
    this_c = 0 if this_raw is None else this_raw
    last_c = 0 if last_raw is None else last_raw
    this_avg, this_n = _awag_average(days, this_first, this_end)
    last_avg, last_n = _awag_average(days, ctx['last_first'], ctx['last_next'])
    prev2_avg, prev2_n = _awag_average(days, ctx['prev2_first'], ctx['prev2_next'])
    ly_avg, ly_n = _awag_average(days, ctx['ly_this_first'], ctx['ly_this_end'])
    ly_last_avg, ly_last_n = _awag_average(
        days, ctx['ly_last_first'], ctx['ly_last_next'])
    ly2_avg, ly2_n = _awag_average(days, ctx['ly2_this_first'], ctx['ly2_this_end'])
    ly2_last_avg, ly2_last_n = _awag_average(
        days, ctx['ly2_last_first'], ctx['ly2_last_next'])
    fq_rows = []
    fq_ly = []
    fq_ly2 = []
    for fid, key, sub, start, end in ctx['fq_specs']:
        if start >= this_end:
            fq_rows.append({
                'id': fid, 'key': key, 'sub': sub,
                'avg': None, 'weeks': 0, 'qoq': None, 'yoy': None, 'yoy2': None,
            })
        else:
            use_end = end
            if use_end > this_end:
                use_end = this_end
            avg, n = _awag_average(days, start, use_end)
            fq_rows.append({
                'id': fid, 'key': key, 'sub': sub,
                'avg': avg, 'weeks': n, 'qoq': None, 'yoy': None, 'yoy2': None,
            })
        ly_favg, ly_fn = _awag_average(days, _add_years(start, -1), _add_years(end, -1))
        fq_ly.append({'avg': ly_favg, 'weeks': ly_fn})
        ly2_favg, ly2_fn = _awag_average(
            days, _add_years(start, -2), _add_years(end, -2))
        fq_ly2.append({'avg': ly2_favg, 'weeks': ly2_fn})
    fi = 0
    while fi < len(fq_rows):
        cur = fq_rows[fi]
        cur_n = _i(cur.get('weeks'))
        cur_avg = cur.get('avg')
        yoy = None
        yoy2 = None
        if cur_avg is not None and cur_n > 0 and fi < len(fq_ly):
            yoy = _avg_yoy(cur_avg, cur_n, fq_ly[fi].get('avg'), fq_ly[fi].get('weeks'))
        if cur_avg is not None and cur_n > 0 and fi < len(fq_ly2):
            yoy2 = _avg_yoy(cur_avg, cur_n, fq_ly2[fi].get('avg'), fq_ly2[fi].get('weeks'))
        qoq = None
        if cur_avg is not None and cur_n > 0:
            if fi > 0:
                prev = fq_rows[fi - 1]
                if prev.get('avg') is not None and _i(prev.get('weeks')) > 0:
                    qoq = float(cur_avg) - float(prev.get('avg'))
            elif len(fq_ly) > 3 and _i(fq_ly[3].get('weeks')) > 0:
                qoq = float(cur_avg) - float(fq_ly[3].get('avg'))
        cur['qoq'] = qoq
        cur['yoy'] = yoy
        cur['yoy2'] = yoy2
        fi += 1
    yoy_week = None
    if ly_c is not None:
        yoy_week = this_c - ly_c
    yoy2_week = None
    if ly2_c is not None:
        yoy2_week = this_c - ly2_c
    return {
        'this_week': this_c,
        'last_week': last_c,
        'wow': this_c - last_c,
        'yoy_week': yoy_week,
        'yoy2_week': yoy2_week,
        'month_avg': this_avg,
        'month_weeks': this_n,
        'last_month_avg': last_avg,
        'last_month_weeks': last_n,
        'month_delta': this_avg - last_avg,
        'month_yoy': _avg_yoy(this_avg, this_n, ly_avg, ly_n),
        'month_yoy2': _avg_yoy(this_avg, this_n, ly2_avg, ly2_n),
        'last_month_delta': last_avg - prev2_avg,
        'last_month_yoy': _avg_yoy(last_avg, last_n, ly_last_avg, ly_last_n),
        'last_month_yoy2': _avg_yoy(last_avg, last_n, ly2_last_avg, ly2_last_n),
        'fq': fq_rows,
    }


def _days_both_services(days):
    """9:00 and 11:00 counts as separate rows so a week total adds both services."""
    out = []
    for row in days or []:
        sched = _s(row.get('sched'))
        if sched != 'am9' and sched != 'am11':
            continue
        d = row.get('day')
        n = _i(row.get('count'))
        if d and n > 0:
            out.append({'day': d, 'count': n})
    return out


def _service_hour_list():
    hours = []
    for _sid, hour, _label in ATT_SCHEDULES:
        hours.append(hour)
    return hours


def _pool_orgs(cfg, which):
    """Class Org#s for all, Faith Littles only, or every class except Faith Littles."""
    orgs = []
    seen = {}
    for row in _grade_rows(cfg):
        key = row.get('key')
        if which == 'littles' and key != 'fl':
            continue
        if which == 'kids' and key == 'fl':
            continue
        for n in _class_org_ids(row):
            if n not in seen:
                seen[n] = True
                orgs.append(n)
    return orgs


def _pairs_for_orgs(pairs, org_ids):
    want = {}
    for n in org_ids or []:
        want[_i(n)] = True
    out = []
    for prim, fall in pairs or []:
        if _i(prim) in want or _i(fall) in want:
            out.append((prim, fall))
    return out


def _unique_hour_id(hr):
    """0 is both services. 9 and 11 match ATT_SCHEDULES."""
    hr = _i(hr, -1)
    if hr == 0:
        return 'both'
    for sid, hour, _label in ATT_SCHEDULES:
        if hour == hr:
            return sid
    return ''


def _sql_token(val):
    """Letters and digits only, for a SQL string literal this script builds."""
    out = []
    for ch in _s(val).lower():
        if ('a' <= ch <= 'z') or ('0' <= ch <= '9'):
            out.append(ch)
    return ''.join(out)


def _attend_window_from(in_sql):
    """Same Attend filter Student Ministry uses, plus the 9:00 / 11:00 services."""
    return (
        'FROM dbo.Attend a '
        'INNER JOIN dbo.People pe ON pe.PeopleId = a.PeopleId '
        'WHERE a.OrganizationId IN (' + in_sql + ') '
        'AND a.AttendanceFlag = 1 '
        'AND a.MeetingDate >= @d1 AND a.MeetingDate < @d2 '
        'AND ISNULL(pe.IsDeceased, 0) = 0 '
        'AND DATEPART(hour, a.MeetingDate) IN (9, 11) '
    )


def _batch_unique_counts(groups, windows, hour_sets, range_start, range_end):
    """Distinct present people in one Attend pass.

    Headcount tiles come from Meetings. This returns one row of counts for
    every class, pool, window, and service. It does not run a separate scan
    per tile.
    """
    out = {}
    if range_start is None or range_end is None:
        return out
    all_orgs = []
    seen_org = {}
    pools = {}
    org_grade = {}
    for gid, org_ids in groups or []:
        ids = []
        id_seen = {}
        token = _sql_token(gid)
        for n in org_ids or []:
            n = _i(n)
            if n <= 0 or n in id_seen:
                continue
            id_seen[n] = True
            ids.append(n)
            if n not in seen_org:
                seen_org[n] = True
                all_orgs.append(n)
        for wid, _wstart, _wend in windows or []:
            for hid, _hours in hour_sets or []:
                out[(gid, wid, hid)] = 0
        if not ids or not token:
            continue
        if token in ('all', 'littles', 'kids'):
            pools[token] = ids
        else:
            for n in ids:
                org_grade[n] = token
    if not all_orgs:
        return out
    frag, names = _sql_in_int(all_orgs, 'oid')
    org_param = {}
    for nm, val in names:
        org_param[_i(val)] = nm

    def _in_sql(ids):
        parts = []
        for n in ids or []:
            nm = org_param.get(_i(n))
            if nm:
                parts.append('@' + nm)
        return ','.join(parts)

    case_parts = []
    for oid in org_grade:
        nm = org_param.get(oid)
        if not nm:
            continue
        case_parts.append('WHEN @' + nm + " THEN '" + org_grade[oid] + "'")
    select_bits = []
    col_map = []
    window_flags = []
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(range_start))
    p.AddValue('d2', _ymd(range_end))
    for wid, wstart, wend in windows or []:
        wtoken = _sql_token(wid)
        if not wtoken or wstart is None or wend is None:
            continue
        window_flags.append(
            'CASE WHEN a.MeetingDate >= @w' + wtoken + 'a AND a.MeetingDate < @w' + wtoken
            + 'b THEN 1 ELSE 0 END AS F_' + wtoken
        )
        p.AddValue('w' + wtoken + 'a', _ymd(wstart))
        p.AddValue('w' + wtoken + 'b', _ymd(wend))
        for gid, org_ids in groups or []:
            token = _sql_token(gid)
            if not token:
                continue
            has_ids = False
            for n in org_ids or []:
                if _i(n) > 0:
                    has_ids = True
                    break
            if not has_ids:
                continue
            if token == 'all':
                gsql = '1=1'
            elif token == 'littles':
                gsql = 'InLittles = 1'
            elif token == 'kids':
                gsql = 'InKids = 1'
            else:
                gsql = "GradeKey = '" + token + "'"
            for hid, _hours in hour_sets or []:
                htoken = _sql_token(hid)
                if htoken == 'am9':
                    hsql = 'Hr = 9'
                elif htoken == 'am11':
                    hsql = 'Hr = 11'
                elif htoken == 'both':
                    hsql = '1=1'
                else:
                    continue
                alias = 'u_' + token + '_' + wtoken + '_' + htoken
                select_bits.append(
                    'COUNT(DISTINCT CASE WHEN F_' + wtoken + ' = 1 AND ' + gsql
                    + ' AND ' + hsql + ' THEN PeopleId END) AS ' + alias
                )
                col_map.append((alias, gid, wid, hid))
    if not select_bits or not window_flags:
        return out
    if case_parts:
        grade_sql = 'CASE a.OrganizationId ' + ' '.join(case_parts) + " ELSE '' END"
    else:
        grade_sql = "''"
    littles_in = _in_sql(pools.get('littles'))
    kids_in = _in_sql(pools.get('kids'))
    if littles_in:
        littles_sql = 'CASE WHEN a.OrganizationId IN (' + littles_in + ') THEN 1 ELSE 0 END'
    else:
        littles_sql = '0'
    if kids_in:
        kids_sql = 'CASE WHEN a.OrganizationId IN (' + kids_in + ') THEN 1 ELSE 0 END'
    else:
        kids_sql = '0'
    sql = (
        'SELECT ' + ', '.join(select_bits) + ' FROM ('
        'SELECT a.PeopleId, DATEPART(hour, a.MeetingDate) AS Hr, '
        + grade_sql + ' AS GradeKey, '
        + littles_sql + ' AS InLittles, '
        + kids_sql + ' AS InKids, '
        + ', '.join(window_flags) + ' '
        + _attend_window_from(frag)
        + ') s'
    )
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('unique counts: ' + _ex_msg(ex))
        return out
    if not rows:
        return out
    row = rows[0]
    for alias, gid, wid, hid in col_map:
        try:
            out[(gid, wid, hid)] = _i(getattr(row, alias))
        except:
            out[(gid, wid, hid)] = 0
    return out


def _attach_window_uniques(stats, uniq, group_id, hour_id):
    stats['week_unique'] = _i((uniq or {}).get((group_id, 'week', hour_id)))
    stats['month_unique'] = _i((uniq or {}).get((group_id, 'month', hour_id)))
    stats['last_month_unique'] = _i((uniq or {}).get((group_id, 'last', hour_id)))


def _pool_attendance(days, orgs, ctx, id_prefix, uniq, group_id):
    """Combined both-services stats, plus one block per service."""
    both = _att_from_days(_days_both_services(days), ctx)
    both['id'] = id_prefix + 'both'
    both['label'] = 'Both services'
    _attach_window_uniques(both, uniq, group_id, 'both')
    services = []
    for sid, hour, slabel in ATT_SCHEDULES:
        stats = _att_from_days(_days_for_schedule(days, sid), ctx)
        stats['id'] = id_prefix + sid
        stats['label'] = slabel
        stats['hour'] = hour
        _attach_window_uniques(stats, uniq, group_id, sid)
        services.append(stats)
    return {'combined': both, 'schedules': services, 'orgs': orgs}


def _attendance_bundle(cfg, full=False, with_uniques=True):
    """Per-class attendance, split into the 9:00 AM and 11:00 AM meetings.

    Three years of comparison shift the date. When a class has a previous Org#,
    a day and service use the roster org if that org met then, otherwise the previous org.
    """
    today = _today()
    dow = _week_dow(cfg)
    this_ws = _week_start(today, dow)
    last_ws = _add_days(this_ws, -7)
    this_end = _add_days(today, 1)
    prev_m = today.month - 1
    prev_y = today.year
    if prev_m < 1:
        prev_m = 12
        prev_y -= 1
    prev2_m = prev_m - 1
    prev2_y = prev_y
    if prev2_m < 1:
        prev2_m = 12
        prev2_y -= 1
    this_first = datetime.date(today.year, today.month, 1)
    last_first, last_next = _month_bounds(prev_y, prev_m)
    prev2_first, prev2_next = _month_bounds(prev2_y, prev2_m)
    ay_start = _academic_year_start(today)
    fq_specs = _academic_fq_specs(today)
    ly2_ws = _add_days(this_ws, -728)
    if full:
        fetch_start = _add_years(ay_start, -2)
        for d in (ly2_ws, prev2_first, _add_years(last_first, -2)):
            if d is not None and d < fetch_start:
                fetch_start = d
        if fq_specs:
            fq0 = _add_years(fq_specs[0][3], -2)
            if fq0 is not None and fq0 < fetch_start:
                fetch_start = fq0
    else:
        # The open page only needs this week, this month, and last month.
        # A multi-year Meetings read holds the TouchPoint session until it finishes.
        fetch_start = last_first
        if last_ws < fetch_start:
            fetch_start = last_ws
        fq_specs = []
    ctx = {
        'this_ws': this_ws,
        'last_ws': last_ws,
        'ly_ws': _add_days(this_ws, -364),
        'ly2_ws': ly2_ws,
        'this_end': this_end,
        'this_first': this_first,
        'last_first': last_first,
        'last_next': last_next,
        'prev2_first': prev2_first,
        'prev2_next': prev2_next,
        'ly_this_first': _add_years(this_first, -1),
        'ly_this_end': _add_years(this_end, -1),
        'ly_last_first': _add_years(last_first, -1),
        'ly_last_next': _add_years(last_next, -1),
        'ly2_this_first': _add_years(this_first, -2),
        'ly2_this_end': _add_years(this_end, -2),
        'ly2_last_first': _add_years(last_first, -2),
        'ly2_last_next': _add_years(last_next, -2),
        'fq_specs': fq_specs,
    }
    lists = []
    days_by_key = {}
    grade_out = []
    other_n = 0
    this_first_b, this_next_b = _month_bounds(today.year, today.month)
    week_end = _add_days(this_ws, 7)
    class_orgs = _all_class_orgs(cfg)
    grade_rows = _grade_rows(cfg)
    meet_by_org = _meeting_days_by_org(class_orgs, fetch_start, this_end)
    uniq_start = last_first if last_first < this_ws else this_ws
    uniq_end = week_end if week_end > this_next_b else this_next_b
    uniq_groups = [('all', class_orgs), ('littles', _pool_orgs(cfg, 'littles')), ('kids', _pool_orgs(cfg, 'kids'))]
    for row in grade_rows:
        uniq_groups.append((row['key'], _class_org_ids(row)))
    uniq_hours = [('both', _service_hour_list())]
    for sid, hour, _slabel in ATT_SCHEDULES:
        uniq_hours.append((sid, [hour]))
    uniq_windows = (
        ('week', this_ws, week_end),
        ('month', this_first_b, this_next_b),
        ('last', last_first, last_next),
    )
    if with_uniques:
        uniq = _batch_unique_counts(uniq_groups, uniq_windows, uniq_hours, uniq_start, uniq_end)
    else:
        uniq = {}
    for row in grade_rows:
        new_id = _i(row.get('org_id'))
        prior_id = _i(row.get('prior_org_id'))
        live_id = _live_org_id(row)
        primary_id = new_id if new_id > 0 else prior_id
        fallback_id = 0
        if new_id > 0 and prior_id > 0 and prior_id != new_id:
            fallback_id = prior_id
        days_primary = []
        days_fallback = []
        if primary_id > 0:
            days_primary, n_other = meet_by_org.get(primary_id, ([], 0))
            other_n += n_other
        if fallback_id > 0:
            days_fallback, n_other = meet_by_org.get(fallback_id, ([], 0))
            other_n += n_other
        days = _prefer_meeting_days(days_primary, days_fallback)
        days_by_key[row['key']] = days
        if days:
            lists.append(days)
        scheds = []
        for sid, hour, slabel in ATT_SCHEDULES:
            stats = _att_from_days(_days_for_schedule(days, sid), ctx)
            stats['id'] = sid
            stats['label'] = slabel
            stats['hour'] = hour
            stats['week_unique'] = _i(uniq.get((row['key'], 'week', sid)))
            stats['unique'] = _i(uniq.get((row['key'], 'month', sid)))
            stats['last_unique'] = _i(uniq.get((row['key'], 'last', sid)))
            scheds.append(stats)
        grade_out.append({
            'key': row['key'],
            'label': row['label'],
            'n': row['n'],
            'org_id': live_id,
            'prior_org_id': prior_id,
            'schedules': scheds,
        })
    if lists:
        org_days = _merge_meeting_days(*lists)
    else:
        org_days = []
    kid_lists = []
    for key in days_by_key:
        if key != 'fl' and days_by_key[key]:
            kid_lists.append(days_by_key[key])
    if kid_lists:
        kids_days = _merge_meeting_days(*kid_lists)
    else:
        kids_days = []
    pools = {
        'all': _pool_attendance(org_days, class_orgs, ctx, '', uniq, 'all'),
        'littles': _pool_attendance(
            days_by_key.get('fl') or [], _pool_orgs(cfg, 'littles'), ctx, 'littles_', uniq, 'littles'),
        'kids': _pool_attendance(kids_days, _pool_orgs(cfg, 'kids'), ctx, 'kids_', uniq, 'kids'),
    }
    return {
        'week_start': this_ws,
        'week_end': _add_days(this_ws, 6),
        'ay_start': ay_start,
        'grades': grade_out,
        'schedules': pools['all']['schedules'],
        'pools': pools,
        'other_meetings': other_n,
    }


def _registration_quarters(cfg, today=None):
    """New unique registrations for the current academic year, one bucket per FQ.

    Faith Littles stands alone: the first join onto Faith Littles.
    Kindergarten through Refuge 6 share one history. A child who was ever
    enrolled in any of those grades is not a new registration when they
    join a later grade. The date is the earliest join, or the current
    enrollment date if that is earlier, on the roster Org# and the previous
    Org#. Moving from a previous Org# to the roster Org# is not new.
    One person counts once per quarter. A quarter that has not started
    yet has count None.
    """
    if today is None:
        today = _today()
    this_end = _add_days(today, 1)
    org_to_key = {}
    labels = {}
    org_ids = []
    seen_org = {}
    for row in _grade_rows(cfg):
        labels[row['key']] = row['label']
        for oid in _class_org_ids(row):
            org_to_key[oid] = row['key']
            if oid not in seen_org:
                seen_org[oid] = True
                org_ids.append(oid)
    buckets = []
    for fid, label, sub, start, end in _academic_fq_specs(today):
        buckets.append({
            'id': fid,
            'key': label,
            'sub': sub,
            'start': start,
            'end': end,
            'count': None,
            'people': [],
        })
    if not org_ids:
        return buckets
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT et.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    et.OrganizationId, o.OrganizationName, et.TransactionDate,
    ISNULL(mt.Description, '') AS MemberTypeName
FROM dbo.EnrollmentTransaction et
INNER JOIN dbo.People pe ON pe.PeopleId = et.PeopleId
INNER JOIN dbo.Organizations o ON o.OrganizationId = et.OrganizationId
LEFT JOIN lookup.MemberType mt ON mt.Id = et.MemberTypeId
WHERE et.OrganizationId IN (""" + frag + """)
AND et.TransactionStatus = 0
AND et.TransactionTypeId = 1
AND ISNULL(pe.IsDeceased, 0) = 0
AND ISNULL(mt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) NOT LIKE '%LEAD%'
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Code,'')))) NOT LIKE '%LEAD%'
UNION ALL
SELECT om.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    om.OrganizationId, o.OrganizationName, om.EnrollmentDate AS TransactionDate,
    ISNULL(mt.Description, '') AS MemberTypeName
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
LEFT JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId
WHERE om.OrganizationId IN (""" + frag + """)
AND om.EnrollmentDate IS NOT NULL
AND ISNULL(pe.IsDeceased, 0) = 0
AND ISNULL(mt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) NOT LIKE '%LEAD%'
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Code,'')))) NOT LIKE '%LEAD%'
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('new registrations: ' + _ex_msg(ex))
        return buckets
    earliest = {}
    for r in rows:
        pid = _i(r.PeopleId)
        oid = _i(r.OrganizationId)
        ck = org_to_key.get(oid)
        d = _parse_date(r.TransactionDate)
        if pid <= 0 or not ck or d is None:
            continue
        # Faith Littles is its own first join. K–6 share one history, so a
        # later grade does not count when any earlier K–6 enrollment exists.
        pool = 'fl' if ck == 'fl' else 'k6'
        prev = earliest.get((pid, pool))
        if prev is not None and prev[0] <= d:
            continue
        rec = _person_row(r)
        rec['grade'] = labels.get(ck, '')
        earliest[(pid, pool)] = (d, rec)
    for b in buckets:
        start = b['start']
        end = b['end']
        if start is None or start >= this_end:
            continue
        by_pid = {}
        for key, pair in earliest.items():
            pid = key[0]
            d, rec = pair
            if d < start or d >= end or d >= this_end:
                continue
            lab = _s(rec.get('grade'))
            hit = by_pid.get(pid)
            if hit is None:
                by_pid[pid] = [d, rec, [lab] if lab else []]
            else:
                if lab and lab not in hit[2]:
                    hit[2].append(lab)
                if d < hit[0]:
                    hit[0] = d
                    hit[1] = rec
        people = []
        for pid in by_pid:
            hit = by_pid[pid]
            rec = hit[1]
            labs = []
            for lab in hit[2]:
                if lab and lab not in labs:
                    labs.append(lab)
            rec['grade'] = ', '.join(labs)
            rec['extra'] = _date_display(hit[0])
            if labs:
                rec['extra'] = rec['extra'] + ' · ' + rec['grade']
            people.append(rec)
        try:
            people.sort(key=lambda r: (_s(r.get('last')).lower(), _s(r.get('first')).lower()))
        except:
            pass
        b['people'] = people
        b['count'] = len(people)
    return buckets


def _event_orgs(cfg):
    """Involvements in Next Gen Program (1112) and optional Division(s).

    TouchPoint stores Program/Division on DivOrg + ProgDiv, not only
    Organizations.DivisionId — OrgSearch uses the same path.
    """
    prog = _cfg_i(cfg, 'event_program_id') or NEXT_GEN_PROGRAM_ID
    if prog <= 0:
        return []
    divs = _parse_id_list(cfg.get('event_division_ids'))
    # Blank division would return every Next Gen involvement, including Students.
    if not divs:
        return []
    exclude = _exclude_orgs(cfg)
    sql = """
SELECT o.OrganizationId, o.OrganizationName,
    o.FirstMeetingDate, o.LastMeetingDate, o.CreatedDate,
    ISNULL(o.MemberCount, 0) AS MemberCount,
    ISNULL(o.OrganizationStatusId, 0) AS OrganizationStatusId,
    ISNULL(d.Name, '') AS DivisionName,
    ISNULL(p.Name, '') AS ProgramName
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON o.DivisionId = d.Id
LEFT JOIN dbo.Program p ON d.ProgId = p.Id
WHERE (
    EXISTS (
        SELECT 1
        FROM dbo.DivOrg do
        INNER JOIN dbo.ProgDiv pd ON pd.DivId = do.DivId
        WHERE do.OrgId = o.OrganizationId
        AND pd.ProgId = @prog
    )
    OR EXISTS (
        SELECT 1
        FROM dbo.ProgDiv pd
        WHERE pd.DivId = o.DivisionId
        AND pd.ProgId = @prog
    )
    OR ISNULL(d.ProgId, 0) = @prog
)
"""
    p = _dd()
    p.AddValue('prog', prog)
    if divs:
        frag, names = _sql_in_int(divs, 'div')
        sql += """
AND (
    o.DivisionId IN (""" + frag + """)
    OR EXISTS (
        SELECT 1 FROM dbo.DivOrg do2
        WHERE do2.OrgId = o.OrganizationId
        AND do2.DivId IN (""" + frag + """)
    )
)
"""
        _bind_ids(p, names)
    sql += ' ORDER BY ISNULL(o.FirstMeetingDate, o.CreatedDate) DESC, o.OrganizationName'
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('events: ' + _ex_msg(ex))
        return []
    skip = {}
    for n in exclude:
        skip[n] = True
    out = []
    for r in rows:
        oid = _i(r.OrganizationId)
        if oid in skip:
            continue
        first = _parse_date_loose(r.FirstMeetingDate)
        last = _parse_date_loose(r.LastMeetingDate)
        created = _parse_date_loose(r.CreatedDate)
        out.append({
            'id': oid,
            'name': _s(r.OrganizationName),
            'start': first or last or created,
            'first': first,
            'last': last,
            'created': created,
            'member_count': _i(r.MemberCount),
            'division': _s(r.DivisionName),
            'status_id': _i(r.OrganizationStatusId),
        })
    return out


def _event_is_past(ev, today=None):
    if today is None:
        today = _today()
    last = ev.get('last')
    start = ev.get('start')
    if last:
        return last < today
    if start:
        return start < today
    return False


def _fy_events(cfg):
    """Ministry-year events: meeting-date overlap, created this FY, or Active with no dates.

    CreatedDate is not treated as a meeting date — orgs built before July 1
    still appear if they have no First/Last meeting or are still Active.
    """
    fy_s, fy_e = _fy_bounds()
    evs = []
    for ev in _event_orgs(cfg):
        first = ev.get('first')
        last = ev.get('last')
        created = ev.get('created')
        status = _i(ev.get('status_id'))
        if first or last:
            begins = first or last
            ends = last or first
            if begins and begins < fy_e and ends and ends >= fy_s:
                evs.append(ev)
            elif begins and fy_s <= begins < fy_e:
                evs.append(ev)
            elif last and fy_s <= last < fy_e:
                evs.append(ev)
            continue
        if created and fy_s <= created < fy_e:
            evs.append(ev)
        elif status == 30:
            evs.append(ev)
    return evs


def _event_roster_counts(org_ids):
    """Leaders vs Members per involvement (MemberType AttendanceType + name)."""
    ids = [n for n in (org_ids or []) if _i(n) > 0]
    out = {}
    for n in ids:
        out[n] = {'leaders': 0, 'members': 0}
    if not ids:
        return out
    frag, names = _sql_in_int(ids, 'oid')
    sql = """
SELECT om.OrganizationId,
    SUM(CASE
            WHEN ISNULL(mt.AttendanceTypeId, 0) = 10
            OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) LIKE '%LEADER%'
            THEN 1 ELSE 0 END) AS LeaderCount,
    SUM(CASE
            WHEN ISNULL(mt.AttendanceTypeId, 0) = 10
            OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) LIKE '%LEADER%'
            THEN 0
            WHEN ISNULL(mt.AttendanceTypeId, 0) = 30
            OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) LIKE '%MEMBER%'
            THEN 1 ELSE 0 END) AS MemberCount
FROM dbo.OrganizationMembers om
LEFT JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE om.OrganizationId IN (""" + frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
GROUP BY om.OrganizationId
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('event roster counts: ' + _ex_msg(ex))
        return out
    for r in rows:
        oid = _i(r.OrganizationId)
        if oid in out:
            out[oid]['leaders'] = _i(r.LeaderCount)
            out[oid]['members'] = _i(r.MemberCount)
    return out


def _event_enrollments(cfg, events):
    ids = [ev['id'] for ev in (events or [])]
    if not ids:
        return 0, 0, []
    frag, names = _sql_in_int(ids, 'oid')
    sql = """
SELECT om.PeopleId, om.OrganizationId, o.OrganizationName,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE om.OrganizationId IN (""" + frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
ORDER BY PersonName, o.OrganizationName
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('event enroll: ' + _ex_msg(ex))
        return 0, 0, []
    people = []
    seen = {}
    for r in rows:
        rec = _person_row(r)
        rec['extra'] = _s(r.OrganizationName)
        people.append(rec)
        seen[_i(r.PeopleId)] = True
    return len(seen), len(people), people


def _event_enrollment_counts(events):
    """Unique people, raw rows, and unique people under 13. No person list."""
    ids = [ev['id'] for ev in (events or [])]
    if not ids:
        return 0, 0, 0
    frag, names = _sql_in_int(ids, 'oid')
    sql = """
SELECT COUNT(*) AS RawCnt,
    COUNT(DISTINCT om.PeopleId) AS UniqCnt,
    COUNT(DISTINCT CASE
        WHEN pe.Age IS NOT NULL AND pe.Age < 13 THEN om.PeopleId
        ELSE NULL END) AS YoungCnt
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE om.OrganizationId IN (""" + frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].UniqCnt), _i(rows[0].RawCnt), _i(rows[0].YoungCnt)
    except Exception, ex:
        _warn('event enroll counts: ' + _ex_msg(ex))
    return 0, 0, 0


def _enrollments_under_age(people, max_age):
    """Unique / raw / rows for event enrollments with Age < max_age. Drops blank ages."""
    cap = _i(max_age)
    out = []
    seen = {}
    for p in people or []:
        age = p.get('age')
        if age == '' or age is None:
            continue
        if _i(age) >= cap:
            continue
        out.append(p)
        pid = _i(p.get('people_id'))
        if pid > 0:
            seen[pid] = True
    return len(seen), len(out), out


def _birthday_people(org_ids, month=None):
    if month is None:
        month = _today().month
    people = _org_members(org_ids)
    if not people:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT DISTINCT
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel,
    pe.BirthDay, pe.BirthMonth
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE om.OrganizationId IN (""" + frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
AND pe.BirthMonth = @m
AND pe.BirthDay IS NOT NULL
ORDER BY pe.BirthDay, PersonName
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('m', month)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('birthdays: ' + _ex_msg(ex))
        return []
    out = []
    for r in rows:
        rec = _person_row(r)
        rec['extra'] = _md_display(_i(r.BirthMonth), _i(r.BirthDay))
        out.append(rec)
    return out


def _people_on_divisions(div_ids, prog_id=0):
    """Current members of involvements in these Divisions (Next Gen Program 1112)."""
    div_ids = [n for n in (div_ids or []) if _i(n) > 0]
    if not div_ids:
        return []
    frag, names = _sql_in_int(div_ids, 'div')
    prog_id = _i(prog_id, 0) or NEXT_GEN_PROGRAM_ID
    sql = """
SELECT DISTINCT
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    COALESCE(
        NULLIF(LTRIM(RTRIM(gl_om.Description)), ''),
        NULLIF(LTRIM(RTRIM(gl_pe.Description)), ''),
        'Unknown'
    ) AS GradeLabel
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
LEFT JOIN dbo.Division d ON o.DivisionId = d.Id
""" + _sql_person_joins() + """
WHERE o.DivisionId IN (""" + frag + """)
AND ISNULL(d.ProgId, 0) = @prog
AND ISNULL(pe.IsDeceased, 0) = 0
ORDER BY PersonName
"""
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('prog', prog_id)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('division people: ' + _ex_msg(ex))
        return []
    return [_person_row(r) for r in rows]


def _grade_key(label):
    s = _s(label).lower()
    digits = ''
    for ch in s:
        if ch >= '0' and ch <= '9':
            digits += ch
        elif digits:
            break
    if digits:
        n = _i(digits)
        if n >= 6 and n <= 12:
            return n
    return 0


def _grade_from_level_id(n):
    """Numeric 6–12, or lookup.GradeLevel Id (130=6th … 190=12th)."""
    n = _i(n)
    if n >= 6 and n <= 12:
        return n
    if n >= 130 and n <= 190 and (n % 10) == 0:
        g = _i((n - 70) / 10)
        if g >= 6 and g <= 12:
            return g
    return 0


def _then_grade(et_grade, current_label):
    """Grade during last ministry year.

    EnrollmentTransaction.Grade is copied from OrganizationMembers.Grade on
    drop and is usually NULL. Join transactions do not store grade. When the
    snapshot is empty, use current person grade minus one (TouchPoint
    promotes GradeLevel on July 1).
    """
    g = _grade_from_level_id(et_grade)
    if g:
        return g
    now = _grade_key(current_label)
    if now >= 7 and now <= 12:
        return now - 1
    if now == 6:
        return 6
    return 0


def _sql_org_in_program(org_alias, div_alias, prog_param):
    """Org is under a Program via DivOrg + ProgDiv, or Division.ProgId."""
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


def _serving_outside(cfg):
    standing = _standing_orgs(cfg)
    if not standing:
        return []
    vol_prog = _cfg_i(cfg, 'volunteer_program_id') or VOLUNTEER_PROGRAM_ID
    extra = _parse_id_list(cfg.get('volunteer_extra_orgids'))
    if vol_prog <= 0 and not extra:
        return []
    st_frag, st_names = _sql_in_int(standing, 'st')
    extra_sql = ''
    p = _dd()
    _bind_ids(p, st_names)
    if extra:
        ex_frag, ex_names = _sql_in_int(extra, 'ex')
        extra_sql = ' OR o2.OrganizationId IN (' + ex_frag + ') '
        _bind_ids(p, ex_names)
    prog_sql = '1=0'
    if vol_prog > 0:
        prog_sql = _sql_org_in_program('o2', 'd2', '@vprog')
        p.AddValue('vprog', vol_prog)
    match_sql = '(' + prog_sql + extra_sql + ')'
    sql = """
SELECT DISTINCT
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel,
    ISNULL(gl.Description, 'Unknown') AS GradeLabel,
    ISNULL(STUFF((
        SELECT ', ' + o2.OrganizationName
        FROM dbo.OrganizationMembers om2
        INNER JOIN dbo.Organizations o2 ON o2.OrganizationId = om2.OrganizationId
        LEFT JOIN dbo.Division d2 ON o2.DivisionId = d2.Id
        WHERE om2.PeopleId = pe.PeopleId
        AND om2.OrganizationId NOT IN (""" + st_frag + """)
        AND """ + match_sql + """
        ORDER BY o2.OrganizationName
        FOR XML PATH(''), TYPE
    ).value('.', 'nvarchar(max)'), 1, 2, ''), '') AS Extra
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.GradeLevel gl ON pe.GradeLevelId = gl.Id
""" + _sql_school_join('pe') + """
WHERE om.OrganizationId IN (""" + st_frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
AND EXISTS (
    SELECT 1
    FROM dbo.OrganizationMembers om2
    INNER JOIN dbo.Organizations o2 ON o2.OrganizationId = om2.OrganizationId
    LEFT JOIN dbo.Division d2 ON o2.DivisionId = d2.Id
    WHERE om2.PeopleId = om.PeopleId
        AND om2.OrganizationId NOT IN (""" + st_frag + """)
        AND """ + match_sql + """
)
ORDER BY PersonName
"""
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('serving outside: ' + _ex_msg(ex))
        return []
    return [_person_row(r) for r in rows]


def _serving_outside_count(cfg):
    """How many standing kids serve outside Kids. Count only, no name list."""
    standing = _standing_orgs(cfg)
    if not standing:
        return 0
    vol_prog = _cfg_i(cfg, 'volunteer_program_id') or VOLUNTEER_PROGRAM_ID
    extra = _parse_id_list(cfg.get('volunteer_extra_orgids'))
    if vol_prog <= 0 and not extra:
        return 0
    st_frag, st_names = _sql_in_int(standing, 'st')
    extra_sql = ''
    p = _dd()
    _bind_ids(p, st_names)
    if extra:
        ex_frag, ex_names = _sql_in_int(extra, 'ex')
        extra_sql = ' OR o2.OrganizationId IN (' + ex_frag + ') '
        _bind_ids(p, ex_names)
    prog_sql = '1=0'
    if vol_prog > 0:
        prog_sql = _sql_org_in_program('o2', 'd2', '@vprog')
        p.AddValue('vprog', vol_prog)
    match_sql = '(' + prog_sql + extra_sql + ')'
    sql = """
SELECT COUNT(DISTINCT pe.PeopleId) AS Cnt
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE om.OrganizationId IN (""" + st_frag + """)
AND ISNULL(pe.IsDeceased, 0) = 0
AND EXISTS (
    SELECT 1
    FROM dbo.OrganizationMembers om2
    INNER JOIN dbo.Organizations o2 ON o2.OrganizationId = om2.OrganizationId
    LEFT JOIN dbo.Division d2 ON o2.DivisionId = d2.Id
    WHERE om2.PeopleId = om.PeopleId
        AND om2.OrganizationId NOT IN (""" + st_frag + """)
        AND """ + match_sql + """
)
"""
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(rows[0].Cnt)
    except Exception, ex:
        _warn('serving outside count: ' + _ex_msg(ex))
    return 0


def _discover_subgroups(org_ids):
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    sql = """
SELECT DISTINCT mt.Name
FROM dbo.MemberTags mt
WHERE mt.OrgId IN (""" + frag + """)
AND LTRIM(RTRIM(ISNULL(mt.Name,''))) <> ''
ORDER BY mt.Name
"""
    p = _dd()
    _bind_ids(p, names)
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('subgroups: ' + _ex_msg(ex))
        return []
    return [_s(r.Name) for r in rows]


def _all_group_names(cfg):
    """Student small groups: Config order first, then extra SubGroups. Not Coaches."""
    names = []
    seen = {}
    skip = _s(_coaches_group_name(cfg)).lower()
    for n in _group_name_list(cfg) + _discover_subgroups(_standing_orgs(cfg) + _leader_orgs(cfg)):
        key = n.lower()
        if n and key not in seen and key != skip:
            seen[key] = True
            names.append(n)
    return names


def _assign_group_names(cfg):
    """Assign dropdown: student groups plus the Coaches SubGroup from Config."""
    names = list(_all_group_names(cfg) or [])
    seen = {}
    for n in names:
        seen[n.lower()] = True
    coaches = _s(_coaches_group_name(cfg))
    if coaches and coaches.lower() not in seen:
        names.append(coaches)
    return names


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def _parse_people_ids(raw):
    ids = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        n = _i(part)
        if n > 0 and n not in seen:
            seen[n] = True
            ids.append(n)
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
    if not people_ids:
        return {'error': 'No people to add to the tag.'}
    clear = _s(clear_first).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + ','.join([str(pid) for pid in people_ids]) + "'"
    model.AddTag(query, tag_name, int(owner_id), clear)
    try:
        import urllib
        tag_q = urllib.quote(tag_name.encode('utf-8'))
    except:
        tag_q = tag_name.replace(' ', '%20')
    return {
        'ok': True,
        'tag_name': tag_name,
        'count': len(people_ids),
        'cleared': clear,
        'tag_url': '/Tags?tag=' + tag_q,
    }


def _writable_db():
    # model.ExecuteSql is debug-only. Writes use CMSDataContext.
    from System import Array, Object, Type
    from System.Reflection import BindingFlags
    t = Type.GetType('CmsData.CMSDataContext, CmsData')
    if t is None:
        try:
            import clr
            clr.AddReference('CmsData')
        except:
            pass
        t = Type.GetType('CmsData.CMSDataContext, CmsData')
    if t is None:
        raise Exception('Could not load CMSDataContext.')
    host = _s(model.DatabaseName)
    if not host:
        raise Exception('Could not read the church database name.')
    flags = BindingFlags.Public | BindingFlags.Static
    chosen = None
    for method in t.GetMethods(flags):
        if method.Name != 'Create':
            continue
        ps = method.GetParameters()
        if len(ps) == 2 and _s(ps[1].ParameterType.FullName) == 'System.Boolean':
            chosen = method
            break
    if chosen is None:
        raise Exception('Could not find CMSDataContext.Create.')
    args = Array[Object]([host, False])
    db = chosen.Invoke(None, args)
    if db is None:
        raise Exception('Could not open a writable database connection.')
    return db


def _attach_note_to_org(task_note_id, org_id):
    """Move a TaskNote off a person and onto an involvement (OrgId, no AboutPersonId)."""
    tnid = _i(task_note_id)
    oid = _i(org_id)
    if tnid <= 0 or oid <= 0:
        return False
    db = _writable_db()
    try:
        n = db.ExecuteCommand(
            """
UPDATE dbo.TaskNote
SET AboutPersonId = NULL, OrgId = {0}
WHERE TaskNoteId = {1}
AND ISNULL(IsArchived, 0) = 0
""",
            int(oid),
            int(tnid),
        )
        return _i(n) > 0
    finally:
        try:
            db.Dispose()
        except:
            pass


def _add_win_note(cfg, people_id, kind, note_text, org_id=0):
    """Create a TaskNote. Stories/Decisions are about a person; Ministry Win is on the org."""
    if not _can_write(cfg):
        return {'error': 'View only.'}
    note_text = _s(note_text)
    if not note_text:
        return {'error': 'Enter a note.'}
    kind = _s(kind).lower()
    names = []
    if kind == 'story':
        names = _stories_kw_names(cfg)
        label = 'Stories of Transformation'
    elif kind == 'decision':
        names = _decision_kw_names(cfg)
        label = 'Decision'
    elif kind == 'win':
        names = _wins_kw_names(cfg)
        label = 'Ministry Win'
    else:
        return {'error': 'Choose Stories of Transformation, Decision, or Ministry Win.'}
    kids = []
    for name in names:
        if not name:
            return {'error': 'Set the ' + label + ' keyword on the Config tab.'}
        kid = _keyword_id(name)
        if kid <= 0:
            return {'error': 'Keyword not found: ' + name + '. Check Config.'}
        kids.append(kid)
    owner = 0
    try:
        owner = int(model.UserPeopleId)
    except:
        owner = 0
    if owner <= 0:
        return {'error': 'You must be signed in to add a note.'}
    about_id = owner
    win_org_id = 0
    if kind == 'win':
        win_org_id = _wins_org_id(cfg)
        if win_org_id <= 0:
            return {'error': 'Set the Ministry Win involvement Org# on the Config tab.'}
    else:
        about_id = _i(people_id)
        if about_id <= 0:
            return {'error': 'Choose a child.'}
    try:
        tnid = model.CreateTaskNote(
            owner, about_id, None, None, True, '', note_text, None, kids, False
        )
        tnid = _i(tnid)
        if tnid <= 0:
            return {'error': 'Note was not created.'}
        if kind == 'win':
            if not _attach_note_to_org(tnid, win_org_id):
                try:
                    model.SetTaskNoteStatus(tnid, 'archived')
                except:
                    pass
                return {'error': 'Note could not be attached to the involvement.'}
        return {'ok': True, 'task_note_id': tnid, 'kind': kind}
    except Exception, ex:
        return {'error': _ex_msg(ex)}


def _user_tag_names():
    """Personal tags owned by the signed-in user (TypeId 1)."""
    owner_id = 0
    try:
        owner_id = int(model.UserPeopleId)
    except:
        owner_id = 0
    if owner_id <= 0:
        return []
    p = _dd()
    p.AddValue('uid', owner_id)
    sql = """
SELECT t.Name
FROM dbo.Tag t
WHERE t.PeopleId = @uid
AND t.TypeId = 1
AND LTRIM(RTRIM(ISNULL(t.Name,''))) <> ''
ORDER BY CASE WHEN t.Name LIKE '.%' THEN 1 ELSE 0 END, t.Name
"""
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('user tags: ' + _ex_msg(ex))
        return []
    names = []
    seen = {}
    for r in rows:
        n = _s(r.Name)
        key = n.lower()
        if n and key not in seen:
            seen[key] = True
            names.append(n)
    return names


def _tag_modal_html():
    names = _user_tag_names()
    has_tags = len(names) > 0
    html = '<div class="tag-modal-overlay" id="tag-modal-overlay">'
    html += '<div class="tag-modal"><div class="tag-modal-header" id="tag-modal-title">Add to Tag</div>'
    html += '<div class="tag-modal-body"><p class="tag-modal-meta" id="tag-modal-count"></p>'
    if has_tags:
        html += '<label class="option-row"><input type="radio" name="tag-source" value="existing" id="tag-source-existing" checked />'
        html += '<span>Use one of my tags</span></label>'
        html += '<div id="tag-existing-wrap" class="tag-source-panel">'
        html += '<select id="tag-existing-select"><option value="">Choose a tag</option>'
        for n in names:
            html += '<option value="' + _html(n) + '">' + _html(n) + '</option>'
        html += '</select></div>'
        html += '<label class="option-row"><input type="radio" name="tag-source" value="new" id="tag-source-new" />'
        html += '<span>Create a new tag</span></label>'
    else:
        html += '<label class="option-row"><input type="radio" name="tag-source" value="new" id="tag-source-new" checked />'
        html += '<span>Create a new tag</span></label>'
    html += '<div id="tag-new-wrap" class="tag-source-panel"'
    if has_tags:
        html += ' style="display:none"'
    html += '>'
    html += '<input type="text" id="tag-name-input" maxlength="50" autocomplete="off" placeholder="New tag name" />'
    html += '</div>'
    html += '<div class="tag-modal-options">'
    html += '<label class="option-row"><input type="radio" name="tag-mode" value="append" checked />'
    html += '<span>Append — keep anyone already on the tag</span></label>'
    html += '<label class="option-row"><input type="radio" name="tag-mode" value="clear" />'
    html += '<span>Clear first — empty the tag, then add only this list</span></label>'
    html += '<label class="option-row"><input type="checkbox" id="tag-open-when-done" checked />'
    html += '<span>Open the tag in a new tab when done</span></label>'
    html += '</div></div><div class="tag-modal-footer">'
    html += '<button type="button" class="btn-secondary" id="btn-tag-cancel">Cancel</button>'
    html += '<button type="button" class="btn-tag-confirm" id="btn-tag-confirm">Add to Tag</button>'
    html += '</div></div></div>'
    return html


def _note_add_button(kind, can_write):
    if not can_write:
        return ''
    kind = _s(kind)
    label = 'Add note'
    if kind == 'story':
        label = 'Add story'
    elif kind == 'decision':
        label = 'Add decision'
    elif kind == 'win':
        label = 'Add win'
    return (
        '<button type="button" class="btn-note-add" data-note-kind="' + _html(kind)
        + '"><i class="fa fa-pencil"></i> ' + _html(label) + '</button>'
    )


def _win_section_head(title, kind, can_write):
    html = '<div class="win-section-head">'
    html += '<h3>' + _html(title) + '</h3>'
    html += _note_add_button(kind, can_write)
    html += '</div>'
    return html


def _note_modal_for(view):
    """The child dropdown is a full roster query. Home attendance has no Add note button."""
    if view == 'ministry':
        return True
    if view != 'home':
        return False
    return _s(_form_val('drill')) in ('decisions', 'stories', 'wins')


def _note_modal_html(cfg):
    people = _kids_members(cfg)
    win_oid = _wins_org_id(cfg)
    win_label = _wins_org_label(cfg)
    refuge_kw = _refuge_kw_name(cfg)
    html = '<div class="tag-modal-overlay" id="note-modal-overlay"'
    html += ' data-hint-story="' + _html(
        'Stories of Transformation notes also get keyword ' + refuge_kw + '.') + '"'
    html += ' data-hint-win="' + _html(
        'Ministry Win is saved on the Kids registration involvement, not on a child. Also gets keyword '
        + refuge_kw + '.') + '">'
    html += '<div class="tag-modal"><div class="tag-modal-header">Add note</div>'
    html += '<div class="tag-modal-body">'
    html += '<p class="tag-modal-meta" id="note-kind-hint">Stories of Transformation notes also get keyword '
    html += _html(refuge_kw) + '.</p>'
    html += '<label class="note-field-label">Type</label>'
    html += '<div class="note-kind-row">'
    html += '<label class="option-row"><input type="radio" name="note-kind" value="story" id="note-kind-story" checked />'
    html += '<span>Stories of Transformation</span></label>'
    html += '<label class="option-row"><input type="radio" name="note-kind" value="win" id="note-kind-win" />'
    html += '<span>Ministry Win</span></label>'
    html += '<label class="option-row"><input type="radio" name="note-kind" value="decision" id="note-kind-decision" />'
    html += '<span>Decision</span></label>'
    html += '</div>'
    html += '<div id="note-org-fields" class="note-org-fields" style="display:none">'
    html += '<input type="hidden" id="note-org-select" value="' + str(win_oid) + '" />'
    if win_oid > 0:
        html += '<p class="note-save-hint">Saved on ' + _html(win_label)
        html += ', not on a child or a grade involvement.</p>'
    else:
        html += '<p class="note-save-hint">Set the Ministry Win involvement Org# on the Config tab.</p>'
    html += '</div>'
    html += '<div id="note-person-fields" class="note-person-fields">'
    html += '<label class="note-field-label" for="note-person-q">Child</label>'
    html += '<input type="search" id="note-person-q" autocomplete="off" placeholder="Filter by name" />'
    html += '<select id="note-person-select"><option value="">Choose a child</option>'
    for p in people or []:
        pid = _i(p.get('people_id'))
        if pid <= 0:
            continue
        label = (_s(p.get('last')) + ', ' + _s(p.get('first'))).strip(', ')
        if not label:
            label = _s(p.get('name')) or ('#' + str(pid))
        grade = _s(p.get('grade'))
        if grade:
            label += ' · ' + grade
        html += '<option value="' + str(pid) + '">' + _html(label) + '</option>'
    html += '</select>'
    html += '<label class="note-field-label" for="note-people-id">Or People #</label>'
    html += '<input type="text" id="note-people-id" inputmode="numeric" autocomplete="off" placeholder="People ID if not in the list" />'
    html += '</div>'
    html += '<label class="note-field-label" for="note-text">Note</label>'
    html += '<textarea id="note-text" rows="5" maxlength="4000" placeholder="What happened"></textarea>'
    html += '</div><div class="tag-modal-footer">'
    html += '<button type="button" class="btn-secondary" id="btn-note-cancel">Cancel</button>'
    html += '<button type="button" class="btn-tag-confirm" id="btn-note-confirm">Save note</button>'
    html += '</div></div></div>'
    return html


def _save_config_from_form(cfg):
    if not _is_admin():
        return False, 'Admin only.'
    keys = [
        'sunday_attendance_orgid', 'week_start_dow', 'event_program_id',
        'event_division_ids', 'event_date_extra', 'leaders_orgid', 'littles_leaders_orgid',
        'greeters_group_name', 'supervisors_group_name',
        'teachers_group_name', 'shepherds_group_name',
        'onboarding_url', 'involvement_dash_url',
        'kw_decision', 'kw_stories', 'kw_wins', 'kw_ministry', 'wins_orgid',
        'next_gen_program_id', 'student_division_id', 'awana_division_id',
        'volunteer_program_id', 'volunteer_list_orgid', 'volunteer_extra_orgids',
        'view_only_role', 'header_logo_url',
    ]
    for _gk, cfg_key, prior_key, _label, _n in GRADE_SPECS:
        keys.append(cfg_key)
        keys.append(prior_key)
    int_keys = {
        'sunday_attendance_orgid', 'week_start_dow', 'event_program_id',
        'leaders_orgid', 'littles_leaders_orgid', 'wins_orgid',
        'next_gen_program_id', 'student_division_id', 'awana_division_id',
        'volunteer_program_id', 'volunteer_list_orgid',
    }
    for _gk, cfg_key, prior_key, _label, _n in GRADE_SPECS:
        int_keys.add(cfg_key)
        int_keys.add(prior_key)
    for k in keys:
        val = _form_val(k, _s(cfg.get(k)))
        if k in int_keys:
            cfg[k] = _i(val, 0)
        else:
            cfg[k] = val
    if 'coaches_orgid' in cfg:
        try:
            del cfg['coaches_orgid']
        except:
            pass
    try:
        _save_config(cfg)
        return True, 'Config saved to ' + CONFIG_CONTENT_NAME + '.'
    except Exception, ex:
        return False, 'Save failed: ' + _ex_msg(ex)


def _ensure_group_name(cfg, name):
    name = _s(name)
    if not name:
        return False, 'Group name is required.'
    names = _group_name_list(cfg)
    low = name.lower()
    for n in names:
        if n.lower() == low:
            return True, name
    names.insert(0, name)
    cfg['small_group_names'] = ', '.join(names)
    if _is_admin() or _can_write(cfg):
        try:
            _save_config(cfg)
        except:
            pass
    return True, name


def _reorder_group(cfg, name, delta):
    """Move a group up (-1) or down (+1) in Config small_group_names."""
    if not _can_write(cfg):
        return False, 'View only — cannot reorder.'
    name = _s(name)
    names = _all_group_names(cfg)
    idx = -1
    i = 0
    while i < len(names):
        if names[i].lower() == name.lower():
            idx = i
            break
        i += 1
    if idx < 0:
        return False, 'Group not found.'
    nxt = idx + _i(delta)
    if nxt < 0 or nxt >= len(names):
        return True, 'Already at the end.'
    tmp = names[idx]
    names[idx] = names[nxt]
    names[nxt] = tmp
    cfg['small_group_names'] = ', '.join(names)
    try:
        _save_config(cfg)
    except Exception, ex:
        return False, 'Save failed: ' + _ex_msg(ex)
    if _i(delta) < 0:
        return True, 'Moved up.'
    return True, 'Moved down.'


def _student_org_for_person(cfg, people_id):
    people_id = _i(people_id)
    for oid in _standing_orgs(cfg):
        try:
            if model.InOrg(people_id, oid):
                return oid
        except:
            pass
    return 0


def _assign_subgroup(cfg, people_id, group_name, replace_from=''):
    if not _can_write(cfg):
        return False, 'View only — cannot assign.'
    people_id = _i(people_id)
    group_name = _s(group_name)
    if not people_id or not group_name:
        return False, 'Person and group are required.'
    ok, group_name = _ensure_group_name(cfg, group_name)
    if not ok:
        return False, group_name
    targets = []
    soid = _student_org_for_person(cfg, people_id)
    if soid:
        targets.append(soid)
    for oid in _leader_orgs(cfg):
        try:
            if model.InOrg(people_id, oid):
                targets.append(oid)
        except:
            pass
    if not targets:
        return False, 'Person is not on a configured Student or Leader involvement.'
    replace_from = _s(replace_from)
    known = _all_group_names(cfg)
    for oid in targets:
        if replace_from == '*':
            for g in known:
                try:
                    model.RemoveSubGroup(people_id, oid, g)
                except:
                    pass
        elif replace_from:
            try:
                model.RemoveSubGroup(people_id, oid, replace_from)
            except:
                pass
        try:
            model.AddSubGroup(people_id, oid, group_name)
        except Exception, ex:
            return False, _ex_msg(ex)
    return True, 'Assigned to ' + group_name + '.'


def _remove_subgroup(cfg, people_id, group_name):
    if not _can_write(cfg):
        return False, 'View only — cannot remove.'
    people_id = _i(people_id)
    group_name = _s(group_name)
    if not people_id or not group_name:
        return False, 'Person and group are required.'
    targets = []
    soid = _student_org_for_person(cfg, people_id)
    if soid:
        targets.append(soid)
    for oid in _leader_orgs(cfg):
        try:
            if model.InOrg(people_id, oid):
                targets.append(oid)
        except:
            pass
    if not targets:
        return False, 'Person is not on a configured Student or Leader involvement.'
    any_ok = False
    last = ''
    for oid in targets:
        try:
            model.RemoveSubGroup(people_id, oid, group_name)
            any_ok = True
        except Exception, ex:
            last = _ex_msg(ex)
    if any_ok:
        return True, 'Removed from ' + group_name + '.'
    return False, last or 'Could not remove from group.'


def _assign_many(cfg, ids_csv, group_name, replace_from='', add_only=False):
    ids = _parse_people_ids(ids_csv)
    if not ids:
        return False, 'Select at least one person.'
    ok_n = 0
    last = ''
    for pid in ids:
        rf = '' if add_only else replace_from
        ok, msg = _assign_subgroup(cfg, pid, group_name, rf)
        last = msg
        if ok:
            ok_n += 1
    if ok_n:
        return True, str(ok_n) + ' assigned to ' + _s(group_name) + '.'
    return False, last or 'No assignments.'


def _remove_many(cfg, ids_csv, group_name):
    ids = _parse_people_ids(ids_csv)
    if not ids:
        return False, 'Select at least one person.'
    group_name = _s(group_name)
    if not group_name:
        return False, 'Choose a group to remove from.'
    ok_n = 0
    last = ''
    for pid in ids:
        ok, msg = _remove_subgroup(cfg, pid, group_name)
        last = msg
        if ok:
            ok_n += 1
    if ok_n:
        return True, str(ok_n) + ' removed from ' + group_name + '.'
    return False, last or 'No removals.'


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------

def _person_link(person, first_last=False):
    pid = _i(person.get('people_id'))
    if first_last:
        fl = (_s(person.get('first')) + ' ' + _s(person.get('last'))).strip()
        name = _html(fl or person.get('name') or '(Unknown)')
    else:
        name = _html(person.get('name') or '(Unknown)')
    if pid <= 0:
        return name
    return '<a href="/Person2/' + str(pid) + '" target="_blank" rel="noopener">' + name + '</a>'


def _people_ids_csv(people):
    ids = []
    seen = {}
    for p in people or []:
        pid = _i(p.get('people_id'))
        if pid and pid not in seen:
            seen[pid] = True
            ids.append(str(pid))
    return ','.join(ids)


def _tag_add_button(people, suggest, can_write):
    if not can_write:
        return ''
    csv = _people_ids_csv(people)
    if not csv:
        return ''
    return (
        '<button type="button" class="btn-tag-add" data-people-ids="'
        + _html(csv) + '" data-tag-suggest="' + _html(suggest)
        + '"><i class="fa fa-tag"></i> Add to Tag</button>'
    )


def _delta_html(n, kind='int'):
    if kind == 'float':
        nshow = _round_half_up(n)
    else:
        nshow = _i(n)
    label = ('+' if nshow > 0 else '') + str(nshow)
    cls = 'delta-flat'
    if nshow > 0:
        cls = 'delta-up'
    elif nshow < 0:
        cls = 'delta-down'
    return '<span class="delta ' + cls + '">' + _html(label) + '</span>'


def _delta_or_dash(n, kind='int'):
    if n is None:
        return '—'
    return _delta_html(n, kind)


def _signed_n_html(n):
    """+N / -N with census green/red. None when there is no comparison."""
    if n is None:
        return '—'
    nshow = _i(n)
    label = ('+' if nshow > 0 else '') + str(nshow)
    cls = 'census-pct-flat'
    if nshow > 0:
        cls = 'census-pct-up'
    elif nshow < 0:
        cls = 'census-pct-down'
    return '<span class="' + cls + '">' + _html(label) + '</span>'


def _signed_pct_html(pct):
    """+X% growth / -X% decrease. None when there is no last-year baseline."""
    if pct is None:
        return '—'
    nshow = _round_half_up(float(pct) * 100.0)
    label = ('+' if nshow > 0 else '') + str(nshow) + '%'
    cls = 'census-pct-flat'
    if nshow > 0:
        cls = 'census-pct-up'
    elif nshow < 0:
        cls = 'census-pct-down'
    return '<span class="' + cls + '">' + _html(label) + '</span>'


def _att_drill_href(key):
    return _script_path() + '?view=home&drill=meetings&att=' + _url_enc(key) + '#sm-drill-list'


def _att_drill_spec(cfg, key):
    """title, org_ids, start, end, is_avg, prefer_pairs, hour for an attendance tile drill."""
    key = _s(key).lower()
    today = _today()
    this_end = _add_days(today, 1)
    this_first = datetime.date(today.year, today.month, 1)
    prev_m = today.month - 1
    prev_y = today.year
    if prev_m < 1:
        prev_m = 12
        prev_y -= 1
    last_first, last_next = _month_bounds(prev_y, prev_m)
    all_orgs = _all_class_orgs(cfg)
    pairs = _class_prefer_pairs(cfg)
    month_name = today.strftime('%B')
    last_month_name = datetime.date(prev_y, prev_m, 1).strftime('%B')
    this_ws = _week_start(today, _week_dow(cfg))
    specs = {}
    littles_orgs = _pool_orgs(cfg, 'littles')
    kids_orgs = _pool_orgs(cfg, 'kids')
    pool_sets = (
        ('', all_orgs, pairs),
        ('littles_', littles_orgs, _pairs_for_orgs(pairs, littles_orgs)),
        ('kids_', kids_orgs, _pairs_for_orgs(pairs, kids_orgs)),
    )
    pool_who = {'littles_': 'Faith Littles · ', 'kids_': 'Faith Kids · '}
    for prefix, orgs, pool_pairs in pool_sets:
        who = pool_who.get(prefix, '')
        week_end = _add_days(this_ws, 7)
        specs[prefix + 'both_week'] = (
            who + 'Both services · this week present', orgs, this_ws, week_end, False, pool_pairs, 'both')
        specs[prefix + 'both_last'] = (
            who + 'Both services · ' + last_month_name + ' avg attendance',
            orgs, last_first, last_next, True, pool_pairs, 'both')
        specs[prefix + 'both_month'] = (
            who + 'Both services · ' + month_name + ' avg attendance',
            orgs, this_first, this_end, True, pool_pairs, 'both')
        for sid, hour, slabel in ATT_SCHEDULES:
            specs[prefix + sid + '_week'] = (
                who + slabel + ' · this week present', orgs, this_ws, week_end, False, pool_pairs, hour)
            specs[prefix + sid + '_last'] = (
                who + slabel + ' · ' + last_month_name + ' avg attendance',
                orgs, last_first, last_next, True, pool_pairs, hour)
            specs[prefix + sid + '_month'] = (
                who + slabel + ' · ' + month_name + ' avg attendance',
                orgs, this_first, this_end, True, pool_pairs, hour)
            for fid, label, sub, start, end in _academic_fq_specs(today):
                use_end = end
                if use_end > this_end:
                    use_end = this_end
                fq_title = label + ' · ' + sub + ' avg attendance'
                specs[prefix + 'both_' + fid] = (
                    who + 'Both services · ' + fq_title, orgs, start, use_end, True, pool_pairs, 'both')
                specs[prefix + sid + '_' + fid] = (
                    who + slabel + ' · ' + fq_title, orgs, start, use_end, True, pool_pairs, hour)
    for sid, hour, slabel in ATT_SCHEDULES:
        for row in _grade_rows(cfg):
            label = row['label']
            oids = _class_org_ids(row)
            row_pairs = []
            new_id = _i(row.get('org_id'))
            prior_id = _i(row.get('prior_org_id'))
            if new_id > 0 and prior_id > 0 and new_id != prior_id:
                row_pairs = [(new_id, prior_id)]
            k = 'g' + _s(row.get('key')) + '_' + sid
            specs[k + '_week'] = (
                label + ' · ' + slabel + ' · this week', oids, this_ws, _add_days(this_ws, 7), False, row_pairs, hour)
            specs[k + '_last'] = (
                label + ' · ' + slabel + ' · ' + last_month_name, oids, last_first, last_next, True, row_pairs, hour)
            specs[k + '_month'] = (
                label + ' · ' + slabel + ' · ' + month_name, oids, this_first, this_end, True, row_pairs, hour)
    return specs.get(key)


def _prefer_class_meetings(meetings, pairs):
    """Drop the previous org's meeting when the roster org met that day and service."""
    primary_of = {}
    prim_ids = {}
    for prim, fall in pairs or []:
        prim = _i(prim)
        fall = _i(fall)
        if prim > 0 and fall > 0:
            primary_of[fall] = prim
            prim_ids[prim] = True
    if not primary_of:
        return meetings or []
    prim_slots = {}
    for m in meetings or []:
        oid = _i(m.get('org_id'))
        d = m.get('day')
        sched = _s(m.get('sched'))
        if oid in prim_ids and d and sched:
            prim_slots[(oid, d, sched)] = True
    out = []
    for m in meetings or []:
        oid = _i(m.get('org_id'))
        prim = primary_of.get(oid)
        sched = _s(m.get('sched'))
        if prim and sched and prim_slots.get((prim, m.get('day'), sched)):
            continue
        out.append(m)
    return out


def _meetings_drill_html(cfg, key):
    spec = _att_drill_spec(cfg, key)
    if not spec:
        return '<div class="empty-state">Unknown attendance drill.</div>'
    title, orgs, start, end, is_avg, pairs, hour = spec
    meetings = _prefer_class_meetings(_meetings_for_orgs(orgs, start, end), pairs)
    if hour is not None:
        kept = []
        for m in meetings:
            meet_hour = _i(m.get('hour'))
            if hour == 'both':
                if _schedule_for_hour(meet_hour):
                    kept.append(m)
            elif meet_hour == _i(hour):
                kept.append(m)
        meetings = kept
    days = _days_from_meetings(meetings)
    last_day = _add_days(end, -1) if end else end
    html = '<p class="meta-line">' + _html(_date_display(start)) + ' – ' + _html(_date_display(last_day))
    html += ' · Used in Avg = Head Count when entered, else Recorded Attendance. Empty weeks are skipped.</p>'
    if is_avg:
        weeks = _awag_week_vals(days, start, end)
        included = []
        for w in weeks:
            if w.get('included'):
                included.append(_i(w.get('count')))
        n = len(included)
        if n > 0:
            avg_s = str(_round_half_up(float(sum(included)) / float(n)))
        else:
            avg_s = '—'
        html += '<div class="table-scroll"><table class="people-table"><thead><tr>'
        html += '<th>Week (Sunday)</th><th class="num">Present</th><th>In average</th></tr></thead><tbody>'
        if not weeks:
            html += '<tr><td colspan="3">No weeks in this range.</td></tr>'
        for w in weeks:
            html += '<tr><td>' + _html(_date_display(w.get('sunday'))) + '</td>'
            html += '<td class="num">' + str(_i(w.get('count'))) + '</td>'
            html += '<td>' + ('Yes' if w.get('included') else 'Skipped (0)') + '</td></tr>'
        html += '</tbody><tfoot><tr><td><strong>Average</strong></td>'
        html += '<td class="num"><strong>' + avg_s + '</strong></td>'
        html += '<td>' + str(n) + ' week' + ('s' if n != 1 else '') + '</td></tr></tfoot></table></div>'
    html += '<div class="list-actions"><p class="meta-line" style="margin:0"><strong>'
    html += str(len(meetings)) + '</strong> meetings · click a header to sort</p></div>'
    html += '<div class="table-scroll"><table class="people-table sm-sortable"><thead><tr>'
    html += '<th class="sm-sort" data-sort="text">Meeting</th>'
    html += '<th class="sm-sort" data-sort="text">Involvement</th>'
    html += '<th class="sm-sort num" data-sort="num">Head Count</th>'
    html += '<th class="sm-sort num" data-sort="num">Recorded Attendance</th>'
    html += '<th class="sm-sort num" data-sort="num">Used in Avg</th></tr></thead><tbody>'
    head_sum = 0
    rec_sum = 0
    used_sum = 0
    if not meetings:
        html += '<tr><td colspan="5">No meetings in this range.</td></tr>'
    for m in meetings:
        head_sum += _i(m.get('head'))
        rec_sum += _i(m.get('recorded'))
        used_sum += _i(m.get('used'))
        mid = _i(m.get('meeting_id'))
        oid = _i(m.get('org_id'))
        when = _html(_dt_display(m.get('when')))
        html += '<tr>'
        if mid > 0:
            html += '<td><a href="/Meeting/' + str(mid) + '" target="_blank" rel="noopener">' + when + '</a></td>'
        else:
            html += '<td>' + when + '</td>'
        orgn = _html(m.get('org_name'))
        if oid > 0:
            html += '<td><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">' + orgn + '</a></td>'
        else:
            html += '<td>' + orgn + '</td>'
        html += '<td class="num">' + str(_i(m.get('head'))) + '</td>'
        html += '<td class="num">' + str(_i(m.get('recorded'))) + '</td>'
        html += '<td class="num">' + str(_i(m.get('used'))) + '</td></tr>'
    html += '</tbody>'
    if meetings:
        html += '<tfoot><tr><td colspan="2"><strong>Total</strong></td>'
        html += '<td class="num"><strong>' + str(head_sum) + '</strong></td>'
        html += '<td class="num"><strong>' + str(rec_sum) + '</strong></td>'
        html += '<td class="num"><strong>' + str(used_sum) + '</strong></td></tr></tfoot>'
    html += '</table></div>'
    return html


def _week_present_card(count, unique, wow, href, label='This week present', yoy=None, yoy2=None):
    html = '<a class="stat-card" href="' + href + '">'
    html += '<div class="stat-value">' + str(_i(count)) + '</div>'
    html += '<div class="stat-label">' + _html(label) + '</div>'
    html += '<div class="stat-sub"><span class="unique-count">' + str(_i(unique)) + '</span> unique'
    html += '<span class="cmp-delta"> · WoW ' + _delta_html(wow)
    html += ' · vs LY ' + _delta_or_dash(yoy)
    html += ' · vs 2yr ' + _delta_or_dash(yoy2) + '</span></div></a>'
    return html


def _month_avg_card(avg, weeks, label, unique, delta, href='', yoy=None, yoy2=None):
    if _i(weeks) <= 0:
        val = '—'
    else:
        val = _avg_label(avg, weeks)
    if href:
        html = '<a class="stat-card" href="' + href + '">'
    else:
        html = '<div class="stat-card">'
    html += '<div class="stat-value">' + val + '</div>'
    html += '<div class="stat-label">' + _html(label) + '</div>'
    html += '<div class="stat-sub"><span class="unique-count">' + str(_i(unique)) + '</span> unique'
    html += '<span class="cmp-delta"> · vs last mo ' + _delta_or_dash(delta, 'float')
    html += ' · vs LY ' + _delta_or_dash(yoy, 'float')
    html += ' · vs 2yr ' + _delta_or_dash(yoy2, 'float') + '</span></div>'
    if href:
        html += '</a>'
    else:
        html += '</div>'
    return html


def _month_col_head(title, note=''):
    html = '<div class="home-month-head">'
    html += '<h4 class="home-month-title">' + _html(title) + '</h4>'
    if note:
        html += '<div class="home-month-note">' + _html(note) + '</div>'
    html += '</div>'
    return html


def _filter_people(people, grade='', gender='', q=''):
    grade = _s(grade).lower()
    gender = _s(gender).lower()
    q = _s(q).lower()
    out = []
    for p in people or []:
        if grade:
            pg = _s(p.get('grade'))
            if pg.lower() != grade:
                gk = _grade_key(pg)
                fk = _grade_key(grade)
                if not gk or gk != fk:
                    continue
        if gender and _s(p.get('gender')).lower() != gender:
            continue
        if q:
            blob = (_s(p.get('name')) + ' ' + _s(p.get('school')) + ' ' + _s(p.get('groups'))).lower()
            if q not in blob:
                continue
        out.append(p)
    return out


def _unique_values(people, key):
    seen = {}
    out = []
    for p in people or []:
        v = _s(p.get(key))
        if v and v not in seen:
            seen[v] = True
            out.append(v)
    out.sort(key=lambda x: x.lower())
    return out


def _roster_table(people, extra_label='', can_write=False, tag_suggest='Student Ministry', show_groups=False, show_extra=False, checkboxes=False, show_grade=True, show_school=True, sg_extras=False, show_member_type=False, show_attends=False, show_attend_pct=False):
    n = 0
    try:
        n = len(people)
    except:
        n = 0
    html = '<div class="list-actions">'
    html += '<p class="meta-line" style="margin:0"><strong>' + str(n) + '</strong> people · click a header to sort</p>'
    html += _tag_add_button(people, tag_suggest, can_write)
    html += '</div>'
    html += '<div class="table-scroll"><table class="people-table sm-sortable"><thead><tr>'
    if checkboxes:
        html += '<th class="sm-check sm-screen-only"><input type="checkbox" class="sm-check-all" title="Select all" /></th>'
    html += '<th class="sm-sort" data-sort="text">Name</th>'
    if show_grade:
        html += '<th class="sm-sort" data-sort="text">Grade</th>'
    html += '<th class="sm-sort" data-sort="text">Gender</th>'
    html += '<th class="sm-sort" data-sort="num">Age</th>'
    if show_member_type:
        html += '<th class="sm-sort" data-sort="text">Member type</th>'
    if show_school:
        html += '<th class="sm-sort" data-sort="text">School District</th>'
    if show_groups:
        html += '<th class="sm-sort" data-sort="text">Groups</th>'
    if show_attends:
        html += '<th class="sm-sort num" data-sort="num">Number of Attends</th>'
    if show_attend_pct:
        html += '<th class="sm-sort num" data-sort="num">Last year att %</th>'
    if show_extra:
        html += '<th class="sm-sort" data-sort="text">' + _html(extra_label or 'Detail') + '</th>'
    if sg_extras:
        html += '<th class="sm-sort col-allergy" data-sort="text">Allergies</th>'
        html += '<th class="sm-sort col-contact" data-sort="text">Parents</th>'
        html += '<th class="sm-sort col-contact" data-sort="text">Emergency</th>'
    html += '</tr></thead><tbody>'
    cols = 3 + (1 if checkboxes else 0) + (1 if show_grade else 0) + (1 if show_school else 0)
    cols += (1 if show_groups else 0) + (1 if show_extra else 0) + (1 if show_member_type else 0)
    cols += (1 if show_attends else 0) + (1 if show_attend_pct else 0)
    if sg_extras:
        cols += 3
    if not people:
        html += '<tr><td colspan="' + str(cols) + '"><div class="empty-state">No people</div></td></tr>'
    for p in people or []:
        html += '<tr>'
        if checkboxes:
            html += '<td class="sm-screen-only"><input type="checkbox" class="sm-row-check" name="pid" value="' + str(_i(p.get('people_id'))) + '" /></td>'
        html += '<td>' + _person_link(p) + '</td>'
        if show_grade:
            html += '<td>' + _html(p.get('grade')) + '</td>'
        html += '<td>' + _html(p.get('gender')) + '</td>'
        html += '<td>' + _html(p.get('age')) + '</td>'
        if show_member_type:
            html += '<td>' + _html(p.get('member_type')) + '</td>'
        if show_school:
            html += '<td>' + _html(p.get('school')) + '</td>'
        if show_groups:
            html += '<td>' + _html(p.get('groups')) + '</td>'
        if show_attends:
            html += '<td class="num">' + str(_i(p.get('attends'))) + '</td>'
        if show_attend_pct:
            html += '<td class="num">' + _html(p.get('attend_pct_label') or '—') + '</td>'
        if show_extra:
            html += '<td>' + _html(p.get('extra')) + '</td>'
        if sg_extras:
            html += '<td class="col-allergy">' + _html(_allergy_text(p)) + '</td>'
            html += '<td class="col-contact">' + _parents_html(p) + '</td>'
            html += '<td class="col-contact">' + _html(_emergency_text(p)) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _win_notes_table(notes):
    """Ministry Win list: involvement notes, not people."""
    n = 0
    try:
        n = len(notes)
    except:
        n = 0
    html = '<div class="list-actions">'
    html += '<p class="meta-line" style="margin:0"><strong>' + str(n) + '</strong> notes · click a header to sort</p>'
    html += '</div>'
    html += '<div class="table-scroll"><table class="people-table sm-sortable"><thead><tr>'
    html += '<th class="sm-sort" data-sort="text">Date</th>'
    html += '<th class="sm-sort" data-sort="text">Involvement</th>'
    html += '<th class="sm-sort" data-sort="text">Note</th>'
    html += '</tr></thead><tbody>'
    if not notes:
        html += '<tr><td colspan="3"><div class="empty-state">No involvement notes</div></td></tr>'
    for rec in notes or []:
        oid = _i(rec.get('org_id'))
        html += '<tr>'
        html += '<td>' + _html(rec.get('date_label')) + '</td>'
        html += '<td>'
        if oid > 0:
            html += '<a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
            html += _html(rec.get('org_name')) + '</a>'
        else:
            html += _html(rec.get('org_name'))
        html += '</td>'
        html += '<td class="note-body">' + _html(rec.get('notes')) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _breakdown_cards(counts, view, key_name, title='', anchor='', ordered=None, gray=False):
    """Tiles for a breakdown. ordered = list of (href_label, display_label, n)."""
    if ordered is None:
        items = []
        for label, n in counts.items():
            items.append((_s(label), _s(label), _i(n)))
        try:
            items.sort(key=lambda x: (-x[2], x[1].lower()))
        except:
            pass
    else:
        items = ordered
    grid = '<div class="stats-grid demo-grid">'
    if not items:
        grid += '<div class="stat-card"><div class="stat-label">No data</div>'
        grid += '<div class="stat-value">0</div></div>'
    for href_label, display, n in items:
        href = _script_path() + '?view=' + view + '&' + key_name + '=' + model.UrlEncode(_s(href_label)) + '#sm-filtered-list'
        grid += '<a class="stat-card link-card" href="' + href + '">'
        grid += '<div class="stat-label">' + _html(display) + '</div>'
        grid += '<div class="stat-value">' + str(_i(n)) + '</div></a>'
    grid += '</div>'
    if not title:
        return grid
    cls = 'demo-row'
    if gray:
        cls += ' home-band home-band-b'
    html = '<div class="' + cls + '"'
    if anchor:
        html += ' id="' + _html(anchor) + '"'
    html += '>'
    html += '<button type="button" class="demo-row-caret" aria-expanded="true">'
    html += '<span class="demo-row-title">' + _html(title) + '</span>'
    html += '<i class="fa fa-caret-up" aria-hidden="true"></i></button>'
    html += '<div class="demo-row-body">' + grid + '</div></div>'
    return html


def _grade_nth(n):
    return str(_i(n)) + 'th'


def _grade_tile_items(counts, nums):
    """Fixed-order grade tiles. Display 6th…12th; href uses the live grade label."""
    by_n = {}
    for label, c in (counts or {}).items():
        k = _grade_key(label)
        if k not in nums:
            continue
        if k not in by_n:
            by_n[k] = [_s(label), 0]
        by_n[k][1] += _i(c)
    out = []
    for n in nums:
        disp = _grade_nth(n)
        if n in by_n:
            out.append((by_n[n][0], disp, by_n[n][1]))
        else:
            out.append((disp, disp, 0))
    return out


def _grade_section(counts):
    ordered = []
    for _key, _cfg_key, _prior_key, label, _n in GRADE_SPECS:
        ordered.append((label, label, counts.get(label, 0)))
    html = '<div id="sm-demo-grade">'
    html += _breakdown_cards(
        counts, 'demographics', 'grade', 'Classes', '', ordered, True)
    html += '</div>'
    return html


def _pie_point(cx, cy, r, deg):
    rad = (deg * math.pi) / 180.0
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def _pie_slice_path(cx, cy, r, start_deg, end_deg):
    sweep = end_deg - start_deg
    if sweep <= 0.05:
        return ''
    if sweep >= 359.95:
        return (
            'M ' + ('%.2f' % cx) + ' ' + ('%.2f' % (cy - r))
            + ' a ' + ('%.2f' % r) + ' ' + ('%.2f' % r) + ' 0 1 1 0 ' + ('%.2f' % (2 * r))
            + ' a ' + ('%.2f' % r) + ' ' + ('%.2f' % r) + ' 0 1 1 0 -' + ('%.2f' % (2 * r))
        )
    x0, y0 = _pie_point(cx, cy, r, start_deg)
    x1, y1 = _pie_point(cx, cy, r, end_deg)
    large = 1 if sweep > 180 else 0
    return (
        'M ' + ('%.2f' % cx) + ' ' + ('%.2f' % cy)
        + ' L ' + ('%.2f' % x0) + ' ' + ('%.2f' % y0)
        + ' A ' + ('%.2f' % r) + ' ' + ('%.2f' % r) + ' 0 ' + str(large) + ' 1 '
        + ('%.2f' % x1) + ' ' + ('%.2f' % y1) + ' Z'
    )


def _school_pie(counts):
    """SVG pie for School District. Slices use Navy / Artisan family colors."""
    items = list((counts or {}).items())
    try:
        items.sort(key=lambda x: (-_i(x[1]), _s(x[0]).lower()))
    except:
        pass
    total = 0
    for _label, n in items:
        total += _i(n)
    colors = [
        BRAND['navy'], BRAND['artisan'], '#3D5A73', '#C46B68',
        '#6B8499', '#E89A97', '#1C3348', '#A34441', '#8FA3B5', '#F0B3B1',
    ]
    html = '<div class="demo-pie-wrap">'
    if total <= 0:
        html += '<div class="empty-state">No school district data</div></div>'
        return html
    cx, cy, r = 100.0, 100.0, 88.0
    html += '<svg class="demo-pie" viewBox="0 0 200 200" role="img" aria-label="School District">'
    angle = -90.0
    i = 0
    legend = '<ul class="demo-pie-legend">'
    for label, n in items:
        n = _i(n)
        if n <= 0:
            continue
        sweep = 360.0 * float(n) / float(total)
        color = colors[i % len(colors)]
        d = _pie_slice_path(cx, cy, r, angle, angle + sweep)
        href = _script_path() + '?view=demographics&school=' + model.UrlEncode(_s(label)) + '#sm-filtered-list'
        pct = int(round(100.0 * float(n) / float(total)))
        tip = _html(label) + ' · ' + str(n) + ' (' + str(pct) + '%)'
        if d:
            html += '<a href="' + href + '"><path d="' + d + '" fill="' + color + '">'
            html += '<title>' + tip + '</title></path></a>'
        legend += '<li><a href="' + href + '"><span class="demo-swatch" style="background:' + color + '"></span>'
        legend += '<span class="demo-pie-name">' + _html(label) + '</span>'
        legend += '<span class="demo-pie-n">' + str(n) + ' · ' + str(pct) + '%</span></a></li>'
        angle += sweep
        i += 1
    html += '</svg>'
    legend += '</ul>'
    html += legend + '</div>'
    return html


def _school_district_block(counts):
    tiles = _breakdown_cards(counts, 'demographics', 'school', '')
    html = '<div class="demo-row home-band home-band-b" id="sm-demo-schools">'
    html += '<button type="button" class="demo-row-caret" aria-expanded="true">'
    html += '<span class="demo-row-title">School District</span>'
    html += '<i class="fa fa-caret-up" aria-hidden="true"></i></button>'
    html += '<div class="demo-row-body">' + tiles + _school_pie(counts) + '</div></div>'
    return html


def _demo_subnav(items=None, aria='Demographics sections'):
    if not items:
        items = [
            ('sm-demo-grade', 'Grade'),
            ('sm-demo-schools', 'School Districts'),
            ('sm-demo-birthdays', 'Birthdays'),
            ('sm-filtered-list', 'Master Roster'),
        ]
    html = '<nav class="subtabs demo-subnav" aria-label="' + _html(aria) + '">'
    for aid, label in items:
        html += '<a class="dash-tab demo-jump" href="#' + aid + '">' + _html(label) + '</a>'
    html += '</nav>'
    return html


def _header_hero_html(cfg):
    """Optional logo on the Downriver header."""
    url = _s((cfg or {}).get('header_logo_url')) or HEADER_LOGO_URL
    if not url:
        return ''
    html = '<div class="sm-header-hero">'
    html += '<img src="' + _html(url) + '" alt="' + _html(APP_TITLE) + '" />'
    html += '</div>'
    return html


def _nav_tabs_html(view, tabs, is_admin):
    html = ''
    for key, label in tabs:
        if key == 'config' and not is_admin:
            continue
        cls = 'dash-tab' + (' active' if key == view else '')
        html += '<a class="' + cls + '" href="' + _script_path() + '?view=' + key + '">' + _html(label) + '</a>'
    return html


def _nav(view, is_admin):
    html = '<nav class="dash-nav" id="sm-dash-nav" aria-label="' + _html(APP_TITLE) + '">'
    html += '<button type="button" class="dash-nav-caret" id="sm-nav-caret" aria-expanded="true" title="Collapse menu">'
    html += '<i class="fa fa-caret-up" aria-hidden="true"></i></button>'
    html += '<div class="dash-nav-body">'
    html += '<div class="dash-nav-segment"><div class="dash-tabs">'
    html += _nav_tabs_html(view, NAV_TABS_TOP, is_admin)
    html += '</div></div>'
    if NAV_TABS_MAIN:
        html += '<div class="dash-nav-segment"><div class="dash-tabs">'
        html += _nav_tabs_html(view, NAV_TABS_MAIN, is_admin)
        html += '</div></div>'
    html += '</div></nav>'
    return html


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

def _home_three_metrics(stats, drill_prefix, month_name, last_month_name, grade=False, slim=False):
    """This week, this month, and last month for one schedule."""
    if grade:
        grid = 'home-row-level-months'
    elif slim:
        grid = 'home-row-sched home-row-sched-slim'
    else:
        grid = 'home-row-sched'
    if grade:
        uniq_key = 'unique'
        last_key = 'last_unique'
    else:
        uniq_key = 'month_unique'
        last_key = 'last_month_unique'
    html = '<div class="stats-grid ' + grid + '">'
    html += '<div class="home-month-col">'
    if not slim:
        html += _month_col_head('Present Week')
    if grade:
        html += _week_present_card(
            stats.get('this_week'), stats.get('week_unique'), stats.get('wow'),
            _att_drill_href(drill_prefix + '_week'), 'This week present',
            stats.get('yoy_week'), stats.get('yoy2_week'))
    else:
        html += '<a class="stat-card" href="' + _att_drill_href(drill_prefix + '_week') + '">'
        html += '<div class="stat-value">' + str(_i(stats.get('this_week'))) + '</div>'
        html += '<div class="stat-label">This week present</div>'
        html += '<div class="stat-sub cmp-delta">WoW ' + _delta_html(stats.get('wow'))
        html += ' · vs LY ' + _delta_or_dash(stats.get('yoy_week'))
        html += ' · vs 2yr ' + _delta_or_dash(stats.get('yoy2_week')) + '</div></a>'
    html += '</div>'
    html += '<div class="home-month-col">'
    if not slim:
        html += _month_col_head(month_name, 'This Month')
    html += _month_avg_card(
        stats.get('month_avg'), stats.get('month_weeks'),
        'Month avg attendance', stats.get(uniq_key),
        stats.get('month_delta'), _att_drill_href(drill_prefix + '_month'),
        stats.get('month_yoy'), stats.get('month_yoy2'))
    html += '</div>'
    html += '<div class="home-month-col">'
    if not slim:
        html += _month_col_head(last_month_name, 'Last Month')
    html += _month_avg_card(
        stats.get('last_month_avg'), stats.get('last_month_weeks'),
        'Last month avg attendance', stats.get(last_key),
        stats.get('last_month_delta'), _att_drill_href(drill_prefix + '_last'),
        stats.get('last_month_yoy'), stats.get('last_month_yoy2'))
    html += '</div></div>'
    return html


def _home_fq_cards(sched, slim=False):
    sid = _s(sched.get('id'))
    grid = 'stats-grid home-row-fq'
    if slim:
        grid += ' home-row-fq-slim'
    html = '<div class="' + grid + '">'
    for fq in (sched.get('fq') or []):
        n = _i(fq.get('weeks'))
        avg = fq.get('avg')
        if avg is None or n <= 0:
            val = '—'
        else:
            val = _avg_label(avg, n)
        fid = _s(fq.get('id') or fq.get('key')).lower()
        html += '<a class="stat-card" href="' + _att_drill_href(sid + '_' + fid) + '">'
        html += '<div class="stat-label">' + _html(fq.get('key')) + '</div>'
        html += '<div class="stat-value">' + val + '</div>'
        html += '<div class="stat-sub">Academic year · ' + _html(fq.get('sub')) + '</div>'
        html += '<div class="stat-sub cmp-delta">QoQ ' + _delta_or_dash(fq.get('qoq'), 'float')
        html += ' · vs LY ' + _delta_or_dash(fq.get('yoy'), 'float')
        html += ' · vs 2yr ' + _delta_or_dash(fq.get('yoy2'), 'float') + '</div>'
        if fid == 'fq1':
            html += '<div class="stat-sub stat-sub-note cmp-delta">vs FQ4 Apr - May LY</div>'
        html += '</a>'
    html += '</div>'
    return html


def _fq_block(pool):
    """Both-services fiscal quarters for one attendance group."""
    combined = (pool or {}).get('combined') or {}
    html = '<h4 class="home-sched-title">Both services</h4>'
    html += _home_fq_cards(combined, False)
    return html


def _fq_sql_rows(cfg):
    """Quarter averages for both services. SQL returns a few rows, not every meeting.

    Hour is applied after the date seek. DATEPART in the WHERE makes SQL Server
    read Meetings for the whole date range before it can keep 9:00 and 11:00.
    """
    today = _today()
    this_end = _add_days(today, 1)
    specs = _academic_fq_specs(today)
    windows = []
    i = 0
    while i < len(specs):
        _fid, _key, _sub, start, end = specs[i]
        if start is not None and end is not None and start < this_end:
            use_end = end
            if use_end > this_end:
                use_end = this_end
            if start < use_end:
                windows.append((i, 'c', start, use_end))
        for span, years in (('ly', -1), ('l2', -2)):
            s2 = _add_years(start, years)
            e2 = _add_years(end, years)
            if s2 is not None and e2 is not None and s2 < e2:
                windows.append((i, span, s2, e2))
        i += 1
    if not windows:
        return {}
    fetch_start = windows[0][2]
    for _qi, _sp, st, _en in windows:
        if st < fetch_start:
            fetch_start = st
    orgs = _all_class_orgs(cfg)
    if not orgs:
        return {}
    frag, names = _sql_in_int(orgs, 'oid')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(fetch_start))
    p.AddValue('d2', _ymd(this_end))
    grade_parts = []
    gi = 0
    for row in _grade_rows(cfg):
        new_id = _i(row.get('org_id'))
        prior_id = _i(row.get('prior_org_id'))
        primary = new_id if new_id > 0 else prior_id
        fallback = 0
        if new_id > 0 and prior_id > 0 and prior_id != new_id:
            fallback = prior_id
        token = _sql_token(row.get('key'))
        if primary <= 0 or not token:
            continue
        grade_parts.append(
            'SELECT @gp' + str(gi) + ' AS PrimaryId, @gf' + str(gi)
            + " AS FallbackId, '" + token + "' AS GradeKey"
        )
        p.AddValue('gp' + str(gi), primary)
        p.AddValue('gf' + str(gi), fallback)
        gi += 1
    if not grade_parts:
        return {}
    win_parts = []
    wi = 0
    for qidx, span, start, end in windows:
        win_parts.append(
            'SELECT ' + str(int(qidx)) + " AS QIdx, '" + span
            + "' AS Span, @ws" + str(wi) + ' AS StartDt, @we' + str(wi) + ' AS EndDt'
        )
        p.AddValue('ws' + str(wi), _ymd(start))
        p.AddValue('we' + str(wi), _ymd(end))
        wi += 1
    sun = 'DATEADD(day, -((DATEDIFF(day, 0, MeetDay) + 1) % 7), MeetDay)'
    present = (
        'CASE WHEN ISNULL(m.HeadCount, 0) > 0 THEN m.HeadCount '
        'WHEN ISNULL(m.NumPresent, 0) > 0 THEN m.NumPresent '
        'ELSE ISNULL(m.MaxCount, 0) END'
    )
    sql = (
        'SET NOCOUNT ON; '
        'DECLARE @meet TABLE (OrganizationId int NOT NULL, MeetDay date NOT NULL, Hr int NOT NULL, Cnt int NOT NULL); '
        'INSERT INTO @meet (OrganizationId, MeetDay, Hr, Cnt) '
        'SELECT m.OrganizationId, CAST(m.MeetingDate AS date), DATEPART(hour, m.MeetingDate), '
        'SUM(' + present + ') '
        'FROM dbo.Meetings m '
        'WHERE m.OrganizationId IN (' + frag + ') '
        'AND ISNULL(m.DidNotMeet, 0) = 0 '
        'AND m.MeetingDate >= @d1 AND m.MeetingDate < @d2 '
        'GROUP BY m.OrganizationId, CAST(m.MeetingDate AS date), DATEPART(hour, m.MeetingDate); '
        'WITH daily AS ('
        'SELECT OrganizationId, MeetDay, Hr, Cnt FROM @meet WHERE Hr IN (9, 11)'
        '), grades AS (' + ' UNION ALL '.join(grade_parts) + '), pref AS ('
        'SELECT g.GradeKey, d.MeetDay, d.Hr, '
        'CASE WHEN SUM(CASE WHEN d.OrganizationId = g.PrimaryId AND g.PrimaryId > 0 THEN d.Cnt ELSE 0 END) > 0 '
        'THEN SUM(CASE WHEN d.OrganizationId = g.PrimaryId AND g.PrimaryId > 0 THEN d.Cnt ELSE 0 END) '
        'ELSE SUM(CASE WHEN d.OrganizationId = g.FallbackId AND g.FallbackId > 0 THEN d.Cnt ELSE 0 END) '
        'END AS Cnt '
        'FROM grades g '
        'INNER JOIN daily d ON ((g.PrimaryId > 0 AND d.OrganizationId = g.PrimaryId) '
        'OR (g.FallbackId > 0 AND d.OrganizationId = g.FallbackId)) '
        'GROUP BY g.GradeKey, d.MeetDay, d.Hr'
        '), gday AS ('
        'SELECT GradeKey, MeetDay, SUM(Cnt) AS DayCnt FROM pref WHERE Cnt > 0 '
        'GROUP BY GradeKey, MeetDay'
        '), pday AS ('
        "SELECT 'littles' AS Pool, MeetDay, " + sun + " AS Sun, DayCnt "
        "FROM gday WHERE GradeKey = 'fl' "
        'UNION ALL '
        "SELECT 'kids', MeetDay, " + sun + ', SUM(DayCnt) '
        "FROM gday WHERE GradeKey <> 'fl' GROUP BY MeetDay"
        '), bounds AS (' + ' UNION ALL '.join(win_parts) + '), hit AS ('
        'SELECT p.Pool, w.QIdx, w.Span, p.Sun, SUM(p.DayCnt) AS WeekCnt '
        'FROM pday p '
        'INNER JOIN bounds w ON p.Sun >= w.StartDt AND p.Sun < w.EndDt AND p.MeetDay < w.EndDt '
        'GROUP BY p.Pool, w.QIdx, w.Span, p.Sun '
        'HAVING SUM(p.DayCnt) > 0'
        ') '
        'SELECT Pool, QIdx, Span, AVG(CAST(WeekCnt AS float)) AS AvgCnt, COUNT(*) AS Weeks '
        'FROM hit GROUP BY Pool, QIdx, Span'
    )
    rows = list(q.QuerySql(sql, p))
    out = {}
    for r in rows:
        pool = _s(r.Pool)
        avg = r.AvgCnt
        if _is_null(avg):
            avg_f = None
        else:
            try:
                avg_f = float(avg)
            except:
                avg_f = None
        weeks = _i(r.Weeks)
        if weeks <= 0:
            avg_f = None
        bucket = out.get(pool)
        if bucket is None:
            bucket = {}
            out[pool] = bucket
        bucket[(_i(r.QIdx), _s(r.Span))] = (avg_f, weeks)
    return out


def _fq_row_list(specs, measures, this_end):
    """Same quarter, year-over-year, and FQ1-vs-FQ4 comparison as the attendance tiles."""
    fq_rows = []
    fq_ly = []
    fq_ly2 = []
    i = 0
    while i < len(specs or []):
        fid, key, sub, start, end = specs[i]
        cur = (measures or {}).get((i, 'c')) or (None, 0)
        ly = (measures or {}).get((i, 'ly')) or (None, 0)
        ly2 = (measures or {}).get((i, 'l2')) or (None, 0)
        if start is None or start >= this_end:
            avg, weeks = None, 0
        else:
            avg, weeks = cur
        fq_rows.append({
            'id': fid, 'key': key, 'sub': sub,
            'avg': avg, 'weeks': weeks, 'qoq': None, 'yoy': None, 'yoy2': None,
        })
        fq_ly.append({'avg': ly[0], 'weeks': ly[1]})
        fq_ly2.append({'avg': ly2[0], 'weeks': ly2[1]})
        i += 1
    fi = 0
    while fi < len(fq_rows):
        cur = fq_rows[fi]
        cur_n = _i(cur.get('weeks'))
        cur_avg = cur.get('avg')
        yoy = None
        yoy2 = None
        if cur_avg is not None and cur_n > 0 and fi < len(fq_ly):
            yoy = _avg_yoy(cur_avg, cur_n, fq_ly[fi].get('avg'), fq_ly[fi].get('weeks'))
        if cur_avg is not None and cur_n > 0 and fi < len(fq_ly2):
            yoy2 = _avg_yoy(cur_avg, cur_n, fq_ly2[fi].get('avg'), fq_ly2[fi].get('weeks'))
        qoq = None
        if cur_avg is not None and cur_n > 0:
            if fi > 0:
                prev = fq_rows[fi - 1]
                if prev.get('avg') is not None and _i(prev.get('weeks')) > 0:
                    qoq = float(cur_avg) - float(prev.get('avg'))
            elif len(fq_ly) > 3 and _i(fq_ly[3].get('weeks')) > 0 and fq_ly[3].get('avg') is not None:
                qoq = float(cur_avg) - float(fq_ly[3].get('avg'))
        cur['qoq'] = qoq
        cur['yoy'] = yoy
        cur['yoy2'] = yoy2
        fi += 1
    return fq_rows


def _fq_html_for(pool_key, fq_rows):
    html = '<h4 class="home-sched-title">Both services</h4>'
    html += _home_fq_cards({'id': pool_key + '_both', 'fq': fq_rows}, False)
    return html


def _fq_averages_payload(cfg):
    """Quarter tiles only. The open page does not run this."""
    today = _today()
    this_end = _add_days(today, 1)
    specs = _academic_fq_specs(today)
    found = _fq_sql_rows(cfg)
    return {
        'ok': True,
        'littles': _fq_html_for('littles', _fq_row_list(specs, found.get('littles') or {}, this_end)),
        'kids': _fq_html_for('kids', _fq_row_list(specs, found.get('kids') or {}, this_end)),
    }


def _pool_sched(pool, suffix):
    """combined ('both') or one service ('am9', 'am11') inside a pool."""
    if not pool:
        return {}
    if suffix == 'both':
        return pool.get('combined') or {}
    for sched in pool.get('schedules') or []:
        sid = _s(sched.get('id'))
        if sid == suffix or sid.endswith('_' + suffix):
            return sched
    return {}


def _home_count_card(count, label, unique, href, wow, yoy, yoy2):
    html = '<a class="stat-card" href="' + href + '">'
    html += '<div class="stat-value">' + str(_i(count)) + '</div>'
    html += '<div class="stat-label">' + _html(label) + '</div>'
    html += '<div class="stat-sub"><span class="unique-count">' + str(_i(unique)) + '</span> unique'
    html += '<span class="cmp-delta"> · WoW ' + _delta_html(wow)
    html += ' · vs LY ' + _delta_or_dash(yoy)
    html += ' · vs 2yr ' + _delta_or_dash(yoy2) + '</span></div></a>'
    return html


def _home_att_cell(stats, kind, label):
    """One equal-height tile. kind is week, month, or last."""
    sid = _s(stats.get('id'))
    if kind == 'week':
        inner = _home_count_card(
            stats.get('this_week'), label, stats.get('week_unique'),
            _att_drill_href(sid + '_week'), stats.get('wow'),
            stats.get('yoy_week'), stats.get('yoy2_week'))
    elif kind == 'month':
        inner = _month_avg_card(
            stats.get('month_avg'), stats.get('month_weeks'), label,
            stats.get('month_unique'), stats.get('month_delta'),
            _att_drill_href(sid + '_month'), stats.get('month_yoy'), stats.get('month_yoy2'))
    else:
        inner = _month_avg_card(
            stats.get('last_month_avg'), stats.get('last_month_weeks'), label,
            stats.get('last_month_unique'), stats.get('last_month_delta'),
            _att_drill_href(sid + '_last'), stats.get('last_month_yoy'), stats.get('last_month_yoy2'))
    return '<div class="home-att-cell">' + inner + '</div>'


def _home_sunday_card(unique_n, sun_avg, sun_n):
    if _i(sun_avg) > 0:
        pct = str(int(round(100.0 * float(unique_n) / float(sun_avg)))) + '%'
    else:
        pct = '—'
    html = '<a class="stat-card" href="' + _script_path() + '?view=home&drill=fy_unique#sm-drill-list">'
    html += '<div class="stat-value">' + pct + '</div>'
    html += '<div class="stat-label">FY unique vs Sunday avg</div>'
    html += '<div class="stat-sub"><span class="unique-count">' + str(_i(unique_n)) + '</span> unique / '
    html += ('%.0f' % float(sun_avg)) + ' avg · ' + str(_i(sun_n)) + ' Sundays</div></a>'
    return html


def _home_att_split_row(stats, label, month_name, last_month_name):
    """Skinny service row: the name sits on the left, three equal tiles fill the row."""
    html = '<div class="home-att-split-row">'
    html += '<div class="home-att-split-label">' + _html(label) + '</div>'
    html += '<div class="home-att-split-tiles">'
    html += _home_att_cell(stats, 'week', 'This week')
    html += _home_att_cell(stats, 'month', month_name)
    html += _home_att_cell(stats, 'last', last_month_name)
    html += '</div></div>'
    return html


def _home_att_grid(pool, month_name, last_month_name, sunday_html):
    """Both-services row is four equal tiles. 9:00 and 11:00 are short rows under it."""
    both = _pool_sched(pool, 'both')
    am9 = _pool_sched(pool, 'am9')
    am11 = _pool_sched(pool, 'am11')
    html = '<div class="home-att-grid">'
    html += '<div class="home-att-colhead">' + _month_col_head('Present Week') + '</div>'
    html += '<div class="home-att-colhead">' + _month_col_head(month_name, 'This Month') + '</div>'
    html += '<div class="home-att-colhead">' + _month_col_head(last_month_name, 'Last Month') + '</div>'
    html += '<div class="home-att-colhead home-att-colhead-empty"></div>'
    html += _home_att_cell(both, 'week', 'Both services')
    html += _home_att_cell(both, 'month', 'Both services')
    html += _home_att_cell(both, 'last', 'Both services')
    html += '<div class="home-att-cell">' + sunday_html + '</div>'
    html += '</div>'
    html += '<div class="home-att-split">'
    html += _home_att_split_row(am9, '9:00 AM', month_name, last_month_name)
    html += _home_att_split_row(am11, '11:00 AM', month_name, last_month_name)
    html += '</div>'
    return html


def _home_secondary_toggles():
    html = '<div class="home-att-toggles">'
    html += '<button type="button" class="btn-col-toggle js-att-toggle" data-att="cmp" aria-pressed="false">Comparisons</button>'
    html += '<button type="button" class="btn-col-toggle js-att-toggle" data-att="level" aria-pressed="false">Grades</button>'
    html += '<button type="button" class="btn-col-toggle js-att-toggle" data-att="fq" aria-pressed="false">FQ averages</button>'
    html += '</div>'
    return html


def _home_grade_block(grades, month_name, last_month_name, pool_key):
    html = '<div class="home-pool-grades">'
    if pool_key == 'littles':
        html += '<p class="meta-line">Faith Littles, split into 9:00 AM and 11:00 AM.</p>'
    else:
        html += '<p class="meta-line">Kindergarten through Refuge 6. Each class is split into 9:00 AM and 11:00 AM.</p>'
    html += '<div class="stats-grid home-row-grades">'
    shown = 0
    for g in grades or []:
        key = g.get('key')
        if pool_key == 'littles' and key != 'fl':
            continue
        if pool_key == 'kids' and key == 'fl':
            continue
        if _i(g.get('org_id')) <= 0:
            continue
        shown += 1
        gk = 'g' + _s(key)
        html += '<div class="home-level-col">'
        html += '<h4 class="home-level-title">' + _html(g.get('label')) + '</h4>'
        for sched in (g.get('schedules') or []):
            html += '<h5 class="home-sched-title">' + _html(sched.get('label')) + '</h5>'
            html += _home_three_metrics(
                sched, gk + '_' + _s(sched.get('id')), month_name, last_month_name, True)
        html += '</div>'
    if shown <= 0:
        html += '<div class="empty-state">Set the Org# for this group on the Config tab.</div>'
    html += '</div></div>'
    return html


def _home_pool_panel(pool_key, pool, grades, month_name, last_month_name, sunday_html, fq_html=''):
    title = 'Faith Littles' if pool_key == 'littles' else 'Faith Kids'
    panel_cls = 'home-pool-panel'
    if pool_key == 'kids':
        panel_cls += ' is-on'
    html = '<div class="' + panel_cls + '" data-pool="' + pool_key + '">'
    html += '<div class="home-att-head">'
    html += '<h3 class="home-row-title home-row-title-artisan">Total ' + title + ' Attendance</h3>'
    html += _home_secondary_toggles()
    html += '</div>'
    html += _home_att_grid(pool, month_name, last_month_name, sunday_html)
    html += '<div class="home-pool-fq"'
    if fq_html:
        html += ' data-loaded="1">' + fq_html
    else:
        html += ' data-loaded="0">'
    html += '</div>'
    html += _home_grade_block(grades, month_name, last_month_name, pool_key)
    html += '</div>'
    return html


def _home_back_link():
    href = _script_path() + '?view=home'
    if _s(_form_val('full')).lower() in ('1', 'true', 'yes'):
        href += '&full=1'
    return '<p class="meta-line"><a href="' + href + '">Back to Home</a></p>'


def _home_drill(cfg, can_write, drill):
    """One list. Does not build the Home tiles."""
    html = _home_back_link()
    html += '<div class="vbs-card" id="sm-drill-list">'
    if drill == 'decisions':
        people = _people_with_keywords(_decision_kw_names(cfg), True, cfg)
        html += _win_section_head('Decisions', 'decision', can_write)
        html += _roster_table(people, 'Note date', can_write, 'SM Decisions', False, True)
    elif drill == 'baptisms':
        people = _baptism_people(cfg)
        html += '<h3>Baptisms</h3>'
        html += _roster_table(people, 'Baptism date', can_write, 'SM Baptisms', False, True)
    elif drill == 'stories':
        people = _people_with_keywords(_stories_kw_names(cfg), True, cfg)
        html += _win_section_head('Stories of Transformation', 'story', can_write)
        html += _roster_table(people, 'Note date', can_write, 'SM Stories', False, True)
    elif drill == 'wins':
        wins = _org_notes_with_keywords(
            _wins_kw_names(cfg), True, _wins_orgs(cfg))
        html += _win_section_head('Ministry Win', 'win', can_write)
        html += '<p class="meta-line">All Ministry Win notes on ' + _html(_wins_org_label(cfg))
        html += ' that have both ' + _html(_s(cfg.get('kw_wins'))) + ' and ' + _html(_refuge_kw_name(cfg))
        html += '. One involvement for the whole ministry. The note must have both keywords.</p>'
        html += _win_notes_table(wins)
    elif drill == 'attendance' or drill == 'meetings':
        att_key = _s(_form_val('att')) or 'week'
        spec = _att_drill_spec(cfg, att_key)
        title = spec[0] if spec else 'Attendance meetings'
        html += '<h3>' + _html(title) + '</h3>'
        html += _meetings_drill_html(cfg, att_key)
    elif drill == 'registrations':
        att_key = _s(_form_val('att')).lower()
        picked = None
        for reg in (_registration_quarters(cfg) or []):
            if _s(reg.get('id')).lower() == att_key:
                picked = reg
                break
        title = 'New unique registrations'
        people = []
        if picked:
            title = _s(picked.get('key')) + ' · ' + _s(picked.get('sub')) + ' new registrations'
            people = picked.get('people') or []
        html += '<h3>' + _html(title) + '</h3>'
        html += '<p class="meta-line">First join onto Faith Littles, or the first time a child joins any grade from Kindergarten through Refuge 6. A later grade promotion is not included. Leaders are excluded. One row per person.</p>'
        html += _roster_table(people, 'Registered', can_write, 'Kids Registrations', False, True)
    elif drill == 'fy_unique':
        fy_s, fy_e = _fy_bounds()
        html += '<h3>Unique attends (ministry year)</h3>'
        html += _roster_table(
            _attend_people(_all_class_orgs(cfg), fy_s, fy_e), '', can_write, 'SM FY Unique', False, False)
    elif drill in ('enroll_unique', 'enroll_raw', 'enroll_engaged'):
        events = _fy_events(cfg)
        _uniq, _raw, enroll_people = _event_enrollments(cfg, events)
        if drill == 'enroll_engaged':
            _engaged_n, _engaged_raw, enroll_people = _enrollments_under_age(enroll_people, 13)
            title = 'Percent Engaged · unique enrollments under 13'
            tag = 'SM Engaged Under 19'
        elif drill == 'enroll_raw':
            title = 'Raw event enrollments'
            tag = 'SM Event Raw'
        else:
            title = 'Unique event enrollments'
            tag = 'SM Event Unique'
            seen = {}
            uniq_people = []
            for p in enroll_people:
                pid = _i(p.get('people_id'))
                if pid not in seen:
                    seen[pid] = True
                    uniq_people.append(p)
            enroll_people = uniq_people
        html += '<h3>' + title + '</h3>'
        html += _roster_table(enroll_people, 'Event', can_write, tag, False, True)
    else:
        html += '<h3>Unknown list</h3>'
        html += '<div class="empty-state">That list is not on this dashboard.</div>'
    html += '</div>'
    return html


def _home_section_nav(part):
    """Milestones, Leadership, and Events stay off until Home is stable."""
    return ''


def _view_home(cfg, can_write):
    drill = _s(_form_val('drill'))
    if drill in ('attendance', 'meetings', 'fy_unique'):
        return _home_drill(cfg, can_write, drill)
    part = 'attendance'
    fy_s, fy_e = _fy_bounds()
    detail = False
    att = None
    regs = []
    fy_unique_attends = 0
    sun_avg, sun_n = 0.0, 0
    decisions = []
    baptisms = []
    stories = []
    wins = []
    events = []
    uniq, raw, engaged_uniq = 0, 0, 0
    engaged_attends = 0
    engaged_label = '—'
    roster_counts = {}
    serving_n = 0
    leaders = {}
    body_n = 0
    if part == 'attendance':
        att = _attendance_bundle(cfg, detail)
        if detail:
            regs = _registration_quarters(cfg)
        fy_unique_attends, _young = _attend_unique_split(
            _all_class_orgs(cfg), fy_s, fy_e, 13)
        sun_oid = _cfg_i(cfg, 'sunday_attendance_orgid') or SUNDAY_ATTEND_ORGID
        sun_avg, sun_n = _sunday_headcount_average(sun_oid, fy_s, fy_e)
    elif part == 'milestones':
        decisions = _people_with_keywords(_decision_kw_names(cfg), True, cfg)
        baptisms = _baptism_people(cfg)
        stories = _people_with_keywords(_stories_kw_names(cfg), True, cfg)
        wins = _org_notes_with_keywords(
            _wins_kw_names(cfg), True, _wins_orgs(cfg))
    elif part == 'leaders':
        serving_n = _serving_outside_count(cfg)
        leaders = _leaders_bundle(cfg, False)
        body_n = _home_kid_counts(cfg)
    else:
        events = _fy_events(cfg)
        uniq, raw, engaged_uniq = _event_enrollment_counts(events)
        _all_n, engaged_attends = _attend_unique_split(
            _all_class_orgs(cfg), fy_s, fy_e, 13)
        if engaged_attends > 0:
            engaged_pct = int(round(100.0 * float(engaged_uniq) / float(engaged_attends)))
            engaged_label = str(engaged_pct) + '%'
        roster_counts = _event_roster_counts([ev['id'] for ev in events])
    today = _today()
    month_name = today.strftime('%B')
    prev_m = today.month - 1
    prev_y = today.year
    if prev_m < 1:
        prev_m = 12
        prev_y -= 1
    last_month_name = datetime.date(prev_y, prev_m, 1).strftime('%B')
    html = '<div class="cover-head cover-head-center"><h2>Metrics &amp; Performance</h2>'
    html += '<p class="meta-line">Ministry year ' + _html(_date_display(fy_s)) + ' – ' + _html(_date_display(_add_days(fy_e, -1))) + '</p></div>'
    html += _home_section_nav(part)
    if part == 'attendance':
        html += '<div class="home-band home-band-b" id="sm-home-attendance">'
        html += '<div class="home-row">'
        html += '<div class="home-pool-tabs" role="tablist" aria-label="Attendance group">'
        html += '<button type="button" class="home-pool-tab" role="tab" data-pool="littles" aria-selected="false">Faith Littles</button>'
        html += '<button type="button" class="home-pool-tab is-on" role="tab" data-pool="kids" aria-selected="true">Faith Kids</button>'
        html += '</div>'
        pools = att.get('pools') or {}
        grades = att.get('grades') or []
        sunday_html = _home_sunday_card(fy_unique_attends, sun_avg, sun_n)
        fq_littles = _fq_block(pools.get('littles')) if detail else ''
        fq_kids = _fq_block(pools.get('kids')) if detail else ''
        html += _home_pool_panel('littles', pools.get('littles'), grades, month_name, last_month_name, sunday_html, fq_littles)
        html += _home_pool_panel('kids', pools.get('kids'), grades, month_name, last_month_name, sunday_html, fq_kids)
        if _i(att.get('other_meetings')) > 0:
            html += '<p class="meta-line">Meetings that are not at 9:00 AM or 11:00 AM are left out of these averages.</p>'
        if detail:
            html += '<div id="sm-home-fq">'
            html += '<h4 class="home-reg-title">New unique registrations</h4>'
            html += '<p class="meta-line">Faith Littles counts the first time a child joins Faith Littles. Kindergarten through Refuge 6 share one history: a later grade is not a new registration if that child was ever enrolled in any of those grades. Moving from the previous Org# to the roster Org# does not count. One person counts once per quarter. A quarter that has not started shows —.</p>'
            html += '<div class="stats-grid home-row-fq">'
            for reg in (regs or []):
                nreg = reg.get('count')
                if nreg is None:
                    html += '<div class="stat-card">'
                    html += '<div class="stat-label">' + _html(reg.get('key')) + '</div>'
                    html += '<div class="stat-value">—</div>'
                    html += '<div class="stat-sub">' + _html(reg.get('sub')) + ' · not started</div>'
                    html += '</div>'
                else:
                    href = _script_path() + '?view=home&full=1&drill=registrations&att=' + _url_enc(_s(reg.get('id'))) + '#sm-drill-list'
                    html += '<a class="stat-card" href="' + href + '">'
                    html += '<div class="stat-label">' + _html(reg.get('key')) + '</div>'
                    html += '<div class="stat-value">' + str(_i(nreg)) + '</div>'
                    html += '<div class="stat-sub">' + _html(reg.get('sub')) + ' · unique people</div>'
                    html += '</a>'
            html += '</div></div>'
        html += '<div class="home-att-foot">'
        html += '<p class="meta-line">Week of ' + _html(_date_display(att['week_start'])) + ' – ' + _html(_date_display(att['week_end'])) + '</p>'
        html += '</div></div></div>'
    elif part == 'milestones':
        html += '<div class="home-band home-band-navy" id="sm-home-milestones">'
        html += '<div class="home-row">'
        html += '<div class="cover-head cover-head-center"><h2>Milestones</h2></div>'
        html += '<div class="stats-grid home-row-hero">'
        html += '<a class="stat-card stat-hero" href="' + _script_path() + '?view=home&part=milestones&drill=decisions#sm-drill-list">'
        html += '<div class="stat-value">' + str(len(decisions)) + '</div>'
        html += '<div class="stat-label">Decisions</div></a>'
        html += '<a class="stat-card stat-hero" href="' + _script_path() + '?view=home&part=milestones&drill=baptisms#sm-drill-list">'
        html += '<div class="stat-value">' + str(len(baptisms)) + '</div>'
        html += '<div class="stat-label">Baptisms</div></a>'
        html += '<a class="stat-card stat-hero" href="' + _script_path() + '?view=home&part=milestones&drill=stories#sm-drill-list">'
        html += '<div class="stat-value">' + str(len(stories)) + '</div>'
        html += '<div class="stat-label">Stories of Transformation</div></a>'
        html += '<a class="stat-card stat-hero" href="' + _script_path() + '?view=home&part=milestones&drill=wins#sm-drill-list">'
        html += '<div class="stat-value">' + str(len(wins)) + '</div>'
        html += '<div class="stat-label">Ministry Win</div></a>'
        html += '</div></div></div>'
    elif part == 'leaders':
        html += '<div class="home-band home-band-a" id="sm-home-leaders">'
        html += '<div class="home-row">'
        html += '<h3 class="home-row-title">Leaders</h3>'
        html += '<div class="stats-grid home-row-leaders">'
        for _key, _gname, label, anchor, people in (leaders.get('roles') or []):
            html += '<a class="stat-card" href="' + _script_path() + '?view=volunteers&panel=subgroups&list='
            html += _url_enc(_key) + '#' + anchor + '">'
            html += '<div class="stat-value">' + str(_people_n(people)) + '</div>'
            html += '<div class="stat-label">' + _html(label) + '</div></a>'
        html += '<a class="stat-card" href="' + _script_path() + '?view=volunteers&panel=subgroups&list=serving#sm-serving-beyond">'
        html += '<div class="stat-value">' + str(_i(serving_n)) + '</div>'
        html += '<div class="stat-label">Kids Serving Beyond Kids Ministry</div>'
        html += '<div class="stat-sub">' + _html(_body_pct_label(serving_n, body_n)) + '</div></a>'
        html += '</div></div></div>'
    elif part == 'events':
        html += '<div class="home-band home-band-b" id="sm-home-events">'
        html += '<div class="home-row">'
        html += '<h3 class="home-row-title">Events</h3>'
        html += '<div class="stats-grid home-row-events">'
        html += '<div class="stat-card"><div class="stat-label">Events since July 1</div>'
        html += '<div class="stat-value">' + str(len(events)) + '</div></div>'
        html += '<a class="stat-card" href="' + _script_path() + '?view=home&drill=enroll_unique#sm-drill-list">'
        html += '<div class="stat-label">Unique event enrollments</div>'
        html += '<div class="stat-value">' + str(uniq) + '</div></a>'
        html += '<a class="stat-card" href="' + _script_path() + '?view=home&drill=enroll_raw#sm-drill-list">'
        html += '<div class="stat-label">Raw event enrollments</div>'
        html += '<div class="stat-value">' + str(raw) + '</div></a>'
        html += '<a class="stat-card" href="' + _script_path() + '?view=home&drill=enroll_engaged#sm-drill-list">'
        html += '<div class="stat-label">Percent Engaged in Events</div>'
        html += '<div class="stat-value">' + engaged_label + '</div>'
        html += '<div class="stat-sub"><span class="unique-count">' + str(engaged_uniq) + '</span> unique enrollments / '
        html += '<span class="unique-count">' + str(engaged_attends) + '</span> unique attends (FY) · under 13</div></a>'
        html += '</div></div>'
        dash = _s(cfg.get('involvement_dash_url')) or '/PyScriptForm/InvolvementDashboard'
        html += '<div class="vbs-card"><h3>Ministry-year events</h3>'
        html += '<p class="meta-line">Past events are grey. Upcoming / in-progress are Navy. When is first–last meeting date. Name opens the involvement; icon opens Involvement Dashboard.</p>'
        html += '<div class="table-scroll"><table class="people-table sm-sortable"><thead><tr>'
        html += '<th class="sm-sort" data-sort="text">Event</th>'
        html += '<th class="sm-sort" data-sort="text">When</th>'
        html += '<th class="sm-sort" data-sort="num">Leaders</th>'
        html += '<th class="sm-sort" data-sort="num">Members</th>'
        html += '<th></th></tr></thead><tbody>'
        if not events:
            html += '<tr><td colspan="5"><div class="empty-state">No events in Program 1112 for the Kids event division this ministry year. Set the division Id on Config, then Refresh.</div></td></tr>'
        ordered = list(events or [])
        def _ev_when_key(ev):
            d = ev.get('start') or ev.get('last') or ev.get('created')
            if d:
                return d
            return datetime.date(1, 1, 1)
        try:
            ordered.sort(key=_ev_when_key, reverse=True)
        except:
            pass
        for ev in ordered:
            past_cls = ' event-past' if _event_is_past(ev) else ' event-upcoming'
            when = _when_display(ev)
            counts = roster_counts.get(ev['id']) or {}
            html += '<tr class="' + past_cls + '">'
            html += '<td><a href="/Org/' + str(ev['id']) + '" target="_blank" rel="noopener">' + _html(ev['name']) + '</a></td>'
            html += '<td>' + _html(when) + '</td>'
            html += '<td>' + str(_i(counts.get('leaders'))) + '</td>'
            html += '<td>' + str(_i(counts.get('members'))) + '</td>'
            html += '<td><a class="icon-btn" title="Involvement Dashboard" href="' + _html(dash) + '?org_id=' + str(ev['id'])
            html += '" target="_blank" rel="noopener"><i class="fa fa-bar-chart"></i></a></td></tr>'
        html += '</tbody></table></div></div></div>'
    return html


def _vol_list_hash(which):
    which = _s(which)
    for key, _cfg_key, _fallback, anchor in ROLE_SPECS:
        if which == key:
            return '#' + anchor
    hashes = {
        'assistants': '#sm-vol-shepherds',
        'untagged': '#sm-vol-untagged',
        'serving': '#sm-serving-beyond',
    }
    return hashes.get(which, '')


def _people_n(people):
    try:
        return len(people or [])
    except:
        return 0


def _vol_card_open(anchor, title, count=0, collapsed=True):
    cls = 'vbs-card vol-fold demo-row'
    if collapsed:
        cls += ' is-collapsed'
    aria = 'false' if collapsed else 'true'
    html = '<div class="' + cls + '" id="' + _html(anchor) + '">'
    html += '<div class="vol-fold-head">'
    html += '<span class="vol-fold-count">' + str(_i(count)) + '</span>'
    html += '<span class="demo-row-title">' + _html(title) + '</span>'
    html += '<button type="button" class="demo-row-caret" aria-expanded="' + aria + '" aria-label="Expand ' + _html(title) + '">'
    html += '<i class="fa fa-caret-down" aria-hidden="true"></i></button>'
    html += '</div><div class="demo-row-body">'
    return html


def _vol_card_close():
    return '</div></div>'


def _vol_org_card(anchor, title, orgid, can_write, show_grade=False):
    people = []
    if orgid > 0:
        people = _org_members([orgid])
    html = _vol_card_open(anchor, title, _people_n(people))
    if orgid <= 0:
        html += '<div class="empty-state">Set this Involvement # on the Config tab.</div>'
    else:
        html += _roster_table(
            people, '', can_write, 'SM ' + title, True, False, False, show_grade, show_grade)
    html += _vol_card_close()
    return html


def _vol_panel_toggle(panel):
    html = '<div class="vol-panel-toggle">'
    for key, label in (('subgroups', 'Subgroups'), ('manage', 'Volunteer management')):
        cls = 'btn-col-toggle'
        if panel == key:
            cls += ' is-on'
        html += '<a class="' + cls + '" href="' + _script_path() + '?view=volunteers&panel=' + key + '">'
        html += _html(label) + '</a>'
    html += '</div>'
    return html


def _volunteer_role_table(people, can_write, tag_suggest):
    return _roster_table(
        people, 'Serves', can_write, tag_suggest, True, True, False, False, False,
        show_member_type=True)


def _volunteer_manage_html():
    """Awana-shaped checklist. Sources stay blank until Kids field names are confirmed."""
    html = '<div class="vbs-card"><h3>Volunteer management</h3>'
    html += '<p class="meta-line">Same shape as the Awana Volunteer Management tab: one row per volunteer, with compliance dates and filters for what is missing. Kids sources are not mapped yet, so this view does not read or save those dates.</p>'
    html += '<div class="table-scroll"><table class="people-table"><thead><tr>'
    html += '<th>Awana column</th><th>Confirm for Kids</th></tr></thead><tbody>'
    rows = (
        ('Application', 'Which involvement means the application is on file.'),
        ('Background check', 'BackgroundChecks report type for adults. Awana hides this for minors.'),
        ('Video / safety training', 'Report type or Extra Value name. Minors on Awana use a different in-person safety date.'),
        ('In-person training', 'Extra Value field name, or the meeting IDs that count as attended.'),
        ('Handbook', 'Extra Value field name. Awana shows this for adults only.'),
        ('Minor rule', 'Age under 18, same as Awana, or a different cutoff.'),
    )
    for label, need in rows:
        html += '<tr><td>' + _html(label) + '</td><td>' + _html(need) + '</td></tr>'
    html += '</tbody></table></div>'
    html += '<p class="meta-line">After those names are set, this tab can filter to missing items and save a training date onto the Extra Value, the way Awana does.</p>'
    html += '</div>'
    return html


def _view_volunteers(cfg, can_write):
    panel = _s(_form_val('panel')).lower()
    if panel not in ('subgroups', 'manage'):
        panel = 'subgroups'
    leaders = _leaders_bundle(cfg)
    serving = _serving_outside(cfg)
    html = '<div class="cover-head"><h2>Volunteers</h2>'
    html += '<p class="meta-line">Subgroups are Greeters, Supervisors, Teachers, and Shepherds. A person can hold more than one. Volunteer management will follow Awana once the Kids sources are confirmed.</p></div>'
    vol_list_oid = _cfg_i(cfg, 'volunteer_list_orgid') or VOLUNTEER_LIST_ORGID
    prospect_n = _prospect_count(vol_list_oid)
    html += '<div class="cover-cta">'
    html += '<a class="vol-prospect-tile" href="/Org/' + str(vol_list_oid) + '" target="_blank" rel="noopener">'
    html += '<span class="vol-prospect-n">' + str(prospect_n) + '</span>'
    html += '<span class="vol-prospect-l">Prospects</span></a>'
    html += '<a class="btn-primary" href="' + _html(_s(cfg.get('onboarding_url'))) + '" target="_blank" rel="noopener">Open Volunteer Onboarding</a>'
    html += '</div>'
    html += _vol_panel_toggle(panel)
    if panel == 'manage':
        html += _volunteer_manage_html()
        return html
    html += '<p class="meta-line">Create those four SubGroups on each leaders involvement. Put Faith Littles volunteers on the Faith Littles leaders Org# and everyone else on the Faith Kids leaders Org#. Serves shows the class when the volunteer is also enrolled on that class. Otherwise it shows Faith Littles or Faith Kids. To name the exact grade every time, enroll the volunteer on that class as a Leader.</p>'
    if not leaders.get('org_ids'):
        html += '<div class="empty-state">Set the Faith Littles and Faith Kids leaders Org#s on the Config tab.</div>'
    jumps = []
    for key, gname, label, anchor, people in leaders.get('roles') or []:
        jumps.append((anchor, label))
    jumps.append(('sm-vol-untagged', 'No role'))
    jumps.append(('sm-serving-beyond', 'Serving beyond'))
    html += _demo_subnav(jumps, 'Volunteer subgroups')
    for key, gname, label, anchor, people in leaders.get('roles') or []:
        html += _vol_card_open(anchor, label, _people_n(people))
        html += '<p class="meta-line">SubGroup ' + _html(gname) + '. People in more than one role appear in each list. Groups lists every role.</p>'
        html += _volunteer_role_table(people, can_write, 'Kids ' + label)
        html += _vol_card_close()
    untagged = leaders.get('untagged') or []
    html += _vol_card_open('sm-vol-untagged', 'No role yet', _people_n(untagged))
    html += '<p class="meta-line">On a leaders involvement, and not in Greeters, Supervisors, Teachers, or Shepherds. Add at least one SubGroup on the involvement.</p>'
    html += _volunteer_role_table(untagged, can_write, 'Kids Volunteers')
    html += _vol_card_close()
    html += _vol_card_open('sm-serving-beyond', 'Kids Serving Beyond Kids Ministry', _people_n(serving))
    html += '<p class="meta-line">Kids enrolled in a class who are also in Volunteer Program '
    html += str(_cfg_i(cfg, 'volunteer_program_id') or VOLUNTEER_PROGRAM_ID)
    html += ' (or extra Org#s).</p>'
    html += _roster_table(serving, 'Volunteer involvements', can_write, 'Kids Serving', True, True)
    html += _vol_card_close()
    return html


def _view_demographics(cfg, can_write):
    people = _kids_members(cfg)
    grade_f = _s(_form_val('grade'))
    gender_f = _s(_form_val('gender'))
    school_f = _s(_form_val('school'))
    q = _s(_form_val('q'))
    grades = {}
    schools = {}
    for p in people:
        g = _s(p.get('grade')) or 'Unknown'
        grades[g] = grades.get(g, 0) + 1
        sch = _s(p.get('school')) or 'Unknown'
        schools[sch] = schools.get(sch, 0) + 1
    filtered = _filter_people(people, grade_f, gender_f, q)
    if school_f:
        tmp = []
        for p in filtered:
            sch = _s(p.get('school')) or 'Unknown'
            if sch.lower() == school_f.lower():
                tmp.append(p)
        filtered = tmp
    html = '<div class="cover-head"><h2>Demographics</h2>'
    html += '<p class="meta-line">Kids enrolled in Faith Littles, Kindergarten through 5th, or Refuge 6, excluding Leader member types. Class is the involvement. School District uses Extra Value School District.</p></div>'
    html += _demo_subnav()
    html += _grade_section(grades)
    html += _school_district_block(schools)
    bdays = _birthday_people(_standing_orgs(cfg))
    html += '<div class="vbs-card" id="sm-demo-birthdays"><h3>Birthdays this month</h3>'
    html += _roster_table(bdays, 'Birthday', can_write, 'SM Birthdays', False, True)
    html += '</div>'
    html += '<div class="vbs-card" id="sm-filtered-list"><h3>Master roster</h3>'
    html += '<form class="filter-bar" method="get" action="' + _script_path() + '">'
    html += '<input type="hidden" name="view" value="demographics" />'
    html += '<input type="search" name="q" value="' + _html(q) + '" placeholder="Search name" />'
    html += '<select name="grade"><option value="">All grades</option>'
    for g in _unique_values(people, 'grade'):
        sel = ' selected' if g == grade_f else ''
        html += '<option value="' + _html(g) + '"' + sel + '>' + _html(g) + '</option>'
    html += '</select><select name="gender"><option value="">All genders</option>'
    for g in ('Male', 'Female', 'Unknown'):
        sel = ' selected' if g.lower() == gender_f.lower() else ''
        html += '<option value="' + _html(g) + '"' + sel + '>' + _html(g) + '</option>'
    html += '</select><button type="submit" class="btn-secondary">Filter</button></form>'
    att_counts = _attend_counts(_all_class_orgs(cfg))
    for p in filtered:
        p['attends'] = att_counts.get(_i(p.get('people_id')), 0)
    html += _roster_table(filtered, '', can_write, 'SM Roster', True, False, show_attends=True)
    html += '</div>'
    return html


def _past_wednesdays(n=2, today=None, dow=6):
    """Most recent n completed meetings on weekday dow (newest first).

    The meeting weekday itself still uses the prior weeks. The next day,
    that meeting counts. Default dow is Sunday.
    """
    if today is None:
        today = _today()
    dow = _i(dow, 6)
    if dow < 0 or dow > 6:
        dow = 6
    back = (today.weekday() - dow) % 7
    latest = _add_days(today, -back)
    if latest == today:
        latest = _add_days(latest, -7)
    out = []
    i = 0
    while i < _i(n):
        out.append(latest)
        latest = _add_days(latest, -7)
        i += 1
    return out


def _people_present_on_days(org_ids, days):
    """PeopleIds with AttendanceFlag=1 on any of the given calendar dates."""
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    dates = [d for d in (days or []) if d]
    if not org_ids or not dates:
        return {}
    frag, names = _sql_in_int(org_ids, 'oid')
    day_parts = []
    p = _dd()
    _bind_ids(p, names)
    i = 0
    for d in dates:
        nm = 'wd' + str(i)
        day_parts.append('@' + nm)
        p.AddValue(nm, _ymd(d))
        i += 1
    sql = """
SELECT DISTINCT a.PeopleId
FROM dbo.Attend a
WHERE a.OrganizationId IN (""" + frag + """)
AND a.AttendanceFlag = 1
AND CAST(a.MeetingDate AS date) IN (""" + ','.join(day_parts) + """)
"""
    seen = {}
    try:
        for r in list(q.QuerySql(sql, p)):
            seen[_i(r.PeopleId)] = True
    except Exception, ex:
        _warn('present on days: ' + _ex_msg(ex))
    return seen


def _students_missing_wednesdays(cfg, n=2):
    days = _past_wednesdays(n, None, _week_dow(cfg))
    standing = _kids_members(cfg)
    present = _people_present_on_days(_all_class_orgs(cfg), days)
    missing = []
    for p in standing or []:
        if _i(p.get('people_id')) not in present:
            missing.append(p)
    return missing, days


def _home_kid_counts(cfg):
    """Enrolled kids on the class rosters, excluding leaders."""
    standing = _standing_orgs(cfg)
    if not standing:
        return 0, 0
    frag, names = _sql_in_int(standing, 'oid')
    leader_sql = """
AND ISNULL(pe.IsDeceased, 0) = 0
AND ISNULL(lmt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(lmt.Description,'')))) NOT LIKE '%LEAD%'
AND UPPER(LTRIM(RTRIM(ISNULL(lmt.Code,'')))) NOT LIKE '%LEAD%'
AND NOT EXISTS (
    SELECT 1
    FROM dbo.OrganizationMembers omL
    LEFT JOIN lookup.MemberType mtL ON mtL.Id = omL.MemberTypeId
    WHERE omL.PeopleId = om.PeopleId
    AND omL.OrganizationId IN (""" + frag + """)
    AND (
        ISNULL(mtL.AttendanceTypeId, 0) = 10
        OR UPPER(LTRIM(RTRIM(ISNULL(mtL.Description,'')))) LIKE '%LEAD%'
        OR UPPER(LTRIM(RTRIM(ISNULL(mtL.Code,'')))) LIKE '%LEAD%'
    )
)
"""
    sql_body = """
SELECT COUNT(DISTINCT om.PeopleId) AS Cnt
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.MemberType lmt ON lmt.Id = om.MemberTypeId
WHERE om.OrganizationId IN (""" + frag + """)
""" + leader_sql
    p = _dd()
    _bind_ids(p, names)
    body_n = 0
    try:
        rows = list(q.QuerySql(sql_body, p))
        if rows:
            body_n = _i(rows[0].Cnt)
    except Exception, ex:
        _warn('kid count: ' + _ex_msg(ex))
    return body_n


def _students_low_attends(cfg, max_n=2, standing=None):
    """Grade-involvement kids with max_n or fewer AttendanceFlag=1 this ministry year."""
    fy_s, fy_e = _fy_bounds()
    today = _today()
    end = fy_e
    if end > _add_days(today, 1):
        end = _add_days(today, 1)
    if standing is None:
        standing = _kids_members(cfg)
    counts = _attend_counts(_all_class_orgs(cfg), fy_s, end)
    out = []
    for p in standing or []:
        n = counts.get(_i(p.get('people_id')), 0)
        if n > max_n:
            continue
        rec = {}
        for k in p:
            rec[k] = p[k]
        rec['attends'] = n
        out.append(rec)
    try:
        out.sort(key=lambda r: (
            _i(r.get('attends')),
            _s(r.get('last')).lower(),
            _s(r.get('first')).lower(),
        ))
    except:
        pass
    return out


def _prior_fy_bounds(years_ago):
    """Ministry-year window years_ago ago. years_ago=1 is last year, 2 is two years ago."""
    fy_s, _fy_e = _fy_bounds()
    years_ago = _i(years_ago)
    if years_ago <= 0:
        return fy_s, _fy_e
    start = _add_years(fy_s, -years_ago)
    end = _add_years(fy_s, -(years_ago - 1))
    return start, end


def _prior_may_bounds(years_ago=1):
    """May of that ministry year (July–June): May is in the year of fy end."""
    _fy_s, fy_e = _prior_fy_bounds(years_ago)
    y = fy_e.year
    return datetime.date(y, 5, 1), datetime.date(y, 6, 1)


def _members_during(org_ids, start, end):
    """People on these orgs during [start, end).

    Previous Members who dropped in the window, plus current members who
    had already joined. Same Org#s every year — the dates change.
    """
    org_ids = [n for n in (org_ids or []) if _i(n) > 0]
    if not org_ids or start is None or end is None:
        return []
    frag, names = _sql_in_int(org_ids, 'oid')
    p = _dd()
    _bind_ids(p, names)
    p.AddValue('d1', _ymd(start))
    p.AddValue('d2', _ymd(end))
    person_cols = """
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(ISNULL(pe.FirstName,'') + ' ' + ISNULL(pe.LastName,'')))) AS PersonName,
    pe.FirstName, pe.LastName, pe.Age,
    """ + _sql_school_select() + """,
    CASE pe.GenderId WHEN 1 THEN 'Male' WHEN 2 THEN 'Female' ELSE 'Unknown' END AS GenderLabel
"""
    sql = """
SELECT DISTINCT
""" + person_cols + """,
    COALESCE(
        NULLIF(LTRIM(RTRIM(ISNULL(gl_pe.Description,''))), ''),
        CASE WHEN ISNULL(pe.Grade, 0) BETWEEN 6 AND 12 THEN 'Grade ' + CAST(pe.Grade AS varchar(4)) ELSE NULL END,
        'Unknown'
    ) AS GradeLabel,
    ISNULL(etd.Grade, 0) AS EtGrade
FROM dbo.EnrollmentTransaction etd
LEFT JOIN dbo.EnrollmentTransaction etj ON etj.TransactionId = etd.EnrollmentTransactionId
INNER JOIN dbo.People pe ON pe.PeopleId = etd.PeopleId
LEFT JOIN lookup.GradeLevel gl_pe ON pe.GradeLevelId = gl_pe.Id
LEFT JOIN lookup.MemberType mt ON mt.Id = etd.MemberTypeId
""" + _sql_school_join('pe') + """
WHERE etd.OrganizationId IN (""" + frag + """)
AND etd.TransactionStatus = 0
AND etd.TransactionTypeId >= 4
AND etd.TransactionDate = (
    SELECT MAX(m.TransactionDate)
    FROM dbo.EnrollmentTransaction m
    WHERE m.PeopleId = etd.PeopleId
    AND m.OrganizationId = etd.OrganizationId
    AND m.TransactionTypeId > 3
    AND m.TransactionStatus = 0
)
AND NOT EXISTS (
    SELECT 1 FROM dbo.OrganizationMembers om0
    WHERE om0.PeopleId = etd.PeopleId
    AND om0.OrganizationId = etd.OrganizationId
)
AND COALESCE(etj.EnrollmentDate, etd.EnrollmentDate, etd.TransactionDate) < @d2
AND etd.TransactionDate >= @d1
AND ISNULL(pe.IsDeceased, 0) = 0
AND ISNULL(etd.MemberTypeId, 0) <> 311
AND ISNULL(mt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) NOT LIKE '%LEADER%'
UNION
SELECT DISTINCT
""" + person_cols + """,
    COALESCE(
        NULLIF(LTRIM(RTRIM(ISNULL(gl_pe.Description,''))), ''),
        CASE WHEN ISNULL(pe.Grade, 0) BETWEEN 6 AND 12 THEN 'Grade ' + CAST(pe.Grade AS varchar(4)) ELSE NULL END,
        'Unknown'
    ) AS GradeLabel,
    ISNULL(NULLIF(om.Grade, 0), ISNULL(om.GradeLevelId, 0)) AS EtGrade
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.GradeLevel gl_pe ON pe.GradeLevelId = gl_pe.Id
LEFT JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId
""" + _sql_school_join('pe') + """
WHERE om.OrganizationId IN (""" + frag + """)
AND om.EnrollmentDate < @d2
AND ISNULL(pe.IsDeceased, 0) = 0
AND ISNULL(om.MemberTypeId, 0) <> 311
AND ISNULL(mt.AttendanceTypeId, 0) <> 10
AND UPPER(LTRIM(RTRIM(ISNULL(mt.Description,'')))) NOT LIKE '%LEADER%'
ORDER BY PersonName
"""
    try:
        rows = list(q.QuerySql(sql, p))
    except Exception, ex:
        _warn('prior-year student people: ' + _ex_msg(ex))
        return []
    out = []
    seen = {}
    for r in rows:
        rec = _person_row(r)
        pid = _i(rec.get('people_id'))
        if pid <= 0 or pid in seen:
            continue
        etg = _i(r.EtGrade) if hasattr(r, 'EtGrade') else 0
        rec['asof_grade'] = _then_grade(etg, rec.get('grade'))
        seen[pid] = True
        out.append(rec)
    return out


def _grade_people_map(people, asof=False):
    """Counts and people lists keyed by grade 6–12."""
    counts = {}
    by_grade = {}
    g = 6
    while g <= 12:
        counts[g] = 0
        by_grade[g] = []
        g += 1
    for p in people or []:
        if asof:
            n = _i(p.get('asof_grade'))
        else:
            n = _grade_key(p.get('grade'))
        if n < 6 or n > 12:
            continue
        counts[n] = counts.get(n, 0) + 1
        by_grade[n].append(p)
    return counts, by_grade


def _missing_from_current(prior_list, current_ids):
    missing = []
    for p in prior_list or []:
        if _i(p.get('people_id')) not in current_ids:
            missing.append(p)
    return missing


def _attach_ly_attend_pct(people, org_ids, start, end):
    """Unique days present / meeting days on these orgs in [start, end)."""
    days_n = _meeting_day_count(org_ids, start, end)
    counts = _attend_counts(org_ids, start, end, True)
    for p in people or []:
        n = counts.get(_i(p.get('people_id')), 0)
        if days_n <= 0:
            p['attend_pct'] = None
            p['attend_pct_label'] = '—'
            continue
        pct = 100.0 * float(n) / float(days_n)
        p['attend_pct'] = pct
        p['attend_pct_label'] = str(_round_half_up(pct)) + '%'
    try:
        people.sort(key=lambda r: (
            999 if r.get('attend_pct') is None else float(r.get('attend_pct')),
            _s(r.get('last')).lower(),
            _s(r.get('first')).lower(),
        ))
    except:
        pass
    return people


def _census_grade_to_grade(cfg, people):
    """Promotion pairs K to 1st through 5th to Refuge 6.

    Faith Littles is not a promotion step. Last May uses the younger class
    previous Org# when that is set, otherwise its roster Org#. This year is
    current members of the next class roster.
    """
    by_org = {}
    for p in people or []:
        oid = _i(p.get('org_id'))
        if oid <= 0:
            continue
        if oid not in by_org:
            by_org[oid] = []
        by_org[oid].append(p)
    may_s, may_e = _prior_may_bounds(1)
    rows = []
    g = 1
    while g <= 6:
        prev = _grade_by_n(cfg, g - 1)
        cur = _grade_by_n(cfg, g)
        this_people = []
        live = _live_org_id(cur) if cur else 0
        if live > 0:
            this_people = by_org.get(live, [])
        current_ids = {}
        for p in this_people:
            pid = _i(p.get('people_id'))
            if pid > 0:
                current_ids[pid] = True
        last_people = []
        ly_org = 0
        if prev:
            prior = _i(prev.get('prior_org_id'))
            if prior > 0:
                ly_org = prior
            else:
                ly_org = _live_org_id(prev)
            if ly_org > 0:
                last_people = _members_during([ly_org], may_s, may_e)
        last_n = len(last_people)
        this_n = len(this_people)
        pct = None
        if last_n > 0:
            pct = (float(this_n) - float(last_n)) / float(last_n)
        rows.append({
            'from': g - 1,
            'to': g,
            'from_label': prev.get('label') if prev else '',
            'to_label': cur.get('label') if cur else '',
            'ly_org_id': ly_org,
            'last_n': last_n,
            'this_n': this_n,
            'diff': this_n - last_n,
            'pct': pct,
            'missing_people': _missing_from_current(last_people, current_ids),
        })
        g += 1
    return rows


def _census_drill_href(gfrom, gto):
    return (_script_path() + '?view=ministry&drill=census&gfrom=' + str(_i(gfrom))
            + '&gto=' + str(_i(gto)) + '#sm-drill-list')


def _view_ministry(cfg, can_write):
    stories = _people_with_keywords(_stories_kw_names(cfg), True, cfg)
    baptisms = _baptism_people(cfg)
    decisions = _people_with_keywords(_decision_kw_names(cfg), True, cfg)
    wins = _org_notes_with_keywords(
        _wins_kw_names(cfg), True, _wins_orgs(cfg))
    standing = _kids_members(cfg)
    census_rows = _census_grade_to_grade(cfg, standing)
    student_overlap = _kids_also_in_division(cfg, standing, 'student_division_id')
    awana_overlap = _kids_also_in_division(cfg, standing, 'awana_division_id')
    low_att = _students_low_attends(cfg, 2, standing)
    fy_s, fy_e = _fy_bounds()

    html = '<div class="cover-head"><h2>Ministry</h2>'
    html += '<p class="meta-line">Grade-to-grade census, Student Ministry and Awana overlap, attendance follow-up, and wins.</p></div>'
    html += _demo_subnav(
        [('sm-min-census', 'Census'), ('sm-min-compare', 'Comparisons'),
        ('sm-min-low', '2 or less'), ('sm-min-wins', 'Wins')],
        'Ministry sections')

    census_n = 0
    for row in census_rows:
        census_n += _i(row.get('this_n'))
    html += _vol_card_open('sm-min-census', 'Grade-to-grade census', census_n, _s(_form_val('drill')) != 'census')
    html += '<p class="meta-line">Last May is who was enrolled on the younger class during May of the prior ministry year. When that class has a previous Org#, last May uses it. Now is who is on the next class today. Faith Littles is not a promotion step. The last row is Crew 45: 5th Grade into Refuge 6. Click a row to see who from last May is not on that class now.</p>'
    if not _standing_orgs(cfg):
        html += '<div class="empty-state">Set the class Org#s on the Config tab.</div>'
    html += '<div class="table-scroll"><table class="people-table"><thead><tr>'
    html += '<th>This year</th><th>Last year</th><th>Now</th><th>Last May</th>'
    html += '<th>Difference</th><th>Change</th></tr></thead><tbody>'
    for row in census_rows:
        gfrom = _i(row.get('from'))
        gto = _i(row.get('to'))
        href = _census_drill_href(gfrom, gto)
        html += '<tr class="census-row">'
        html += '<td><a href="' + href + '">' + _html(row.get('to_label')) + '</a></td>'
        html += '<td><a href="' + href + '">' + _html(row.get('from_label')) + '</a></td>'
        html += '<td><a href="' + href + '">' + str(_i(row.get('this_n'))) + '</a></td>'
        html += '<td><a href="' + href + '">' + str(_i(row.get('last_n'))) + '</a></td>'
        html += '<td><a href="' + href + '">' + _signed_n_html(row.get('diff')) + '</a></td>'
        html += '<td><a href="' + href + '">' + _signed_pct_html(row.get('pct')) + '</a></td></tr>'
    html += '</tbody></table></div>'
    drill = _s(_form_val('drill'))
    if drill == 'census':
        gfrom = _i(_form_val('gfrom'))
        gto = _i(_form_val('gto'))
        match = None
        for row in census_rows:
            if _i(row.get('from')) == gfrom and _i(row.get('to')) == gto:
                match = row
                break
        html += '<div id="sm-drill-list">'
        if not match:
            html += '<h3>Grade census</h3><div class="empty-state">Unknown grade pair.</div>'
        else:
            ly_s, ly_e = _prior_fy_bounds(1)
            missing = _attach_ly_attend_pct(
                match.get('missing_people') or [], [match.get('ly_org_id')], ly_s, ly_e)
            title = _s(match.get('from_label')) + ' last May · ' + str(len(missing))
            title += ' not on ' + _s(match.get('to_label'))
            note = 'Enrolled on ' + _s(match.get('from_label')) + ' in May of the prior ministry year, '
            note += 'and not a current member of ' + _s(match.get('to_label')) + '. '
            note += 'Last year att % is unique days present on that grade divided by its meeting days last ministry year.'
            html += '<h3>' + _html(title) + '</h3>'
            html += '<p class="meta-line">' + _html(note) + '</p>'
            html += _roster_table(missing, '', can_write, 'Kids Census Missing', True, False, show_attend_pct=True)
        html += '</div>'
    html += _vol_card_close()

    html += _compare_block(cfg, student_overlap, awana_overlap, can_write)

    html += _vol_card_open('sm-min-low', '2 or less', _people_n(low_att), True)
    html += '<p class="meta-line">Kids on a grade involvement with two or fewer recorded attends since '
    html += _html(_date_display(fy_s)) + '.</p>'
    html += _roster_table(low_att, '', can_write, 'Kids Two or Less', True, False, show_attends=True)
    html += _vol_card_close()

    html += _vol_card_open('sm-min-wins', 'Wins',
        _people_n(wins) + _people_n(stories) + _people_n(baptisms) + _people_n(decisions), True)
    html += _win_section_head('Ministry Win', 'win', can_write)
    html += '<p class="meta-line">All Ministry Win notes on ' + _html(_wins_org_label(cfg))
    html += ' that have both ' + _html(_s(cfg.get('kw_wins'))) + ' and ' + _html(_refuge_kw_name(cfg))
    html += '. The note must have the ministry keyword and Ministry Win — not every keyword on one note.</p>'
    html += _win_notes_table(wins)
    html += _win_section_head('Stories of Transformation', 'story', can_write)
    html += '<p class="meta-line">Notes that have both ' + _html(_s(cfg.get('kw_stories'))) + ' and '
    html += _html(_ministry_kw_name(cfg)) + '.</p>'
    html += _roster_table(stories, 'Note date', can_write, 'Kids Stories', False, True)
    html += '<h3>Baptisms</h3>'
    html += '<p class="meta-line">Baptism date in this ministry year, and the child is enrolled on a grade involvement.</p>'
    html += _roster_table(baptisms, 'Baptism date', can_write, 'Kids Baptisms', False, True)
    html += _win_section_head('Decisions', 'decision', can_write)
    html += '<p class="meta-line">Notes that have both ' + _html(_s(cfg.get('kw_decision'))) + ' and '
    html += _html(_ministry_kw_name(cfg)) + '.</p>'
    html += _roster_table(decisions, 'Note date', can_write, 'Kids Decisions', False, True)
    html += _vol_card_close()
    return html


def _people_ids_on_division(div_id, prog_id):
    """PeopleIds currently on an involvement in this division under the program."""
    div_id = _i(div_id)
    if div_id <= 0:
        return {}
    prog_id = _i(prog_id) or NEXT_GEN_PROGRAM_ID
    sql = """
SELECT DISTINCT om.PeopleId
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE ISNULL(pe.IsDeceased, 0) = 0
AND (
    o.DivisionId = @div
    OR EXISTS (
        SELECT 1 FROM dbo.DivOrg dx
        WHERE dx.OrgId = o.OrganizationId AND dx.DivId = @div
    )
)
AND (
    EXISTS (
        SELECT 1 FROM dbo.DivOrg do
        INNER JOIN dbo.ProgDiv pd ON pd.DivId = do.DivId
        WHERE do.OrgId = o.OrganizationId AND pd.ProgId = @prog
    )
    OR EXISTS (
        SELECT 1 FROM dbo.ProgDiv pd2
        WHERE pd2.DivId = o.DivisionId AND pd2.ProgId = @prog
    )
    OR EXISTS (
        SELECT 1 FROM dbo.Division d
        WHERE d.Id = o.DivisionId AND ISNULL(d.ProgId, 0) = @prog
    )
)
"""
    p = _dd()
    p.AddValue('div', div_id)
    p.AddValue('prog', prog_id)
    seen = {}
    try:
        for r in list(q.QuerySql(sql, p)):
            pid = _i(r.PeopleId)
            if pid > 0:
                seen[pid] = True
    except Exception, ex:
        _warn('division people: ' + _ex_msg(ex))
    return seen


def _kids_also_in_division(cfg, kids, div_key):
    """Enrolled kids who are also members of the named division. None if unset."""
    div_id = _cfg_i(cfg, div_key)
    if div_id <= 0:
        return None
    ids = _people_ids_on_division(
        div_id, _cfg_i(cfg, 'next_gen_program_id') or NEXT_GEN_PROGRAM_ID)
    out = []
    for person in kids or []:
        if _i(person.get('people_id')) in ids:
            out.append(person)
    return out


def _compare_block(cfg, student_people, awana_people, can_write):
    """Kids enrolled on a grade involvement who are also in Student Ministry or Awana."""
    drill = _s(_form_val('drill'))
    which = _s(_form_val('which'))
    html = '<div class="vbs-card demo-row" id="sm-min-compare">'
    html += '<button type="button" class="demo-row-caret" aria-expanded="true">'
    html += '<span class="demo-row-title">Ministry comparisons</span>'
    html += '<i class="fa fa-caret-down" aria-hidden="true"></i></button>'
    html += '<div class="demo-row-body">'
    html += '<p class="meta-line">Kids enrolled on a grade involvement who are also current members of an involvement in that division (Next Generation program).</p>'
    html += '<div class="stats-grid">'
    pairs = (
        ('student', 'Student Ministry', 'student_division_id', student_people),
        ('awana', 'Awana', 'awana_division_id', awana_people),
    )
    for key, label, cfg_key, people in pairs:
        div_id = _cfg_i(cfg, cfg_key)
        href = _script_path() + '?view=ministry&drill=compare&which=' + key + '#sm-min-compare'
        html += '<a class="stat-card" href="' + href + '">'
        if div_id <= 0 or people is None:
            html += '<div class="stat-value">—</div>'
            html += '<div class="stat-label">' + _html(label) + '</div>'
            html += '<div class="stat-sub">Set the division Id on Config</div>'
        else:
            html += '<div class="stat-value">' + str(len(people)) + '</div>'
            html += '<div class="stat-label">Also in ' + _html(label) + '</div>'
            html += '<div class="stat-sub">Division ' + str(div_id) + '</div>'
        html += '</a>'
    html += '</div>'
    if drill == 'compare':
        picked = None
        picked_label = ''
        for key, label, cfg_key, people in pairs:
            if which == key:
                picked = people
                picked_label = label
                break
        html += '<div id="sm-drill-list">'
        if picked is None:
            html += '<div class="empty-state">Set the ' + _html(picked_label or 'division')
            html += ' Id on the Config tab.</div>'
        else:
            html += '<h3>Also in ' + _html(picked_label) + '</h3>'
            html += _roster_table(picked, '', can_write, 'Kids ' + picked_label, False, False)
        html += '</div>'
    html += '</div></div>'
    return html


def _subgroup_name(cfg, key, fallback):
    name = _s((cfg or {}).get(key)) or fallback
    return name


def _merge_group_text(a, b):
    seen = {}
    out = []
    blob = _s(a) + ', ' + _s(b)
    for part in blob.split(','):
        name = part.strip()
        key = name.lower()
        if name and key not in seen:
            seen[key] = True
            out.append(name)
    return ', '.join(out)


def _leader_pools(cfg):
    """(Org#, pool label). Faith Littles is separate from Faith Kids and Crew 45."""
    return (
        (_cfg_i(cfg, 'littles_leaders_orgid'), 'Faith Littles'),
        (_cfg_i(cfg, 'leaders_orgid'), 'Faith Kids'),
    )


def _class_labels_by_person(cfg):
    """Class label for people enrolled on a live class roster, including leaders."""
    by_pid = {}
    people = _org_members(_standing_orgs(cfg))
    for p in people or []:
        pid = _i(p.get('people_id'))
        label = _org_grade_label(cfg, p.get('org_id'))
        if pid <= 0 or not label:
            continue
        labs = by_pid.get(pid)
        if labs is None:
            labs = []
            by_pid[pid] = labs
        if label not in labs:
            labs.append(label)
    return by_pid


def _serves_label(pid, leader_orgs, class_labels, pools):
    """Prefer the class they are enrolled on. Otherwise the leader pool."""
    labs = class_labels.get(_i(pid)) or []
    if labs:
        return ', '.join(labs)
    names = []
    on = {}
    for oid in leader_orgs or []:
        on[_i(oid)] = True
    for oid, name in pools:
        if oid > 0 and oid in on and name not in names:
            names.append(name)
    return ', '.join(names)


def _leaders_bundle(cfg, with_classes=True):
    """Role lists from both leader involvements. One person can be in several roles."""
    pools = _leader_pools(cfg)
    org_ids = []
    for oid, _name in pools:
        if oid > 0 and oid not in org_ids:
            org_ids.append(oid)
    by_pid = {}
    order = []
    for p in _org_members(org_ids) or []:
        pid = _i(p.get('people_id'))
        if pid <= 0:
            continue
        if pid not in by_pid:
            rec = {}
            for k in p:
                rec[k] = p[k]
            rec['leader_orgs'] = []
            by_pid[pid] = rec
            order.append(pid)
        rec = by_pid[pid]
        oid = _i(p.get('org_id'))
        if oid > 0 and oid not in rec['leader_orgs']:
            rec['leader_orgs'].append(oid)
        rec['groups'] = _merge_group_text(rec.get('groups'), p.get('groups'))
    class_labels = _class_labels_by_person(cfg) if with_classes else {}
    role_names = []
    for key, cfg_key, fallback, anchor in ROLE_SPECS:
        role_names.append((key, _subgroup_name(cfg, cfg_key, fallback), fallback, anchor))
    buckets = {}
    for key, _gname, _fallback, _anchor in role_names:
        buckets[key] = []
    untagged = []
    for pid in order:
        rec = by_pid[pid]
        rec['extra'] = _serves_label(pid, rec.get('leader_orgs'), class_labels, pools)
        matched = False
        for key, gname, _fallback, _anchor in role_names:
            if _person_in_group(rec, gname):
                buckets[key].append(rec)
                matched = True
        if not matched:
            untagged.append(rec)
    roles = []
    for key, gname, fallback, anchor in role_names:
        roles.append((key, gname, fallback, anchor, _sort_people(buckets[key])))
    return {'roles': roles, 'untagged': _sort_people(untagged), 'org_ids': org_ids}


def _person_in_group(person, group_name):
    g = ',' + _s(person.get('groups')).replace(', ', ',').lower() + ','
    return (',' + _s(group_name).lower() + ',') in g


def _people_without_groups(people, group_names):
    """Standing people who are not in any of the named small groups."""
    out = []
    for p in people or []:
        found = False
        for gname in group_names or []:
            if _person_in_group(p, gname):
                found = True
                break
        if not found:
            out.append(p)
    return out


def _partition_leaders_and_coaches(cfg):
    """Split the combined Refuge Leaders org: Coaches SubGroup vs everyone else."""
    people = _org_members(_leader_orgs(cfg))
    gname = _coaches_group_name(cfg)
    leaders = []
    coaches = []
    for p in people or []:
        if gname and _person_in_group(p, gname):
            coaches.append(p)
        else:
            leaders.append(p)
    return _sort_people(leaders), _sort_people(coaches)


def _campus_people(cfg):
    """Unique people on standing/leader orgs who are in Campus Ministry Leaders small groups."""
    names = _campus_group_names(cfg)
    if not names:
        return []
    people = _org_members(_standing_orgs(cfg) + _leader_orgs(cfg))
    by_id = {}
    order = []
    for p in people or []:
        matched = []
        for gname in names:
            if _person_in_group(p, gname):
                matched.append(gname)
        if not matched:
            continue
        pid = _i(p.get('people_id'))
        if pid <= 0:
            continue
        if pid not in by_id:
            rec = {}
            for k in p:
                rec[k] = p[k]
            rec['groups'] = ', '.join(matched)
            by_id[pid] = rec
            order.append(pid)
        else:
            have = {}
            for part in _s(by_id[pid].get('groups')).split(','):
                part = part.strip()
                if part:
                    have[part.lower()] = part
            for gname in matched:
                if gname.lower() not in have:
                    have[gname.lower()] = gname
            bits = []
            for gname in names:
                if gname.lower() in have:
                    bits.append(have[gname.lower()])
            by_id[pid]['groups'] = ', '.join(bits)
    out = []
    for pid in order:
        out.append(by_id[pid])
    return _sort_people(out)


def _sort_people(people):
    out = list(people or [])
    try:
        out.sort(key=lambda p: (
            _s(p.get('last')).lower(),
            _s(p.get('first')).lower(),
            _s(p.get('name')).lower(),
        ))
    except:
        pass
    return out


def _gender_counts(people):
    boys = 0
    girls = 0
    for p in people or []:
        g = _s(p.get('gender')).lower()
        if g.startswith('m'):
            boys += 1
        elif g.startswith('f'):
            girls += 1
    return boys, girls


def _group_member_table(people):
    people = _sort_people(people)
    html = '<div class="table-scroll"><table class="people-table sm-sortable"><thead><tr>'
    html += '<th class="sm-sort" data-sort="text">First</th>'
    html += '<th class="sm-sort" data-sort="text">Last</th>'
    html += '<th class="sm-sort" data-sort="text">Gender</th>'
    html += '<th class="sm-sort" data-sort="num">Age</th>'
    html += '<th class="sm-sort" data-sort="text">Grade</th>'
    html += '<th class="sm-sort" data-sort="text">School District</th>'
    html += '<th class="sm-sort col-allergy" data-sort="text">Allergies</th>'
    html += '<th class="sm-sort col-contact" data-sort="text">Parents</th>'
    html += '<th class="sm-sort col-contact" data-sort="text">Emergency</th>'
    html += '</tr></thead><tbody>'
    if not people:
        html += '<tr><td colspan="9"><div class="empty-state">No students</div></td></tr>'
    for p in people:
        first = _s(p.get('first')) or _s(p.get('name'))
        html += '<tr>'
        html += '<td>' + _person_link({'people_id': p.get('people_id'), 'name': first}) + '</td>'
        html += '<td>' + _html(p.get('last')) + '</td>'
        html += '<td>' + _html(p.get('gender')) + '</td>'
        html += '<td>' + _html(p.get('age')) + '</td>'
        html += '<td>' + _html(p.get('grade')) + '</td>'
        html += '<td>' + _html(p.get('school')) + '</td>'
        html += '<td class="col-allergy">' + _html(_allergy_text(p)) + '</td>'
        html += '<td class="col-contact">' + _parents_html(p) + '</td>'
        html += '<td class="col-contact">' + _html(_emergency_text(p)) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _sg_toggle_bar():
    html = '<div class="sg-col-toggles">'
    html += '<button type="button" class="btn-col-toggle btn-col-toggle-allergy" data-col="allergy" aria-pressed="false">Allergies</button>'
    html += '<button type="button" class="btn-col-toggle" data-col="contact" aria-pressed="false">Parent &amp; emergency contacts</button>'
    html += '</div>'
    return html


def _sg_section_toolbar(print_which, print_label, show_toggles=False):
    html = '<div class="sg-col-toolbar sm-screen-only">'
    if show_toggles:
        html += '<p class="meta-line" style="margin:0">Toggle extra columns, then print landscape Letter.</p>'
    html += '<div class="sg-col-actions">'
    html += '<button type="button" class="btn-print" data-print="' + _html(print_which) + '">' + _html(print_label) + '</button>'
    if show_toggles:
        html += _sg_toggle_bar()
    html += '</div></div>'
    return html


def _sg_stat(n, label):
    return (
        '<div class="sg-stat"><div class="sg-stat-n">' + str(_i(n)) + '</div>'
        '<div class="sg-stat-l">' + _html(label) + '</div></div>'
    )


def _group_block_html(gname, leaders, students, can_write, idx=0, total=1):
    leaders = _sort_people(leaders)
    students = _sort_people(students)
    boys, girls = _gender_counts(students)
    team = len(leaders) + len(students)
    html = '<div class="sg-block demo-row is-collapsed">'
    html += '<div class="sg-block-header">'
    if can_write and total > 1:
        html += '<form method="post" action="' + _script_path() + '" class="sg-order">'
        html += '<input type="hidden" name="view" value="groups" />'
        html += '<input type="hidden" name="group_name" value="' + _html(gname) + '" />'
        up_dis = ' disabled' if idx <= 0 else ''
        down_dis = ' disabled' if idx >= total - 1 else ''
        html += '<button type="submit" name="action" value="sg_up" class="sg-order-btn"' + up_dis
        html += ' title="Move up" aria-label="Move ' + _html(gname) + ' up">'
        html += '<i class="fa fa-chevron-up" aria-hidden="true"></i></button>'
        html += '<button type="submit" name="action" value="sg_down" class="sg-order-btn"' + down_dis
        html += ' title="Move down" aria-label="Move ' + _html(gname) + ' down">'
        html += '<i class="fa fa-chevron-down" aria-hidden="true"></i></button>'
        html += '</form>'
    html += '<button type="button" class="demo-row-caret sg-caret" aria-expanded="false">'
    html += '<span class="sg-title">' + _html(gname) + '</span>'
    html += '<i class="fa fa-caret-down" aria-hidden="true"></i></button>'
    html += '<div class="sg-stats">'
    html += _sg_stat(team, 'Team')
    html += _sg_stat(len(students), 'Students')
    html += _sg_stat(boys, 'Boys')
    html += _sg_stat(girls, 'Girls')
    html += '</div>'
    html += _tag_add_button(leaders + students, 'SM ' + gname, can_write)
    html += '</div>'
    html += '<h2 class="sg-print-heading sg-print-only">' + _html(gname) + '</h2>'
    html += '<div class="sg-block-body demo-row-body">'
    html += '<div class="sg-leader-row"><span class="sg-leader-label">Leaders</span><span>'
    if leaders:
        bits = []
        for p in leaders:
            bits.append(_person_link(p, True))
        html += ', '.join(bits)
    else:
        html += '<em>No leaders assigned</em>'
    html += '</span></div>'
    html += _group_member_table(students)
    html += '</div></div>'
    return html


def _view_groups(cfg, can_write):
    names = _all_group_names(cfg)
    students = _org_members(_standing_orgs(cfg), exclude_leaders=True)
    leaders = _org_members(_leader_orgs(cfg))
    grade_f = _s(_form_val('grade'))
    gender_f = _s(_form_val('gender'))
    q = _s(_form_val('q'))
    ungrouped = _people_without_groups(students, names)
    ungrouped_on = _s(_form_val('ungrouped')) == '1'
    if ungrouped_on:
        filtered = _filter_people(ungrouped, grade_f, gender_f, q)
    else:
        filtered = _filter_people(students, grade_f, gender_f, q)

    html = '<div class="cover-head sm-screen-only"><h2>Small Groups</h2>'
    html += '<p class="meta-line">Same SubGroup name on student and leader involvements. Assign can add a second group; Move replaces one name.</p></div>'
    html += _demo_subnav(
        [('sm-sg-groups', 'Groups'), ('sm-sg-assign', 'Assign')],
        'Small Groups sections')
    ug_n = _people_n(ungrouped)
    if ungrouped_on:
        ug_href = _script_path() + '?view=groups&section=sm-sg-assign#sm-sg-assign'
    else:
        ug_href = _script_path() + '?view=groups&ungrouped=1&section=sm-sg-assign#sm-sg-assign'
    html += '<div class="stats-grid sg-unassigned-row sm-screen-only">'
    html += '<a class="stat-card'
    if ungrouped_on:
        html += ' sg-unassigned-on'
    html += '" href="' + ug_href + '">'
    html += '<div class="stat-value">' + str(ug_n) + '</div>'
    html += '<div class="stat-label">No small group</div>'
    html += '<div class="stat-sub">Standing students not in a group'
    if ungrouped_on:
        html += ' · click to show all'
    else:
        html += ' · click to list'
    html += '</div></a></div>'

    html += '<div id="sm-sg-root" class="sg-print-view">'
    html += '<div class="sg-print-header sg-print-only">Student Ministry Central — Small Groups</div>'
    html += '<div id="sm-sg-groups" class="sg-section-fold demo-row">'
    html += '<button type="button" class="demo-row-caret sm-screen-only" aria-expanded="true">'
    html += '<span class="demo-row-title">Groups</span>'
    html += '<i class="fa fa-caret-down" aria-hidden="true"></i></button>'
    html += '<h2 class="sg-print-heading sg-print-only">Groups</h2>'
    html += '<div class="demo-row-body">'
    html += '<div class="sg-stack">'
    html += _sg_section_toolbar('groups', 'Print Groups — landscape Letter', True)
    if not names:
        html += '<div class="empty-state">No groups yet. Create one below.</div>'
    nlen = 0
    try:
        nlen = len(names)
    except:
        nlen = 0
    gi = 0
    for gname in names:
        g_leaders = []
        g_kids = []
        for p in leaders:
            if _person_in_group(p, gname):
                g_leaders.append(p)
        for p in students:
            if _person_in_group(p, gname):
                g_kids.append(p)
        html += _group_block_html(gname, g_leaders, g_kids, can_write, gi, nlen)
        gi += 1
    html += '</div></div></div>'

    html += '<div class="vbs-card" id="sm-sg-assign"><h3 class="sm-screen-only">Assign</h3>'
    html += '<h2 class="sg-print-heading sg-print-only">Assign</h2>'
    html += _sg_section_toolbar('assign', 'Print Assign — landscape Letter')
    if not can_write:
        html += '<p class="meta-line sm-screen-only">View only — assignments are disabled.</p>'
    html += '<form method="get" action="' + _script_path() + '#sm-sg-assign" class="filter-bar sm-screen-only">'
    html += '<input type="hidden" name="view" value="groups" />'
    html += '<input type="hidden" name="section" value="sm-sg-assign" />'
    if ungrouped_on:
        html += '<input type="hidden" name="ungrouped" value="1" />'
    html += '<input type="search" name="q" value="' + _html(q) + '" placeholder="Search name" />'
    html += '<select name="grade"><option value="">All grades</option>'
    for g in _unique_values(students, 'grade'):
        sel = ' selected' if g == grade_f else ''
        html += '<option value="' + _html(g) + '"' + sel + '>' + _html(g) + '</option>'
    html += '</select><select name="gender"><option value="">All genders</option>'
    for g in ('Male', 'Female', 'Unknown'):
        sel = ' selected' if g.lower() == gender_f.lower() else ''
        html += '<option value="' + _html(g) + '"' + sel + '>' + _html(g) + '</option>'
    html += '</select>'
    html += '<button type="submit" class="btn-secondary">Filter list</button></form>'
    html += '<form method="post" action="' + _script_path() + '" class="assign-form">'
    html += '<input type="hidden" name="view" value="groups" />'
    html += '<div class="sm-screen-only">'
    html += '<div class="filter-bar">'
    html += '<select name="group_name"><option value="">Choose group</option>'
    for gname in _assign_group_names(cfg):
        html += '<option value="' + _html(gname) + '">' + _html(gname) + '</option>'
    html += '</select>'
    html += '<input type="text" name="new_group" placeholder="New group name" />'
    if can_write:
        html += '<button type="submit" name="action" value="sg_create" class="btn-secondary">Create group</button>'
        html += '<button type="submit" name="action" value="sg_add" class="btn-primary">Add to group</button>'
        html += '<button type="submit" name="action" value="sg_move" class="btn-secondary">Move to group</button>'
        html += '<button type="submit" name="action" value="sg_remove" class="btn-secondary">Remove from group</button>'
        html += '<label class="option-row"><input type="checkbox" name="add_only" value="1" checked /> Keep existing groups (add)</label>'
    html += '</div>'
    html += '<p class="meta-line">Select people below. Add keeps other groups. Move clears student group tags, then assigns the new one (Coaches SubGroup is kept). Remove drops the chosen group only. The Coaches SubGroup from Config is in this list even if it was created on the involvement.</p>'
    html += '</div>'
    stu_n = 0
    try:
        stu_n = len(filtered)
    except:
        stu_n = 0
    html += '<div class="sg-assign-fold demo-row">'
    html += '<button type="button" class="demo-row-caret" aria-expanded="true">'
    stu_title = 'Students without a group' if ungrouped_on else 'Students'
    html += '<span class="demo-row-title">' + stu_title + ' (' + str(stu_n) + ')</span>'
    html += '<i class="fa fa-caret-down" aria-hidden="true"></i></button>'
    html += '<div class="demo-row-body">'
    html += _roster_table(filtered, '', can_write, 'SM Assign', True, False, True)
    html += '</div></div>'
    leader_oids = _sg_assign_leader_orgs(cfg)
    leader_titles = _org_names_ordered(leader_oids)
    html += '<h4>' + _html(' · '.join(leader_titles) or 'Leaders') + '</h4>'
    html += _roster_table(
        _org_members(leader_oids), '', can_write, 'SM Leaders', True, False, True,
        show_grade=False, show_member_type=True)
    html += '</form></div>'
    html += '</div>'
    return html


def _cfg_field(cfg, key, label, hint=''):
    html = '<label class="cfg-field">' + _html(label)
    html += '<input type="text" name="' + _html(key) + '" value="' + _html(cfg.get(key)) + '" />'
    if hint:
        html += '<span class="meta-line">' + _html(hint) + '</span>'
    html += '</label>'
    return html


def _view_grades(cfg, can_write):
    """One roster per class. Faith Littles, grades, and Refuge 6 are Org#s."""
    html = '<div class="cover-head"><h2>Grades</h2>'
    html += '<p class="meta-line">Faith Littles, Kindergarten through 5th grade, and Refuge 6. Refuge 6 is its own program. Each one is an involvement. The roster is the Org# when it is set, otherwise the previous Org#. Membership is managed on the involvement.</p></div>'
    any_org = False
    for row in _grade_rows(cfg):
        oid = _live_org_id(row)
        new_id = _i(row.get('org_id'))
        prior_id = _i(row.get('prior_org_id'))
        people = []
        if oid > 0:
            any_org = True
            people = _stamp_grade(cfg, _org_members([oid], exclude_leaders=True))
        html += _vol_card_open('km-grade-' + row['key'], row['label'], _people_n(people), True)
        html += '<input type="search" class="km-grade-search" placeholder="Search this grade" aria-label="Search '
        html += _html(row['label']) + '" />'
        if oid <= 0:
            html += '<div class="empty-state">Set the ' + _html(row['label']) + ' Org# on the Config tab.</div>'
        else:
            html += '<p class="meta-line"><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
            html += 'Roster involvement #' + str(oid) + '</a>'
            if new_id > 0 and prior_id > 0 and prior_id != new_id:
                html += ' · <a href="/Org/' + str(prior_id) + '" target="_blank" rel="noopener">'
                html += 'Previous #' + str(prior_id) + '</a>'
                html += ' (attendance on dates the roster org did not meet, and last May census)'
            html += '</p>'
            html += _roster_table(people, '', can_write, 'Kids ' + row['label'], False, False)
        html += _vol_card_close()
    if not any_org:
        html += '<div class="empty-state">No class Org#s yet. Add them on the Config tab.</div>'
    return html


def _view_config(cfg):
    html = '<div class="cover-head"><h2>Config</h2>'
    html += '<p class="meta-line">Stored as Special Content Text <code>' + _html(CONFIG_CONTENT_NAME) + '</code>. '
    html += _html(_CONFIG_LOAD_INFO) + '</p></div>'
    html += '<form method="post" action="' + _script_path() + '" class="cfg-form">'
    html += '<input type="hidden" name="view" value="config" />'
    html += '<input type="hidden" name="action" value="save_config" />'
    html += '<div class="vbs-card"><h3>Class involvements</h3>'
    html += '<p class="meta-line">Faith Littles, Kindergarten through 5th grade, and Refuge 6. Put the involvement you use today in Org#. Leave previous Org# at 0 until the new registration form exists. Then put the new involvement in Org# and move today&apos;s number to previous Org#. Attendance on a date uses the roster Org# when that org met, otherwise the previous Org#. Clear previous Org# after about three years, once the comparisons no longer need it. Census last May uses previous Org# when it is set.</p>'
    for _key, cfg_key, prior_key, label, _n in GRADE_SPECS:
        html += _cfg_field(
            cfg, cfg_key, label + ' Org#',
            'Roster. After the new registration form exists, this is that involvement.')
        html += _cfg_field(
            cfg, prior_key, label + ' previous Org#',
            'Older involvement. Leave 0 until the new form exists, then put the old Org# here. Clear after about three years.')
    html += _cfg_field(
        cfg, 'wins_orgid', 'Ministry Win involvement Org#',
        'Where Ministry Win notes are saved. 0 hides a real count until you set it. Not a grade involvement.')
    html += _cfg_field(
        cfg, 'sunday_attendance_orgid', 'Sunday in-person attendance Org#',
        'Same as Student Ministry. FCC default 35 — two Sunday meeting times, head count.')
    html += _cfg_field(
        cfg, 'week_start_dow', 'Week start (0=Mon … 6=Sun)',
        'Default 6 = Sunday. This-week attendance uses this weekday.')
    html += '</div>'
    html += '<div class="vbs-card"><h3>Events (Prog/Div)</h3>'
    html += _cfg_field(cfg, 'event_program_id', 'Next Generation Program Id', 'FCC default 1112 — all Next Gen')
    html += _cfg_field(
        cfg, 'event_division_ids', 'Kids event Division Ids (comma-separated)',
        'Not Student Ministry division 46. Leave blank until you have the Kids event division Id.')
    html += _cfg_field(
        cfg, 'event_date_extra', 'Event date Extra Value name',
        'Not used for When. When uses First/Last meeting dates on the involvement.')
    html += '</div>'
    html += '<div class="vbs-card"><h3>Leader involvements</h3>'
    html += '<p class="meta-line">Two pools. Faith Littles is its own leaders involvement. Kindergarten through Crew 45 and Refuge 6 share the other. On each involvement, create SubGroups Greeters, Supervisors, Teachers, and Shepherds. A person can be in more than one.</p>'
    html += _cfg_field(
        cfg, 'littles_leaders_orgid', 'Faith Littles leaders Org#',
        'Volunteers who serve Faith Littles.')
    html += _cfg_field(
        cfg, 'leaders_orgid', 'Faith Kids leaders Org#',
        'Volunteers for Kindergarten through Crew 45 and Refuge 6.')
    html += _cfg_field(cfg, 'greeters_group_name', 'Greeters SubGroup', 'Default: Greeters')
    html += _cfg_field(cfg, 'supervisors_group_name', 'Supervisors SubGroup', 'Default: Supervisors')
    html += _cfg_field(cfg, 'teachers_group_name', 'Teachers SubGroup', 'Default: Teachers')
    html += _cfg_field(cfg, 'shepherds_group_name', 'Shepherds SubGroup', 'Default: Shepherds')
    html += '</div>'
    html += '<div class="vbs-card"><h3>Keywords &amp; URLs</h3>'
    html += '<p class="meta-line">Each note is the ministry keyword AND one outcome keyword. A decision is not also required to be a story.</p>'
    html += _cfg_field(cfg, 'kw_ministry', 'Ministry keyword (AND)', 'Default: Ministry: Kids. Confirm the TouchPoint keyword name.')
    html += _cfg_field(cfg, 'kw_decision', 'Decision keyword', 'AND with the ministry keyword. Default: Decision to Follow Jesus')
    html += _cfg_field(cfg, 'kw_stories', 'Stories of Transformation keyword', 'AND with the ministry keyword.')
    html += _cfg_field(
        cfg, 'kw_wins', 'Ministry Win keyword',
        'AND with the ministry keyword. Saved on the Ministry Win involvement, not on a child.')
    html += _cfg_field(cfg, 'onboarding_url', 'Volunteer Onboarding URL')
    html += _cfg_field(cfg, 'involvement_dash_url', 'Involvement Dashboard URL')
    html += '</div>'
    html += '<div class="vbs-card"><h3>Ministry comparisons</h3>'
    html += _cfg_field(cfg, 'next_gen_program_id', 'Next Generation Program Id', 'Always 1112 at FCC')
    html += _cfg_field(cfg, 'student_division_id', 'Student Ministry Division Id')
    html += _cfg_field(cfg, 'awana_division_id', 'Awana Division Id')
    html += _cfg_field(cfg, 'volunteer_program_id', 'Volunteer Program Id (serving outside)', 'FCC default 1120')
    html += _cfg_field(
        cfg, 'volunteer_list_orgid', 'Volunteer list Org# (Prospects tile)',
        'FCC default 85 — count of Prospect member type')
    html += _cfg_field(cfg, 'volunteer_extra_orgids', 'Extra volunteer Org#s (comma-separated)')
    html += _cfg_field(cfg, 'view_only_role', 'View Only role name')
    html += _cfg_field(cfg, 'header_logo_url', 'Header logo URL', 'Optional. Shown on the Downriver header.')
    html += '</div>'
    html += '<button type="submit" class="btn-primary">Save config</button>'
    html += '</form>'
    html += _raw_config_block(CONFIG_CONTENT_NAME, _raw_content_text(CONFIG_CONTENT_NAME))
    return html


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


def _view_denied():
    return (
        '<div class="info-banner danger"><strong>No access.</strong> '
        'Need (Staff or Elders) and Next Gen, or Admin.</div>'
    )


def _view_body(view, cfg, can_write):
    if view == 'config':
        return _view_config(cfg)
    return _view_home(cfg, can_write)


def _css():
    ny = BRAND['navy']
    wt = BRAND['white']
    gy = BRAND['gray']
    dg = BRAND['dark-gray']
    ar = BRAND['artisan']
    az = BRAND['azure']
    fo = BRAND['forest']
    vm = BRAND['vermillion']
    return (
        '.sm-root{display:block!important;visibility:visible!important;max-width:1400px;margin:0 auto;'
        'padding:20px;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'
        'background:' + wt + '!important;color:' + ny + '!important;min-height:240px}'
        '.dashboard-header{background:' + ny + ';color:' + wt + '!important;padding:18px 24px 16px;border-radius:12px;'
        'margin:0 auto 12px auto;box-shadow:0 4px 15px rgba(20,40,60,.25);text-align:center;max-width:960px}'
        '.sm-header-hero{text-align:center;margin:0 0 8px 0;line-height:0}'
        '.sm-header-hero img{display:block;margin:0 auto;max-height:110px;max-width:min(92%,720px);'
        'width:auto;height:auto;object-fit:contain}'
        '.dashboard-header h1{margin:0 0 4px;font-size:18px;font-weight:600;color:' + wt + '!important}'
        '.hdr-actions{display:flex;align-items:center;justify-content:center;gap:10px;margin-top:8px;flex-wrap:wrap}'
        '.role-pill{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;'
        'font-weight:600;background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.35)}'
        '.btn-refresh{display:inline-block;padding:4px 12px;border-radius:12px;font-size:12px;font-weight:700;'
        'background:' + wt + ';color:' + ny + '!important;text-decoration:none!important;'
        'border:1px solid rgba(255,255,255,.55)}'
        '.btn-refresh:hover{background:' + gy + '}'
        '.dash-nav{text-align:center;margin:0 0 14px;background:' + wt + ';border:1px solid ' + gy + ';border-radius:10px;'
        'padding:8px 10px;box-shadow:0 1px 4px rgba(20,40,60,.06);position:relative}'
        '.dash-nav-caret{position:absolute;top:4px;right:6px;width:24px;height:24px;padding:0;'
        'display:inline-flex;align-items:center;justify-content:center;'
        'border:1px solid ' + ny + ';background:' + wt + ';border-radius:4px;'
        'color:' + ny + ';cursor:pointer}'
        '.dash-nav.is-collapsed .dash-nav-body{display:none!important}'
        '.dash-nav-body,.dash-nav-segment,.dash-tabs{text-align:center;justify-content:center}'
        '.dash-nav-segment{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 6px;margin:0 0 4px}'
        '.dash-tab{display:inline-block;border:1px solid ' + gy + ';background:' + wt + ';color:' + ny + '!important;padding:4px 10px;'
        'border-radius:6px;font-weight:600;font-size:12px;text-decoration:none!important;margin:1px 2px}'
        '.dash-tab:hover{border-color:' + ny + ';color:' + ny + '!important}'
        '.dash-tab.active{border-color:' + ny + ';background:' + ny + ';color:' + wt + '!important}'
        '.subtabs{margin:0 0 12px}'
        '.demo-subnav{text-align:center;position:sticky;top:0;z-index:6;background:' + wt + ';'
        'padding:8px 10px 10px;margin:0 0 14px;border:1px solid ' + ar + ';border-radius:10px}'
        '.demo-subnav .dash-tab{margin:3px;border-color:' + ar + '}'
        '.demo-subnav .dash-tab:hover{border-color:' + ny + ';color:' + ny + '!important}'
        '.demo-subnav .dash-tab.active{border-color:' + ny + ';background:' + ny + ';color:' + wt + '!important}'
        '.cover-head h2{margin:0 0 4px;color:' + ny + '}'
        '.cover-head-center,.cover-head-center h2,.cover-head-center .meta-line{text-align:center}'
        '.meta-line{color:' + ny + ';opacity:.7;font-size:13px;margin:4px 0 10px}'
        '.stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:0 0 16px}'
        '.stats-grid.compact{grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}'
        '.stats-grid>:only-child{max-width:50%}'
        '.home-row-hero>:only-child,.home-row-att>:only-child,.home-row-events>:only-child,'
        '.home-row-leaders>:only-child,.home-row-fq>:only-child,.home-row-level>:only-child,'
        '.home-row-level-months>:only-child,.home-row-sched>:only-child,.home-row-grades>:only-child,'
        '.sg-unassigned-row>:only-child{max-width:none}'
        '.home-row{margin:0 0 20px}'
        '.home-band{padding:16px 16px 10px;border-radius:12px;margin:0 0 14px}'
        '.home-band .home-row{margin:0 0 8px}'
        '.home-band .vbs-card{margin:0}'
        '.home-band-a{background:' + wt + '}'
        '.home-band-b{background:' + gy + '}'
        '.home-band-navy{background:' + ny + '}'
        '.home-band-navy .cover-head h2,.home-band-navy .home-row-title{color:' + wt + '}'
        '.home-band-navy .meta-line{color:' + wt + ';opacity:.85}'
        '.home-band-navy .stat-card,.home-band-navy a.stat-card{background:' + wt + '!important;color:' + ny + '!important}'
        '.home-band-navy .stat-value,.home-band-navy .stat-label{color:' + ny + '!important}'
        '.home-row-title{margin:0 0 8px;color:' + ny + ';font-size:16px}'
        '.home-row-title-artisan{color:' + ar + ';font-weight:700}'
        '.home-att-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin:0 0 8px}'
        '.home-att-head .home-row-title{margin:0}'
        '.home-att-toggles{display:flex;align-items:center;gap:8px;flex-wrap:wrap}'
        '.home-att-toggles .btn-col-toggle{border-color:' + ar + '}'
        '.home-att-toggles .btn-col-toggle:hover,.home-att-toggles .btn-col-toggle.is-on{border-color:' + ar + '}'
        '#sm-home-attendance:not(.show-cmp) .cmp-delta{display:none!important}'
        '#sm-home-attendance:not(.show-level) .home-pool-grades{display:none!important}'
        '#sm-home-attendance:not(.show-fq) .home-pool-fq{display:none!important}'
        '.home-pool-tabs{display:inline-flex;margin:0 0 14px;border:1px solid ' + ny + ';border-radius:8px;overflow:hidden}'
        '.home-pool-tab{border:none;background:' + wt + ';color:' + ny + ';padding:8px 18px;font-size:14px;font-weight:700;cursor:pointer}'
        '.home-pool-tab + .home-pool-tab{border-left:1px solid ' + ny + '}'
        '.home-pool-tab.is-on{background:' + ny + ';color:' + wt + '}'
        '.home-pool-panel{display:none}'
        '.home-pool-panel.is-on{display:block}'
        '.home-att-grid{display:grid;grid-template-columns:1fr 1fr 1fr 1fr;'
        'grid-template-rows:auto 132px;gap:8px 12px;align-items:stretch;margin:0 0 8px}'
        '.home-att-colhead{min-height:3.2em}'
        '.home-att-cell{display:flex;min-width:0;min-height:0;height:100%}'
        '.home-att-cell .stat-card{flex:1 1 auto;width:100%;height:100%;min-height:0;box-sizing:border-box;'
        'display:flex;flex-direction:column;justify-content:center;overflow:hidden}'
        '.home-att-split{display:flex;flex-direction:column;gap:8px;margin:0 0 8px}'
        '.home-att-split-row{display:grid;grid-template-columns:72px minmax(0,1fr);gap:10px;align-items:stretch}'
        '.home-att-split-label{display:flex;align-items:center;color:' + ar + ';font-size:13px;font-weight:700;line-height:1.15}'
        '.home-att-split-tiles{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px 12px;min-width:0}'
        '.home-att-split .home-att-cell .stat-card{height:72px;min-height:72px;padding:6px 10px}'
        '#sm-home-attendance.show-cmp .home-att-split .home-att-cell .stat-card{height:auto;min-height:72px}'
        '.home-att-split .stat-value{font-size:22px;line-height:1.1}'
        '.home-att-split .stat-label{font-size:11px;margin-top:2px}'
        '.home-att-split .stat-sub{font-size:11px}'
        '.home-pool-fq .stat-card,#sm-home-fq .home-row-fq .stat-card{height:132px;min-height:132px;box-sizing:border-box;'
        'display:flex;flex-direction:column;justify-content:center;overflow:hidden}'
        '.home-row-hero{grid-template-columns:1fr 1fr 1fr 1fr;gap:12px;margin:0 0 20px}'
        '.home-row-att{grid-template-columns:1fr 1fr 1fr 1fr;align-items:end}'
        '.home-row-att .home-month-head{min-height:3.4em}'
        '.home-row-att .stat-card{display:flex;flex-direction:column;justify-content:center;'
        'box-sizing:border-box;height:144px;min-height:144px;overflow:hidden}'
        '.home-sched-list{display:flex;flex-direction:column;gap:16px;margin:0 0 8px}'
        '.home-sched-title{margin:0 0 6px;color:' + ar + ';font-size:16px;font-weight:700}'
        '.home-row-sched{grid-template-columns:1fr 1fr 1fr;align-items:end}'
        '.home-row-sched .home-month-head{min-height:3.4em}'
        '.home-row-sched .stat-card{display:flex;flex-direction:column;justify-content:center;'
        'box-sizing:border-box;height:144px;min-height:144px;overflow:hidden}'
        '.home-sched-pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:4px 0 8px}'
        '.home-sched-title-slim{font-size:13px;margin:0 0 4px}'
        '.home-row-sched-slim{gap:8px}'
        '.home-row-sched-slim .stat-card{height:auto;min-height:0;padding:8px 10px}'
        '.home-row-sched-slim .stat-value{font-size:22px}'
        '.home-row-sched-slim .stat-label,.home-row-sched-slim .stat-sub{font-size:11px}'
        '.home-row-fq-slim .stat-card{padding:8px 10px}'
        '.home-row-fq-slim .stat-value{font-size:20px}'
        '.home-pool-toggle{margin:8px 0 4px;padding-top:12px;border-top:1px solid rgba(0,20,41,.12)}'
        '.home-pool-fq{margin-top:8px}'
        '.home-sunday{max-width:360px;margin:4px 0 12px}'
        '.home-row-fq{grid-template-columns:repeat(4,1fr);margin:12px 0 10px}'
        '.home-reg-title{margin:16px 0 4px;color:' + ar + ';font-size:16px;font-weight:700}'
        '.home-row-fq .stat-label{color:' + ar + ';margin-top:0;margin-bottom:6px}'
        '.home-row-level{grid-template-columns:1fr 1fr;margin:12px 0 10px;gap:16px}'
        '.home-row-grades{grid-template-columns:1fr;margin:12px 0 10px;gap:14px}'
        '.home-level-col{display:flex;flex-direction:column;min-width:0}'
        '.home-row-level-months{grid-template-columns:1fr 1fr 1fr;margin:0;align-items:end}'
        '.home-month-col{display:flex;flex-direction:column;min-width:0}'
        '.home-att-foot{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:4px 0 2px}'
        '.home-att-foot .meta-line{margin:0}'
        '.home-opp{display:flex;flex-direction:column;align-items:flex-end;gap:6px;margin-left:auto}'
        '.home-opp-label{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:' + ar + '}'
        '.home-opp-tiles{display:flex;gap:8px}'
        '.home-month-head{margin:0 0 6px}'
    '.home-month-title{margin:0;color:' + dg + ';font-size:18px;font-weight:700}'
        '.home-month-note{display:block;margin-top:2px;font-size:11px;font-weight:400;font-style:italic;color:' + dg + ';opacity:.65}'
    '.home-level-title{margin:0 0 6px;color:' + ar + ';font-size:18px;font-weight:700}'
        '.home-row-events{grid-template-columns:repeat(4,1fr)}'
        '.demo-row{margin:0 0 16px;width:100%}'
        '.demo-row-caret{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;'
        'border:none;background:transparent;padding:0 0 8px;cursor:default;color:' + ny + ';text-align:left}'
        '.demo-row-title{margin:0;font-size:18px;font-weight:700;color:' + ny + '}'
        '.demo-row-caret i,.sg-caret i{display:none;color:' + ny + ';font-size:13px;line-height:18px;'
        'width:20px;height:20px;box-sizing:border-box;text-align:center;'
        'border:1px solid ' + ny + ';background:' + wt + ';border-radius:4px}'
        '.fq-block{margin:0 0 10px}'
        '.demo-row-caret.fq-caret{justify-content:center;cursor:pointer;padding:4px 0 8px}'
    '.fq-title{margin:0;font-size:16px;font-weight:700;color:' + ar + ';text-align:center}'
        '.demo-row-caret.fq-caret i{display:inline-block;color:' + ny + ';font-size:16px}'
        '.fq-block.is-collapsed .demo-row-body{display:none!important}'
        '.fq-block.is-collapsed .fq-caret i{transform:none}'
        '.fq-block:not(.is-collapsed) .fq-caret i{transform:rotate(180deg)}'
        '.demo-row-body{width:100%}'
        '.demo-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));width:100%;gap:10px;margin:0}'
        '.demo-grid>:only-child{max-width:50%}'
        '.demo-grid .stat-card{text-align:center;min-width:0}'
        '.demo-grid .stat-label{color:' + ar + ';margin-top:0;margin-bottom:6px;word-break:break-word}'
        '.demo-grid .stat-value{color:' + ny + '}'
        '.demo-pie-wrap{display:flex;align-items:center;justify-content:center;gap:20px;flex-wrap:wrap;margin:14px 0 0}'
        '.demo-pie{width:220px;height:220px;max-width:100%}'
        '.demo-pie-legend{list-style:none;margin:0;padding:0;min-width:180px}'
        '.demo-pie-legend li{margin:0 0 6px}'
        '.demo-pie-legend a{display:flex;align-items:center;gap:8px;text-decoration:none!important;color:' + ny + '!important;font-size:12px}'
        '.demo-swatch{width:10px;height:10px;border-radius:2px;flex-shrink:0}'
        '.demo-pie-name{flex:1;font-weight:600}'
        '.demo-pie-n{opacity:.7;white-space:nowrap}'
        '.home-row-leaders{grid-template-columns:repeat(5,1fr)}'
        '.km-grade-search{display:block;width:100%;max-width:320px;margin:0 0 10px;padding:8px 10px;'
        'border:1px solid #E2E5E8;border-radius:8px;font-size:13px;box-sizing:border-box}'
        '.vol-panel-toggle{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}'
        'a.btn-col-toggle{text-decoration:none;display:inline-block}'
        '.sg-unassigned-row{grid-template-columns:minmax(180px,240px);margin:0 0 16px;justify-content:start}'
        '.sg-unassigned-row .stat-card.sg-unassigned-on{border-color:' + ar + ';box-shadow:0 0 0 3px ' + ar + '}'
        '#sm-drill-list{scroll-margin-top:16px;margin-top:28px;padding-top:4px}'
        '#sm-drill-list h3{margin-top:0}'
        '.vol-fold .demo-row-body h3{margin:28px 0 10px;color:' + ny + ';font-size:18px}'
        '.vol-fold .demo-row-body h3:first-child{margin-top:4px}'
        '#sm-home-attendance,#sm-home-milestones,#sm-home-leaders,#sm-home-events,'
        '#sm-filtered-list,#sm-demo-grade,#sm-demo-schools,#sm-demo-birthdays,'
        '#sm-sg-groups,#sm-sg-assign,'
        '#sm-vol-leaders,#sm-vol-coaches,#sm-vol-students,#sm-vol-reach,#sm-vol-campus,'
        '#sm-serving-beyond,#sm-min-missed,#sm-min-census,#sm-min-low,#sm-min-wins{scroll-margin-top:52px}'
        '.stat-card{background:' + wt + ';border:1px solid #E2E5E8;border-radius:10px;padding:12px 14px;box-shadow:0 1px 4px rgba(20,40,60,.04);'
        'text-decoration:none!important;color:inherit!important;display:block}'
        '.stat-card.stat-hero{padding:28px 20px;text-align:center}'
        '.stat-card.stat-hero .stat-value{font-size:52px}'
        '.stat-card.stat-hero .stat-label{font-size:16px;margin-top:8px}'
        '.stat-card:hover{border-color:' + ar + ';box-shadow:0 0 0 3px ' + ar + '}'
        '.stat-value{font-size:28px;font-weight:700;color:' + ny + ';line-height:1.1}'
        '.stat-label{font-size:12px;font-weight:600;color:' + ny + ';margin-top:4px}'
        '.stat-sub{font-size:11px;color:' + ny + ';margin-top:4px}'
        '.stat-sub-note{font-size:10px;opacity:.5;margin-top:2px}'
        '.delta-up{color:' + ny + ';font-weight:700}'
        '.delta-down{color:' + ar + ';font-weight:700}'
        '.delta-flat{color:' + ny + ';opacity:.7;font-weight:600}'
        '.unique-count{color:' + ar + ';font-weight:700;opacity:1}'
        '.vbs-card{background:' + wt + ';border:1px solid #E2E5E8;border-radius:12px;padding:16px;margin:0 0 16px;'
        'box-shadow:0 1px 4px rgba(20,40,60,.04)}'
        '.vbs-card h3{margin:0 0 8px;color:' + ny + ';font-size:18px}'
        '.people-table{width:100%;border-collapse:collapse;font-size:13px}'
        '.people-table th,.people-table td{padding:7px 8px;border-bottom:1px solid ' + gy + ';text-align:left}'
        '.people-table th{background:' + gy + ';color:' + ny + ';font-size:12px}'
        '.people-table .num{text-align:right}'
        '.sm-sort{cursor:pointer}'
        '.people-table a{color:' + ny + ';font-weight:600;text-decoration:none}'
        '.people-table a:hover{text-decoration:underline}'
        '.census-row{cursor:pointer}'
        '.census-row td{padding:0}'
        '.census-row a{display:block;padding:7px 8px;color:' + ny + '!important;font-weight:600;'
        'text-decoration:none!important}'
        '.census-plain{display:block;padding:7px 8px;font-weight:600}'
        '.census-row:hover td{background:' + gy + '}'
        '.census-pct-up{color:' + fo + ';font-weight:700}'
        '.census-pct-down{color:' + vm + ';font-weight:700}'
        '.census-pct-flat{color:' + ny + ';opacity:.7;font-weight:600}'
        '.census-row a .census-pct-up{color:' + fo + '!important}'
        '.census-row a .census-pct-down{color:' + vm + '!important}'
        '.census-row a .census-pct-flat{color:' + ny + '!important}'
        '.table-scroll{overflow-x:auto}'
        '.empty-state{padding:16px;color:' + ny + ';opacity:.65;text-align:center}'
        '.list-actions{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:0 0 8px;flex-wrap:wrap}'
        '.win-section-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:16px 0 8px}'
        '.win-section-head h3,.vol-fold .demo-row-body .win-section-head h3{margin:0}'
        '.win-section-head:first-child{margin-top:0}'
        '.note-field-label{display:block;font-size:12px;font-weight:700;margin:10px 0 4px}'
        '.note-save-hint{margin:6px 0 0;font-size:11px;font-weight:400;font-style:italic;color:' + dg + ';opacity:.65;line-height:1.35}'
        '.note-kind-row{display:flex;flex-wrap:wrap;gap:4px 16px}'
        '.note-body{white-space:pre-wrap;max-width:48em}'
        '#note-org-select,#note-person-select{width:100%;max-width:100%;box-sizing:border-box}'
        '.tag-modal-body textarea{width:100%;min-height:96px;padding:8px;border:1px solid #cbd5e1;border-radius:8px;box-sizing:border-box;font:inherit}'
        '.sm-root .btn-note-add{background:' + gy + ';color:' + ny + '!important}'
        '.sm-root .btn-primary,.sm-root .btn-secondary,.sm-root .btn-tag-add,.sm-root .btn-note-add,.sm-root .btn-tag-confirm{border:none;'
        'border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;font-size:13px;'
        'text-decoration:none!important;display:inline-block}'
        '.sm-root .btn-primary,.sm-root .btn-tag-confirm{background:' + ny + ';color:' + wt + '!important}'
        '.sm-root .btn-secondary{background:' + wt + ';color:' + ny + '!important;border:1px solid #E2E5E8}'
        '.sm-root .btn-tag-add{background:' + gy + ';color:' + ny + '!important}'
        '.icon-btn{color:' + ny + ';font-size:16px;padding:4px}'
        'tr.event-upcoming td:first-child{border-left:3px solid ' + ny + '}'
        'tr.event-upcoming td:first-child a{color:' + ny + '}'
        'tr.event-past{color:' + ny + ';opacity:.5}'
        'tr.event-past a{color:' + ny + '!important}'
        '.info-banner{background:' + gy + ';border:1px solid #E2E5E8;color:' + ny + ';padding:10px 12px;border-radius:8px;margin:0 0 12px}'
        '.info-banner.danger{background:' + wt + ';border-color:' + ar + ';color:' + ar + '}'
        '.filter-bar,.assign-form .filter-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 12px}'
        '.filter-bar input,.filter-bar select,.cfg-field input{padding:8px 10px;border:1px solid #E2E5E8;border-radius:8px;font-size:13px}'
        '.cfg-form .vbs-card{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}'
        '.cfg-form h3{grid-column:1/-1}'
        '.cfg-field{display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:600;color:' + ny + '}'
        '.group-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:0 0 16px}'
        '.group-grid>:only-child{max-width:50%}'
        '.group-card{background:' + wt + ';border:1px solid #E2E5E8;border-radius:10px;padding:12px}'
        '.group-card h3{margin:0 0 4px;color:' + ny + '}'
        '.sg-stack{display:flex;flex-direction:column;gap:12px;margin:0 0 16px}'
        '.sg-block{background:' + wt + ';border:1px solid #E2E5E8;border-radius:12px;padding:14px 16px;'
        'box-shadow:0 1px 4px rgba(20,40,60,.04)}'
        '.sg-block-header{display:flex;align-items:center;gap:12px;flex-wrap:wrap}'
        '.sg-order{display:flex;flex-direction:column;gap:2px;margin:0;flex:0 0 auto}'
        '.sg-order-btn{width:26px;height:20px;padding:0;border:1px solid #E2E5E8;background:' + wt + ';'
        'color:' + ny + ';border-radius:4px;cursor:pointer;line-height:1;font-size:10px}'
        '.sg-order-btn:hover{border-color:' + ny + '}'
        '.sg-order-btn:disabled{opacity:.35;cursor:default}'
        '.sg-caret{display:flex;align-items:center;gap:8px;border:none;background:transparent;padding:0;'
        'cursor:pointer;color:' + ny + ';text-align:left;flex:0 1 auto;width:auto}'
        '.sg-title{margin:0;font-size:18px;font-weight:700;color:' + ny + '}'
        '.sg-caret i{display:inline-block}'
        '.sg-block.is-collapsed .sg-caret i{transform:none}'
        '.sg-block:not(.is-collapsed) .sg-caret i{transform:rotate(180deg)}'
        '.sg-block.is-collapsed .sg-block-body{display:none!important}'
        '.sg-assign-fold,.vol-fold,.sg-section-fold{margin:0 0 16px}'
        '.sg-assign-fold .demo-row-caret,.vol-fold .demo-row-caret,.sg-section-fold .demo-row-caret{'
        'cursor:pointer;padding:4px 0}'
        '.sg-assign-fold .demo-row-caret i,.vol-fold .demo-row-caret i,.sg-section-fold .demo-row-caret i{'
        'display:inline-block}'
        '.sg-assign-fold.is-collapsed .demo-row-body,.vol-fold.is-collapsed .demo-row-body,'
        '.sg-section-fold.is-collapsed .demo-row-body{display:none!important}'
        '.sg-assign-fold.is-collapsed .demo-row-caret i,.vol-fold.is-collapsed .demo-row-caret i,'
        '.sg-section-fold.is-collapsed .demo-row-caret i{transform:none}'
        '.sg-assign-fold:not(.is-collapsed) .demo-row-caret i,'
        '.vol-fold:not(.is-collapsed) .demo-row-caret i,'
        '.sg-section-fold:not(.is-collapsed) .demo-row-caret i{transform:rotate(180deg)}'
        '.vol-fold-head{display:flex;align-items:center;gap:10px;margin:0 0 8px}'
        '.vol-fold.is-collapsed .vol-fold-head{margin-bottom:0}'
        '.vol-fold-count{flex:0 0 auto;min-width:1.4em;font-size:13px;font-weight:600;'
        'color:' + ny + ';opacity:.45;text-align:right;line-height:1}'
        '.vol-fold-head .demo-row-title{flex:0 1 auto}'
        '.vol-fold-head .demo-row-caret{width:auto;flex:0 0 auto;margin-left:auto;padding:0;'
        'justify-content:center}'
        '.sg-stats{display:grid;grid-template-columns:repeat(4,minmax(70px,1fr));gap:8px;flex:1;min-width:220px}'
        '.sg-stat{background:' + gy + ';border-radius:8px;text-align:center;padding:8px 6px}'
        '.sg-stat-n{font-size:20px;font-weight:700;color:' + ny + ';line-height:1.1}'
        '.sg-stat-l{font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:' + ny + ';opacity:.65;margin-top:2px}'
        '.sg-block-body{margin-top:12px}'
        '.sg-leader-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:' + gy + ';'
        'border-radius:8px;padding:8px 12px;margin:0 0 8px;border-left:3px solid ' + ny + '}'
        '.sg-leader-label{font-size:12px;font-weight:700;color:' + ny + ';min-width:64px}'
        '.sg-leader-row a{color:' + ny + ';font-weight:600;text-decoration:none}'
        '.sg-leader-row a:hover{text-decoration:underline}'
        '.sg-block .btn-tag-add{margin-left:auto}'
        '.sg-print-only{display:none}'
        '.sg-col-toolbar{margin:0 0 12px}'
        '.sg-col-actions{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-top:8px}'
        '.sg-col-toggles{display:flex;flex-wrap:wrap;gap:8px;align-items:center}'
        '.btn-print{background:' + ny + ';color:' + wt + '!important;border:none;border-radius:8px;'
        'padding:8px 14px;font-weight:700;cursor:pointer;font-size:13px}'
        '.btn-print:hover{opacity:.92}'
        '.btn-col-toggle{background:' + wt + ';color:' + ny + '!important;border:1px solid #E2E5E8;'
        'border-radius:6px;padding:6px 12px;font-size:13px;font-weight:600;cursor:pointer}'
        '.btn-col-toggle:hover{border-color:' + ny + '}'
        '.btn-col-toggle.is-on{background:' + ny + ';color:' + wt + '!important;border-color:' + ny + '}'
        '.btn-col-toggle-allergy.is-on{background:' + ar + ';color:' + wt + '!important;border-color:' + ar + '}'
        '.sg-print-view:not(.show-allergy) .col-allergy{display:none!important}'
        '.sg-print-view:not(.show-contact) .col-contact{display:none!important}'
        '.sg-print-view.show-allergy th.col-allergy,.sg-print-view.show-allergy td.col-allergy{'
        'background:#fee2e2!important;color:#7f1d1d!important}'
        '.cover-cta{margin:0 0 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}'
        '.vol-prospect-tile{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;'
        'min-width:72px;padding:6px 12px;background:' + wt + ';color:' + ny + '!important;'
        'border:2px solid ' + az + ';border-radius:8px;text-decoration:none!important;line-height:1.1}'
        '.vol-prospect-n{font-size:22px;font-weight:700;color:' + ny + '}'
        '.vol-prospect-l{font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;'
        'color:' + ny + ';margin-top:2px}'
        '.vol-prospect-tile:hover{background:' + gy + '}'
        '.home-opp-tile{min-width:72px;width:72px;min-height:72px;padding:8px 6px;box-sizing:border-box;'
        'border:2px solid ' + ar + '}'
        '.home-opp-tile:hover{background:' + wt + ';border-color:' + ar + '}'
        '.home-opp-tile .vol-prospect-n{display:block;text-align:center}'
        '.home-opp-tile .vol-prospect-n:after{content:"";display:block;width:16px;height:1px;'
        'background:' + dg + ';opacity:.4;margin:4px auto 0}'
        '.home-opp-tile .vol-prospect-l{color:' + dg + '!important;text-align:center;width:100%;'
        'white-space:nowrap;text-transform:none}'
        '.sm-root .tag-modal-overlay{display:none!important;position:fixed;inset:0;background:rgba(20,40,60,.45);'
        'z-index:40;align-items:center;justify-content:center}'
        '.sm-root .tag-modal-overlay.visible{display:flex!important}'
        '.tag-modal{background:#fff;border-radius:12px;max-width:420px;width:90%;padding:0;box-shadow:0 8px 30px rgba(20,40,60,.2)}'
        '.tag-modal-header{background:' + ny + ';color:#fff;padding:12px 16px;border-radius:12px 12px 0 0;font-weight:700}'
        '.tag-modal-body{padding:14px 16px}'
        '.tag-modal-body input[type=text],.tag-modal-body select{width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:8px;box-sizing:border-box}'
        '.tag-source-panel{margin:0 0 10px 24px}'
        '.tag-modal-footer{padding:10px 16px 14px;display:flex;justify-content:flex-end;gap:8px}'
        '.option-row{display:flex;gap:8px;align-items:flex-start;font-size:12px;margin:8px 0;font-weight:500}'
        '@media (max-width:720px){'
        '.sm-root{padding:10px}'
        '.dashboard-header{padding:14px 12px 12px;max-width:100%}'
        '.sm-header-hero img{max-height:72px}'
        '.dashboard-header h1{font-size:15px}'
        '.dash-nav{text-align:center;padding:28px 8px 10px}'
        '.dash-nav-caret{left:50%;right:auto;transform:translateX(-50%);top:4px}'
        '.dash-nav-body,.dash-nav-segment,.dash-tabs{width:100%;text-align:center;justify-content:center}'
        '.dash-tab{margin:3px}'
        '.home-row-hero,.home-row-att,.home-row-sched,.home-row-events,.home-row-leaders,'
        '.home-row-fq,.home-row-level,'
        '.stats-grid,.stats-grid.compact,.demo-grid{grid-template-columns:1fr}'
        '.stats-grid>:only-child,.demo-grid>:only-child{max-width:none}'
        '.home-row-att .stat-card,.home-row-sched .stat-card{height:auto;min-height:128px}'
        '.home-sched-pair{grid-template-columns:1fr}'
        '.home-row-sched-slim .stat-card{min-height:0;height:auto}'
        '.home-att-grid{grid-template-columns:1fr;grid-template-rows:none}'
        '.home-att-colhead-empty{display:none}'
        '.home-att-cell .stat-card{height:132px;min-height:132px}'
        '.home-att-split-row{grid-template-columns:64px minmax(0,1fr);gap:8px}'
        '.home-att-split .home-att-cell .stat-card{height:72px;min-height:72px}'
        '#sm-home-attendance.show-cmp .home-att-split .home-att-cell .stat-card{height:auto;min-height:72px}'
        '.home-sunday{max-width:none}'
        '.stat-card.stat-hero{padding:20px 12px}'
        '.stat-card.stat-hero .stat-value{font-size:40px}'
        '.demo-row-caret{cursor:pointer}'
        '.demo-row-caret i{display:inline-block}'
        '.demo-row.is-collapsed .demo-row-body{display:none!important}'
        '.demo-row.is-collapsed .demo-row-caret i{transform:rotate(180deg)}'
        '.fq-block.is-collapsed .fq-caret i{transform:none}'
        '.fq-block:not(.is-collapsed) .fq-caret i{transform:rotate(180deg)}'
        '.sg-block-header{flex-direction:column;align-items:stretch}'
        '.sg-stats{grid-template-columns:repeat(2,1fr);min-width:0}'
        '.sg-block .btn-tag-add{margin-left:0}'
        '.sg-block.is-collapsed .sg-caret i{transform:none}'
        '.sg-block:not(.is-collapsed) .sg-caret i{transform:rotate(180deg)}'
        '.vol-fold.is-collapsed .demo-row-caret i{transform:none}'
        '.vol-fold:not(.is-collapsed) .demo-row-caret i{transform:rotate(180deg)}'
        '.sg-assign-fold.is-collapsed .demo-row-caret i{transform:none}'
        '.sg-assign-fold:not(.is-collapsed) .demo-row-caret i{transform:rotate(180deg)}'
        '.sg-section-fold.is-collapsed .demo-row-caret i{transform:none}'
        '.sg-section-fold:not(.is-collapsed) .demo-row-caret i{transform:rotate(180deg)}'
        '.group-grid{grid-template-columns:1fr}'
        '.group-grid>:only-child{max-width:none}'
        '.cfg-form .vbs-card{grid-template-columns:1fr}'
        '.filter-bar,.assign-form .filter-bar,.list-actions{flex-direction:column;align-items:stretch}'
        '.filter-bar input,.filter-bar select,.cfg-field input{width:100%;box-sizing:border-box}'
        '.people-table{font-size:12px}'
        '.table-scroll{-webkit-overflow-scrolling:touch}'
        '}'
        '@media print{'
        '@page{size:landscape letter;margin:.75in}'
        '.navbar,.navbar-fixed-top,.breadcrumb,.page-header,.box-header,#header,'
        'header.main-header,.main-header,.sidebar,.main-sidebar,.control-sidebar,footer,.footer{'
        'display:none!important}'
        '.sm-screen-only,.sm-root .dashboard-header,.sm-root .dash-nav,.sm-root .demo-subnav,'
        '.sm-root .tag-modal-overlay,.sg-col-toolbar,.sg-order,.btn-tag-add,.btn-note-add,.list-actions{'
        'display:none!important}'
        '.sg-print-only{display:block!important}'
        '.sg-print-header{font-size:11pt;font-weight:700;color:#000;border-bottom:1px solid #999;'
        'padding:0 0 8px;margin:0 0 12px}'
        '.sg-print-heading{font-size:18pt;font-weight:700;color:#000;margin:0 0 10px}'
        '.sm-root{max-width:none;padding:0;background:#fff!important;color:#000!important}'
        '.vbs-card,.sg-block{box-shadow:none!important;border:1px solid #cbd5e1;background:#fff!important}'
        '.sg-block{page-break-after:always;page-break-inside:avoid;margin:0 0 12px;padding:10px 0}'
        '.sg-block:last-child{page-break-after:auto}'
        '.sg-block-header{display:none!important}'
        '.sg-block.is-collapsed .sg-block-body,.sg-block .sg-block-body{display:block!important}'
        '.sg-assign-fold.is-collapsed .demo-row-body,.vol-fold.is-collapsed .demo-row-body,'
        '.sg-section-fold.is-collapsed .demo-row-body{display:block!important}'
        '.vol-fold-head .demo-row-caret i,.sg-section-fold .demo-row-caret{display:none!important}'
        '.sg-leader-row{background:#fff!important;border-left:2px solid #000;color:#000}'
        '.people-table th,.people-table td{padding:5px 6px!important;font-size:10pt!important;color:#000!important;'
        'border-bottom:1px solid #ccc}'
        '.people-table th{background:#eee!important}'
        '.people-table a{color:#000!important;text-decoration:none!important}'
        '.table-scroll{overflow:visible!important}'
        '.sm-root.sm-print-groups #sm-sg-assign{display:none!important}'
        '.sm-root.sm-print-assign #sm-sg-groups{display:none!important}'
        '.sm-root.sm-print-assign .sg-block{page-break-after:auto}'
        '.sg-print-view:not(.show-allergy) .col-allergy{display:none!important}'
        '.sg-print-view:not(.show-contact) .col-contact{display:none!important}'
        '.sg-print-view.show-allergy th.col-allergy,.sg-print-view.show-allergy td.col-allergy{'
        'background:#fee2e2!important;color:#7f1d1d!important;'
        '-webkit-print-color-adjust:exact;print-color-adjust:exact}'
        '}'
    )


def _page_script():
    path = _script_path()
    return (
        "(function(){try{"
        "var scriptUrl='" + path.replace("'", "\\'") + "';"
        "function $(s,r){return (r||document).querySelector(s);}"
        "function hasClass(el,c){return !!(el&&(' '+el.className+' ').indexOf(' '+c+' ')>=0);}"
        "function addClass(el,c){if(!el||hasClass(el,c))return;el.className=(el.className+' '+c).replace(/^\\s+|\\s+$/g,'');}"
        "function removeClass(el,c){if(!el)return;el.className=(' '+el.className+' ').split(' '+c+' ').join(' ').replace(/\\s+/g,' ').replace(/^\\s+|\\s+$/g,'');}"
        "function initSgColToggles(){var root=document.getElementById('sm-sg-root');if(!root)return;"
        "var KEYA='sm-sg-show-allergy';var KEYC='sm-sg-show-contact';"
        "function apply(col,on){var cls=col==='allergy'?'show-allergy':'show-contact';"
        "if(on)addClass(root,cls);else removeClass(root,cls);"
        "var btns=root.querySelectorAll('.btn-col-toggle[data-col=\"'+col+'\"]');"
        "for(var i=0;i<btns.length;i++){if(on)addClass(btns[i],'is-on');else removeClass(btns[i],'is-on');"
        "btns[i].setAttribute('aria-pressed',on?'true':'false');}}"
        "function read(key){try{return window.localStorage&&localStorage.getItem(key)==='1';}catch(e){return false;}}"
        "function write(key,on){try{if(window.localStorage)localStorage.setItem(key,on?'1':'0');}catch(e){}}"
        "apply('allergy',read(KEYA));apply('contact',read(KEYC));"
        "var toggles=root.querySelectorAll('.btn-col-toggle');"
        "for(var t=0;t<toggles.length;t++){toggles[t].addEventListener('click',function(e){"
        "e.preventDefault();e.stopPropagation();var col=this.getAttribute('data-col')||'';"
        "if(col!=='allergy'&&col!=='contact')return;"
        "var on=!hasClass(root,col==='allergy'?'show-allergy':'show-contact');"
        "apply(col,on);write(col==='allergy'?KEYA:KEYC,on);});}}"
        "function initAttToggles(){var band=document.getElementById('sm-home-attendance');if(!band)return;"
        "var specs=[{att:'cmp',cls:'show-cmp',key:'sm-home-show-cmp'},"
        "{att:'level',cls:'show-level',key:'sm-home-show-level'},"
        "{att:'fq',cls:'show-fq',key:'sm-home-show-fq'}];"
        "function read(key){try{return window.localStorage&&localStorage.getItem(key);}catch(e){return '';}}"
        "function write(key,val){try{if(window.localStorage)localStorage.setItem(key,val);}catch(e){}}"
        "function applyOne(spec,on){if(on)addClass(band,spec.cls);else removeClass(band,spec.cls);"
        "var btns=band.querySelectorAll('.js-att-toggle');"
        "for(var b=0;b<btns.length;b++){if(btns[b].getAttribute('data-att')!==spec.att)continue;"
        "if(on)addClass(btns[b],'is-on');else removeClass(btns[b],'is-on');"
        "btns[b].setAttribute('aria-pressed',on?'true':'false');}}"
        "for(var i=0;i<specs.length;i++){(function(spec){"
        "if(spec.att==='fq')return;"
        "applyOne(spec,read(spec.key)==='1');})(specs[i]);}"
        "function fqSpec(){for(var i=0;i<specs.length;i++){if(specs[i].att==='fq')return specs[i];}return null;}"
        "function fqBoxes(){return band.querySelectorAll('.home-pool-fq');}"
        "function fqReady(){var boxes=fqBoxes();if(!boxes.length)return false;"
        "for(var i=0;i<boxes.length;i++){if(boxes[i].getAttribute('data-loaded')!=='1')return false;}return true;}"
        "function fqNote(text){var boxes=fqBoxes();"
        "for(var i=0;i<boxes.length;i++){boxes[i].innerHTML='';"
        "var p=document.createElement('p');p.className='meta-line';"
        "p.appendChild(document.createTextNode(text));boxes[i].appendChild(p);}}"
        "function loadFq(done){if(fqReady()){done(true);return;}"
        "if(band.getAttribute('data-fq-loading')==='1')return;"
        "band.setAttribute('data-fq-loading','1');"
        "fqNote('Loading fiscal quarters…');"
        "var x=new XMLHttpRequest();x.open('POST',scriptUrl,true);"
        "x.setRequestHeader('Content-Type','application/x-www-form-urlencoded');"
        "x.onreadystatechange=function(){if(x.readyState!==4)return;"
        "band.setAttribute('data-fq-loading','0');"
        "var d=null;try{d=JSON.parse(x.responseText);}catch(e){d=null;}"
        "if(!d||d.error){fqNote((d&&d.error)?d.error:'Fiscal quarters did not load.');done(false);return;}"
        "var boxes=fqBoxes();"
        "for(var i=0;i<boxes.length;i++){var pool=boxes[i].parentNode?boxes[i].parentNode.getAttribute('data-pool'):'';"
        "boxes[i].innerHTML=(pool==='littles'?(d.littles||''):(d.kids||''));"
        "boxes[i].setAttribute('data-loaded','1');}"
        "done(true);};"
        "x.send('ajax=true&action=fq_averages');}"
        "var toggles=band.querySelectorAll('.js-att-toggle');"
        "for(var t=0;t<toggles.length;t++){toggles[t].addEventListener('click',function(e){"
        "e.preventDefault();e.stopPropagation();var att=this.getAttribute('data-att')||'';"
        "for(var s=0;s<specs.length;s++){if(specs[s].att!==att)continue;"
        "var on=!hasClass(band,specs[s].cls);"
        "if(att==='fq'){var spec=fqSpec();if(!spec)return;"
        "if(!on){applyOne(spec,false);return;}"
        "applyOne(spec,true);"
        "loadFq(function(){});return;}"
        "applyOne(specs[s],on);write(specs[s].key,on?'1':'0');}});}"
        "function applyPool(pool){if(pool!=='littles'&&pool!=='kids')pool='kids';"
        "var tabs=band.querySelectorAll('.home-pool-tab');"
        "for(var i=0;i<tabs.length;i++){var on=tabs[i].getAttribute('data-pool')===pool;"
        "if(on)addClass(tabs[i],'is-on');else removeClass(tabs[i],'is-on');"
        "tabs[i].setAttribute('aria-selected',on?'true':'false');}"
        "var panels=band.querySelectorAll('.home-pool-panel');"
        "for(var p=0;p<panels.length;p++){if(panels[p].getAttribute('data-pool')===pool)addClass(panels[p],'is-on');"
        "else removeClass(panels[p],'is-on');}"
        "write('sm-home-pool',pool);}"
        "applyPool(read('sm-home-pool')||'kids');"
        "var ptabs=band.querySelectorAll('.home-pool-tab');"
        "for(var q=0;q<ptabs.length;q++){ptabs[q].addEventListener('click',function(e){"
        "e.preventDefault();e.stopPropagation();applyPool(this.getAttribute('data-pool')||'kids');});}}"
        "function printSg(which){var root=document.querySelector('.sm-root');"
        "if(!root){window.print();return;}"
        "removeClass(root,'sm-print-groups');removeClass(root,'sm-print-assign');"
        "addClass(root,which==='assign'?'sm-print-assign':'sm-print-groups');"
        "var blocks=document.querySelectorAll('.sg-block');"
        "for(var i=0;i<blocks.length;i++)removeClass(blocks[i],'is-collapsed');"
        "setTimeout(function(){window.print();},50);}"
        "if(window.addEventListener)window.addEventListener('afterprint',function(){"
        "var root=document.querySelector('.sm-root');if(!root)return;"
        "removeClass(root,'sm-print-groups');removeClass(root,'sm-print-assign');});"
        "var pending=[];"
        "function parseIds(csv){var o=[],s={};String(csv||'').split(',').forEach(function(x){var n=parseInt(x,10);if(n>0&&!s[n]){s[n]=1;o.push(n);}});return o;}"
        "function tagSource(){var r=document.querySelector('input[name=tag-source]:checked');return r?r.value:'new';}"
        "function syncTagSource(){var src=tagSource();var ew=$('#tag-existing-wrap');var nw=$('#tag-new-wrap');"
        "if(ew)ew.style.display=src==='existing'?'block':'none';if(nw)nw.style.display=src==='new'?'block':'none';}"
        "function setTagSource(v){var radios=document.querySelectorAll('input[name=tag-source]');"
        "for(var i=0;i<radios.length;i++)radios[i].checked=(radios[i].value===v);syncTagSource();}"
        "function openTag(ids,sug){pending=ids||[];if(!pending.length){alert('No people in this list.');return;}"
        "var c=$('#tag-modal-count');if(c)c.textContent=pending.length+' people will be added.';"
        "var i=$('#tag-name-input');if(i)i.value=sug||'';"
        "var sel=$('#tag-existing-select');var matched=false;"
        "if(sel&&sug){var sl=String(sug).toLowerCase();for(var oi=0;oi<sel.options.length;oi++){"
        "if(String(sel.options[oi].value||'').toLowerCase()===sl){sel.selectedIndex=oi;matched=true;break;}}}"
        "if(sel&&!matched)sel.selectedIndex=0;"
        "if(matched)setTagSource('existing');else setTagSource('new');"
        "var o=$('#tag-modal-overlay');if(o)addClass(o,'visible');"
        "if(matched&&sel)try{sel.focus();}catch(e0){}else if(i)try{i.focus();}catch(e1){}}"
        "function closeTag(){var o=$('#tag-modal-overlay');if(o)removeClass(o,'visible');pending=[];}"
        "function submitTag(){var name='';"
        "if(tagSource()==='existing'){var sel=$('#tag-existing-select');name=sel?String(sel.value||'').replace(/^\\s+|\\s+$/g,''):'';"
        "if(!name){alert('Choose a tag.');return;}}"
        "else{var i=$('#tag-name-input');name=i?String(i.value||'').replace(/^\\s+|\\s+$/g,''):'';"
        "if(!name){alert('Enter a tag name.');return;}}"
        "if(!pending.length){alert('No people.');return;}"
        "var mode=$('input[name=tag-mode]:checked');var clear=mode&&mode.value==='clear';"
        "var openEl=$('#tag-open-when-done');var openDone=openEl?!!openEl.checked:true;"
        "var ids=pending.join(',');closeTag();"
        "var body='ajax=true&action=add_to_tag&people_ids='+encodeURIComponent(ids)+'&tag_name='+encodeURIComponent(name)+'&clear_first='+(clear?'1':'0');"
        "var x=new XMLHttpRequest();x.open('POST',scriptUrl,true);x.setRequestHeader('Content-Type','application/x-www-form-urlencoded');"
        "x.onreadystatechange=function(){if(x.readyState!==4)return;var d=null;try{d=JSON.parse(x.responseText);}catch(e){alert('Tag failed.');return;}"
        "if(d&&d.error){alert(d.error);return;}if(openDone&&d&&d.tag_url)window.open(d.tag_url,'_blank','noopener');else alert((d&&d.count?d.count:0)+' added.');};"
        "x.send(body);}"
        "function noteKind(){var radios=document.querySelectorAll('input[name=note-kind]');"
        "for(var i=0;i<radios.length;i++){if(radios[i].checked)return radios[i].value;}return 'story';}"
        "function setNoteKind(kind){if(kind!=='decision'&&kind!=='win')kind='story';"
        "var radios=document.querySelectorAll('input[name=note-kind]');"
        "for(var i=0;i<radios.length;i++)radios[i].checked=(radios[i].value===kind);syncNoteKind();}"
        "function syncNoteKind(){var kind=noteKind();var isWin=kind==='win';"
        "var pf=$('#note-person-fields');var of=$('#note-org-fields');"
        "if(pf)pf.style.display=isWin?'none':'block';if(of)of.style.display=isWin?'block':'none';"
        "var hint=$('#note-kind-hint');var overlay=$('#note-modal-overlay');"
        "if(hint&&overlay){hint.textContent=isWin"
        "?(overlay.getAttribute('data-hint-win')||'')"
        ":(overlay.getAttribute('data-hint-story')||'');}}"
        "function filterNotePeople(){var q=$('#note-person-q');q=q?String(q.value||'').toLowerCase():'';"
        "var sel=$('#note-person-select');if(!sel)return;var opts=sel.options;"
        "for(var i=1;i<opts.length;i++){var t=String(opts[i].text||'').toLowerCase();"
        "var hide=!!(q&&t.indexOf(q)<0);opts[i].disabled=hide;opts[i].hidden=hide;}}"
        "function openNote(kind){setNoteKind(kind||'story');var q=$('#note-person-q');if(q)q.value='';"
        "filterNotePeople();var sel=$('#note-person-select');if(sel)sel.selectedIndex=0;"
        "var pid=$('#note-people-id');if(pid)pid.value='';var tx=$('#note-text');if(tx)tx.value='';"
        "var o=$('#note-modal-overlay');if(o)addClass(o,'visible');"
        "if(kind==='win'){if(tx)try{tx.focus();}catch(e2){}}"
        "else if(q)try{q.focus();}catch(e0){}}"
        "function closeNote(){var o=$('#note-modal-overlay');if(o)removeClass(o,'visible');}"
        "function submitNote(){var kind=noteKind();"
        "var tx=$('#note-text');var note=tx?String(tx.value||'').replace(/^\\s+|\\s+$/g,''):'';"
        "if(!note){alert('Enter a note.');return;}"
        "var pid=0;var oid=0;"
        "if(kind==='win'){var os=$('#note-org-select');oid=os?parseInt(os.value||'0',10):0;"
        "if(!(oid>0)){alert('Set the Ministry Win involvement Org# on Config.');return;}}"
        "else{var sel=$('#note-person-select');pid=sel?parseInt(sel.value||'0',10):0;"
        "if(!(pid>0)){var raw=$('#note-people-id');pid=raw?parseInt(String(raw.value||'').replace(/^\\s+|\\s+$/g,''),10):0;}"
        "if(!(pid>0)){alert('Choose a child or enter a People #.');return;}}"
        "closeNote();"
        "var body='ajax=true&action=add_win_note&people_id='+encodeURIComponent(String(pid))"
        "+'&org_id='+encodeURIComponent(String(oid))"
        "+'&kind='+encodeURIComponent(kind)+'&note_text='+encodeURIComponent(note);"
        "var x=new XMLHttpRequest();x.open('POST',scriptUrl,true);x.setRequestHeader('Content-Type','application/x-www-form-urlencoded');"
        "x.onreadystatechange=function(){if(x.readyState!==4)return;var d=null;try{d=JSON.parse(x.responseText);}catch(e){alert('Note failed.');return;}"
        "if(d&&d.error){alert(d.error);return;}"
        "var root=document.querySelector('.sm-root');var view='ministry';"
        "if(root&&root.className){var m=(' '+root.className+' ').match(/ sm-view-([a-z]+) /);if(m)view=m[1];}"
        "var hash=view==='ministry'?'#sm-min-wins':(window.location.hash||'');"
        "window.location=scriptUrl+'?view='+encodeURIComponent(view)+'&msg='+encodeURIComponent('Note added.')+hash;"
        "};x.send(body);}"
        "document.addEventListener('click',function(e){var t=e.target;"
        "var order=t;while(order&&order!==document){if(order.className&&(' '+order.className+' ').indexOf(' sg-order ')>=0)return;order=order.parentNode;}"
        "var bar=t;while(bar&&bar!==document){if(bar.className&&(' '+bar.className+' ').indexOf(' sg-col-toolbar ')>=0){"
        "var btn=t;while(btn&&btn!==bar){if(btn.className&&(' '+btn.className+' ').indexOf(' btn-print ')>=0){"
        "e.preventDefault();printSg(btn.getAttribute('data-print')||'groups');return;}btn=btn.parentNode;}"
        "return;}bar=bar.parentNode;}"
        "while(t&&t!==document){if(t.className&&(' '+t.className+' ').indexOf(' btn-tag-add ')>=0){e.preventDefault();openTag(parseIds(t.getAttribute('data-people-ids')),t.getAttribute('data-tag-suggest')||'');return;}"
        "if(t.className&&(' '+t.className+' ').indexOf(' btn-note-add ')>=0){e.preventDefault();e.stopPropagation();openNote(t.getAttribute('data-note-kind')||'story');return;}"
        "if(t.id==='btn-tag-cancel'){e.preventDefault();closeTag();return;}"
        "if(t.id==='btn-tag-confirm'){e.preventDefault();submitTag();return;}"
        "if(t.id==='btn-note-cancel'){e.preventDefault();closeNote();return;}"
        "if(t.id==='btn-note-confirm'){e.preventDefault();submitNote();return;}"
        "if(t.id==='sm-nav-caret'){e.preventDefault();var n=document.getElementById('sm-dash-nav');if(n){if((' '+n.className+' ').indexOf(' is-collapsed ')>=0)removeClass(n,'is-collapsed');else addClass(n,'is-collapsed');}return;}"
        "if(t.className&&((' '+t.className+' ').indexOf(' demo-row-caret ')>=0||(' '+t.className+' ').indexOf(' sg-block-header ')>=0||(' '+t.className+' ').indexOf(' sg-stat ')>=0||(' '+t.className+' ').indexOf(' sg-title ')>=0)){e.preventDefault();var row=t;"
        "while(row&&row!==document){if(row.className&&(' '+row.className+' ').indexOf(' demo-row ')>=0){if((' '+row.className+' ').indexOf(' is-collapsed ')>=0)removeClass(row,'is-collapsed');else addClass(row,'is-collapsed');"
        "var exp=(' '+row.className+' ').indexOf(' is-collapsed ')<0;var caret=row.querySelector?row.querySelector('.demo-row-caret'):null;if(caret)caret.setAttribute('aria-expanded',exp?'true':'false');return;}row=row.parentNode;}return;}"
        "if(t.className&&(' '+t.className+' ').indexOf(' demo-jump ')>=0){"
        "var href0=String(t.getAttribute('href')||'');if(href0.charAt(0)!=='#')return;"
        "e.preventDefault();var hid=href0.replace(/^#/,'');"
        "var el=document.getElementById(hid);if(el){var row=el;"
        "while(row&&row!==document){if(row.className&&(' '+row.className+' ').indexOf(' demo-row ')>=0){removeClass(row,'is-collapsed');break;}row=row.parentNode;}"
        "var nested=el.querySelectorAll?el.querySelectorAll('.demo-row'):[];"
        "if(hid==='sm-demo-grade'){for(var ni=0;ni<nested.length;ni++)removeClass(nested[ni],'is-collapsed');}"
        "var jumps=document.querySelectorAll('.demo-jump');for(var ji=0;ji<jumps.length;ji++){"
        "if((jumps[ji].getAttribute('href')||'').replace(/^#/,'')===hid)addClass(jumps[ji],'active');else removeClass(jumps[ji],'active');}"
        "jumpTo(hid);}return;}"
        "if(t.className&&(' '+t.className+' ').indexOf(' sm-sort ')>=0){e.preventDefault();sortTable(t);return;}"
        "t=t.parentNode;}});"
        "var nq=document.getElementById('note-person-q');if(nq)nq.addEventListener('input',filterNotePeople);"
        "document.addEventListener('change',function(e){if(e.target&&e.target.name==='note-kind'){syncNoteKind();return;}"
        "if(e.target&&e.target.name==='tag-source'){syncTagSource();return;}"
        "if(e.target&&e.target.className&&e.target.className.indexOf('sm-check-all')>=0){"
        "var on=!!e.target.checked;var tbl=e.target.closest?e.target.closest('table'):null;if(!tbl)return;"
        "var boxes=tbl.querySelectorAll('.sm-row-check');for(var i=0;i<boxes.length;i++)boxes[i].checked=on;}});"
        "function sortTable(th){var table=th.parentNode;while(table&&table.tagName!=='TABLE')table=table.parentNode;"
        "if(!table)return;var idx=th.cellIndex;var kind=th.getAttribute('data-sort')||'text';"
        "var rows=Array.prototype.slice.call(table.tBodies[0].rows);"
        "var dir=th.getAttribute('data-dir')==='asc'?'desc':'asc';"
        "var heads=table.tHead?table.tHead.rows[0].cells:[];for(var i=0;i<heads.length;i++)heads[i].removeAttribute('data-dir');"
        "th.setAttribute('data-dir',dir);"
        "rows.sort(function(a,b){var ta=(a.cells[idx]?a.cells[idx].textContent:'').replace(/^\\s+|\\s+$/g,'');"
        "var tb=(b.cells[idx]?b.cells[idx].textContent:'').replace(/^\\s+|\\s+$/g,'');"
        "if(kind==='num'){var na=parseFloat(ta)||0,nb=parseFloat(tb)||0;return dir==='asc'?na-nb:nb-na;}"
        "ta=ta.toLowerCase();tb=tb.toLowerCase();if(ta<tb)return dir==='asc'?-1:1;if(ta>tb)return dir==='asc'?1:-1;return 0;});"
        "var tbod=table.tBodies[0];for(var j=0;j<rows.length;j++)tbod.appendChild(rows[j]);}"
        "function jumpTo(id){if(!id)return;var el=document.getElementById(id);if(!el)return;"
        "var row=el;while(row&&row!==document){if(row.className&&(' '+row.className+' ').indexOf(' demo-row ')>=0){"
        "removeClass(row,'is-collapsed');var caret=row.querySelector?row.querySelector('.demo-row-caret'):null;"
        "if(caret)caret.setAttribute('aria-expanded','true');}row=row.parentNode;}"
        "setTimeout(function(){try{el.scrollIntoView({behavior:'smooth',block:'start'});}catch(e3){el.scrollIntoView(true);}},80);}"
        "var sec='';var qs='';try{qs=window.location.search||'';var m=qs.match(/[?&]section=([^&]+)/);if(m)sec=decodeURIComponent(m[1]);}catch(e2){}"
        "if(!sec&&window.location.hash)sec=String(window.location.hash).replace(/^#/,'');"
        "if(sec==='serving')sec='sm-serving-beyond';"
        "if(!sec){try{if(/[?&]drill=/.test(qs))sec='sm-drill-list';"
        "else if(/[?&]view=volunteers/.test(qs)){var lm=qs.match(/[?&]list=([^&]+)/);var lk=lm?decodeURIComponent(lm[1]):'';"
        "if(lk==='assistants'||lk==='shepherds')sec='sm-vol-shepherds';"
        "else if(lk==='greeters')sec='sm-vol-greeters';"
        "else if(lk==='supervisors')sec='sm-vol-supervisors';"
        "else if(lk==='untagged'||lk==='other')sec='sm-vol-untagged';"
        "else if(lk==='serving')sec='sm-serving-beyond';"
        "else if(lk==='teachers')sec='sm-vol-teachers';}"
        "else if(/[?&](grade|gender|school|q)=/.test(qs)&&/[?&]view=demographics/.test(qs))sec='sm-filtered-list';"
        "else if(/[?&]view=groups/.test(qs)&&/[?&](grade|gender|q|section|ungrouped)=/.test(qs))sec='sm-sg-assign';}catch(e4){}}"
        "document.addEventListener('input',function(e){var t=e.target;"
        "if(!t||!t.className||(' '+t.className+' ').indexOf(' km-grade-search ')<0)return;"
        "var card=t;while(card&&card!==document){"
        "if(card.className&&(' '+card.className+' ').indexOf(' vol-fold ')>=0)break;card=card.parentNode;}"
        "if(!card||card===document)return;"
        "var q=String(t.value||'').replace(/^\\s+|\\s+$/g,'').toLowerCase();"
        "var rows=card.querySelectorAll('tbody tr');"
        "for(var i=0;i<rows.length;i++){var text=String(rows[i].textContent||'').toLowerCase();"
        "rows[i].style.display=(!q||text.indexOf(q)>=0)?'':'none';}});"
        "initSgColToggles();"
        "initAttToggles();"
        "jumpTo(sec);"
        "}catch(err){}}"
        ")();"
    )


def _page(view, cfg, msg, can_write, can_admin, can_access):
    try:
        if not can_access:
            body = _view_denied()
        else:
            body = _view_body(view, cfg, can_write)
    except Exception, ex:
        detail = _html(_ex_msg(ex))
        if can_admin:
            detail += '\n' + _html(traceback.format_exc())
        body = (
            '<div class="info-banner danger"><strong>View error (' + _html(view) + ')</strong>'
            '<pre style="white-space:pre-wrap">' + detail + '</pre></div>'
        )
    alert = ''
    if msg:
        alert = '<div class="info-banner">' + _html(msg) + '</div>'
    if _LOAD_WARNINGS:
        alert += '<div class="info-banner danger"><strong>Data load warning</strong><ul>'
        for w in _LOAD_WARNINGS:
            alert += '<li>' + _html(w) + '</li>'
        alert += '</ul></div>'
    if can_admin:
        role_label = 'Admin'
    elif can_write:
        role_label = 'Ministry leader'
    elif can_access:
        role_label = 'View only'
    else:
        role_label = 'No access'
    html = '<style type="text/css">' + _css() + '</style>'
    html += '<div class="sm-root sm-view-' + _html(view) + '">'
    html += _tag_modal_html()
    if can_write and _note_modal_for(view):
        html += _note_modal_html(cfg)
    html += '<div class="dashboard-header">'
    html += _header_hero_html(cfg)
    html += '<h1>' + _html(APP_TITLE) + '</h1>'
    html += '<div class="hdr-actions">'
    html += '<div class="role-pill">' + role_label + '</div>'
    html += _refresh_button(view)
    html += '</div></div>'
    html += _nav(view, can_admin)
    html += alert
    html += '<div class="sm-main">' + body + '</div></div>'
    try:
        model.Script = _page_script()
    except:
        pass
    return html


def main():
    model.Title = APP_TITLE
    model.Header = APP_TITLE
    model.Styles = ''
    cfg = _load_config()
    can_admin = _is_admin()
    can_access = _can_access(cfg)
    can_write = _can_write(cfg)
    view = _resolve_view(cfg)
    msg = _form_val('msg', '')

    is_ajax = _s(_form_val('ajax')).lower() == 'true'
    if is_ajax:
        action = _form_val('action')
        if action == 'add_to_tag':
            if not can_write:
                _json_out({'error': 'View only.'})
            else:
                try:
                    _json_out(_add_people_to_tag(
                        _form_val('people_ids'),
                        _form_val('tag_name'),
                        _form_val('clear_first'),
                    ))
                except Exception, ex:
                    _json_out({'error': _ex_msg(ex)})
        elif action == 'fq_averages':
            if not can_access:
                _json_out({'error': 'No access.'})
            else:
                try:
                    _json_out(_fq_averages_payload(cfg))
                except Exception, ex:
                    _json_out({'error': _ex_msg(ex)})
        elif action == 'add_win_note':
            if not can_write:
                _json_out({'error': 'View only.'})
            else:
                try:
                    _json_out(_add_win_note(
                        cfg,
                        _form_val('people_id'),
                        _form_val('kind'),
                        _form_val('note_text'),
                        _form_val('org_id'),
                    ))
                except Exception, ex:
                    _json_out({'error': _ex_msg(ex)})
        else:
            _json_out({'error': 'Unknown action'})
        return

    if model.HttpMethod == 'post':
        action = _form_val('action')
        message = 'Unknown action.'
        view = _resolve_view(cfg)
        if action == 'save_config':
            ok, message = _save_config_from_form(cfg)
            view = 'config'
        elif action in ('sg_create', 'sg_up', 'sg_down', 'sg_add', 'sg_move', 'sg_remove'):
            message = 'Grades are involvements. SubGroup assign is not used on this dashboard.'
            view = 'grades'
        elif action == 'add_to_tag':
            if not can_write:
                message = 'You do not have permission to tag people.'
            else:
                result = _add_people_to_tag(
                    _form_val('people_ids'), _form_val('tag_name'), _form_val('clear_first'))
                if result.get('error'):
                    message = result['error']
                else:
                    message = str(result.get('count', 0)) + ' people tagged.'
        _redirect(message, view)
        return

    _show(_page(view, cfg, msg, can_write, can_admin, can_access))


try:
    main()
except Exception, ex:
    detail = _html(_ex_msg(ex))
    if _is_admin():
        detail += '\n' + _html(traceback.format_exc())
    err = (
        '<div style="background:#FFFFFF;border:2px solid #E52300;color:#E52300;padding:16px;margin:12px;'
        'border-radius:8px;font-family:sans-serif"><strong>Kids Ministry Central error</strong>'
        '<pre style="white-space:pre-wrap">' + detail + '</pre></div>'
    )
    try:
        _show(err)
    except:
        print err
