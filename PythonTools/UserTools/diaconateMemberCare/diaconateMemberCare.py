#Roles=Admin,Staff,Elders,Diaconate
# Category: User Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: diaconateMemberCare.py
# Purpose: Diaconate member-care roster for one involvement. Shows phone,
#   Known, MC Member, Missional Community enrollments, and Assigned Deacon.
#   Opens a contact card, adds and reads Deacon Note records limited to the
#   Diaconate role, updates subgroups and the Assigned Deacon extra value,
#   lists roster people who are not in a Missional Community, and imports
#   church Members who are not yet in the involvement.
# Author: FCC IT
# Date: 2026-12-29
#
# Install: Special Content -> Python Scripts -> name diaconateMemberCare
# Run: /PyScriptForm/diaconateMemberCare
#
# Look: User Tool (Standards/StyleGuides/USER_TOOL_STANDARD.md).
# The first line and ROLES are the same set. /PyScriptForm ignores the
# header, so the script also calls model.UserIsInRole before any query.
# GET paints the shell only. Roster, Status Update, New Member Import, contact cards,
# notes, and writes are POST actions. A POST prints JSON.
# Writes run only on POST, after the role check, and only for people in
# the expected set. The button asks before a write.
#
# Roles are Admin, Staff, Elders, and Diaconate. The page shows addresses,
# phones, emails, birthdays, and deacon notes, and it can change membership.
# Access alone is the Involvement Dashboard audience and is too wide for
# that data. Elders and Diaconate are included so deacon care can open
# the page. Notes are limited to the Diaconate role.
#
# IronPython 2.7: no f-strings, no except/as.
# PyScriptForm: model.Form and model.Script on GET. POST prints JSON only.

import sys

SCRIPT_PATH = '/PyScriptForm/diaconateMemberCare'
# Same names as the #Roles= line. Any one of them may open the page.
ROLES = ('Admin', 'Staff', 'Elders', 'Diaconate')

# Named configuration. Involvement 1987 and these labels were requested.
ORG_ID = 1987
SUBGROUP_KNOWN = 'Known'
SUBGROUP_IN_MC = 'In MC'
SUBGROUP_NOT_IN_MC = 'Not in MC'
EV_ASSIGNED_DEACON = 'Assigned Deacon'
NOTE_KEYWORD = 'Deacon Note'
NOTE_LIMIT_ROLE = 'Diaconate'
MC_ORG_TYPE = 'Missional Community'
ORG_STATUS_ACTIVE = 30
LEADER_ATTENDANCE_TYPE = 10
MEMBER_STATUS_MEMBER = 'Member'
NOTE_TEXT_MAX = 4000
DEACON_TEXT_MAX = 100
IMPORT_CAP = 2000
# One import POST joins at most this many people. The page sends larger
# Select All imports in groups of this size after one confirmation.
IMPORT_BATCH = 100
# One status POST updates at most this many people. The page sends a larger
# Select All update in groups of this size after one confirmation.
STATUS_BATCH = 100

BRAND = {
    'black-pearl': '#001429',
    'downriver': '#012B58',
    'azure': '#019CFF',
    'hawkes': '#CCEBFF',
    'linen': '#F5F4E8',
    'light-gray': '#F5F5F5',
    'forest': '#005C3B',
    'deep-copper': '#801D13',
    'vermillion': '#E52300',
    'crusta': '#FF7941',
}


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


def _html(val):
    s = _s(val)
    return (s
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;')
            .replace("'", '&#39;'))


def _int_or_none(val):
    s = _s(val)
    if s == '':
        return None
    try:
        return int(float(s))
    except:
        return None


def _i(val, default=0):
    n = _int_or_none(val)
    if n is None:
        return default
    return n


def _row_val(row, name, default=None):
    try:
        return getattr(row, name)
    except:
        return default


def _get(name, default=None):
    v = None
    try:
        if hasattr(model, 'Data') and hasattr(model.Data, name):
            v = getattr(model.Data, name)
    except:
        v = None
    if v is None or _s(v) == '':
        try:
            v = Data.GetValue(name)
        except:
            v = None
    if v is None or _s(v) == '':
        return default
    return v


def _script_url():
    name = _s(model.ScriptName)
    if not name:
        return SCRIPT_PATH
    return '/PyScriptForm/' + name


def _in_role(name):
    try:
        return bool(model.UserIsInRole(name))
    except:
        return False


def _role_ok():
    # SEC-01: /PyScriptForm does not read #Roles=. Check the same names.
    for name in ROLES:
        if _in_role(name):
            return True
    return False


def _is_post():
    try:
        return _s(model.HttpMethod).lower() == 'post'
    except:
        return False


def _json_quote(text):
    s = _s(text)
    parts = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            parts.append('\\"')
        elif ch == '\\':
            parts.append('\\\\')
        elif ch == '\n':
            parts.append('\\n')
        elif ch == '\r':
            parts.append('\\r')
        elif ch == '\t':
            parts.append('\\t')
        elif o < 32 or o > 126:
            parts.append('\\u%04x' % o)
        else:
            parts.append(ch)
    parts.append('"')
    return ''.join(parts)


def _json_dump(obj):
    if obj is None:
        return 'null'
    if obj is True:
        return 'true'
    if obj is False:
        return 'false'
    if isinstance(obj, (int, long)) and not isinstance(obj, bool):
        return str(int(obj))
    if isinstance(obj, float):
        return str(obj)
    if isinstance(obj, dict):
        parts = []
        for key in obj:
            parts.append(_json_quote(key) + ':' + _json_dump(obj[key]))
        return '{' + ','.join(parts) + '}'
    if isinstance(obj, (list, tuple)):
        return '[' + ','.join([_json_dump(item) for item in obj]) + ']'
    return _json_quote(obj)


def _json_out(obj):
    print _json_dump(obj)
    try:
        sys.stdout.flush()
    except:
        pass


def _fmt_phone(val):
    s = _s(val)
    if not s:
        return ''
    digits = []
    for ch in s:
        if ch >= '0' and ch <= '9':
            digits.append(ch)
    d = ''.join(digits)
    if len(d) == 11 and d[0] == '1':
        d = d[1:]
    if len(d) == 10:
        return '(' + d[0:3] + ') ' + d[3:6] + '-' + d[6:10]
    if len(d) == 7:
        return d[0:3] + '-' + d[3:7]
    return s


def _date_label(val):
    if val is None or _s(val) == '':
        return ''
    try:
        return _s(val.ToString('MMM d, yyyy'))
    except:
        text = _s(val)
        if len(text) >= 10 and text[4:5] == '-' and text[7:8] == '-':
            return text[:10]
        return text[:10]


def _birthday_label(row):
    month = _int_or_none(_row_val(row, 'BirthMonth'))
    day = _int_or_none(_row_val(row, 'BirthDay'))
    year = _int_or_none(_row_val(row, 'BirthYear'))
    if not month or not day:
        if year:
            return str(year)
        return ''
    names = (
        '', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
        'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    )
    if month < 1 or month > 12:
        return ''
    label = names[month] + ' ' + str(day)
    if year:
        label = label + ', ' + str(year)
    return label


def _age_from_birth(row):
    age = _int_or_none(_row_val(row, 'Age'))
    if age is not None and age >= 0:
        return age
    year = _int_or_none(_row_val(row, 'BirthYear'))
    if year is None:
        return None
    month = _int_or_none(_row_val(row, 'BirthMonth')) or 1
    day = _int_or_none(_row_val(row, 'BirthDay')) or 1
    if month < 1 or month > 12:
        month = 1
    if day < 1 or day > 31:
        day = 1
    try:
        from System import DateTime
        today = DateTime.Today
        age = int(today.Year) - year
        if (int(today.Month) < month or
                (int(today.Month) == month and int(today.Day) < day)):
            age = age - 1
        if age < 0:
            return None
        return age
    except:
        return None


def _parse_ids(raw):
    found = []
    seen = {}
    for part in _s(raw).split(','):
        pid = _i(part, 0)
        if pid > 0 and pid not in seen:
            seen[pid] = 1
            found.append(pid)
    return found


def _ids_csv(ids):
    return ','.join([str(int(pid)) for pid in ids])


# Same visibility as the involvement dashboard: LimitToRole + OrgLeadersOnly.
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
            p = model.DynamicData()
            p.pid = pid
            rows = list(q.QuerySql(
                "SELECT TOP 1 UserId FROM dbo.Users "
                "WHERE PeopleId = @pid ORDER BY UserId",
                p))
            if rows:
                uid = _i(_row_val(rows[0], 'UserId'), 0)
        except:
            uid = 0
    return {'people_id': pid, 'user_id': uid, 'olo': 1 if olo else 0}


def _org_visible():
    """True when this user may open involvement ORG_ID."""
    sql = """
SELECT TOP 1 o.OrganizationId, o.OrganizationName
FROM dbo.Organizations o
WHERE o.OrganizationId = @OrgId
""" + _ORG_ACCESS_SQL
    auth = _auth_context()
    params = model.DynamicData()
    params.OrgId = ORG_ID
    params.userId = auth['user_id']
    params.pid = auth['people_id']
    params.olo = auth['olo']
    rows = list(q.QuerySql(sql, params))
    if not rows:
        return None
    return _s(_row_val(rows[0], 'OrganizationName')) or (
        'Involvement ' + str(ORG_ID))


def _keyword_id():
    sql = """
SELECT TOP 1 KeywordId
FROM dbo.Keyword
WHERE Description = @desc
"""
    p = model.DynamicData()
    p.desc = NOTE_KEYWORD
    rows = list(q.QuerySql(sql, p))
    if not rows:
        return 0
    return _i(_row_val(rows[0], 'KeywordId'), 0)


def _role_id_by_name(role_name):
    """RoleId for a role name. 0 when that role does not exist."""
    sql = """
SELECT TOP 1 RoleId
FROM dbo.Roles
WHERE RoleName = @roleName
"""
    p = model.DynamicData()
    p.roleName = role_name
    try:
        rows = list(q.QuerySql(sql, p))
        if rows:
            return _i(_row_val(rows[0], 'RoleId'), 0)
    except:
        pass
    return 0


def _viewer_pid():
    try:
        return int(model.UserPeopleId or 0)
    except:
        return 0


def _can_see_private_notes():
    return _in_role('ViewPrivateTouchpoints')


# TouchPoint note visibility: no role limit, the viewer has that role,
# the viewer owns or is assigned the note, or ViewPrivateTouchpoints.
# Admin alone does not see a note limited to a role the viewer lacks.
_NOTE_ACCESS_SQL = """
  AND (
        @seePrivate = 1
        OR tn.RoleId IS NULL
        OR tn.OwnerId = @viewerPid
        OR tn.AssigneeId = @viewerPid
        OR EXISTS (
            SELECT 1
            FROM dbo.Users u
            INNER JOIN dbo.UserRole ur ON ur.UserId = u.UserId
            WHERE u.PeopleId = @viewerPid
              AND ur.RoleId = tn.RoleId
        )
      )
"""


def _bind_note_access(params):
    params.seePrivate = 1 if _can_see_private_notes() else 0
    params.viewerPid = _viewer_pid()
    return params


def _active_keywords():
    sql = """
SELECT Description
FROM dbo.Keyword
WHERE ISNULL(IsActive, 1) = 1
  AND LTRIM(RTRIM(ISNULL(Description, ''))) <> ''
ORDER BY Description
"""
    found = []
    seen = {}
    try:
        rows = list(q.QuerySql(sql))
    except:
        rows = []
    for row in rows:
        desc = _s(_row_val(row, 'Description'))
        if not desc or desc in seen:
            continue
        seen[desc] = 1
        found.append(desc)
    if NOTE_KEYWORD not in seen:
        found.insert(0, NOTE_KEYWORD)
    return found


_PHONE_SQL = """
COALESCE(
    NULLIF(LTRIM(RTRIM(pe.CellPhone)), ''),
    NULLIF(LTRIM(RTRIM(f.HomePhone)), '')
)
"""

_LIVE_PERSON_SQL = """
  AND ISNULL(pe.IsDeceased, 0) = 0
  AND pe.DeceasedDate IS NULL
  AND ISNULL(pe.ArchivedFlag, 0) = 0
"""

_CURRENT_MEMBER_SQL = """
  AND ISNULL(om.Pending, 0) = 0
  AND om.InactiveDate IS NULL
"""


def _roster_sql():
    return """
SELECT
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(
        ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')
    ))) AS PersonName,
    pe.LastName,
    pe.FirstName,
    """ + _PHONE_SQL + """ AS Phone,
    CASE WHEN known.PeopleId IS NULL THEN 0 ELSE 1 END AS IsKnown,
    CASE
        WHEN inmc.PeopleId IS NOT NULL THEN @inMc
        WHEN notmc.PeopleId IS NOT NULL THEN @notMc
        ELSE ''
    END AS McMember,
    ISNULL(NULLIF(LTRIM(RTRIM(ev.StrValue)), ''),
           ISNULL(ev.Data, '')) AS AssignedDeacon,
    ISNULL(notes.NoteCount, 0) AS NoteCount
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN dbo.Families f ON f.FamilyId = pe.FamilyId
LEFT JOIN dbo.PeopleExtra ev
    ON ev.PeopleId = pe.PeopleId AND ev.Field = @evName
LEFT JOIN (
    SELECT omt.PeopleId
    FROM dbo.OrgMemMemTags omt
    INNER JOIN dbo.MemberTags mt
        ON mt.Id = omt.MemberTagId AND mt.OrgId = omt.OrgId
    WHERE omt.OrgId = @OrgId
      AND mt.Name = @knownName
) known ON known.PeopleId = pe.PeopleId
LEFT JOIN (
    SELECT omt.PeopleId
    FROM dbo.OrgMemMemTags omt
    INNER JOIN dbo.MemberTags mt
        ON mt.Id = omt.MemberTagId AND mt.OrgId = omt.OrgId
    WHERE omt.OrgId = @OrgId
      AND mt.Name = @inMc
) inmc ON inmc.PeopleId = pe.PeopleId
LEFT JOIN (
    SELECT omt.PeopleId
    FROM dbo.OrgMemMemTags omt
    INNER JOIN dbo.MemberTags mt
        ON mt.Id = omt.MemberTagId AND mt.OrgId = omt.OrgId
    WHERE omt.OrgId = @OrgId
      AND mt.Name = @notMc
) notmc ON notmc.PeopleId = pe.PeopleId
LEFT JOIN (
    SELECT tn.AboutPersonId AS PeopleId, COUNT(*) AS NoteCount
    FROM dbo.TaskNote tn
    INNER JOIN dbo.TaskNoteKeyword tnk
        ON tnk.TaskNoteId = tn.TaskNoteId
    INNER JOIN dbo.Keyword k ON k.KeywordId = tnk.KeywordId
    WHERE ISNULL(tn.IsArchived, 0) = 0
      AND k.Description = @noteKeyword
""" + _NOTE_ACCESS_SQL + """
    GROUP BY tn.AboutPersonId
) notes ON notes.PeopleId = pe.PeopleId
WHERE om.OrganizationId = @OrgId
""" + _CURRENT_MEMBER_SQL + _LIVE_PERSON_SQL + """
ORDER BY pe.LastName, pe.FirstName, pe.PeopleId
"""


def _roster_params():
    p = model.DynamicData()
    p.OrgId = ORG_ID
    p.evName = EV_ASSIGNED_DEACON
    p.knownName = SUBGROUP_KNOWN
    p.inMc = SUBGROUP_IN_MC
    p.notMc = SUBGROUP_NOT_IN_MC
    p.noteKeyword = NOTE_KEYWORD
    return _bind_note_access(p)


def _person_name_sql(alias):
    return (
        "ISNULL(" + alias + ".Name2, LTRIM(RTRIM(ISNULL(" + alias +
        ".FirstName, '') + ' ' + ISNULL(" + alias + ".LastName, ''))))"
    )


def _load_mc_enrollments(people_ids):
    """Current enrollments in active Missional Community involvements.

    One query for the roster, then one query for leaders of those
    involvements. Returns people_id -> list of {id, name, leaders}.
    """
    found = {}
    if not people_ids:
        return found
    csv = _ids_csv(people_ids)
    auth = _auth_context()
    sql = """
SELECT
    om.PeopleId,
    o.OrganizationId,
    o.OrganizationName
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Organizations o ON o.OrganizationId = om.OrganizationId
INNER JOIN lookup.OrganizationType ot ON ot.Id = o.OrganizationTypeId
WHERE om.PeopleId IN (""" + csv + """)
  AND ISNULL(om.Pending, 0) = 0
  AND om.InactiveDate IS NULL
  AND o.OrganizationStatusId = @activeStatus
  AND LTRIM(RTRIM(ISNULL(ot.Description, ''))) = @mcType
""" + _ORG_ACCESS_SQL + """
ORDER BY o.OrganizationName, o.OrganizationId
"""
    params = model.DynamicData()
    params.activeStatus = ORG_STATUS_ACTIVE
    params.mcType = MC_ORG_TYPE
    params.userId = auth['user_id']
    params.pid = auth['people_id']
    params.olo = auth['olo']
    org_ids = []
    seen_org = {}
    rows = []
    try:
        rows = list(q.QuerySql(sql, params))
    except:
        rows = []
    for row in rows:
        pid = _i(_row_val(row, 'PeopleId'), 0)
        oid = _i(_row_val(row, 'OrganizationId'), 0)
        if pid <= 0 or oid <= 0:
            continue
        if pid not in found:
            found[pid] = []
        found[pid].append({
            'id': oid,
            'name': _s(_row_val(row, 'OrganizationName'), 'Involvement ' + str(oid)),
            'leaders': [],
        })
        if oid not in seen_org:
            seen_org[oid] = 1
            org_ids.append(oid)
    leaders = _load_mc_leaders(org_ids)
    for pid in found:
        for item in found[pid]:
            item['leaders'] = leaders.get(item['id'], [])
    return found


def _load_mc_leaders(org_ids):
    """Leaders for the given involvements, in one query."""
    found = {}
    if not org_ids:
        return found
    csv = _ids_csv(org_ids)
    sql = """
SELECT
    om.OrganizationId,
    """ + _person_name_sql('pe') + """ AS PersonName
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN lookup.MemberType mt ON mt.Id = om.MemberTypeId
WHERE om.OrganizationId IN (""" + csv + """)
  AND ISNULL(om.Pending, 0) = 0
  AND om.InactiveDate IS NULL
""" + _LIVE_PERSON_SQL + """
  AND (
        ISNULL(mt.AttendanceTypeId, 0) = @leaderType
        OR UPPER(LTRIM(RTRIM(ISNULL(mt.Description, '')))) LIKE '%LEADER%'
      )
ORDER BY om.OrganizationId, pe.LastName, pe.FirstName, pe.PeopleId
"""
    params = model.DynamicData()
    params.leaderType = LEADER_ATTENDANCE_TYPE
    rows = []
    try:
        rows = list(q.QuerySql(sql, params))
    except:
        rows = []
    for row in rows:
        oid = _i(_row_val(row, 'OrganizationId'), 0)
        name = _s(_row_val(row, 'PersonName'))
        if oid <= 0 or not name:
            continue
        if oid not in found:
            found[oid] = []
        if name not in found[oid]:
            found[oid].append(name)
    return found


def _mc_label(orgs):
    names = []
    for item in orgs or []:
        names.append(item.get('name') or '')
    return ', '.join([n for n in names if n])


def _load_roster_rows():
    rows = list(q.QuerySql(_roster_sql(), _roster_params()))
    people = []
    ids = []
    for row in rows:
        pid = _i(_row_val(row, 'PeopleId'), 0)
        if pid <= 0:
            continue
        known = _i(_row_val(row, 'IsKnown'), 0) == 1
        people.append({
            'people_id': pid,
            'name': _s(_row_val(row, 'PersonName'), '(Unknown)'),
            'phone': _fmt_phone(_row_val(row, 'Phone')),
            'known': 'Yes' if known else '',
            'mc': _s(_row_val(row, 'McMember')),
            'deacon': _s(_row_val(row, 'AssignedDeacon')),
            'note_count': _i(_row_val(row, 'NoteCount'), 0),
            'mc_orgs': [],
            'mc_names': '',
        })
        ids.append(pid)
    enrollments = _load_mc_enrollments(ids)
    for person in people:
        orgs = enrollments.get(person['people_id'], [])
        person['mc_orgs'] = orgs
        person['mc_names'] = _mc_label(orgs)
    return people


def _mc_check_rows(people):
    missing = []
    for person in people:
        if not person.get('mc_orgs'):
            missing.append(person)
    return missing


def _member_id_set():
    sql = """
SELECT om.PeopleId
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
WHERE om.OrganizationId = @OrgId
""" + _CURRENT_MEMBER_SQL + _LIVE_PERSON_SQL
    p = model.DynamicData()
    p.OrgId = ORG_ID
    found = {}
    for row in q.QuerySql(sql, p):
        pid = _i(_row_val(row, 'PeopleId'), 0)
        if pid > 0:
            found[pid] = 1
    return found


def _in_expected_members(ids):
    allowed = _member_id_set()
    kept = []
    for pid in ids:
        if pid in allowed:
            kept.append(pid)
    return kept


def _load_contact(people_id):
    sql = """
SELECT TOP 1
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(
        ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')
    ))) AS PersonName,
    pe.FirstName,
    pe.LastName,
    pe.NickName,
    pe.EmailAddress,
    pe.EmailAddress2,
    pe.CellPhone,
    pe.WorkPhone,
    f.HomePhone,
    f.AddressLineOne,
    f.AddressLineTwo,
    f.CityName,
    f.StateCode,
    f.ZipCode,
    pe.BirthMonth,
    pe.BirthDay,
    pe.BirthYear,
    pe.Age,
    ISNULL(g.Description, '') AS Gender,
    ISNULL(ms.Description, '') AS MaritalStatus,
    pe.WeddingDate,
    ISNULL(mst.Description, '') AS MemberStatus
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People pe ON pe.PeopleId = om.PeopleId
LEFT JOIN dbo.Families f ON f.FamilyId = pe.FamilyId
LEFT JOIN lookup.Gender g ON g.Id = pe.GenderId
LEFT JOIN lookup.MaritalStatus ms ON ms.Id = pe.MaritalStatusId
LEFT JOIN lookup.MemberStatus mst ON mst.Id = pe.MemberStatusId
WHERE om.OrganizationId = @OrgId
  AND pe.PeopleId = @pid
""" + _CURRENT_MEMBER_SQL + _LIVE_PERSON_SQL
    p = model.DynamicData()
    p.OrgId = ORG_ID
    p.pid = people_id
    rows = list(q.QuerySql(sql, p))
    if not rows:
        return None
    row = rows[0]
    age = _age_from_birth(row)
    addr_parts = []
    line1 = _s(_row_val(row, 'AddressLineOne'))
    line2 = _s(_row_val(row, 'AddressLineTwo'))
    city = _s(_row_val(row, 'CityName'))
    state = _s(_row_val(row, 'StateCode'))
    zipc = _s(_row_val(row, 'ZipCode'))
    if line1:
        addr_parts.append(line1)
    if line2:
        addr_parts.append(line2)
    city_line = city
    if state:
        city_line = (city_line + ', ' + state).strip(', ')
    if zipc:
        city_line = (city_line + ' ' + zipc).strip()
    if city_line:
        addr_parts.append(city_line)
    return {
        'people_id': people_id,
        'name': _s(_row_val(row, 'PersonName'), '(Unknown)'),
        'nickname': _s(_row_val(row, 'NickName')),
        'address': ', '.join(addr_parts),
        'cell': _fmt_phone(_row_val(row, 'CellPhone')),
        'home': _fmt_phone(_row_val(row, 'HomePhone')),
        'work': _fmt_phone(_row_val(row, 'WorkPhone')),
        'email': _s(_row_val(row, 'EmailAddress')),
        'email2': _s(_row_val(row, 'EmailAddress2')),
        'birthday': _birthday_label(row),
        'age': '' if age is None else str(age),
        'gender': _s(_row_val(row, 'Gender')),
        'marital': _s(_row_val(row, 'MaritalStatus')),
        'wedding': _date_label(_row_val(row, 'WeddingDate')),
        'member_status': _s(_row_val(row, 'MemberStatus')),
    }


def _load_notes(people_id):
    sql = """
SELECT tn.TaskNoteId, tn.Notes, tn.CreatedDate,
       ISNULL(owner.Name2, '') AS OwnerName
FROM dbo.TaskNote tn
INNER JOIN dbo.TaskNoteKeyword tnk ON tnk.TaskNoteId = tn.TaskNoteId
INNER JOIN dbo.Keyword k ON k.KeywordId = tnk.KeywordId
LEFT JOIN dbo.People owner ON owner.PeopleId = tn.OwnerId
WHERE tn.AboutPersonId = @pid
  AND k.Description = @noteKeyword
  AND ISNULL(tn.IsArchived, 0) = 0
""" + _NOTE_ACCESS_SQL + """
ORDER BY tn.CreatedDate DESC, tn.TaskNoteId DESC
"""
    p = model.DynamicData()
    p.pid = people_id
    p.noteKeyword = NOTE_KEYWORD
    _bind_note_access(p)
    notes = []
    for row in q.QuerySql(sql, p):
        notes.append({
            'id': _i(_row_val(row, 'TaskNoteId'), 0),
            'text': _s(_row_val(row, 'Notes')),
            'when': _date_label(_row_val(row, 'CreatedDate')),
            'owner': _s(_row_val(row, 'OwnerName')),
        })
    return notes


def _new_members_sql():
    return """
SELECT TOP """ + str(int(IMPORT_CAP)) + """
    pe.PeopleId,
    ISNULL(pe.Name2, LTRIM(RTRIM(
        ISNULL(pe.FirstName, '') + ' ' + ISNULL(pe.LastName, '')
    ))) AS PersonName,
    """ + _PHONE_SQL + """ AS Phone,
    ISNULL(pe.EmailAddress, '') AS EmailAddress,
    pe.Age,
    pe.BirthYear,
    pe.BirthMonth,
    pe.BirthDay
FROM dbo.People pe
INNER JOIN lookup.MemberStatus ms ON ms.Id = pe.MemberStatusId
LEFT JOIN dbo.Families f ON f.FamilyId = pe.FamilyId
WHERE LTRIM(RTRIM(ms.Description)) = @statusName
""" + _LIVE_PERSON_SQL + """
  AND NOT EXISTS (
        SELECT 1
        FROM dbo.OrganizationMembers om
        WHERE om.OrganizationId = @OrgId
          AND om.PeopleId = pe.PeopleId
          AND ISNULL(om.Pending, 0) = 0
          AND om.InactiveDate IS NULL
      )
ORDER BY pe.LastName, pe.FirstName, pe.PeopleId
"""


def _load_new_members():
    p = model.DynamicData()
    p.OrgId = ORG_ID
    p.statusName = MEMBER_STATUS_MEMBER
    people = []
    for row in q.QuerySql(_new_members_sql(), p):
        pid = _i(_row_val(row, 'PeopleId'), 0)
        if pid <= 0:
            continue
        age = _age_from_birth(row)
        people.append({
            'people_id': pid,
            'name': _s(_row_val(row, 'PersonName'), '(Unknown)'),
            'phone': _fmt_phone(_row_val(row, 'Phone')),
            'email': _s(_row_val(row, 'EmailAddress')),
            'age': '' if age is None else str(age),
        })
    return people


def _import_candidates(ids):
    """People who are living Members and not current members of ORG_ID."""
    if not ids:
        return []
    csv = _ids_csv(ids)
    sql = """
SELECT pe.PeopleId
FROM dbo.People pe
INNER JOIN lookup.MemberStatus ms ON ms.Id = pe.MemberStatusId
WHERE pe.PeopleId IN (""" + csv + """)
  AND LTRIM(RTRIM(ms.Description)) = @statusName
""" + _LIVE_PERSON_SQL + """
  AND NOT EXISTS (
        SELECT 1
        FROM dbo.OrganizationMembers om
        WHERE om.OrganizationId = @OrgId
          AND om.PeopleId = pe.PeopleId
          AND ISNULL(om.Pending, 0) = 0
          AND om.InactiveDate IS NULL
      )
"""
    p = model.DynamicData()
    p.OrgId = ORG_ID
    p.statusName = MEMBER_STATUS_MEMBER
    found = []
    seen = {}
    for row in q.QuerySql(sql, p):
        pid = _i(_row_val(row, 'PeopleId'), 0)
        if pid > 0 and pid not in seen:
            seen[pid] = 1
            found.append(pid)
    return found


def _set_known(people_id, want):
    if want:
        model.AddSubGroup(int(people_id), int(ORG_ID), SUBGROUP_KNOWN)
    else:
        model.RemoveSubGroup(int(people_id), int(ORG_ID), SUBGROUP_KNOWN)


def _set_mc(people_id, value):
    pid = int(people_id)
    oid = int(ORG_ID)
    if value == SUBGROUP_IN_MC:
        try:
            model.RemoveSubGroup(pid, oid, SUBGROUP_NOT_IN_MC)
        except:
            pass
        model.AddSubGroup(pid, oid, SUBGROUP_IN_MC)
    elif value == SUBGROUP_NOT_IN_MC:
        try:
            model.RemoveSubGroup(pid, oid, SUBGROUP_IN_MC)
        except:
            pass
        model.AddSubGroup(pid, oid, SUBGROUP_NOT_IN_MC)
    elif value == 'none':
        try:
            model.RemoveSubGroup(pid, oid, SUBGROUP_IN_MC)
        except:
            pass
        try:
            model.RemoveSubGroup(pid, oid, SUBGROUP_NOT_IN_MC)
        except:
            pass
    else:
        raise Exception('Unknown MC value.')


def _set_deacon(people_id, text, clear):
    pid = int(people_id)
    if clear or not _s(text):
        model.DeleteExtraValue(pid, EV_ASSIGNED_DEACON)
        return
    model.AddExtraValueText(pid, EV_ASSIGNED_DEACON, _s(text))


def _apply_status(ids, known_mode, mc_mode, deacon_mode, deacon_text):
    changed = 0
    errors = []
    for pid in ids:
        try:
            if known_mode == 'yes':
                _set_known(pid, True)
            elif known_mode == 'no':
                _set_known(pid, False)
            if mc_mode and mc_mode != 'keep':
                _set_mc(pid, mc_mode)
            if deacon_mode == 'set':
                _set_deacon(pid, deacon_text, False)
            elif deacon_mode == 'clear':
                _set_deacon(pid, '', True)
            changed += 1
        except Exception, ex:
            errors.append(str(pid) + ': ' + _s(ex)[:80])
    return changed, errors


def _add_note(people_id, keyword_desc, note_text):
    note_text = _s(note_text)
    keyword_desc = _s(keyword_desc) or NOTE_KEYWORD
    if not note_text:
        return False, 'Write a note before saving.'
    if len(note_text) > NOTE_TEXT_MAX:
        return False, 'That note is too long.'
    kid = 0
    sql = """
SELECT TOP 1 KeywordId
FROM dbo.Keyword
WHERE Description = @desc
"""
    p = model.DynamicData()
    p.desc = keyword_desc
    rows = list(q.QuerySql(sql, p))
    if rows:
        kid = _i(_row_val(rows[0], 'KeywordId'), 0)
    if kid <= 0:
        return False, 'Keyword "' + keyword_desc + '" was not found.'
    owner = 0
    try:
        owner = int(model.UserPeopleId or 0)
    except:
        owner = 0
    if owner <= 0:
        return False, 'You must be signed in to add a note.'
    role_id = _role_id_by_name(NOTE_LIMIT_ROLE)
    if role_id <= 0:
        return False, ('Role "' + NOTE_LIMIT_ROLE +
                       '" was not found. The note was not saved.')
    try:
        # CreateTaskNote(owner, about, assignee, roleId, isNote,
        #   instructions, notes, dueDate, keywords, sendEmails)
        tnid = model.CreateTaskNote(
            owner, people_id, None, role_id, True, '', note_text,
            None, [kid], False)
        tnid = _i(tnid, 0)
    except Exception, ex:
        return False, _s(ex)[:120] or 'The note could not be saved.'
    if tnid <= 0:
        return False, 'The note could not be saved.'
    return True, ''


def _brand_css():
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    css = _s(css)
    if not css or '<' in css:
        return ''
    return '<style type="text/css">' + css + '</style>'


def _styles():
    return """
<style>
.dashboard-container {
    max-width: 1400px;
    margin: 0 auto;
    padding: 20px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
        sans-serif;
    color: #001429;
}
.dashboard-header {
    background: linear-gradient(135deg, #012b58 0%, #012b58 25%,
        #019cff 100%);
    color: white;
    padding: 24px 30px 30px;
    border-radius: 12px;
    margin-bottom: 20px;
    box-shadow: 0 4px 15px rgba(1, 43, 88, 0.35);
}
.dashboard-header h1 { margin: 0 0 10px 0; font-size: 32px; color: white; }
.dashboard-header h1 a { color: inherit; text-decoration: none; }
.dashboard-header h1 a:hover { text-decoration: underline; }
.dashboard-header p { margin: 0; opacity: 0.9; }
.dash-tabs {
    display: flex;
    gap: 8px;
    margin-bottom: 20px;
    flex-wrap: wrap;
}
.dash-tab {
    border: 2px solid #e2e8f0;
    background: white;
    color: #475569;
    padding: 10px 18px;
    border-radius: 8px;
    font-weight: 600;
    cursor: pointer;
}
.dash-tab.active {
    border-color: #012b58;
    background: #012b58;
    color: #f5f4e8;
}
.dash-tab-refresh {
    border: 2px solid #e2e8f0;
    background: white;
    color: #475569;
    padding: 10px 14px;
    border-radius: 8px;
    font-weight: 600;
    cursor: pointer;
    margin-left: auto;
}
.dash-tab-refresh:hover { border-color: #019cff; color: #012b58; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }
.section {
    background: white;
    padding: 25px;
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    margin-bottom: 20px;
}
.section-title {
    font-size: 20px;
    font-weight: 600;
    margin: 0 0 16px 0;
    color: #1e293b;
}
.stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 20px;
    margin-bottom: 20px;
}
.stat-card {
    background: white;
    padding: 25px;
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    text-align: center;
}
.stat-card-clickable {
    cursor: pointer;
    border: 2px solid transparent;
}
.stat-card-clickable:hover {
    box-shadow: 0 4px 14px rgba(1, 43, 88, 0.15);
    transform: translateY(-1px);
    border-color: #019cff;
}
.stat-card-clickable.active {
    border-color: #012b58;
    background: #eef6ff;
}
.stat-value {
    font-size: 36px;
    font-weight: bold;
    color: #012b58;
    margin: 10px 0;
}
.stat-label {
    color: #64748b;
    font-size: 14px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
.stat-drill-hint { font-size: 11px; color: #64748b; margin-top: 4px; }
.dmc-fill { background: #F5F5F5; }
.people-table { width: 100%; border-collapse: collapse; }
.people-table th, .people-table td {
    text-align: left;
    padding: 10px 12px;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
}
.people-table th {
    color: #64748b;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    font-weight: 600;
    background: #F5F5F5;
}
.people-table a { color: #019cff; font-weight: 600; text-decoration: none; }
.people-table a:hover { text-decoration: underline; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]:after { content: " \\2191"; }
.col-sort[data-dir="desc"]:after { content: " \\2193"; }
.dmc-filter-row input, .dmc-filter-row select {
    width: 100%;
    box-sizing: border-box;
    padding: 6px 8px;
    border: 2px solid #e2e8f0;
    border-radius: 8px;
    font-size: 13px;
}
.table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
.list-actions {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin: 0 0 12px;
    flex-wrap: wrap;
}
.list-actions p { margin: 0; color: #64748b; font-size: 13px; }
.btn-tag-add, .btn-quiet, .btn-search, .btn-send {
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 700;
    cursor: pointer;
}
.btn-tag-add, .btn-quiet {
    background: #fff;
    color: #012b58;
    border: 1px solid #e2e8f0;
}
.btn-search { background: #012b58; color: #fff; border: none; }
.btn-send { background: #005C3B; color: #fff; border: none; }
.dmc-icon-btn {
    background: #F5F5F5;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    width: 36px;
    height: 36px;
    cursor: pointer;
    color: #012b58;
    margin-right: 4px;
}
.dmc-icon-btn:hover { border-color: #019cff; }
.dmc-mc-names { display: flex; flex-wrap: wrap; gap: 6px 10px; }
.dmc-mc-link { color: #012b58; font-weight: 600; }
.dmc-note-icon { color: #801D13; }
.dmc-left { white-space: nowrap; width: 1%; }
.dmc-banner {
    padding: 12px 14px;
    border-radius: 8px;
    margin: 0 0 16px 0;
    background: #F5F5F5;
}
.dmc-banner.bad { color: #801D13; border: 1px solid #E52300; }
.dmc-banner.ok { color: #005C3B; }
.dmc-tools {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    align-items: flex-end;
    margin: 0 0 16px 0;
    background: #F5F5F5;
    padding: 12px;
    border-radius: 10px;
}
.dmc-tools label {
    display: flex;
    flex-direction: column;
    gap: 6px;
    color: #475569;
    font-size: 13px;
    font-weight: 600;
}
.dmc-tools input, .dmc-tools select, .dmc-tools textarea {
    padding: 10px 12px;
    font-size: 16px;
    border: 2px solid #e2e8f0;
    border-radius: 8px;
    color: #001429;
    background: #fff;
}
.dmc-modal-overlay {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,20,41,0.45);
    z-index: 40;
    align-items: center;
    justify-content: center;
}
.dmc-modal-overlay.visible { display: flex; }
.dmc-modal {
    background: #fff;
    border-radius: 12px;
    width: 520px;
    max-width: calc(100% - 32px);
    max-height: calc(100% - 32px);
    overflow: auto;
    box-shadow: 0 8px 24px rgba(0,0,0,0.2);
}
.dmc-modal-header {
    padding: 16px 18px;
    font-weight: 700;
    color: #1e293b;
    border-bottom: 1px solid #e2e8f0;
}
.dmc-modal-body { padding: 16px 18px; }
.dmc-modal-body dt { color: #64748b; font-size: 12px; margin-top: 8px; }
.dmc-modal-body dd { margin: 2px 0 0 0; color: #1e293b; }
.dmc-modal-footer {
    padding: 12px 18px 16px;
    display: flex;
    gap: 8px;
    justify-content: flex-end;
}
.dmc-note-item {
    background: #F5F5F5;
    border-radius: 8px;
    padding: 10px 12px;
    margin: 0 0 8px 0;
}
.dmc-note-when { color: #64748b; font-size: 12px; }
.tag-modal-note { color: #801D13; min-height: 1.2em; }
@media (max-width: 720px) {
    .dashboard-container { padding: 10px; }
    .dashboard-header h1 { font-size: 24px; }
    .stats-grid { grid-template-columns: 1fr; }
    .people-table { font-size: 12px; }
    .list-actions, .dmc-tools, .dash-tabs { flex-direction: column; }
    .dash-tab-refresh { margin-left: 0; }
    .btn-search, .btn-tag-add, .btn-send { width: 100%; }
}
</style>
"""


def _page_script():
    return """
<script>
var dmcUrl = '""" + _html(_script_url()) + """';
var dmcOrgId = """ + str(int(ORG_ID)) + """;
function dmcEsc(text) {
  return String(text == null ? '' : text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
function dmcPost(fields, done) {
  var xhr = new XMLHttpRequest();
  xhr.open('POST', dmcUrl, true);
  xhr.setRequestHeader(
    'Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
  xhr.onload = function() {
    var data = null;
    try { data = JSON.parse(xhr.responseText || ''); } catch (e) { data = null; }
    done(data);
  };
  xhr.onerror = function() { done(null); };
  var parts = [];
  for (var key in fields) {
    if (!fields.hasOwnProperty(key)) continue;
    parts.push(encodeURIComponent(key) + '=' +
      encodeURIComponent(fields[key] == null ? '' : fields[key]));
  }
  xhr.send(parts.join('&'));
}
function dmcShowTab(name) {
  var tabs = document.querySelectorAll('.dash-tab');
  for (var i = 0; i < tabs.length; i++) {
    var on = tabs[i].getAttribute('data-tab') === name;
    if (tabs[i].classList) tabs[i].classList.toggle('active', on);
  }
  var panels = document.querySelectorAll('.tab-panel');
  for (var p = 0; p < panels.length; p++) {
    var show = panels[p].getAttribute('data-tab') === name;
    if (panels[p].classList) panels[p].classList.toggle('active', show);
  }
  if (name === 'roster') dmcLoad('load_roster', 'dmc-roster');
  if (name === 'status') dmcLoad('load_status', 'dmc-status');
  if (name === 'mccheck') dmcLoad('load_mc_check', 'dmc-mccheck');
  if (name === 'new') dmcLoad('load_new', 'dmc-new');
}
function dmcLoad(action, boxId) {
  var box = document.getElementById(boxId);
  if (box) box.innerHTML = '<div class="dmc-banner">Loading...</div>';
  dmcPost({ action: action }, function(data) {
    if (!box) return;
    if (!data) {
      box.innerHTML = '<div class="dmc-banner bad">Could not read that response.</div>';
      return;
    }
    if (data.error && !data.html) {
      box.innerHTML = '<div class="dmc-banner bad">' + dmcEsc(data.error) + '</div>';
      return;
    }
    box.innerHTML = data.html || '';
    dmcBindFilters(box);
    dmcSyncTag(box);
  });
}
function dmcFilterTable(table) {
  if (!table) return;
  var rows = table.tBodies[0] ? table.tBodies[0].rows : [];
  var filters = table.querySelectorAll('.dmc-col-filter');
  var shown = 0;
  for (var r = 0; r < rows.length; r++) {
    var row = rows[r];
    if (!row.getAttribute('data-people')) continue;
    var ok = true;
    for (var f = 0; f < filters.length; f++) {
      var idx = parseInt(filters[f].getAttribute('data-col'), 10);
      var want = (filters[f].value || '').toLowerCase();
      if (!want) continue;
      var cell = row.children[idx];
      var have = '';
      if (cell) have = (cell.getAttribute('data-value') || cell.textContent || '');
      have = String(have).toLowerCase();
      if (filters[f].getAttribute('data-exact') === '1') {
        if (have !== want) ok = false;
      } else if (have.indexOf(want) < 0) {
        ok = false;
      }
    }
    var card = table.getAttribute('data-card-filter') || '';
    if (card) {
      var flag = row.getAttribute('data-' + card) || '';
      if (card === 'notes') {
        if (flag === '0' || flag === '') ok = false;
      } else if (flag !== '1' && flag !== card) {
        if (!(card === 'known' && flag === '1')) ok = false;
      }
    }
    row.style.display = ok ? '' : 'none';
    if (ok) shown += 1;
  }
  var note = table.parentNode.querySelector('.dmc-shown');
  if (note) note.innerHTML = shown + ' shown';
  dmcSyncTag(table);
  dmcSyncSelectAll(table);
}
function dmcBindFilters(root) {
  var tables = (root || document).querySelectorAll('table.people-table');
  for (var t = 0; t < tables.length; t++) {
    (function(table) {
      var filters = table.querySelectorAll('.dmc-col-filter');
      for (var i = 0; i < filters.length; i++) {
        filters[i].onkeyup = function() { dmcFilterTable(table); };
        filters[i].onchange = function() { dmcFilterTable(table); };
      }
      dmcFilterTable(table);
      var picks = table.querySelectorAll('input.dmc-pick');
      for (var p = 0; p < picks.length; p++) {
        picks[p].onchange = function() { dmcSyncSelectAll(table); };
      }
    })(tables[t]);
  }
}
function dmcVisiblePicks(table) {
  var picks = [];
  if (!table || !table.tBodies[0]) return picks;
  var rows = table.tBodies[0].rows;
  for (var i = 0; i < rows.length; i++) {
    if (!rows[i].getAttribute('data-people')) continue;
    if (rows[i].style.display === 'none') continue;
    var box = rows[i].querySelector('input.dmc-pick');
    if (box) picks.push(box);
  }
  return picks;
}
function dmcSyncSelectAll(table) {
  if (!table) return;
  var all = table.querySelector('input.dmc-select-all');
  if (!all) return;
  var picks = dmcVisiblePicks(table);
  var checked = 0;
  for (var i = 0; i < picks.length; i++) {
    if (picks[i].checked) checked += 1;
  }
  all.disabled = picks.length === 0;
  all.checked = picks.length > 0 && checked === picks.length;
  all.indeterminate = checked > 0 && checked < picks.length;
}
function dmcToggleSelectAll(box) {
  var table = box;
  while (table && table.tagName !== 'TABLE') table = table.parentNode;
  var picks = dmcVisiblePicks(table);
  for (var i = 0; i < picks.length; i++) picks[i].checked = !!box.checked;
  if (box) box.indeterminate = false;
}
function dmcSortTable(th) {
  var table = th;
  while (table && table.tagName !== 'TABLE') table = table.parentNode;
  if (!table) return;
  var idx = 0;
  var heads = th.parentNode.children;
  for (var h = 0; h < heads.length; h++) {
    if (heads[h] === th) idx = h;
    else if (heads[h].removeAttribute) heads[h].removeAttribute('data-dir');
  }
  var dir = th.getAttribute('data-dir') === 'asc' ? 'desc' : 'asc';
  th.setAttribute('data-dir', dir);
  var body = table.tBodies[0];
  if (!body) return;
  var rows = [];
  for (var i = 0; i < body.rows.length; i++) {
    if (body.rows[i].getAttribute('data-people')) rows.push(body.rows[i]);
  }
  var numeric = th.getAttribute('data-sort') === 'num';
  rows.sort(function(a, b) {
    var av = (a.children[idx] && (a.children[idx].getAttribute('data-value') ||
      a.children[idx].textContent)) || '';
    var bv = (b.children[idx] && (b.children[idx].getAttribute('data-value') ||
      b.children[idx].textContent)) || '';
    if (numeric) {
      av = parseFloat(av); bv = parseFloat(bv);
      if (isNaN(av)) av = -1;
      if (isNaN(bv)) bv = -1;
      return dir === 'asc' ? av - bv : bv - av;
    }
    av = String(av).toLowerCase();
    bv = String(bv).toLowerCase();
    if (av < bv) return dir === 'asc' ? -1 : 1;
    if (av > bv) return dir === 'asc' ? 1 : -1;
    return 0;
  });
  for (var r = 0; r < rows.length; r++) body.appendChild(rows[r]);
}
function dmcCardFilter(kind) {
  var table = document.getElementById('dmc-roster-table');
  if (!table) return;
  var current = table.getAttribute('data-card-filter') || '';
  table.setAttribute('data-card-filter', current === kind ? '' : kind);
  var cards = document.querySelectorAll('#dmc-roster .stat-card-clickable');
  for (var i = 0; i < cards.length; i++) {
    var on = cards[i].getAttribute('data-filter') ===
      table.getAttribute('data-card-filter');
    if (cards[i].classList) cards[i].classList.toggle('active', !!on);
  }
  dmcFilterTable(table);
}
function dmcOpenOverlay(id) {
  var el = document.getElementById(id);
  if (el) el.className = 'dmc-modal-overlay visible';
}
function dmcCloseOverlay(id) {
  var el = document.getElementById(id);
  if (el) el.className = 'dmc-modal-overlay';
}
function dmcContact(pid) {
  var body = document.getElementById('dmc-contact-body');
  if (body) body.innerHTML = '<p>Loading...</p>';
  dmcOpenOverlay('dmc-contact-modal');
  dmcPost({ action: 'contact_card', people_id: pid }, function(data) {
    if (!body) return;
    if (!data || data.error) {
      body.innerHTML = '<p class="dmc-banner bad">' +
        dmcEsc((data && data.error) || 'Could not load that contact card.') +
        '</p>';
      return;
    }
    body.innerHTML = data.html || '';
  });
}
function dmcNotes(pid, name) {
  var body = document.getElementById('dmc-notes-body');
  var title = document.getElementById('dmc-notes-title');
  if (title) title.innerHTML = 'Deacon notes';
  if (body) body.innerHTML = '<p>Loading...</p>';
  dmcOpenOverlay('dmc-notes-modal');
  dmcPost({ action: 'load_notes', people_id: pid }, function(data) {
    if (!body) return;
    if (!data || data.error) {
      body.innerHTML = '<p class="dmc-banner bad">' +
        dmcEsc((data && data.error) || 'Could not load notes.') + '</p>';
      return;
    }
    if (title && data.name) title.innerHTML = 'Deacon notes · ' + dmcEsc(data.name);
    body.innerHTML = data.html || '';
  });
}
function dmcOpenNote(pid, name) {
  var hid = document.getElementById('dmc-note-pid');
  var sub = document.getElementById('dmc-note-sub');
  var text = document.getElementById('dmc-note-text');
  var kw = document.getElementById('dmc-note-keyword');
  if (hid) hid.value = String(pid);
  if (sub) sub.innerHTML = name || '';
  if (text) text.value = '';
  dmcOpenOverlay('dmc-note-modal');
  dmcPost({ action: 'note_keywords' }, function(data) {
    if (!kw) return;
    var html = '';
    var items = (data && data.keywords) ? data.keywords : ['Deacon Note'];
    var def = (data && data.default_keyword) ? data.default_keyword : 'Deacon Note';
    for (var i = 0; i < items.length; i++) {
      html += '<option value="' + dmcEsc(items[i]) + '"' +
        (items[i] === def ? ' selected="selected"' : '') + '>' +
        dmcEsc(items[i]) + '</option>';
    }
    kw.innerHTML = html;
  });
}
function dmcSaveNote() {
  var pid = document.getElementById('dmc-note-pid');
  var kw = document.getElementById('dmc-note-keyword');
  var text = document.getElementById('dmc-note-text');
  var err = document.getElementById('dmc-note-error');
  if (!window.confirm('Save this note?')) return;
  dmcPost({
    action: 'add_note',
    people_id: pid ? pid.value : '',
    keyword: kw ? kw.value : 'Deacon Note',
    note_text: text ? text.value : '',
    confirm: '1'
  }, function(data) {
    if (!data || data.error) {
      if (err) err.innerHTML = dmcEsc((data && data.error) || 'Could not save.');
      return;
    }
    dmcCloseOverlay('dmc-note-modal');
    dmcLoad('load_roster', 'dmc-roster');
  });
}
function dmcSelected(tableId) {
  var table = document.getElementById(tableId);
  var ids = [];
  if (!table) return ids;
  var boxes = table.querySelectorAll('input.dmc-pick');
  for (var i = 0; i < boxes.length; i++) {
    var row = boxes[i];
    while (row && row.tagName !== 'TR') row = row.parentNode;
    if (!boxes[i].checked) continue;
    if (row && row.style.display === 'none') continue;
    ids.push(boxes[i].value);
  }
  return ids;
}
function dmcSaveStatus(pid) {
  var known = document.getElementById('dmc-known-' + pid);
  var mc = document.getElementById('dmc-mc-' + pid);
  var deacon = document.getElementById('dmc-deacon-' + pid);
  if (!window.confirm('Save status for this person?')) return;
  dmcPost({
    action: 'save_status',
    people_ids: String(pid),
    known_mode: known && known.checked ? 'yes' : 'no',
    mc_mode: mc ? mc.value : 'keep',
    deacon_mode: 'set',
    deacon_text: deacon ? deacon.value : '',
    confirm: '1'
  }, function(data) {
    if (!data || data.error) {
      alert((data && data.error) || 'Could not save status.');
      return;
    }
    dmcLoad('load_status', 'dmc-status');
  });
}
var dmcStatusBatch = """ + str(int(STATUS_BATCH)) + """;
function dmcBulkStatus() {
  var ids = dmcSelected('dmc-status-table');
  if (!ids.length) { alert('Select at least one person.'); return; }
  var known = document.getElementById('dmc-bulk-known');
  var mc = document.getElementById('dmc-bulk-mc');
  var deaconMode = document.getElementById('dmc-bulk-deacon-mode');
  var deacon = document.getElementById('dmc-bulk-deacon');
  var noun = ids.length === 1 ? ' person' : ' people';
  var msg = 'Update ' + ids.length + noun + '?';
  if (ids.length > dmcStatusBatch) {
    msg += ' They will be updated in groups of ' + dmcStatusBatch + '.';
  }
  if (!window.confirm(msg)) return;
  dmcBulkStatusBatches(ids, 0, 0, {
    known_mode: known ? known.value : 'keep',
    mc_mode: mc ? mc.value : 'keep',
    deacon_mode: deaconMode ? deaconMode.value : 'keep',
    deacon_text: deacon ? deacon.value : ''
  });
}
function dmcBulkStatusBatches(ids, start, failed, modes) {
  var chunk = ids.slice(start, start + dmcStatusBatch);
  dmcPost({
    action: 'save_status',
    people_ids: chunk.join(','),
    known_mode: modes.known_mode,
    mc_mode: modes.mc_mode,
    deacon_mode: modes.deacon_mode,
    deacon_text: modes.deacon_text,
    confirm: '1'
  }, function(data) {
    if (!data || data.error) {
      alert((data && data.error) || 'Could not save status.');
      dmcLoad('load_status', 'dmc-status');
      return;
    }
    if (data.errors && data.errors.length) failed += data.errors.length;
    if (start + dmcStatusBatch < ids.length) {
      dmcBulkStatusBatches(ids, start + dmcStatusBatch, failed, modes);
      return;
    }
    if (failed) {
      alert(failed + ' could not be updated.');
    }
    dmcLoad('load_status', 'dmc-status');
  });
}
var dmcImportBatch = """ + str(int(IMPORT_BATCH)) + """;
function dmcImport(ids) {
  if (!ids || !ids.length) { alert('Select at least one person.'); return; }
  var noun = ids.length === 1 ? ' person' : ' people';
  var msg = 'Import ' + ids.length + noun + ' into this involvement?';
  if (ids.length > dmcImportBatch) {
    msg += ' They will be added in groups of ' + dmcImportBatch + '.';
  }
  if (!window.confirm(msg)) return;
  dmcImportBatches(ids, 0, 0, 0);
}
function dmcImportBatches(ids, start, added, failed) {
  var chunk = ids.slice(start, start + dmcImportBatch);
  dmcPost({
    action: 'import_members',
    people_ids: chunk.join(','),
    confirm: '1'
  }, function(data) {
    if (!data || data.error) {
      alert((data && data.error) || 'Could not import.');
      dmcLoad('load_new', 'dmc-new');
      return;
    }
    added += data.added || 0;
    if (data.failed && data.failed.length) failed += data.failed.length;
    if (start + dmcImportBatch < ids.length) {
      dmcImportBatches(ids, start + dmcImportBatch, added, failed);
      return;
    }
    if (failed) {
      alert('Imported ' + added + '. ' + failed +
        ' could not be imported.');
    }
    dmcLoad('load_new', 'dmc-new');
  });
}
function dmcImportOne(pid) { dmcImport([String(pid)]); }
function dmcImportSelected() { dmcImport(dmcSelected('dmc-new-table')); }
function dmcSyncTag(root) {
  var scope = root && root.querySelectorAll ? root : document;
  var buttons = scope.querySelectorAll
    ? scope.querySelectorAll('.btn-tag-add')
    : [];
  if (!buttons.length && scope.classList) {
    buttons = document.querySelectorAll('.btn-tag-add');
  }
  for (var b = 0; b < buttons.length; b++) {
    var tableId = buttons[b].getAttribute('data-table');
    var table = document.getElementById(tableId);
    var ids = [];
    if (table && table.tBodies[0]) {
      var rows = table.tBodies[0].rows;
      for (var i = 0; i < rows.length; i++) {
        if (!rows[i].getAttribute('data-people')) continue;
        if (rows[i].style.display === 'none') continue;
        ids.push(rows[i].getAttribute('data-people'));
      }
    }
    buttons[b].setAttribute('data-people-ids', ids.join(','));
  }
}
function dmcOpenTag(btn) {
  dmcSyncTag(document);
  var ids = btn ? (btn.getAttribute('data-people-ids') || '') : '';
  var n = ids ? ids.split(',').length : 0;
  var count = document.getElementById('dmc-tag-count');
  if (count) count.innerHTML = n + (n === 1
    ? ' person will be added.' : ' people will be added.');
  var name = document.getElementById('dmc-tag-name');
  if (name) name.value = btn
    ? (btn.getAttribute('data-tag-suggest') || 'Diaconate Member Care')
    : 'Diaconate Member Care';
  var hid = document.getElementById('dmc-tag-ids');
  if (hid) hid.value = ids;
  var err = document.getElementById('dmc-tag-error');
  if (err) err.innerHTML = '';
  dmcOpenOverlay('dmc-tag-modal');
}
function dmcConfirmTag() {
  var ids = document.getElementById('dmc-tag-ids');
  var name = document.getElementById('dmc-tag-name');
  var clear = document.getElementById('dmc-tag-clear');
  var open = document.getElementById('dmc-tag-open');
  dmcPost({
    action: 'add_to_tag',
    people_ids: ids ? ids.value : '',
    tag_name: name ? name.value : '',
    clear_first: clear && clear.checked ? '1' : '0'
  }, function(data) {
    var err = document.getElementById('dmc-tag-error');
    if (!data || data.error) {
      if (err) err.innerHTML = dmcEsc((data && data.error) ||
        'Those people could not be added to the tag.');
      return;
    }
    dmcCloseOverlay('dmc-tag-modal');
    if (open && open.checked && data.tag_url) window.open(data.tag_url, '_blank');
  });
}
if (document.addEventListener) {
  document.addEventListener('click', function(e) {
    var target = e.target || e.srcElement;
    while (target && target !== document) {
      if (target.className && String(target.className).indexOf('col-sort') >= 0) {
        dmcSortTable(target);
        return;
      }
      if (target.className && String(target.className).indexOf('dash-tab') >= 0 &&
          String(target.className).indexOf('dash-tab-refresh') < 0) {
        dmcShowTab(target.getAttribute('data-tab'));
        return;
      }
      target = target.parentNode;
    }
  });
  document.addEventListener('DOMContentLoaded', function() {
    dmcShowTab('roster');
  });
}
dmcShowTab('roster');
</script>
"""


def _icon_btn(kind, pid, name, extra_class=''):
    cls = 'dmc-icon-btn'
    if extra_class:
        cls += ' ' + extra_class
    title = 'Contact card'
    icon = 'fa-user'
    click = 'dmcContact(' + str(int(pid)) + ')'
    if kind == 'notes':
        title = 'Deacon notes'
        icon = 'fa-sticky-note-o'
        click = ("dmcNotes(" + str(int(pid)) + ", '" +
                 _html(name).replace("'", '&#39;') + "')")
    elif kind == 'add':
        title = 'Add a note'
        icon = 'fa-plus'
        click = ("dmcOpenNote(" + str(int(pid)) + ", '" +
                 _html(name).replace("'", '&#39;') + "')")
    html = '<button type="button" class="' + cls + '" title="' + title + '"'
    html += ' onclick="' + click + '">'
    html += '<i class="fa ' + icon + '" aria-hidden="true"></i></button>'
    return html


def _filter_cell(idx, exact=False, options=None):
    html = '<th>'
    if options:
        html += '<select class="dmc-col-filter" data-col="' + str(idx) + '"'
        if exact:
            html += ' data-exact="1"'
        html += '><option value="">All</option>'
        for opt in options:
            html += '<option value="' + _html(opt) + '">' + _html(opt)
            html += '</option>'
        html += '</select>'
    else:
        html += '<input class="dmc-col-filter" data-col="' + str(idx) + '" '
        html += 'type="text" placeholder="Filter" />'
    html += '</th>'
    return html


def _stat_card(label, count, filt):
    html = '<a class="stat-card stat-card-clickable" href="#drill-list" '
    html += 'data-filter="' + _html(filt) + '" '
    html += 'onclick="dmcCardFilter(\'' + _html(filt) + '\'); return false;">'
    html += '<div class="stat-label">' + _html(label) + '</div>'
    html += '<div class="stat-value">' + str(int(count)) + '</div>'
    html += '<div class="stat-drill-hint">Click to show these people</div></a>'
    return html


def _tag_button(table_id, suggest):
    html = '<button type="button" class="btn-tag-add" data-people-ids="" '
    html += 'data-table="' + _html(table_id) + '" '
    html += 'data-tag-suggest="' + _html(suggest) + '" '
    html += 'onclick="dmcOpenTag(this)">Add to Tag</button>'
    return html


def _mc_cell(person):
    orgs = person.get('mc_orgs') or []
    label = person.get('mc_names') or ''
    html = '<td data-value="' + _html(label) + '">'
    if not orgs:
        html += '</td>'
        return html
    html += '<span class="dmc-mc-names">'
    first = True
    for item in orgs:
        if not first:
            html += '<span>, </span>'
        first = False
        leaders = item.get('leaders') or []
        if leaders:
            tip = 'Leaders: ' + ', '.join(leaders)
        else:
            tip = 'Leaders: none listed'
        html += '<a class="dmc-mc-link" href="/Org/' + str(int(item['id']))
        html += '" target="_blank" rel="noopener" title="' + _html(tip) + '">'
        html += _html(item.get('name')) + '</a>'
    html += '</span></td>'
    return html


def _roster_html(people, org_name):
    known_n = 0
    in_mc = 0
    notes_n = 0
    for person in people:
        if person['known'] == 'Yes':
            known_n += 1
        if person['mc'] == SUBGROUP_IN_MC:
            in_mc += 1
        if person['note_count'] > 0:
            notes_n += 1
    parts = []
    parts.append('<div class="stats-grid">')
    parts.append(_stat_card('On roster', len(people), ''))
    parts.append(_stat_card('Known', known_n, 'known'))
    parts.append(_stat_card('In MC', in_mc, 'mc'))
    parts.append(_stat_card('Have notes', notes_n, 'notes'))
    parts.append('</div>')
    parts.append('<div class="section" id="drill-list">')
    parts.append('<h2 class="section-title">Master roster</h2>')
    parts.append('<p class="list-actions"><span>' + str(len(people)) +
                 ' people. Click a header to sort. Filter a column below '
                 'its heading.</span></p>')
    parts.append('<div class="list-actions"><p><span class="dmc-shown"></span>'
                 '</p>')
    if people:
        parts.append(_tag_button(
            'dmc-roster-table', 'Diaconate Member Care roster'))
    parts.append('</div>')
    parts.append('<div class="table-scroll"><table class="people-table" '
                 'id="dmc-roster-table"><thead><tr>')
    parts.append('<th></th>')
    parts.append('<th class="col-sort" data-sort="text">Name</th>')
    parts.append('<th class="col-sort" data-sort="text">Phone</th>')
    parts.append('<th class="col-sort" data-sort="text">Known</th>')
    parts.append('<th class="col-sort" data-sort="text">MC Member</th>')
    parts.append('<th class="col-sort" data-sort="text">MC</th>')
    parts.append('<th class="col-sort" data-sort="text">Assigned Deacon</th>')
    parts.append('</tr><tr class="dmc-filter-row">')
    parts.append('<th></th>')
    parts.append(_filter_cell(1))
    parts.append(_filter_cell(2))
    parts.append(_filter_cell(3, True, ['Yes']))
    parts.append(_filter_cell(4, True, [SUBGROUP_IN_MC, SUBGROUP_NOT_IN_MC]))
    parts.append(_filter_cell(5))
    parts.append(_filter_cell(6))
    parts.append('</tr></thead><tbody>')
    if not people:
        parts.append('<tr><td colspan="7">No current members on this '
                     'involvement.</td></tr>')
    for person in people:
        pid = person['people_id']
        name = person['name']
        known_flag = '1' if person['known'] == 'Yes' else '0'
        mc_flag = '1' if person['mc'] == SUBGROUP_IN_MC else '0'
        parts.append('<tr data-people="' + str(pid) + '" data-known="' +
                     known_flag + '" data-mc="' + mc_flag +
                     '" data-notes="' + str(person['note_count']) + '">')
        parts.append('<td class="dmc-left">')
        parts.append(_icon_btn('contact', pid, name))
        parts.append(_icon_btn('add', pid, name))
        if person['note_count'] > 0:
            parts.append(_icon_btn('notes', pid, name, 'dmc-note-icon'))
        parts.append('</td>')
        parts.append('<td data-value="' + _html(name) + '"><a href="/Person2/' +
                     str(pid) + '" target="_blank" rel="noopener">' +
                     _html(name) + '</a></td>')
        parts.append('<td data-value="' + _html(person['phone']) + '">' +
                     _html(person['phone']) + '</td>')
        parts.append('<td data-value="' + _html(person['known']) + '">' +
                     _html(person['known']) + '</td>')
        parts.append('<td data-value="' + _html(person['mc']) + '">' +
                     _html(person['mc']) + '</td>')
        parts.append(_mc_cell(person))
        parts.append('<td data-value="' + _html(person['deacon']) + '">' +
                     _html(person['deacon']) + '</td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div></div>')
    return ''.join(parts)


def _mc_check_html(people):
    parts = []
    parts.append('<div class="section">')
    parts.append('<h2 class="section-title">MC Check</h2>')
    parts.append('<p>Roster members who are not currently enrolled in an '
                 'active involvement whose type is ' + _html(MC_ORG_TYPE) +
                 '.</p>')
    parts.append('<div class="list-actions"><p>' + str(len(people)) +
                 ' people. Click a header to sort. Filter a column below '
                 'its heading. <span class="dmc-shown"></span></p>')
    if people:
        parts.append(_tag_button(
            'dmc-mccheck-table', 'Diaconate Member Care MC Check'))
    parts.append('</div>')
    parts.append('<div class="table-scroll"><table class="people-table" '
                 'id="dmc-mccheck-table"><thead><tr>')
    parts.append('<th></th>')
    parts.append('<th class="col-sort" data-sort="text">Name</th>')
    parts.append('<th class="col-sort" data-sort="text">Phone</th>')
    parts.append('<th class="col-sort" data-sort="text">Known</th>')
    parts.append('<th class="col-sort" data-sort="text">MC Member</th>')
    parts.append('<th class="col-sort" data-sort="text">Assigned Deacon</th>')
    parts.append('</tr><tr class="dmc-filter-row">')
    parts.append('<th></th>')
    parts.append(_filter_cell(1))
    parts.append(_filter_cell(2))
    parts.append(_filter_cell(3, True, ['Yes']))
    parts.append(_filter_cell(4, True, [SUBGROUP_IN_MC, SUBGROUP_NOT_IN_MC]))
    parts.append(_filter_cell(5))
    parts.append('</tr></thead><tbody>')
    if not people:
        parts.append('<tr><td colspan="6">Everyone on the roster is in a '
                     'Missional Community.</td></tr>')
    for person in people:
        pid = person['people_id']
        name = person['name']
        parts.append('<tr data-people="' + str(pid) + '">')
        parts.append('<td class="dmc-left">')
        parts.append(_icon_btn('contact', pid, name))
        parts.append(_icon_btn('add', pid, name))
        if person['note_count'] > 0:
            parts.append(_icon_btn('notes', pid, name, 'dmc-note-icon'))
        parts.append('</td>')
        parts.append('<td data-value="' + _html(name) + '"><a href="/Person2/' +
                     str(pid) + '" target="_blank" rel="noopener">' +
                     _html(name) + '</a></td>')
        parts.append('<td data-value="' + _html(person['phone']) + '">' +
                     _html(person['phone']) + '</td>')
        parts.append('<td data-value="' + _html(person['known']) + '">' +
                     _html(person['known']) + '</td>')
        parts.append('<td data-value="' + _html(person['mc']) + '">' +
                     _html(person['mc']) + '</td>')
        parts.append('<td data-value="' + _html(person['deacon']) + '">' +
                     _html(person['deacon']) + '</td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div></div>')
    return ''.join(parts)


def _status_html(people):
    parts = []
    parts.append('<div class="section">')
    parts.append('<h2 class="section-title">Status Update</h2>')
    parts.append('<p>Change Known, MC Member, and Assigned Deacon for one '
                 'person or for the selected rows. In MC and Not in MC stay '
                 'mutually exclusive. Update selected saves them in groups of ' +
                 str(int(STATUS_BATCH)) + '.</p>')
    parts.append('<div class="dmc-tools">')
    parts.append('<label>Known<select id="dmc-bulk-known">'
                 '<option value="keep">Leave unchanged</option>'
                 '<option value="yes">Yes</option>'
                 '<option value="no">Clear</option></select></label>')
    parts.append('<label>MC Member<select id="dmc-bulk-mc">'
                 '<option value="keep">Leave unchanged</option>'
                 '<option value="' + _html(SUBGROUP_IN_MC) + '">In MC</option>'
                 '<option value="' + _html(SUBGROUP_NOT_IN_MC) +
                 '">Not in MC</option>'
                 '<option value="none">Neither</option></select></label>')
    parts.append('<label>Assigned Deacon<select id="dmc-bulk-deacon-mode">'
                 '<option value="keep">Leave unchanged</option>'
                 '<option value="set">Set to</option>'
                 '<option value="clear">Clear</option></select></label>')
    parts.append('<label>Deacon name<input type="text" id="dmc-bulk-deacon" '
                 'maxlength="' + str(DEACON_TEXT_MAX) + '" /></label>')
    parts.append('<button type="button" class="btn-search" '
                 'onclick="dmcBulkStatus()">Update selected</button>')
    parts.append('</div>')
    parts.append('<div class="list-actions"><p>' + str(len(people)) +
                 ' people. Click a header to sort.</p>')
    if people:
        parts.append(_tag_button(
            'dmc-status-table', 'Diaconate Member Care Status Update'))
    parts.append('</div>')
    parts.append('<div class="table-scroll"><table class="people-table" '
                 'id="dmc-status-table"><thead><tr>')
    parts.append('<th><input type="checkbox" class="dmc-select-all" '
                 'title="Select all shown" aria-label="Select all shown" '
                 'onchange="dmcToggleSelectAll(this)" /></th>')
    parts.append('<th class="col-sort" data-sort="text">Name</th>')
    parts.append('<th class="col-sort" data-sort="text">Known</th>')
    parts.append('<th class="col-sort" data-sort="text">MC Member</th>')
    parts.append('<th class="col-sort" data-sort="text">Assigned Deacon</th>')
    parts.append('<th></th>')
    parts.append('</tr><tr class="dmc-filter-row">')
    parts.append('<th></th>')
    parts.append(_filter_cell(1))
    parts.append(_filter_cell(2, True, ['Yes']))
    parts.append(_filter_cell(3, True, [SUBGROUP_IN_MC, SUBGROUP_NOT_IN_MC]))
    parts.append(_filter_cell(4))
    parts.append('<th></th>')
    parts.append('</tr></thead><tbody>')
    if not people:
        parts.append('<tr><td colspan="6">No current members.</td></tr>')
    for person in people:
        pid = person['people_id']
        name = person['name']
        checked = ' checked="checked"' if person['known'] == 'Yes' else ''
        parts.append('<tr data-people="' + str(pid) + '">')
        parts.append('<td><input type="checkbox" class="dmc-pick" value="' +
                     str(pid) + '" /></td>')
        parts.append('<td data-value="' + _html(name) + '"><a href="/Person2/' +
                     str(pid) + '" target="_blank" rel="noopener">' +
                     _html(name) + '</a></td>')
        parts.append('<td data-value="' + _html(person['known']) + '">')
        parts.append('<label><input type="checkbox" id="dmc-known-' +
                     str(pid) + '"' + checked + ' /> Known</label></td>')
        parts.append('<td data-value="' + _html(person['mc']) + '">')
        parts.append('<select id="dmc-mc-' + str(pid) + '">')
        parts.append('<option value="none"' +
                     (' selected="selected"' if not person['mc'] else '') +
                     '>Neither</option>')
        parts.append('<option value="' + _html(SUBGROUP_IN_MC) + '"' +
                     (' selected="selected"'
                      if person['mc'] == SUBGROUP_IN_MC else '') +
                     '>In MC</option>')
        parts.append('<option value="' + _html(SUBGROUP_NOT_IN_MC) + '"' +
                     (' selected="selected"'
                      if person['mc'] == SUBGROUP_NOT_IN_MC else '') +
                     '>Not in MC</option>')
        parts.append('</select></td>')
        parts.append('<td data-value="' + _html(person['deacon']) + '">')
        parts.append('<input type="text" id="dmc-deacon-' + str(pid) +
                     '" value="' + _html(person['deacon']) +
                     '" maxlength="' + str(DEACON_TEXT_MAX) + '" /></td>')
        parts.append('<td><button type="button" class="btn-quiet" '
                     'onclick="dmcSaveStatus(' + str(pid) +
                     ')">Save</button></td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div></div>')
    return ''.join(parts)


def _new_html(people):
    parts = []
    parts.append('<div class="section">')
    parts.append('<h2 class="section-title">New Member Import</h2>')
    parts.append('<p>People whose member status is Member and who are not '
                 'in this involvement. Import adds them as members. '
                 'The list shows up to ' + str(int(IMPORT_CAP)) +
                 ' people. Import selected adds them in groups of ' +
                 str(int(IMPORT_BATCH)) + '.</p>')
    parts.append('<div class="list-actions"><p>' + str(len(people)) +
                 ' people. Click a header to sort. Filter a column below '
                 'its heading.</p>')
    parts.append('<span>')
    if people:
        parts.append('<button type="button" class="btn-send" '
                     'onclick="dmcImportSelected()">Import selected</button> ')
        parts.append(_tag_button(
            'dmc-new-table', 'Diaconate Member Care New Member Import'))
    parts.append('</span></div>')
    parts.append('<div class="table-scroll"><table class="people-table" '
                 'id="dmc-new-table"><thead><tr>')
    parts.append('<th><input type="checkbox" class="dmc-select-all" '
                 'title="Select all shown" aria-label="Select all shown" '
                 'onchange="dmcToggleSelectAll(this)" /></th>')
    parts.append('<th class="col-sort" data-sort="text">Name</th>')
    parts.append('<th class="col-sort" data-sort="text">Phone</th>')
    parts.append('<th class="col-sort" data-sort="text">Email</th>')
    parts.append('<th class="col-sort" data-sort="num">Age</th>')
    parts.append('<th></th>')
    parts.append('</tr><tr class="dmc-filter-row">')
    parts.append('<th></th>')
    parts.append(_filter_cell(1))
    parts.append(_filter_cell(2))
    parts.append(_filter_cell(3))
    parts.append(_filter_cell(4))
    parts.append('<th></th>')
    parts.append('</tr></thead><tbody>')
    if not people:
        parts.append('<tr><td colspan="6">No members are waiting to be '
                     'imported.</td></tr>')
    for person in people:
        pid = person['people_id']
        name = person['name']
        parts.append('<tr data-people="' + str(pid) + '">')
        parts.append('<td><input type="checkbox" class="dmc-pick" value="' +
                     str(pid) + '" /></td>')
        parts.append('<td data-value="' + _html(name) + '"><a href="/Person2/' +
                     str(pid) + '" target="_blank" rel="noopener">' +
                     _html(name) + '</a></td>')
        parts.append('<td data-value="' + _html(person['phone']) + '">' +
                     _html(person['phone']) + '</td>')
        parts.append('<td data-value="' + _html(person['email']) + '">' +
                     _html(person['email']) + '</td>')
        parts.append('<td data-value="' + _html(person['age']) + '">' +
                     _html(person['age']) + '</td>')
        parts.append('<td><button type="button" class="btn-quiet" '
                     'onclick="dmcImportOne(' + str(pid) +
                     ')">Import</button></td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div></div>')
    return ''.join(parts)


def _contact_html(card):
    def row(label, value):
        if not value:
            value = '—'
        return ('<dt>' + _html(label) + '</dt><dd>' + _html(value) + '</dd>')

    parts = ['<dl>']
    parts.append(row('Name', card.get('name')))
    if card.get('nickname'):
        parts.append(row('Goes by', card.get('nickname')))
    parts.append(row('People ID', str(card.get('people_id'))))
    parts.append(row('Address', card.get('address')))
    parts.append(row('Cell phone', card.get('cell')))
    parts.append(row('Home phone', card.get('home')))
    parts.append(row('Work phone', card.get('work')))
    parts.append(row('Email', card.get('email')))
    parts.append(row('Email 2', card.get('email2')))
    parts.append(row('Birthday', card.get('birthday')))
    parts.append(row('Age', card.get('age')))
    parts.append(row('Gender', card.get('gender')))
    parts.append(row('Marital status', card.get('marital')))
    parts.append(row('Wedding date', card.get('wedding')))
    parts.append(row('Member status', card.get('member_status')))
    parts.append('</dl>')
    parts.append('<p><a href="/Person2/' + str(int(card.get('people_id'))) +
                 '" target="_blank" rel="noopener">Open person record</a></p>')
    return ''.join(parts)


def _notes_html(notes):
    if not notes:
        return '<p>No Deacon Note records for this person.</p>'
    parts = []
    for note in notes:
        parts.append('<div class="dmc-note-item">')
        when = note.get('when') or ''
        owner = note.get('owner') or ''
        meta = when
        if owner:
            meta = (meta + ' · ' + owner).strip(' ·')
        parts.append('<div class="dmc-note-when">' + _html(meta) + '</div>')
        parts.append('<div>' + _html(note.get('text')).replace('\n', '<br />') +
                     '</div></div>')
    return ''.join(parts)


def _modals():
    parts = []
    parts.append('<div class="dmc-modal-overlay" id="dmc-contact-modal">')
    parts.append('<div class="dmc-modal"><div class="dmc-modal-header">'
                 'Contact card</div>')
    parts.append('<div class="dmc-modal-body" id="dmc-contact-body"></div>')
    parts.append('<div class="dmc-modal-footer">'
                 '<button type="button" class="btn-quiet" '
                 'onclick="dmcCloseOverlay(\'dmc-contact-modal\')">Close'
                 '</button></div></div></div>')
    parts.append('<div class="dmc-modal-overlay" id="dmc-notes-modal">')
    parts.append('<div class="dmc-modal"><div class="dmc-modal-header" '
                 'id="dmc-notes-title">Deacon notes</div>')
    parts.append('<div class="dmc-modal-body" id="dmc-notes-body"></div>')
    parts.append('<div class="dmc-modal-footer">'
                 '<button type="button" class="btn-quiet" '
                 'onclick="dmcCloseOverlay(\'dmc-notes-modal\')">Close'
                 '</button></div></div></div>')
    parts.append('<div class="dmc-modal-overlay" id="dmc-note-modal">')
    parts.append('<div class="dmc-modal"><div class="dmc-modal-header">'
                 'Add a note</div><div class="dmc-modal-body">')
    parts.append('<p id="dmc-note-sub"></p>')
    parts.append('<input type="hidden" id="dmc-note-pid" value="" />')
    parts.append('<label>Keyword<select id="dmc-note-keyword"></select>'
                 '</label>')
    parts.append('<p class="tag-modal-note">Limit to Role: ' +
                 _html(NOTE_LIMIT_ROLE) + '</p>')
    parts.append('<label>Note<textarea id="dmc-note-text" rows="5" '
                 'style="width:100%;margin-top:6px;"></textarea></label>')
    parts.append('<p class="tag-modal-note" id="dmc-note-error"></p></div>')
    parts.append('<div class="dmc-modal-footer">')
    parts.append('<button type="button" class="btn-quiet" '
                 'onclick="dmcCloseOverlay(\'dmc-note-modal\')">Cancel'
                 '</button>')
    parts.append('<button type="button" class="btn-search" '
                 'onclick="dmcSaveNote()">Save note</button>')
    parts.append('</div></div></div>')
    parts.append('<div class="dmc-modal-overlay" id="dmc-tag-modal">')
    parts.append('<div class="dmc-modal"><div class="dmc-modal-header">'
                 'Add to tag</div><div class="dmc-modal-body">')
    parts.append('<p id="dmc-tag-count"></p>')
    parts.append('<input type="hidden" id="dmc-tag-ids" value="" />')
    parts.append('<label>Tag name<input type="text" id="dmc-tag-name" '
                 'maxlength="50" /></label>')
    parts.append('<label><input type="checkbox" id="dmc-tag-clear" /> '
                 'Clear the tag first</label>')
    parts.append('<label><input type="checkbox" id="dmc-tag-open" /> '
                 'Open the tag when finished</label>')
    parts.append('<p class="tag-modal-note" id="dmc-tag-error"></p></div>')
    parts.append('<div class="dmc-modal-footer">')
    parts.append('<button type="button" class="btn-quiet" '
                 'onclick="dmcCloseOverlay(\'dmc-tag-modal\')">Cancel'
                 '</button>')
    parts.append('<button type="button" class="btn-search" '
                 'onclick="dmcConfirmTag()">Add</button>')
    parts.append('</div></div></div>')
    return ''.join(parts)


def _shell(org_name):
    title = 'Diaconate Member Care'
    parts = [_brand_css(), _styles(), '<div class="dashboard-container">']
    parts.append('<div class="dashboard-header">')
    parts.append('<h1>' + _html(title) + '</h1>')
    link = '<a href="/Org/' + str(int(ORG_ID)) + '" target="_blank" '
    link += 'rel="noopener">' + _html(org_name or ('Involvement ' +
                                                   str(ORG_ID))) + '</a>'
    parts.append('<p>' + link + ' · ID ' + str(int(ORG_ID)) + '</p></div>')
    parts.append('<div class="dash-tabs visible">')
    parts.append('<button type="button" class="dash-tab active" '
                 'data-tab="roster">Roster</button>')
    parts.append('<button type="button" class="dash-tab" '
                 'data-tab="status">Status Update</button>')
    parts.append('<button type="button" class="dash-tab" '
                 'data-tab="mccheck">MC Check</button>')
    parts.append('<button type="button" class="dash-tab" '
                 'data-tab="new">New Member Import</button>')
    parts.append('<button type="button" class="dash-tab dash-tab-refresh" '
                 'onclick="dmcShowTab(document.querySelector'
                 '(\'.dash-tab.active\').getAttribute(\'data-tab\'))">'
                 'Refresh</button>')
    parts.append('</div>')
    parts.append('<div class="tab-panel active" data-tab="roster" '
                 'id="dmc-roster"><div class="dmc-banner">Loading roster...'
                 '</div></div>')
    parts.append('<div class="tab-panel" data-tab="status" id="dmc-status">'
                 '</div>')
    parts.append('<div class="tab-panel" data-tab="mccheck" id="dmc-mccheck">'
                 '</div>')
    parts.append('<div class="tab-panel" data-tab="new" id="dmc-new"></div>')
    parts.append(_modals())
    parts.append('</div>')
    return ''.join(parts)


def _denied():
    return ('<div class="dashboard-container"><div class="dashboard-header">'
            '<h1>Diaconate Member Care</h1>'
            '<p>You do not have access to this page.</p>'
            '</div></div>')


def _need_org():
    name = _org_visible()
    if not name:
        return None
    return name


def _post_load_roster():
    name = _need_org()
    if not name:
        _json_out({'error': 'That involvement is not available.'})
        return
    people = _load_roster_rows()
    _json_out({'html': _roster_html(people, name), 'orgName': name})


def _post_load_status():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    _json_out({'html': _status_html(_load_roster_rows())})


def _post_load_mc_check():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    people = _mc_check_rows(_load_roster_rows())
    _json_out({'html': _mc_check_html(people)})


def _post_load_new():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    _json_out({'html': _new_html(_load_new_members())})


def _post_contact():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    pid = _i(_get('people_id'), 0)
    if pid <= 0 or pid not in _member_id_set():
        _json_out({'error': 'That person is not on this roster.'})
        return
    card = _load_contact(pid)
    if not card:
        _json_out({'error': 'That person is not on this roster.'})
        return
    _json_out({'html': _contact_html(card), 'name': card.get('name')})


def _post_load_notes():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    pid = _i(_get('people_id'), 0)
    allowed = _member_id_set()
    if pid <= 0 or pid not in allowed:
        _json_out({'error': 'That person is not on this roster.'})
        return
    notes = _load_notes(pid)
    name = ''
    for person in _load_roster_rows():
        if person['people_id'] == pid:
            name = person['name']
            break
    _json_out({'html': _notes_html(notes), 'name': name, 'count': len(notes)})


def _post_note_keywords():
    _json_out({
        'keywords': _active_keywords(),
        'default_keyword': NOTE_KEYWORD,
    })


def _confirmed():
    return _s(_get('confirm')) == '1'


def _post_add_note():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    if not _confirmed():
        _json_out({'error': 'Confirm before a note is saved.'})
        return
    pid = _i(_get('people_id'), 0)
    if pid <= 0 or pid not in _member_id_set():
        _json_out({'error': 'That person is not on this roster.'})
        return
    ok, err = _add_note(pid, _get('keyword'), _get('note_text'))
    if not ok:
        _json_out({'error': err})
        return
    _json_out({'ok': True})


def _post_save_status():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    if not _confirmed():
        _json_out({'error': 'Confirm before status is saved.'})
        return
    ids = _in_expected_members(_parse_ids(_get('people_ids')))
    if not ids:
        _json_out({'error': 'Select people who are on this roster.'})
        return
    if len(ids) > STATUS_BATCH:
        _json_out({'error': 'Update at most ' + str(int(STATUS_BATCH)) +
                   ' people at a time.'})
        return
    known_mode = _s(_get('known_mode'), 'keep')
    mc_mode = _s(_get('mc_mode'), 'keep')
    deacon_mode = _s(_get('deacon_mode'), 'keep')
    deacon_text = _s(_get('deacon_text'))
    if known_mode not in ('keep', 'yes', 'no'):
        _json_out({'error': 'Unknown Known value.'})
        return
    if mc_mode not in ('keep', 'none', SUBGROUP_IN_MC, SUBGROUP_NOT_IN_MC):
        _json_out({'error': 'Unknown MC value.'})
        return
    if deacon_mode not in ('keep', 'set', 'clear'):
        _json_out({'error': 'Unknown Assigned Deacon action.'})
        return
    if deacon_mode == 'set' and len(deacon_text) > DEACON_TEXT_MAX:
        _json_out({'error': 'Assigned Deacon is too long.'})
        return
    if (known_mode == 'keep' and mc_mode == 'keep' and
            deacon_mode == 'keep'):
        _json_out({'error': 'Choose a value to change.'})
        return
    changed, errors = _apply_status(
        ids, known_mode, mc_mode, deacon_mode, deacon_text)
    if errors and changed == 0:
        _json_out({'error': 'Status could not be saved.'})
        return
    _json_out({'ok': True, 'changed': changed, 'errors': errors})


def _post_import():
    if not _need_org():
        _json_out({'error': 'That involvement is not available.'})
        return
    if not _confirmed():
        _json_out({'error': 'Confirm before people are imported.'})
        return
    ids = _import_candidates(_parse_ids(_get('people_ids')))
    if not ids:
        _json_out({'error': 'Select members who are not already in this '
                   'involvement.'})
        return
    if len(ids) > IMPORT_BATCH:
        _json_out({'error': 'Import at most ' + str(int(IMPORT_BATCH)) +
                   ' people at a time.'})
        return
    added = 0
    failed = []
    for pid in ids:
        try:
            model.JoinOrg(int(ORG_ID), int(pid))
            added += 1
        except Exception, ex:
            failed.append(str(pid) + ': ' + _s(ex)[:80])
    if added == 0:
        _json_out({'error': 'No one was imported.'})
        return
    _json_out({'ok': True, 'added': added, 'failed': failed})


def _post_add_to_tag():
    owner_id = 0
    try:
        owner_id = int(model.UserPeopleId or 0)
    except:
        owner_id = 0
    if owner_id <= 0:
        _json_out({'error': 'You must be signed in to add people to a tag.'})
        return
    tag_name = _s(_get('tag_name')).replace('!', '_').strip()
    if not tag_name:
        _json_out({'error': 'Tag name is required.'})
        return
    if len(tag_name) > 50:
        _json_out({'error': 'Tag name is too long (max 50 characters).'})
        return
    people_ids = _parse_ids(_get('people_ids'))
    if not people_ids:
        _json_out({'error': 'No people to add to the tag.'})
        return
    clear = _s(_get('clear_first')).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + _ids_csv(people_ids) + "'"
    model.AddTag(query, tag_name, int(owner_id), clear)
    try:
        import urllib
        tag_q = urllib.quote(tag_name.encode('utf-8'))
    except:
        tag_q = tag_name.replace(' ', '%20')
    _json_out({
        'ok': True,
        'tag_name': tag_name,
        'count': len(people_ids),
        'tag_url': '/Tags?tag=' + tag_q,
    })


POST_ACTIONS = {
    'load_roster': _post_load_roster,
    'load_status': _post_load_status,
    'load_mc_check': _post_load_mc_check,
    'load_new': _post_load_new,
    'contact_card': _post_contact,
    'load_notes': _post_load_notes,
    'note_keywords': _post_note_keywords,
    'add_note': _post_add_note,
    'save_status': _post_save_status,
    'import_members': _post_import,
    'add_to_tag': _post_add_to_tag,
}


model.Header = 'Diaconate Member Care'

try:
    if not _role_ok():
        if _is_post():
            _json_out({'error': 'not authorized'})
        else:
            model.Form = _denied()
    elif _is_post():
        action = _s(_get('action'))
        handler = POST_ACTIONS.get(action)
        if handler:
            try:
                handler()
            except:
                _json_out({'error': 'That request could not be completed.'})
        else:
            _json_out({'error': 'Unknown request.'})
    else:
        # GET is the shell only. Org name is filled after the first POST
        # would query; the header uses the configured involvement id.
        model.Form = _shell('Involvement ' + str(ORG_ID))
        model.Script = _page_script()
except:
    if _is_post():
        _json_out({'error': 'That request could not be completed.'})
    else:
        model.Form = _denied()
