#Roles=Access
# Script: KidsMinistryHome.py
# Purpose: Small Faith Kids home page. Attendance for Faith Littles and
#   Faith Kids from Meetings: recorded attends, or head count when that
#   number is entered. This week, this month, and last month,
#   split into 9:00 AM and 11:00 AM. Config edits the class Org#s.
#   Replaces the long KidsMinistryCentral script on the server so opening
#   the page does not scan Attend or hold the TouchPoint session.
# Author: Jake Pierson
# Date: 2026-12-16
#
# Install: Special Content -> Python Scripts.
#   Paste over KidsMinistryCentral so /PyScriptForm/KidsMinistryCentral
#   runs this file. Or save it as KidsMinistryHome and open that name.
# Config: Special Content -> Text -> KidsMinistryCentralConfig
#   Saving updates class Org#s, week start, and the header logo URL.
#   Other saved settings stay.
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

BRAND = {
    'black-pearl': '#001429',
    'downriver': '#012B58',
    'azure': '#019CFF',
    'hawkes': '#CCEBFF',
    'gray': '#F0F0F0',
    'forest': '#005C3B',
    'vermillion': '#E52300',
    'crusta': '#FF7941',
    'white': '#FFFFFF',
}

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
    if _is_admin():
        return True
    staff = _in_role('Staff') or _in_role('Elders')
    return staff and _in_role('Next Gen')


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


def _card(value, label, sub):
    html = '<div class="tile"><div class="val">' + _html(value) + '</div>'
    html += '<div class="lbl">' + _html(label) + '</div>'
    html += '<div class="sub">' + _html(sub) + '</div></div>'
    return html


def _pool_html(title, pool_key, slots, windows, dow, on):
    week, month_avg, month_n, last_avg, last_n = _metrics(slots, windows, dow)
    month_val, month_sub = _fmt_avg(month_avg, month_n)
    last_val, last_sub = _fmt_avg(last_avg, last_n)
    cls = 'pool'
    if on:
        cls += ' is-on'
    html = '<div class="' + cls + '" data-pool="' + pool_key + '">'
    html += '<h2>' + _html(title) + '</h2>'
    html += '<div class="tiles">'
    html += _card(_fmt_count(week), 'This week', 'Both services')
    html += _card(month_val, windows['month_name'], month_sub + ' weekly avg')
    html += _card(last_val, windows['last_name'], last_sub + ' weekly avg')
    html += '</div>'
    for hour, label in ((9, '9:00 AM'), (11, '11:00 AM')):
        w, ma, mn, la, ln = _service_metrics(slots, windows, dow, hour)
        mv, ms = _fmt_avg(ma, mn)
        lv, ls = _fmt_avg(la, ln)
        html += '<div class="svc"><div class="svc-name">' + label + '</div><div class="tiles">'
        html += _card(_fmt_count(w), 'This week', 'Attendance')
        html += _card(mv, windows['month_name'], ms)
        html += _card(lv, windows['last_name'], ls)
        html += '</div></div>'
    html += '</div>'
    return html


def _home(cfg):
    grades = _grade_rows(cfg)
    org_ids = []
    seen = {}
    for g in grades:
        for n in (g['org_id'], g['prior_id']):
            if n > 0 and n not in seen:
                seen[n] = True
                org_ids.append(n)
    dow = _cfg_i(cfg, 'week_start_dow')
    if dow < 0 or dow > 6:
        dow = 6
    windows = _windows(_today(), dow)
    warn = ''
    raw = {}
    if not org_ids:
        warn = 'Set the class Org#s on Config.'
    else:
        try:
            raw = _index_meetings(_meeting_rows(org_ids, windows['fetch'], windows['end']))
        except Exception, ex:
            warn = 'Meetings did not load. ' + _ex_msg(ex)
    slots = _grade_slots(grades, raw)
    littles = _pool_slots(slots, ('fl',))
    kid_keys = []
    for g in grades:
        if g['key'] != 'fl':
            kid_keys.append(g['key'])
    kids = _pool_slots(slots, kid_keys)
    html = '<div class="cover-head"><h2>Metrics &amp; Performance</h2>'
    html += '<p class="meta-line">Ministry year ' + _html(_fy_range_label()) + '</p></div>'
    html += _dead_nav(
        (('Attendance', True), ('Milestones', False), ('Leadership', False), ('Events', False)),
        'Home sections',
        True,
    )
    html += '<div class="band">'
    html += '<div class="tabs" role="tablist">'
    html += '<button type="button" class="tab" data-pool="littles">Faith Littles</button>'
    html += '<button type="button" class="tab is-on" data-pool="kids">Faith Kids</button>'
    html += '</div>'
    if warn:
        html += '<p class="warn">' + _html(warn) + '</p>'
    html += _pool_html('Faith Littles', 'littles', littles, windows, dow, False)
    html += _pool_html('Faith Kids', 'kids', kids, windows, dow, True)
    html += '</div>'
    return html


def _cfg_field(cfg, key, label, hint):
    html = '<label class="field">' + _html(label)
    html += '<input type="text" name="' + _html(key) + '" value="' + _html(_s(cfg.get(key))) + '" />'
    html += '<span>' + _html(hint) + '</span></label>'
    return html


def _config_form(cfg):
    html = '<form method="post" action="' + _script_path() + '" class="cfg">'
    html += '<input type="hidden" name="view" value="config" />'
    html += '<input type="hidden" name="action" value="save_config" />'
    logo = _logo_url(cfg)
    html += '<div class="card"><h2>Header logo</h2>'
    html += '<label class="field field-wide">Header logo URL'
    html += '<input type="text" name="header_logo_url" value="' + _html(logo) + '" />'
    html += '<span>Image address on the header. Clear it and save to use the Kids Ministries logo.</span></label>'
    if logo:
        html += '<div class="logo-preview"><img src="' + _html(logo) + '" alt="Header logo" /></div>'
    html += '<h2>Class involvements</h2>'
    html += '<p class="note">Org# is the roster. Previous Org# is the older involvement. '
    html += 'Leave previous at 0 when there is not one. A date uses the roster org when that org met.</p>'
    for _key, org_key, prior_key, label in GRADE_SPECS:
        html += '<div class="grade-row">'
        html += '<div class="grade-name">' + _html(label) + '</div>'
        html += _cfg_field(cfg, org_key, 'Org#', 'Roster involvement')
        html += _cfg_field(cfg, prior_key, 'Previous Org#', 'Older involvement, or 0')
        html += '</div>'
    html += _cfg_field(
        cfg, 'week_start_dow', 'Week starts on',
        '0 = Monday through 6 = Sunday. FCC default is 6.')
    html += '<button type="submit" class="btn">Save config</button>'
    html += '</div></form>'
    return html


def _css():
    c = BRAND
    return (
        '.km,.km *{box-sizing:border-box}'
        '.km{display:block!important;visibility:visible!important;min-height:240px;'
        'max-width:1400px;margin:0 auto;padding:20px;'
        'padding-left:max(20px, env(safe-area-inset-left));'
        'padding-right:max(20px, env(safe-area-inset-right));'
        'font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'
        'background:' + c['white'] + ';color:' + c['black-pearl'] + ';'
        '-webkit-text-size-adjust:100%}'
        '.dashboard-header{background:' + c['downriver'] + ';color:' + c['white'] + ';'
        'padding:18px 24px 16px;border-radius:12px;margin:0 auto 12px;text-align:center;max-width:960px}'
        '.sm-header-hero{text-align:center;margin:0 0 8px;line-height:0}'
        '.sm-header-hero img{display:block;margin:0 auto;max-height:110px;max-width:min(92%,720px);'
        'width:auto;height:auto;object-fit:contain}'
        '.dashboard-header h1{margin:0;font-size:18px;font-weight:600;color:' + c['white'] + '}'
        '.hdr-actions{display:flex;align-items:center;justify-content:center;gap:10px;margin-top:8px;flex-wrap:wrap}'
        '.role-pill{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:600;'
        'background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.35)}'
        '.btn-refresh{display:inline-flex;align-items:center;min-height:28px;padding:4px 12px;border-radius:12px;'
        'font-size:12px;font-weight:700;background:' + c['white'] + ';color:' + c['downriver'] + ';'
        'text-decoration:none;border:1px solid rgba(255,255,255,.55)}'
        '.dash-nav{text-align:center;margin:0 0 14px;background:' + c['white'] + ';'
        'border:1px solid rgba(0,20,41,.12);border-radius:10px;padding:8px 10px;position:relative}'
        '.dash-nav-caret{position:absolute;top:4px;right:6px;width:28px;height:28px;padding:0;'
        'display:inline-flex;align-items:center;justify-content:center;border:1px solid ' + c['downriver'] + ';'
        'background:' + c['white'] + ';border-radius:4px;color:' + c['downriver'] + ';cursor:pointer}'
        '.dash-nav.is-collapsed .dash-nav-body{display:none}'
        '.dash-nav-segment{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 6px;margin:0 0 4px}'
        '.dash-tab{display:inline-block;border:1px solid rgba(0,20,41,.15);background:' + c['white'] + ';'
        'color:' + c['downriver'] + ';padding:6px 12px;min-height:32px;border-radius:6px;font-weight:600;'
        'font-size:12px;text-decoration:none;margin:1px 2px;cursor:default;font-family:inherit}'
        'a.dash-tab{cursor:pointer}'
        '.dash-tab.active{border-color:' + c['downriver'] + ';background:' + c['downriver'] + ';color:' + c['white'] + '}'
        '.cover-head{text-align:center}'
        '.cover-head h2{margin:8px 0 4px;color:' + c['downriver'] + ';font-weight:500;font-size:28px}'
        '.meta-line{color:' + c['black-pearl'] + ';opacity:.7;font-size:13px;margin:4px 0 10px}'
        '.demo-subnav{text-align:center;padding:8px 10px 10px;margin:0 0 14px;'
        'border:1px solid ' + c['crusta'] + ';border-radius:10px}'
        '.demo-subnav .dash-tab{margin:3px;border-color:' + c['crusta'] + '}'
        '.demo-subnav .dash-tab.active{border-color:' + c['downriver'] + ';background:' + c['downriver'] + ';'
        'color:' + c['white'] + '}'
        '.msg{margin:14px 0;padding:10px 12px;background:' + c['hawkes'] + ';border-radius:8px}'
        '.warn{margin:0 0 12px;padding:10px 12px;background:#fff;color:' + c['vermillion'] + ';border-radius:8px}'
        '.tabs{display:flex;width:100%;max-width:420px;border:1px solid ' + c['downriver'] + ';'
        'border-radius:8px;overflow:hidden;margin:16px 0}'
        '.tab{flex:1;border:0;background:' + c['white'] + ';color:' + c['downriver'] + ';'
        'padding:10px 12px;min-height:44px;font-weight:700;font-size:16px;cursor:pointer}'
        '.tab + .tab{border-left:1px solid ' + c['downriver'] + '}'
        '.tab.is-on{background:' + c['downriver'] + ';color:' + c['white'] + '}'
        '.pool{display:none}'
        '.pool.is-on{display:block}'
        '.pool h2{margin:0 0 10px;color:' + c['crusta'] + ';font-size:18px}'
        '.tiles{display:grid;grid-template-columns:repeat(3, minmax(0, 1fr));gap:10px}'
        '.tile{background:' + c['gray'] + ';border-radius:10px;padding:14px;min-height:92px}'
        '.val{font-size:32px;font-weight:700;color:' + c['downriver'] + ';line-height:1.1}'
        '.lbl{font-weight:700;margin-top:4px;overflow-wrap:anywhere}'
        '.sub{font-size:13px;opacity:.8;margin-top:2px;overflow-wrap:anywhere}'
        '.svc{display:grid;grid-template-columns:88px minmax(0, 1fr);gap:10px;align-items:stretch;margin-top:8px}'
        '.svc-name{display:flex;align-items:center;font-weight:700;color:' + c['downriver'] + '}'
        '.svc .tile{min-height:72px;padding:10px 12px}'
        '.svc .val{font-size:24px}'
        '.note{color:' + c['black-pearl'] + ';font-size:13px;margin-top:14px}'
        '.card{background:' + c['gray'] + ';border-radius:12px;padding:16px;margin-top:16px}'
        '.grade-row{display:grid;grid-template-columns:190px minmax(0, 1fr) minmax(0, 1fr);'
        'gap:12px;align-items:start;margin:0 0 14px}'
        '.grade-name{font-weight:700;color:' + c['downriver'] + ';padding-top:28px}'
        '.field{display:block;margin:0 0 12px;min-width:0}'
        '.grade-row .field{margin:0}'
        '.field input{display:block;margin-top:4px;padding:10px 8px;width:100%;max-width:220px;'
        'font-size:16px;border:1px solid ' + c['downriver'] + ';border-radius:6px}'
        '.field-wide input{max-width:none}'
        '.logo-preview{background:' + c['downriver'] + ';border-radius:8px;padding:12px;margin:0 0 16px;text-align:center}'
        '.logo-preview img{max-height:80px;max-width:100%;width:auto;height:auto}'
        '.field span{display:block;font-size:12px;margin-top:2px}'
        '.btn{background:' + c['downriver'] + ';color:' + c['white'] + ';border:0;border-radius:8px;'
        'padding:10px 16px;min-height:44px;font-size:16px;font-weight:700;cursor:pointer}'
        '@media (max-width:720px){'
        '.km{padding:12px;padding-left:max(12px, env(safe-area-inset-left));'
        'padding-right:max(12px, env(safe-area-inset-right))}'
        '.dashboard-header{padding:14px 12px 12px;max-width:100%}'
        '.sm-header-hero img{max-height:72px}'
        '.dashboard-header h1{font-size:15px}'
        '.dash-nav{padding:36px 8px 10px}'
        '.dash-nav-caret{left:50%;right:auto;transform:translateX(-50%)}'
        '.cover-head h2{font-size:22px}'
        '.tabs{max-width:none}'
        '.tiles{gap:6px}'
        '.tile{padding:8px;min-height:0}'
        '.val{font-size:22px}'
        '.lbl,.sub{font-size:12px}'
        '.svc{grid-template-columns:minmax(0, 1fr);gap:4px}'
        '.svc-name{padding-top:8px}'
        '.svc .tile{min-height:0;padding:8px}'
        '.svc .val{font-size:20px}'
        '.grade-row{grid-template-columns:minmax(0, 1fr) minmax(0, 1fr)}'
        '.grade-name{grid-column:1 / -1;padding-top:0}'
        '.field input{max-width:none}'
        '.btn{width:100%}'
        '}'
    )


def _page_script():
    # PyScriptForm wraps model.Script in its own script tag. Do not add another.
    return (
        '(function(){'
        'var vp=document.querySelector("meta[name=viewport]");'
        'if(!vp){vp=document.createElement("meta");vp.name="viewport";'
        'vp.content="width=device-width, initial-scale=1";document.head.appendChild(vp);}'
        'var caret=document.getElementById("km-nav-caret");'
        'if(caret){caret.onclick=function(){var nav=document.getElementById("km-nav");if(!nav)return;'
        'var collapsed=nav.className.indexOf("is-collapsed")>=0;'
        'nav.className=collapsed?"dash-nav":"dash-nav is-collapsed";'
        'caret.setAttribute("aria-expanded",collapsed?"true":"false");'
        'var icon=caret.getElementsByTagName("i")[0];'
        'if(icon){icon.className=collapsed?"fa fa-caret-up":"fa fa-caret-down";}};}'
        'var root=document.querySelector(".km");'
        'var tabs=root?root.querySelectorAll(".tab"):[];'
        'function show(pool){'
        'for(var i=0;i<tabs.length;i++){'
        'var on=tabs[i].getAttribute("data-pool")===pool;'
        'if(on)tabs[i].className="tab is-on";else tabs[i].className="tab";}'
        'var panels=root?root.querySelectorAll(".pool"):[];'
        'for(var p=0;p<panels.length;p++){'
        'if(panels[p].getAttribute("data-pool")===pool)panels[p].className="pool is-on";'
        'else panels[p].className="pool";}}'
        'for(var t=0;t<tabs.length;t++){tabs[t].onclick=function(){show(this.getAttribute("data-pool"));};}'
        '})();'
    )


def _fy_range_label():
    today = _today()
    year = today.year if today.month >= 7 else today.year - 1
    start = datetime.date(year, 7, 1)
    end = datetime.date(year + 1, 6, 30)

    def _fmt_day(d):
        # strftime can return unicode on IronPython. Keep the join ASCII.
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
    html = '<div class="' + cls + '" aria-label="' + _html(aria) + '">'
    for label, active in items:
        html += _dead_tab(label, active)
    html += '</div>'
    return html


def _shell(view, body, msg, is_admin, cfg):
    path = _script_path()
    logo = _logo_url(cfg)
    role = 'Admin' if is_admin else 'Staff'
    refresh = path if view != 'config' else path + '?view=config'
    html = '<style>' + _css() + '</style><div class="km">'
    html += '<div class="dashboard-header">'
    if logo:
        html += '<div class="sm-header-hero"><img src="' + _html(logo) + '" alt="" /></div>'
    html += '<h1>' + _html(APP_TITLE) + '</h1>'
    html += '<div class="hdr-actions"><span class="role-pill">' + role + '</span>'
    html += '<a class="btn-refresh" href="' + refresh + '"><i class="fa fa-refresh" aria-hidden="true"></i> Refresh</a>'
    html += '</div></div>'
    html += '<nav class="dash-nav" id="km-nav" aria-label="' + _html(APP_TITLE) + '">'
    html += '<button type="button" class="dash-nav-caret" id="km-nav-caret" aria-expanded="true" title="Collapse menu">'
    html += '<i class="fa fa-caret-up" aria-hidden="true"></i></button>'
    html += '<div class="dash-nav-body"><div class="dash-nav-segment">'
    home_cls = 'dash-tab' + (' active' if view == 'home' else '')
    html += '<a class="' + home_cls + '" href="' + path + '">Home</a>'
    if is_admin:
        cfg_cls = 'dash-tab' + (' active' if view == 'config' else '')
        html += '<a class="' + cfg_cls + '" href="' + path + '?view=config">Config</a>'
    html += '</div>'
    html += _dead_nav(
        (('Volunteers', False), ('Demographics', False), ('Ministry', False), ('Small Groups', False)),
        'More sections',
        False,
    )
    html += '</div></nav>'
    if msg:
        html += '<div class="msg">' + _html(msg) + '</div>'
    html += body
    html += '</div>'
    try:
        model.Script = _page_script()
    except:
        pass
    return html


def main():
    model.Title = APP_TITLE
    model.Header = APP_TITLE
    model.Styles = ''
    if not _can_access():
        _show(_shell('home', '<p class="warn">Need (Staff or Elders) and Next Gen, or Admin.</p>', '', False, None))
        return
    raw = _content_text(CONFIG_NAME)
    cfg = _parse_config(raw)
    if cfg is None:
        cfg = {}
        bad_config = True
    else:
        bad_config = False
    is_admin = _is_admin()
    view = _s(_form_val('view')).lower()
    if view != 'config':
        view = 'home'
    if view == 'config' and not is_admin:
        view = 'home'
    if model.HttpMethod == 'post' and _form_val('action') == 'save_config':
        if not is_admin:
            _redirect('Admin only.', 'home')
            return
        if bad_config and raw:
            _redirect('Config text could not be read, so it was not overwritten.', 'config')
            return
        try:
            _save_owned(cfg)
        except Exception, ex:
            _redirect('Save failed: ' + _ex_msg(ex), 'config')
            return
        _redirect('Config saved.', 'config')
        return
    msg = _form_val('msg')
    if view == 'config':
        body = _config_form(cfg)
    else:
        body = _home(cfg)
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
