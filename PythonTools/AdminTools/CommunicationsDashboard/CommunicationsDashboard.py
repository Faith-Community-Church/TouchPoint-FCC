#Roles=Admin,Staff,Communications
# Category: Admin Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Look: Standards/StyleGuides/ADMIN_TOOL_STANDARD.md
# Script: CommunicationsDashboard.py
# Purpose: Communications Admin Tool for a TouchPoint instance.
#   Home has the date-range filter on the aggregated
#   "How did you hear about this event?" registration report.
#   Sites & Mobile lists involvements published in Sites and
#   Mobile Events (3.10), and can unpublish selected rows.
#   Tools opens Media & Resources and can resort Sermon Outline
#   and Conversation Guides by start date.
# Author: Jake Pierson
# Date: 2026-07-30
# Updated: 2026-12-17
#
# Install: Special Content -> Python Scripts -> name CommunicationsDashboard
# Run: /PyScriptForm/CommunicationsDashboard
#
# Access: Admin, or Staff AND Communications. The header lists all
#   three roles. /PyScriptForm ignores the header, so the script
#   checks the same rule in code on GET and POST. Admin is enough
#   on its own. Without Admin, both Staff and Communications are
#   required.
# GET paints the shell (PAGE-02). Each list is its own POST.
# Resort writes Resource.DisplayOrder after the user confirms (SEC-09).
# Unpublish clears ShowInSites or MobileEventsEnabled for selected involvements.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - Use print without parentheses; except Exception, ex
#   - Put UI in model.Form on GET (PyScriptForm ignores Output)
#   - Prefer model.DynamicData() for SQL params
#   - Prefer token replace / concat over .format() for large HTML (JS braces)
#   - Never unicode(byte_string) with default encoding ('unknown' codec);
#     use _s() / _json_out() for safe text + ASCII JSON (handles ö / 0xF6)
#   - model.ExecuteSql is debug-only; writes use CMSDataContext.ExecuteCommand

import json
import traceback

try:
    import sys
    reload(sys)
    sys.setdefaultencoding('latin-1')
except:
    pass

REGISTRATION_FORM_TYPE = 26
STATUS_COMPLETED = 2
ORG_STATUS_ACTIVE = 30
QTYPE_SINGLE = 2
QTYPE_MULTI = 3
QTYPE_DROPDOWN = 6
CHOICE_TYPES = (QTYPE_SINGLE, QTYPE_MULTI, QTYPE_DROPDOWN)
SUBTYPE_MENU = 1

HEAR_ABOUT_NEEDLE = 'how did you hear about this event'
SERMON_TAB_NAME = 'Sermon Notes'
SERMON_GROUP_NAME = 'Sermon Outline and Conversation Guides'
MEDIA_PATH = '/Media/'

ROLES = ['Staff', 'Communications']

TABS = (
    ('home', 'Home'),
    ('email', 'Email'),
    ('sms', 'SMS'),
    ('sites', 'Sites & Mobile'),
    ('tools', 'Tools'),
)

# Jump targets on the Sites & Mobile tab. Add a row here when a new
# section lands on that tab.
SITES_SECTIONS = (
    ('sites', 'Sites', 'cd-jump-sites'),
    ('mobile', 'Mobile', 'cd-jump-mobile'),
)


# ---------------------------------------------------------------------------
# Helpers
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
    """Convert any DB/CLR/byte value to a pure Python unicode string."""
    if _is_null(val):
        return default
    try:
        from System import String as NetString
        from System.Text import Encoding

        net = None
        try:
            if isinstance(val, str) and not isinstance(val, unicode):
                return unicode(val, 'latin-1', 'replace')
        except:
            pass
        try:
            if isinstance(val, NetString):
                net = val
        except:
            pass
        if net is not None:
            try:
                return unicode(Encoding.UTF8.GetString(Encoding.UTF8.GetBytes(net)), 'utf-8', 'replace')
            except:
                try:
                    return unicode(str(net), 'latin-1', 'replace')
                except:
                    pass
        if isinstance(val, unicode):
            return val
        try:
            return unicode(val)
        except:
            try:
                return unicode(str(val), 'latin-1', 'replace')
            except:
                return default
    except:
        try:
            return unicode(str(val), 'latin-1', 'replace')
        except:
            return default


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


def _html(val):
    s = _s(val)
    return (s.replace('&', '&amp;')
             .replace('<', '&lt;')
             .replace('>', '&gt;')
             .replace('"', '&quot;')
             .replace("'", '&#39;'))


def _dd():
    return model.DynamicData()


def _data(name, default=None):
    if hasattr(model.Data, name):
        return getattr(model.Data, name)
    return default


def _form_val(name, default=''):
    v = _data(name, None)
    if v is None:
        return default
    return _s(v, default)


def _in_role(role):
    try:
        return bool(model.UserIsInRole(role))
    except:
        return False


def _allowed():
    # Admin has full rights. Without Admin, Staff AND Communications
    # are both required. Header roles are any-of on /PyScript; this
    # page is /PyScriptForm and checks the rule in code.
    if _in_role('Admin'):
        return True
    for r in ROLES:
        if not _in_role(r):
            return False
    return True


def _is_post():
    try:
        return _s(model.HttpMethod).lower() == 'post'
    except:
        return False


def _is_hear_about_question(label):
    return HEAR_ABOUT_NEEDLE in _s(label).lower()


def _json_safe(obj):
    if obj is None:
        return None
    if isinstance(obj, bool):
        return obj
    try:
        if isinstance(obj, (int, long)) and not isinstance(obj, bool):
            return int(obj)
        if isinstance(obj, float):
            return float(obj)
    except:
        try:
            if isinstance(obj, int) and not isinstance(obj, bool):
                return int(obj)
            if isinstance(obj, float):
                return float(obj)
        except:
            pass
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            out[_s(k, u'')] = _json_safe(v)
        return out
    if isinstance(obj, (list, tuple)):
        return [_json_safe(x) for x in obj]
    try:
        from System import Decimal as NetDecimal
        if isinstance(obj, NetDecimal):
            return float(obj)
    except:
        pass
    try:
        if not isinstance(obj, (str, unicode)):
            return float(obj)
    except:
        pass
    return _s(obj, u'')


def _json_quote(s):
    s = _s(s, u'')
    parts = ['"']
    for ch in s:
        o = ord(ch)
        if ch == u'"':
            parts.append('\\"')
        elif ch == u'\\':
            parts.append('\\\\')
        elif ch == u'\b':
            parts.append('\\b')
        elif ch == u'\f':
            parts.append('\\f')
        elif ch == u'\n':
            parts.append('\\n')
        elif ch == u'\r':
            parts.append('\\r')
        elif ch == u'\t':
            parts.append('\\t')
        elif o < 0x20 or o > 0x7e:
            parts.append('\\u%04x' % o)
        else:
            parts.append(chr(o))
    parts.append('"')
    return ''.join(parts)


def _json_dump_raw(obj):
    if obj is None:
        return 'null'
    if obj is True:
        return 'true'
    if obj is False:
        return 'false'
    try:
        if isinstance(obj, (int, long)) and not isinstance(obj, bool):
            return str(int(obj))
    except:
        if isinstance(obj, int) and not isinstance(obj, bool):
            return str(int(obj))
    if isinstance(obj, float):
        try:
            if obj != obj or obj == float('inf') or obj == float('-inf'):
                return 'null'
        except:
            pass
        return repr(float(obj))
    if isinstance(obj, dict):
        items = []
        for k, v in obj.items():
            items.append(_json_quote(_s(k)) + ':' + _json_dump_raw(v))
        return '{' + ','.join(items) + '}'
    if isinstance(obj, (list, tuple)):
        return '[' + ','.join([_json_dump_raw(x) for x in obj]) + ']'
    return _json_quote(_s(obj))


def _json_dump(obj):
    return _json_dump_raw(_json_safe(obj))


def _json_out(obj):
    print _json_dump(obj)


def _today_ymd():
    try:
        from System import DateTime
        t = DateTime.Today
        return '%04d-%02d-%02d' % (t.Year, t.Month, t.Day)
    except:
        import datetime
        t = datetime.date.today()
        return t.strftime('%Y-%m-%d')


def _year_start_ymd():
    try:
        from System import DateTime
        t = DateTime.Today
        return '%04d-%02d-%02d' % (t.Year, 1, 1)
    except:
        import datetime
        t = datetime.date.today()
        return '%04d-01-01' % t.year


def _parse_ymd(val):
    """Return yyyy-MM-dd or '' if missing/invalid."""
    s = _s(val).strip()
    if not s:
        return ''
    parts = s.replace('/', '-').split('-')
    if len(parts) != 3:
        return ''
    try:
        y = int(parts[0])
        m = int(parts[1])
        d = int(parts[2])
        if y < 1900 or y > 2100 or m < 1 or m > 12 or d < 1 or d > 31:
            return ''
        return '%04d-%02d-%02d' % (y, m, d)
    except:
        return ''


def _fmt_date(val):
    if _is_null(val):
        return ''
    try:
        return val.ToString('yyyy-MM-dd')
    except:
        s = _s(val)
        if len(s) >= 10:
            return s[:10]
        return s


# ---------------------------------------------------------------------------
# Org visibility (mirrors dbo.OrgSearch: LimitToRole + OrgLeadersOnly)
# ---------------------------------------------------------------------------

_ORG_ACCESS_SQL = """
  AND (
        o.LimitToRole IS NULL
        OR EXISTS (
            SELECT NULL
            FROM dbo.Roles r
            INNER JOIN dbo.UserRole ur ON ur.RoleId = r.RoleId
            WHERE ur.UserId = @userId
              AND r.RoleName = o.LimitToRole
        )
      )
  AND (
        @olo = 0
        OR EXISTS (
            SELECT NULL
            FROM (
                SELECT om.OrganizationId AS OrgId
                FROM dbo.OrganizationMembers om
                WHERE om.PeopleId = @pid
                UNION
                SELECT o2.OrganizationId
                FROM dbo.Organizations o2
                WHERE o2.ParentOrgId IN (
                    SELECT om.OrganizationId
                    FROM dbo.OrganizationMembers om
                    WHERE om.PeopleId = @pid
                )
                UNION
                SELECT o3.OrganizationId
                FROM dbo.Organizations o3
                WHERE o3.ParentOrgId IN (
                    SELECT o2.OrganizationId
                    FROM dbo.Organizations o2
                    WHERE o2.ParentOrgId IN (
                        SELECT om.OrganizationId
                        FROM dbo.OrganizationMembers om
                        WHERE om.PeopleId = @pid
                    )
                )
            ) allowed
            WHERE allowed.OrgId = o.OrganizationId
        )
      )
"""


def _auth_context():
    pid = 0
    try:
        if model.UserPeopleId:
            pid = int(model.UserPeopleId)
    except:
        pid = 0
    olo = False
    try:
        olo = bool(model.UserIsInRole('OrgLeadersOnly'))
    except:
        olo = False
    uid = 0
    if pid > 0:
        try:
            p = _dd()
            p.AddValue('pid', pid)
            rows = list(q.QuerySql(
                "SELECT TOP 1 UserId FROM dbo.Users WHERE PeopleId = @pid ORDER BY UserId",
                p
            ))
            if rows:
                uid = _i(rows[0].UserId, 0)
        except:
            uid = 0
    return {
        'people_id': pid,
        'user_id': uid,
        'olo': 1 if olo else 0,
    }


def _bind_org_access(params):
    auth = _auth_context()
    params.AddValue('userId', auth['user_id'])
    params.AddValue('pid', auth['people_id'])
    params.AddValue('olo', auth['olo'])
    return auth


# ---------------------------------------------------------------------------
# Answer parsing / choice counting (mirrors InvolvementDashboard)
# ---------------------------------------------------------------------------

def _parse_answer(raw):
    s = _s(raw)
    if not s:
        return None
    try:
        return json.loads(s)
    except:
        return s


def _is_blank_answer(val):
    if val is None:
        return True
    if isinstance(val, list):
        for x in val:
            if _s(x) and _s(x) != '0':
                return False
        return True
    s = _s(val)
    if not s:
        return True
    if s.replace('\n', '').replace('null', '').strip() == '':
        return True
    return False


def _parse_options(options_json):
    raw = _s(options_json)
    if not raw:
        return []
    try:
        opts = json.loads(raw)
    except:
        return []
    result = []
    if not isinstance(opts, list):
        return result
    for o in opts:
        if not isinstance(o, dict):
            continue
        text = _s(o.get('text') or o.get('Text'))
        value = _s(o.get('value') or o.get('Value') or text)
        result.append({
            'text': text or value,
            'value': value or text,
            'other': bool(o.get('other') or o.get('Other')),
        })
    return result


def _choice_selected_values(parsed, options, sub_type_id):
    selected = []
    if parsed is None:
        return selected
    if sub_type_id == SUBTYPE_MENU and isinstance(parsed, list):
        i = 0
        while i < len(options) and i < len(parsed):
            qty = _s(parsed[i])
            if qty and qty != '0':
                selected.append(options[i]['value'])
            i += 1
        return selected
    values = parsed if isinstance(parsed, list) else [parsed]
    opt_by_text = {}
    opt_by_value = {}
    for o in options:
        opt_by_text[o['text']] = o['value']
        opt_by_value[o['value']] = o['value']
    for v in values:
        sv = _s(v)
        if not sv:
            continue
        if sv in opt_by_value:
            selected.append(opt_by_value[sv])
        elif sv in opt_by_text:
            selected.append(opt_by_text[sv])
        else:
            selected.append(sv)
    return selected


def _norm_option_key(text):
    """Case-insensitive key for merging matching options across involvements."""
    return _s(text).strip().lower()


def _build_aggregated_choice_options(selection_rows, answered_count):
    """
    Merge choice selections from many questions into one bar chart.
    selection_rows: list of dicts {text, value, is_other}
    Known options aggregate by normalized text; unmatched / Other collapse into Other.
    """
    known_counts = {}
    other_counts = {}

    for row in selection_rows:
        text = _s(row.get('text'))
        value = _s(row.get('value') or text)
        is_other = bool(row.get('is_other'))
        if not text and not value:
            continue
        if is_other:
            label = text or value
            other_counts[label] = other_counts.get(label, 0) + 1
            continue
        key = _norm_option_key(text or value)
        if not key:
            continue
        if key not in known_counts:
            known_counts[key] = {
                'text': text or value,
                'value': value or text,
                'count': 0,
            }
        known_counts[key]['count'] += 1

    opt_out = []
    for key, info in sorted(known_counts.items(), key=lambda x: (-x[1]['count'], x[1]['text'].lower())):
        c = info['count']
        pct = int(round((100.0 * c / answered_count), 0)) if answered_count else 0
        opt_out.append({
            'value': info['value'],
            'text': info['text'],
            'count': c,
            'pct': pct,
        })

    other_variants = []
    other_total = 0
    for ov, c in sorted(other_counts.items(), key=lambda x: (-x[1], x[0].lower())):
        pct = int(round((100.0 * c / answered_count), 0)) if answered_count else 0
        display = ov if ov.lower().endswith('(other)') else (ov + ' (other)')
        other_variants.append({
            'value': ov,
            'text': display,
            'count': c,
            'pct': pct,
        })
        other_total += c

    if other_variants:
        other_pct = int(round((100.0 * other_total / answered_count), 0)) if answered_count else 0
        opt_out.append({
            'value': '__other__',
            'text': 'Other',
            'count': other_total,
            'pct': other_pct,
            'is_other_group': True,
            'variant_count': len(other_variants),
            'variants': other_variants,
        })
    return opt_out


def _selections_from_answer(parsed, options, sub_type_id):
    """Turn one answer into list of {text, value, is_other} for cross-org aggregation."""
    selected = _choice_selected_values(parsed, options, sub_type_id)
    if not selected:
        return []
    by_value = {}
    by_text = {}
    for o in options:
        by_value[o['value']] = o
        by_text[o['text']] = o
    rows = []
    for sel in selected:
        if sel in by_value:
            o = by_value[sel]
            rows.append({
                'text': o['text'],
                'value': o['value'],
                'is_other': bool(o.get('other')),
            })
        elif sel in by_text:
            o = by_text[sel]
            rows.append({
                'text': o['text'],
                'value': o['value'],
                'is_other': bool(o.get('other')),
            })
        else:
            rows.append({
                'text': sel,
                'value': sel,
                'is_other': True,
            })
    return rows


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def _hear_about_rows(start_ymd, end_ymd):
    """One statement: matching questions, latest completed registrants, answers."""
    has_start = 1 if start_ymd else 0
    has_end = 1 if end_ymd else 0
    sql = """
;WITH Questions AS (
    SELECT
        rq.RegQuestionId,
        rq.OrganizationId,
        rq.Label,
        rq.QuestionSubTypeId,
        rq.Options
    FROM dbo.RegQuestion rq
    INNER JOIN dbo.Organizations o ON o.OrganizationId = rq.OrganizationId
    WHERE ISNULL(rq.IsDisabled, 0) = 0
      AND o.RegistrationTypeId = @regType
      AND LOWER(ISNULL(rq.Label, '')) LIKE '%' + @needle + '%'
      AND rq.QuestionTypeId IN (2, 3, 6)
""" + _ORG_ACCESS_SQL + """
),
Ranked AS (
    SELECT
        rp.RegPeopleId,
        rp.PeopleId,
        r.OrganizationId,
        ROW_NUMBER() OVER (
            PARTITION BY r.OrganizationId, rp.PeopleId
            ORDER BY rp.CompletedDate DESC, rp.RegPeopleId
        ) AS rn
    FROM dbo.RegPeople rp
    INNER JOIN dbo.Registration r ON r.RegistrationId = rp.RegistrationId
    INNER JOIN Questions qn ON qn.OrganizationId = r.OrganizationId
    WHERE rp.Status = @status
      AND rp.CompletedDate IS NOT NULL
      AND rp.PeopleId IS NOT NULL
      AND (@hasStart = 0 OR rp.CompletedDate >= CAST(@startDate AS datetime))
      AND (@hasEnd = 0 OR rp.CompletedDate < DATEADD(day, 1, CAST(@endDate AS datetime)))
)
SELECT
    qn.RegQuestionId,
    qn.OrganizationId,
    qn.Label,
    qn.QuestionSubTypeId,
    qn.Options,
    rk.RegPeopleId,
    rk.PeopleId,
    ra.AnswerValue
FROM Questions qn
LEFT JOIN Ranked rk
    ON rk.OrganizationId = qn.OrganizationId
   AND rk.rn = 1
LEFT JOIN dbo.RegAnswer ra
    ON ra.RegPeopleId = rk.RegPeopleId
   AND ra.RegQuestionId = qn.RegQuestionId
"""
    p = _dd()
    p.AddValue('regType', REGISTRATION_FORM_TYPE)
    p.AddValue('needle', HEAR_ABOUT_NEEDLE)
    p.AddValue('status', STATUS_COMPLETED)
    p.AddValue('hasStart', has_start)
    p.AddValue('hasEnd', has_end)
    p.AddValue('startDate', start_ymd or '1900-01-01')
    p.AddValue('endDate', end_ymd or '2100-01-01')
    _bind_org_access(p)
    return list(q.QuerySql(sql, p))


def _build_hear_about_summary(start_ymd, end_ymd):
    """Aggregate every matching hear-about question into one combined report."""
    rows = _hear_about_rows(start_ymd, end_ymd)
    questions = {}
    org_ids = {}
    answered_count = 0
    blank_count = 0
    completed_count = 0
    all_selections = []

    for row in rows:
        if not _is_hear_about_question(row.Label):
            continue
        qid = _s(row.RegQuestionId)
        oid = _i(row.OrganizationId)
        if qid and qid not in questions:
            questions[qid] = {
                'options': _parse_options(row.Options),
                'sub_type_id': _i(row.QuestionSubTypeId, 0) if not _is_null(row.QuestionSubTypeId) else 0,
            }
        if oid > 0:
            org_ids[oid] = True
        if _is_null(row.RegPeopleId) or _i(row.PeopleId) <= 0:
            continue
        completed_count += 1
        parsed = _parse_answer(row.AnswerValue)
        if _is_blank_answer(parsed):
            blank_count += 1
        else:
            answered_count += 1
            qinfo = questions.get(qid) or {'options': [], 'sub_type_id': 0}
            for sel in _selections_from_answer(parsed, qinfo['options'], qinfo['sub_type_id']):
                all_selections.append(sel)

    if not questions:
        return {
            'start_date': start_ymd,
            'end_date': end_ymd,
            'question_count': 0,
            'involvement_count': 0,
            'answered': 0,
            'blank': 0,
            'completed_count': 0,
            'options': [],
            'empty': True,
            'message': 'No "How did you hear about this event?" questions found on Registration Form involvements you can access.',
        }

    message = ''
    if answered_count == 0:
        message = 'No completed registration answers in this date range yet.'

    return {
        'start_date': start_ymd,
        'end_date': end_ymd,
        'question_count': len(questions),
        'involvement_count': len(org_ids),
        'label': 'How did you hear about this event? (Check all that apply)',
        'kind': 'choice',
        'answered': answered_count,
        'blank': blank_count,
        'completed_count': completed_count,
        'options': _build_aggregated_choice_options(all_selections, answered_count),
        'empty': False,
        'message': message,
    }


def _org_rows(flag_sql):
    sql = """
SELECT
    o.OrganizationId,
    o.OrganizationName,
    ISNULL(d.Name, '') AS DivisionName,
    ISNULL(p.Name, '') AS ProgramName,
    ISNULL(o.MemberCount, 0) AS MemberCount,
    o.FirstMeetingDate,
    o.LastMeetingDate,
    ISNULL(o.Location, '') AS Location
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON d.Id = o.DivisionId
LEFT JOIN dbo.Program p ON p.Id = d.ProgId
WHERE o.OrganizationStatusId = @status
  AND """ + flag_sql + """
ORDER BY o.OrganizationName
"""
    p = _dd()
    p.AddValue('status', ORG_STATUS_ACTIVE)
    out = []
    for r in q.QuerySql(sql, p):
        out.append({
            'org_id': _i(r.OrganizationId),
            'name': _s(r.OrganizationName),
            'division': _s(r.DivisionName),
            'program': _s(r.ProgramName),
            'members': _i(r.MemberCount),
            'first_meeting': _fmt_date(r.FirstMeetingDate),
            'last_meeting': _fmt_date(r.LastMeetingDate),
            'location': _s(r.Location),
        })
    return out


def _sermon_guide_rows():
    sql = """
SELECT
    r.ResourceId,
    r.Name,
    r.StartDate,
    r.ResourceDate,
    r.DisplayOrder
FROM dbo.Resource r
INNER JOIN dbo.ResourceCategory c ON c.ResourceCategoryId = r.ResourceCategoryId
INNER JOIN dbo.ResourceType t ON t.ResourceTypeId = r.ResourceTypeId
WHERE LOWER(LTRIM(RTRIM(t.Name))) = LOWER(@tabName)
  AND LOWER(LTRIM(RTRIM(c.Name))) = LOWER(@groupName)
ORDER BY ISNULL(r.DisplayOrder, 999999), r.ResourceId
"""
    p = _dd()
    p.AddValue('tabName', SERMON_TAB_NAME)
    p.AddValue('groupName', SERMON_GROUP_NAME)
    out = []
    for r in q.QuerySql(sql, p):
        start = _fmt_date(r.StartDate) or _fmt_date(r.ResourceDate)
        order = None
        if not _is_null(r.DisplayOrder):
            order = _i(r.DisplayOrder, 0)
        out.append({
            'resource_id': _i(r.ResourceId),
            'name': _s(r.Name),
            'start_date': start,
            'display_order': order,
        })
    return out


def _writable_db():
    """Writable church database. model.ExecuteSql only runs when TouchPoint is in debug."""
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
    for m in t.GetMethods(flags):
        if m.Name != 'Create':
            continue
        ps = m.GetParameters()
        if len(ps) == 2 and _s(ps[1].ParameterType.FullName) == 'System.Boolean':
            chosen = m
            break
    if chosen is None:
        raise Exception('Could not find CMSDataContext.Create.')
    args = Array[Object]([host, False])
    db = chosen.Invoke(None, args)
    if db is None:
        raise Exception('Could not open a writable database connection.')
    return db


def _sermon_sort_key(row):
    start = _s(row.get('start_date'))
    rid = _i(row.get('resource_id'))
    if not start:
        return (1, '', rid)
    # Newest first: invert yyyy-mm-dd by sorting the string descending later.
    return (0, start, rid)


def _parse_org_ids(raw):
    ids = []
    seen = {}
    for part in _s(raw).replace(';', ',').split(','):
        oid = _i(part, 0)
        if oid > 0 and oid not in seen:
            seen[oid] = True
            ids.append(oid)
    return ids


def _unpublish_orgs(org_ids, column):
    """Clear ShowInSites or MobileEventsEnabled for the selected involvements."""
    if column not in ('ShowInSites', 'MobileEventsEnabled'):
        return {'ok': False, 'error': 'Unknown unpublish target.', 'updated': 0}
    if not org_ids:
        return {'ok': False, 'error': 'Select at least one involvement.', 'updated': 0}
    if len(org_ids) > 500:
        return {'ok': False, 'error': 'Select 500 involvements or fewer.', 'updated': 0}
    placeholders = []
    args = []
    i = 0
    while i < len(org_ids):
        placeholders.append('{' + str(i) + '}')
        args.append(int(org_ids[i]))
        i += 1
    sql = (
        "UPDATE dbo.Organizations SET " + column + " = 0, ModifiedDate = GETDATE() "
        "WHERE OrganizationStatusId = 30 AND " + column + " = 1 "
        "AND OrganizationId IN (" + ",".join(placeholders) + ")"
    )
    db = None
    updated = 0
    try:
        db = _writable_db()
        updated = _i(apply(db.ExecuteCommand, [sql] + args), 0)
    finally:
        if db is not None:
            try:
                db.Dispose()
            except:
                pass
    flag_sql = 'o.ShowInSites = 1' if column == 'ShowInSites' else 'o.MobileEventsEnabled = 1'
    label = 'Sites' if column == 'ShowInSites' else 'Mobile Events'
    return {
        'ok': True,
        'updated': updated,
        'rows': _org_rows(flag_sql),
        'message': 'Unpublished ' + str(updated) + ' involvement' + ('' if updated == 1 else 's') + ' from ' + label + '.',
    }


def _resort_sermon_guides():
    rows = _sermon_guide_rows()
    if not rows:
        return {
            'ok': False,
            'error': 'No resources found in Sermon Notes / Sermon Outline and Conversation Guides.',
            'rows': [],
        }
    dated = [r for r in rows if _s(r.get('start_date'))]
    undated = [r for r in rows if not _s(r.get('start_date'))]
    dated.sort(key=lambda r: (_s(r.get('start_date')), _i(r.get('resource_id'))), reverse=True)
    undated.sort(key=lambda r: _i(r.get('resource_id')))
    ordered = dated + undated
    db = None
    updated = 0
    try:
        db = _writable_db()
        i = 0
        while i < len(ordered):
            rid = _i(ordered[i].get('resource_id'))
            if rid > 0:
                n = db.ExecuteCommand(
                    "UPDATE dbo.Resource SET DisplayOrder = {0}, UpdateDate = GETDATE() WHERE ResourceId = {1}",
                    int(i),
                    int(rid)
                )
                updated += _i(n, 0)
            i += 1
    finally:
        if db is not None:
            try:
                db.Dispose()
            except:
                pass
    fresh = _sermon_guide_rows()
    return {
        'ok': True,
        'updated': updated,
        'count': len(fresh),
        'rows': fresh,
        'message': 'Sorted ' + str(len(fresh)) + ' resources by start date, newest first.',
    }


# ---------------------------------------------------------------------------
# Shell
# ---------------------------------------------------------------------------

def _brand_css():
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    css = _s(css)
    if css and '<' not in css:
        return '<style type="text/css">' + css + '</style>'
    return ''


def _styles():
    return _brand_css() + r'''
<style>
.cd-root { max-width: 1400px; margin: 0 auto; padding: 16px 20px 40px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: var(--fcc-black-pearl, #001429); background: var(--fcc-light-gray, #F5F5F5); box-sizing: border-box; }
.cd-root * { box-sizing: border-box; }
.cd-head { background: var(--fcc-downriver, #012B58); color: #fff; border-radius: 10px; padding: 18px 20px; margin-bottom: 16px; }
.cd-head h1 { margin: 0; font-size: 22px; font-weight: 650; color: #fff; }
.cd-card { background: #fff; border: 1px solid #e4e2d6; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
.cd-date { max-width: 560px; margin: 0 auto 16px auto; text-align: center; padding-bottom: 16px; border-bottom: 1px solid #eee; }
.cd-date .cd-date-label { font-size: 12px; font-weight: 600; color: #667; text-transform: uppercase; letter-spacing: .04em; margin: 0 0 10px; }
.cd-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; justify-content: center; }
.cd-field { display: flex; flex-direction: column; gap: 4px; font-size: 13px; text-align: left; }
.cd-field input { font: inherit; color: var(--fcc-black-pearl, #001429); border: 1px solid #cfcabb; border-radius: 6px; padding: 7px 9px; min-width: 11em; background: #fff; }
.cd-btn { font: inherit; border: 0; border-radius: 999px; padding: 8px 16px; cursor: pointer; display: inline-block; text-decoration: none; }
.cd-btn-primary { background: var(--fcc-downriver, #012B58); color: #fff; }
.cd-btn-go { background: var(--fcc-forest, #005C3B); color: #fff; }
.cd-btn[disabled] { opacity: .55; cursor: not-allowed; }
.cd-tabs { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin: 0 0 16px; }
.cd-tab { display: inline-flex; align-items: center; padding: 8px 14px; border-radius: 999px; background: #fff; border: 1px solid #e4e2d6; color: var(--fcc-downriver, #012B58); text-decoration: none; font-weight: 600; font-size: 13px; cursor: pointer; }
.cd-tab:hover { border-color: var(--fcc-azure, #019CFF); color: var(--fcc-azure, #019CFF); }
.cd-tab.active { background: var(--fcc-downriver, #012B58); color: #fff; border-color: var(--fcc-downriver, #012B58); }
.cd-subtabs { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin: 0 0 14px; }
.cd-subtab { display: inline-flex; align-items: center; padding: 6px 12px; border-radius: 999px; background: #fff; border: 1px solid #e4e2d6; color: var(--fcc-downriver, #012B58); font: inherit; font-weight: 600; font-size: 13px; cursor: pointer; }
.cd-subtab:hover { border-color: var(--fcc-azure, #019CFF); color: var(--fcc-azure, #019CFF); }
.cd-subtab.active { background: var(--fcc-hawkes, #CCEBFF); color: var(--fcc-downriver, #012B58); border-color: var(--fcc-azure, #019CFF); }
.cd-jump { scroll-margin-top: 16px; }
.cd-panel { display: none; }
.cd-panel.active { display: block; }
.cd-meta { font-size: 14px; margin: 0 0 10px; }
.cd-meta a, table.cd a { color: var(--fcc-azure, #019CFF); text-decoration: none; }
table.cd a.cd-org-link { cursor: pointer; font-weight: 600; }
table.cd a.cd-org-link:hover { text-decoration: underline; }
.cd-note { border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 14px; }
.cd-note.ok { background: #e7f5ee; color: var(--fcc-forest, #005C3B); }
.cd-note.bad { background: #fdecea; color: var(--fcc-deep-copper, #801D13); }
.cd-empty { background: #fff; border: 1px dashed #cfcabb; border-radius: 10px; padding: 22px; text-align: center; color: #667; }
.cd-table-wrap { overflow-x: auto; }
table.cd { width: 100%; border-collapse: collapse; font-size: 14px; background: #fff; }
table.cd th, table.cd td { text-align: left; padding: 8px 8px; border-bottom: 1px solid #eee; vertical-align: top; }
table.cd th { font-size: 12px; letter-spacing: .02em; color: var(--fcc-downriver, #012B58); }
table.cd .num { text-align: right; }
table.cd .chk { width: 36px; text-align: center; }
.list-actions { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin: 0 0 10px; flex-wrap: wrap; }
.list-actions p { margin: 0; font-size: 14px; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]::after { content: " \2191"; }
.col-sort[data-dir="desc"]::after { content: " \2193"; }
.cd-muted { color: #667; }
.cd-section-title { margin: 0 0 12px; font-size: 18px; color: var(--fcc-downriver, #012B58); }
.cd-chart-bar { display: flex; align-items: center; margin-bottom: 12px; }
.cd-chart-label { width: 180px; font-size: 14px; word-break: break-word; }
.cd-chart-track { flex: 1; background: #f1f5f9; height: 28px; border-radius: 6px; overflow: hidden; margin: 0 12px; }
.cd-chart-fill { height: 100%; background: var(--fcc-azure, #019CFF); color: #fff; display: flex; align-items: center; justify-content: flex-end; padding-right: 8px; font-size: 12px; font-weight: 600; }
.cd-chart-count { width: 52px; text-align: right; font-weight: 600; color: var(--fcc-downriver, #012B58); }
.cd-other-toggle { cursor: pointer; display: flex; align-items: center; gap: 8px; width: 100%; border: none; background: #f8fafc; border-radius: 6px; padding: 6px 8px; text-align: left; }
.cd-other-variants { display: none; margin: 4px 0 12px 12px; padding-left: 8px; border-left: 3px solid #cbd5e1; }
.cd-other-variants.open { display: block; }
.cd-collapse-toggle { width: 100%; text-align: left; background: #fff; border: 1px solid #e4e2d6; border-radius: 10px; padding: 12px 14px; font: inherit; font-weight: 650; color: var(--fcc-downriver, #012B58); cursor: pointer; }
.cd-collapse-caret { display: inline-block; width: 1em; margin-right: 8px; transition: transform .15s ease; }
.cd-collapse-toggle[aria-expanded="true"] .cd-collapse-caret { transform: rotate(90deg); }
.cd-collapse-body { display: none; margin-top: 12px; }
.cd-collapse-body.open { display: block; }
.cd-tools-launch { margin-bottom: 16px; }
.cd-btn .cd-launch-icon { display: inline-block; width: 14px; height: 14px; margin-left: 8px; vertical-align: -2px; }
.cd-list-write { margin: 0 0 12px; }
.cd-collapse-toggle.cd-list-toggle { border: 0; padding: 0; background: transparent; }
@media (max-width: 720px) {
  .cd-root { padding: 10px 10px 32px; }
  .cd-row, .list-actions, .cd-tabs, .cd-subtabs { flex-direction: column; align-items: stretch; }
  .cd-field, .cd-field input, .cd-btn, .cd-tab, .cd-subtab { width: 100%; min-width: 0; }
  table.cd { font-size: 12px; }
  .cd-table-wrap { -webkit-overflow-scrolling: touch; }
  .cd-chart-label { width: 110px; font-size: 12px; }
}
</style>
'''


def _shell():
    start = _year_start_ymd()
    end = _today_ymd()
    tabs = []
    for tid, label in TABS:
        cls = 'cd-tab'
        if tid == 'home':
            cls += ' active'
        tabs.append('<button type="button" class="' + cls + '" data-tab="' + tid + '">' + _html(label) + '</button>')
    html = []
    html.append(_styles())
    html.append('<div class="cd-root fcc fcc-admin">')
    html.append('<div class="cd-head"><h1>Communications Dashboard</h1></div>')
    html.append('<div class="cd-tabs" role="tablist">' + ''.join(tabs) + '</div>')

    html.append('<div class="cd-panel active" id="cd-panel-home"><div class="cd-card">')
    html.append('<div class="cd-date"><p class="cd-date-label">Date range</p><div class="cd-row">')
    html.append('<label class="cd-field">From<input type="date" id="cd-start" value="' + _html(start) + '" /></label>')
    html.append('<label class="cd-field">To<input type="date" id="cd-end" value="' + _html(end) + '" /></label>')
    html.append('<button type="button" class="cd-btn cd-btn-primary" id="cd-apply">Apply</button>')
    html.append('</div><p class="cd-meta" style="margin-top:10px;">Filters completed registration answers by completion date. Clear either date for open-ended.</p></div>')
    html.append('<h2 class="cd-section-title">How did you hear about this event?</h2>')
    html.append('<div id="cd-hear">Loading...</div></div></div>')

    html.append('<div class="cd-panel" id="cd-panel-email"><div class="cd-card"><h2 class="cd-section-title">Email</h2>')
    html.append('<div class="cd-empty">Email metrics will land here.</div></div></div>')

    html.append('<div class="cd-panel" id="cd-panel-sms"><div class="cd-card"><h2 class="cd-section-title">SMS</h2>')
    html.append('<div class="cd-empty">SMS metrics will land here.</div></div></div>')

    html.append('<div class="cd-panel" id="cd-panel-sites">')
    subtabs = []
    for sid, label, target in SITES_SECTIONS:
        cls = 'cd-subtab'
        if sid == 'sites':
            cls += ' active'
        subtabs.append('<button type="button" class="' + cls + '" data-jump="' + target + '">' + _html(label) + '</button>')
    html.append('<div class="cd-subtabs" role="navigation" aria-label="Sites and Mobile sections">' + ''.join(subtabs) + '</div>')
    html.append('<div class="cd-card cd-jump" id="cd-jump-sites">')
    html.append('<button type="button" class="cd-collapse-toggle cd-list-toggle" id="cd-sites-toggle" aria-expanded="true"><span class="cd-collapse-caret" aria-hidden="true">&#9656;</span>Published in Sites</button>')
    html.append('<div class="cd-collapse-body open" id="cd-sites-body"><div id="cd-sites">Open this tab to load.</div></div>')
    html.append('</div>')
    html.append('<div class="cd-card cd-jump" id="cd-jump-mobile">')
    html.append('<button type="button" class="cd-collapse-toggle cd-list-toggle" id="cd-mobile-toggle" aria-expanded="true"><span class="cd-collapse-caret" aria-hidden="true">&#9656;</span>Mobile Events (3.10)</button>')
    html.append('<div class="cd-collapse-body open" id="cd-mobile-body"><div id="cd-mobile">Open this tab to load.</div></div>')
    html.append('</div>')
    html.append('</div>')

    html.append('<div class="cd-panel" id="cd-panel-tools"><div class="cd-card">')
    html.append('<div class="cd-tools-launch"><a class="cd-btn cd-btn-primary" href="' + MEDIA_PATH + '" target="_blank" rel="noopener">Launch Media and Resources <svg class="cd-launch-icon" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M9 1h6v6h-2V4.41L7.7 9.7 6.3 8.3 11.59 3H9V1zM3 3h5v2H5v6h6V8h2v5H3V3z"/></svg></a></div>')
    html.append('<button type="button" class="cd-collapse-toggle" id="cd-sermon-toggle" aria-expanded="false"><span class="cd-collapse-caret" aria-hidden="true">&#9656;</span>Sermon Guide Sort Order</button>')
    html.append('<div class="cd-collapse-body" id="cd-sermon-body"><div id="cd-sermon">Open this section to load.</div></div>')
    html.append('</div></div>')
    html.append('</div>')
    return ''.join(html)


def _script():
    return r'''<script>
(function () {
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function parseJson(text) {
    try { return JSON.parse(text); } catch (e) { return { error: 'tile failed' }; }
  }
  function postTile(payload, done) {
    $.post(window.location.pathname, payload)
      .done(function (d) { done(parseJson(d)); })
      .fail(function () { done({ error: 'tile failed' }); });
  }
  function dateRange() {
    return {
      start_date: String($('#cd-start').val() || '').trim(),
      end_date: String($('#cd-end').val() || '').trim()
    };
  }
  function unavailable(sel, msg) {
    $(sel).html('<div class="cd-note bad">' + esc(msg || 'This section did not load.') + '</div>');
  }
  function renderBars(options) {
    var html = '';
    var maxC = 0;
    (options || []).forEach(function (o) { if (o.count > maxC) maxC = o.count; });
    (options || []).forEach(function (o) {
      if (!o.count) return;
      var barPct = maxC > 0 ? Math.round((o.count / maxC) * 100) : 0;
      if (o.is_other_group && o.variants && o.variants.length) {
        html += '<div><button type="button" class="cd-other-toggle">';
        html += '<span class="cd-chart-label">Other</span>';
        html += '<span class="cd-chart-track"><span class="cd-chart-fill" style="width:' + barPct + '%;">' + (o.pct || 0) + '%</span></span>';
        html += '<span class="cd-chart-count">' + o.count + '</span></button>';
        html += '<div class="cd-other-variants">';
        html += '<p class="cd-meta">' + (o.variant_count || o.variants.length) + ' free-text answers collapsed. Expand to view.</p>';
        (o.variants || []).forEach(function (v) {
          if (!v.count) return;
          var vp = maxC > 0 ? Math.round((v.count / maxC) * 100) : 0;
          html += '<div class="cd-chart-bar"><div class="cd-chart-label">' + esc(v.text) + '</div>';
          html += '<div class="cd-chart-track"><div class="cd-chart-fill" style="width:' + vp + '%;">' + (v.pct || 0) + '%</div></div>';
          html += '<div class="cd-chart-count">' + v.count + '</div></div>';
        });
        html += '</div></div>';
        return;
      }
      html += '<div class="cd-chart-bar"><div class="cd-chart-label">' + esc(o.text) + '</div>';
      html += '<div class="cd-chart-track"><div class="cd-chart-fill" style="width:' + barPct + '%;">' + (o.pct || 0) + '%</div></div>';
      html += '<div class="cd-chart-count">' + o.count + '</div></div>';
    });
    return html;
  }
  function renderHear(data) {
    if (data.error) { unavailable('#cd-hear', data.error === 'not authorized' ? 'Not authorized.' : data.error); return; }
    if (data.empty) { $('#cd-hear').html('<div class="cd-empty">' + esc(data.message || 'No matching questions found.') + '</div>'); return; }
    var html = '<p class="cd-meta">Combined from <strong>' + (data.question_count || 0) + '</strong> question';
    html += (data.question_count === 1 ? '' : 's');
    html += ' across <strong>' + (data.involvement_count || 0) + '</strong> involvement';
    html += (data.involvement_count === 1 ? '' : 's');
    if (data.start_date || data.end_date) {
      html += ' · ';
      if (data.start_date && data.end_date) html += esc(data.start_date) + ' to ' + esc(data.end_date);
      else if (data.start_date) html += 'from ' + esc(data.start_date);
      else html += 'through ' + esc(data.end_date);
    }
    html += '</p>';
    if (data.message) html += '<div class="cd-empty" style="margin-bottom:12px;">' + esc(data.message) + '</div>';
    html += '<p class="cd-meta">' + (data.answered || 0) + ' answered / ' + (data.blank || 0) + ' blank · ' + (data.completed_count || 0) + ' completed registrants</p>';
    html += renderBars(data.options || []);
    $('#cd-hear').html(html);
  }
  function loadHear() {
    var range = dateRange();
    $('#cd-hear').html('<div class="cd-empty">Loading...</div>');
    $('#cd-apply').prop('disabled', true);
    postTile({ tile: 'hear_about', start_date: range.start_date, end_date: range.end_date }, function (data) {
      $('#cd-apply').prop('disabled', false);
      renderHear(data);
    });
  }
  function orgTable(rows, emptyMsg, kind) {
    if (!rows || !rows.length) return '<div class="cd-empty">' + esc(emptyMsg) + '</div>';
    var html = '<p class="cd-list-write"><button type="button" class="cd-btn cd-btn-go cd-unpublish" data-kind="' + esc(kind) + '">Unpublish selected</button></p>';
    html += '<div class="list-actions"><p>' + rows.length + ' involvements. Click a header to sort.</p></div>';
    html += '<div class="cd-table-wrap"><table class="cd"><thead><tr>';
    html += '<th class="chk"><input type="checkbox" class="cd-check-all" data-kind="' + esc(kind) + '" title="Select all" /></th>';
    html += '<th class="col-sort" data-sort="text">Involvement</th>';
    html += '<th class="col-sort" data-sort="text">Program / Division</th>';
    html += '<th class="col-sort" data-sort="num">Members</th>';
    html += '<th class="col-sort" data-sort="text">First meeting</th>';
    html += '<th class="col-sort" data-sort="text">Last meeting</th>';
    html += '<th class="col-sort" data-sort="text">Location</th>';
    html += '</tr></thead><tbody>';
    rows.forEach(function (r) {
      var prog = [];
      if (r.program) prog.push(r.program);
      if (r.division) prog.push(r.division);
      html += '<tr>';
      html += '<td class="chk"><input type="checkbox" class="cd-unpub" data-kind="' + esc(kind) + '" value="' + esc(r.org_id) + '" /></td>';
      var orgId = parseInt(r.org_id, 10);
      var title = r.name ? r.name : ('Involvement ' + orgId);
      if (orgId > 0) {
        html += '<td><a class="cd-org-link" href="/Org/' + orgId + '" target="_blank" rel="noopener" title="Open involvement">' + esc(title) + '</a></td>';
      } else {
        html += '<td>' + esc(title) + '</td>';
      }
      html += '<td>' + (prog.length ? esc(prog.join(' / ')) : '<span class="cd-muted">—</span>') + '</td>';
      html += '<td class="num">' + esc(r.members) + '</td>';
      html += '<td>' + (r.first_meeting ? esc(r.first_meeting) : '<span class="cd-muted">—</span>') + '</td>';
      html += '<td>' + (r.last_meeting ? esc(r.last_meeting) : '<span class="cd-muted">—</span>') + '</td>';
      html += '<td>' + (r.location ? esc(r.location) : '<span class="cd-muted">—</span>') + '</td>';
      html += '</tr>';
    });
    html += '</tbody></table></div>';
    return html;
  }
  function selectedOrgIds(kind) {
    var ids = [];
    $('.cd-unpub[data-kind="' + kind + '"]:checked').each(function () {
      var id = parseInt($(this).val(), 10);
      if (id > 0) ids.push(id);
    });
    return ids;
  }
  function sermonTable(rows) {
    if (!rows || !rows.length) return '<div class="cd-empty">No resources in Sermon Notes / Sermon Outline and Conversation Guides.</div>';
    var html = '<p style="margin:0 0 12px;"><button type="button" class="cd-btn cd-btn-go" id="cd-sermon-resort">Sort newest start date first</button></p>';
    html += '<div class="list-actions"><p>' + rows.length + ' resources. Click a header to sort.</p></div>';
    html += '<div class="cd-table-wrap"><table class="cd"><thead><tr>';
    html += '<th class="col-sort" data-sort="num">Order</th>';
    html += '<th class="col-sort" data-sort="text">Resource</th>';
    html += '<th class="col-sort" data-sort="text">Start date</th>';
    html += '</tr></thead><tbody>';
    rows.forEach(function (r) {
      html += '<tr>';
      html += '<td class="num">' + (r.display_order == null ? '<span class="cd-muted">—</span>' : esc(r.display_order)) + '</td>';
      html += '<td>' + esc(r.name) + '</td>';
      html += '<td>' + (r.start_date ? esc(r.start_date) : '<span class="cd-muted">—</span>') + '</td>';
      html += '</tr>';
    });
    html += '</tbody></table></div>';
    return html;
  }
  function bindSort(root) {
    $(root).find('th.col-sort').off('click').on('click', function () {
      var $th = $(this);
      var $table = $th.closest('table');
      var idx = $th.index();
      var type = $th.attr('data-sort') || 'text';
      var dir = $th.attr('data-dir') === 'asc' ? 'desc' : 'asc';
      $table.find('th.col-sort').removeAttr('data-dir');
      $th.attr('data-dir', dir);
      var rows = $table.find('tbody tr').get();
      rows.sort(function (a, b) {
        var av = $(a).children().eq(idx).text().replace(/,/g, '').trim();
        var bv = $(b).children().eq(idx).text().replace(/,/g, '').trim();
        if (type === 'num') {
          av = parseFloat(av); bv = parseFloat(bv);
          if (isNaN(av)) av = dir === 'asc' ? Infinity : -Infinity;
          if (isNaN(bv)) bv = dir === 'asc' ? Infinity : -Infinity;
          return dir === 'asc' ? av - bv : bv - av;
        }
        if (av < bv) return dir === 'asc' ? -1 : 1;
        if (av > bv) return dir === 'asc' ? 1 : -1;
        return 0;
      });
      $.each(rows, function (_, row) { $table.children('tbody').append(row); });
    });
  }
  var loaded = { sites: false, mobile: false, sermon: false };
  function loadSites() {
    if (loaded.sites) return;
    $('#cd-sites').html('<div class="cd-empty">Loading...</div>');
    postTile({ tile: 'sites_published' }, function (data) {
      if (data.error) { unavailable('#cd-sites'); return; }
      loaded.sites = true;
      $('#cd-sites').html(orgTable(data.rows || [], 'No active involvements are published in Sites.', 'sites'));
      bindSort('#cd-sites');
    });
  }
  function loadMobile() {
    if (loaded.mobile) return;
    $('#cd-mobile').html('<div class="cd-empty">Loading...</div>');
    postTile({ tile: 'mobile_events' }, function (data) {
      if (data.error) { unavailable('#cd-mobile'); return; }
      loaded.mobile = true;
      $('#cd-mobile').html(orgTable(data.rows || [], 'No active involvements have Mobile Events enabled.', 'mobile'));
      bindSort('#cd-mobile');
    });
  }
  function loadSermon() {
    $('#cd-sermon').html('<div class="cd-empty">Loading...</div>');
    postTile({ tile: 'sermon_guides' }, function (data) {
      if (data.error) { unavailable('#cd-sermon'); return; }
      loaded.sermon = true;
      $('#cd-sermon').html(sermonTable(data.rows || []));
      bindSort('#cd-sermon');
    });
  }
  function showTab(tab) {
    $('.cd-tab').removeClass('active');
    $('.cd-tab[data-tab="' + tab + '"]').addClass('active');
    $('.cd-panel').removeClass('active');
    $('#cd-panel-' + tab).addClass('active');
    if (tab === 'sites') { loadSites(); loadMobile(); }
  }
  $(function () {
    $(document).on('click', '.cd-tab', function () { showTab($(this).attr('data-tab')); });
    $(document).on('click', '.cd-subtab', function () {
      var target = $(this).attr('data-jump');
      var $card = $('#' + target);
      $('.cd-subtab').removeClass('active');
      $(this).addClass('active');
      $card.find('.cd-collapse-body').addClass('open');
      $card.find('.cd-collapse-toggle').attr('aria-expanded', 'true');
      if ($card.length && $card[0].scrollIntoView) {
        $card[0].scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
    $(document).on('click', '#cd-apply', function () { loadHear(); });
    $(document).on('keydown', '#cd-start, #cd-end', function (e) {
      if (e.which === 13) { e.preventDefault(); loadHear(); }
    });
    $(document).on('click', '.cd-other-toggle', function () {
      $(this).next('.cd-other-variants').toggleClass('open');
    });
    $(document).on('click', '#cd-sites-toggle, #cd-mobile-toggle', function () {
      var bodyId = String($(this).attr('id') || '').replace('-toggle', '-body');
      var open = $('#' + bodyId).hasClass('open');
      if (open) {
        $('#' + bodyId).removeClass('open');
        $(this).attr('aria-expanded', 'false');
      } else {
        $('#' + bodyId).addClass('open');
        $(this).attr('aria-expanded', 'true');
      }
    });
    $(document).on('click', '#cd-sermon-toggle', function () {
      var open = $('#cd-sermon-body').hasClass('open');
      if (open) {
        $('#cd-sermon-body').removeClass('open');
        $(this).attr('aria-expanded', 'false');
      } else {
        $('#cd-sermon-body').addClass('open');
        $(this).attr('aria-expanded', 'true');
        if (!loaded.sermon) loadSermon();
      }
    });
    $(document).on('change', '.cd-check-all', function () {
      var kind = $(this).attr('data-kind');
      $('.cd-unpub[data-kind="' + kind + '"]').prop('checked', $(this).is(':checked'));
    });
    $(document).on('click', '.cd-unpublish', function () {
      var kind = $(this).attr('data-kind');
      var ids = selectedOrgIds(kind);
      if (!ids.length) {
        window.alert('Select at least one involvement.');
        return;
      }
      var where = kind === 'mobile' ? 'Mobile Events' : 'Sites';
      if (!window.confirm('Unpublish ' + ids.length + ' selected involvement' + (ids.length === 1 ? '' : 's') + ' from ' + where + '?')) return;
      var $btn = $(this);
      var target = kind === 'mobile' ? '#cd-mobile' : '#cd-sites';
      var emptyMsg = kind === 'mobile' ? 'No active involvements have Mobile Events enabled.' : 'No active involvements are published in Sites.';
      $btn.prop('disabled', true);
      postTile({
        action: kind === 'mobile' ? 'unpublish_mobile' : 'unpublish_sites',
        org_ids: ids.join(',')
      }, function (data) {
        $btn.prop('disabled', false);
        if (data.error || data.ok === false) {
          unavailable(target, data.error || data.message || 'The unpublish did not finish.');
          return;
        }
        $(target).html('<div class="cd-note ok">' + esc(data.message || 'Unpublished.') + '</div>' + orgTable(data.rows || [], emptyMsg, kind));
        bindSort(target);
      });
    });
    $(document).on('click', '#cd-sermon-resort', function () {
      if (!window.confirm('Resort Sermon Outline and Conversation Guides by start date, newest at the top? This changes Media display order.')) return;
      var $btn = $(this);
      $btn.prop('disabled', true);
      postTile({ action: 'resort_sermon_guides' }, function (data) {
        $btn.prop('disabled', false);
        if (data.error || data.ok === false) {
          unavailable('#cd-sermon', data.error || data.message || 'The sort did not finish.');
          return;
        }
        $('#cd-sermon').html('<div class="cd-note ok">' + esc(data.message || 'Sorted.') + '</div>' + sermonTable(data.rows || []));
        bindSort('#cd-sermon');
      });
    });
    loadHear();
  });
})();
</script>'''


def tile_hear_about():
    start_ymd = _parse_ymd(_form_val('start_date'))
    end_ymd = _parse_ymd(_form_val('end_date'))
    if start_ymd and end_ymd and start_ymd > end_ymd:
        _json_out({'error': 'Start date must be on or before end date.'})
        return
    _json_out(_build_hear_about_summary(start_ymd, end_ymd))


def tile_sites_published():
    _json_out({'rows': _org_rows('o.ShowInSites = 1')})


def tile_mobile_events():
    _json_out({'rows': _org_rows('o.MobileEventsEnabled = 1')})


def tile_sermon_guides():
    _json_out({'rows': _sermon_guide_rows()})


TILES = {
    'hear_about': tile_hear_about,
    'sites_published': tile_sites_published,
    'mobile_events': tile_mobile_events,
    'sermon_guides': tile_sermon_guides,
}


def _run_tile(name):
    fn = TILES.get(name)
    if not fn:
        _json_out({'error': 'unknown tile'})
        return
    try:
        fn()
    except Exception:
        _json_out({'error': 'tile failed'})


model.Header = 'Communications Dashboard'
model.Title = 'Communications Dashboard'

try:
    if not _allowed():
        if _is_post():
            print '{"error": "not authorized"}'
        else:
            model.Form = _styles() + '<div class="cd-root"><div class="cd-note bad">Admin, or both Staff and Communications, is required.</div></div>'
    elif not _is_post():
        model.Form = _shell()
        model.Script = _script()
    else:
        action = _form_val('action')
        if action == 'resort_sermon_guides':
            try:
                _json_out(_resort_sermon_guides())
            except Exception:
                _json_out({'error': 'tile failed', 'ok': False})
        elif action == 'unpublish_sites':
            try:
                _json_out(_unpublish_orgs(_parse_org_ids(_form_val('org_ids')), 'ShowInSites'))
            except Exception:
                _json_out({'error': 'tile failed', 'ok': False})
        elif action == 'unpublish_mobile':
            try:
                _json_out(_unpublish_orgs(_parse_org_ids(_form_val('org_ids')), 'MobileEventsEnabled'))
            except Exception:
                _json_out({'error': 'tile failed', 'ok': False})
        else:
            _run_tile(_form_val('tile'))
except Exception:
    if _is_post():
        print '{"error": "tile failed"}'
    else:
        model.Form = _styles() + '<div class="cd-root"><div class="cd-note bad">This page did not load.</div></div>'
