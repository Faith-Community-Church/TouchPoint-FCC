#Roles=Staff
# Category: User Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: participationWaiverBackfill.py
# Purpose: One-time send of Dropbox Sign waivers to people already enrolled
#   in an involvement. Uses the same parent-question and template rules as
#   participationWaiverOnEnroll. Preview is the default. Nothing is emailed
#   until a staff member confirms Send.
# Author: Jake Pierson
# Date: 2026-12-17
#
# Install: Special Content -> Python Scripts -> name participationWaiverBackfill
# Run: /PyScriptForm/participationWaiverBackfill
#
# Look: User Tool (Standards/StyleGuides/USER_TOOL_STANDARD.md).
# The first line and ROLES are the same set. /PyScriptForm ignores the
# header, so the script also calls model.UserIsInRole before any query.
# GET paints the shell only. Search, roster, template confirm, and Send
# are POST actions. A POST prints JSON. Confirm writes
# WaiverInvolvementTemplates. Send calls the signature API.
#
# Search an involvement by name. Leave the template ids blank to use the
# Dropbox Sign question saved on that involvement. Type them when that
# question has been removed. The document-id box looks up
# SignatureTemplates.TemplateId from a Dropbox ExternalId. The waiver-name
# box searches synced template titles and shows that same template id.
# That lookup starts collapsed. Staff and Admin can open it.
# A template typed in by hand must match the Dropbox question or a waiver
# already sent for this involvement. Otherwise the roster stays hidden
# until that template is confirmed by name. A confirmed pair is saved in
# Special Content text WaiverInvolvementTemplates and fills in on the
# next load of that involvement.
# People who already have an open or completed request for that template
# are skipped. TouchPoint treats expiration 0 as still valid, so a second
# run does not email them again.
# An enrolled adult with no registration is sent from the profile name
# and email. A minor with no registration is listed and not sent.
#
# A downloadable waiver on the registration response is the signature
# question's saved answer. That answer points at PeopleSignatureRequests
# by request id. The request may belong to another involvement, or only
# to RegPeopleId, and the signer row can be signed while the parent
# request is still awaiting_signature. Those still count as on file.
#
# IronPython 2.7: no f-strings, no except/as.
# PyScriptForm: model.Form and model.Script on GET. POST prints JSON only.

import json
import sys

SCRIPT_PATH = '/PyScriptForm/participationWaiverBackfill'
SCRIPT = 'participation_waiver_backfill'
# Same name as the #Roles= line. Any one of them may open the page.
ROLES = ('Staff',)

# Special Content SQL script. The button opens /RunScript/<this name>.
TEMPLATE_LIST_SCRIPT = 'DropboxTemplates'
# One Special Content text record. Lines are involvementId,minorId,adultId.
TEMPLATE_MAP_NAME = 'WaiverInvolvementTemplates'

BRAND = {
    'black-pearl': '#001429',
    'downriver': '#012B58',
    'azure': '#019CFF',
    'hawkes': '#CCEBFF',
    'linen': '#F5F4E8',
    'forest': '#005C3B',
    'deep-copper': '#801D13',
    'vermillion': '#E52300',
    'crusta': '#FF7941',
}

# Optional defaults. The page can load any involvement without these.
# SignatureTemplates.TemplateId is the TouchPoint id, not the Dropbox id.
ORG_ID = 0
ADULT_TEMPLATE_ID = 0
MINOR_TEMPLATE_ID = 0
ADULT_MIN_AGE = 18

ADULT_ROLE_NAME = ''
MINOR_ROLE_NAME = ''

PARENT_NAME_LABELS = 'Parent/Guardian Name, Parent Name'
PARENT_EMAIL_LABELS = 'Parent/Guardian Email, Parent Email'
PARENT_FIRST_LABELS = ''
PARENT_LAST_LABELS = ''
ADULT_EMAIL_LABELS = ''
AGE_LABEL = ''

# Completed waiver. These people are listed and are not emailed again.
SIGNED_STATUSES = (
    'all_signed',
    'signed',
    'success',
    'signature_request_all_signed',
)

# Sent, not finished.
WAITING_STATUSES = (
    'awaiting_signature',
    'error_unknown',
)


def _s(val, default=''):
    if val is None:
        return default
    try:
        s = unicode(val).strip()
    except:
        try:
            s = str(val).strip()
        except:
            return default
    if s == '' or s == 'None':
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


def _is_true(val):
    return _s(val).lower() in ('true', '1', 'yes')


def _labels(csv):
    found = []
    for part in _s(csv).split(','):
        label = part.strip()
        if label:
            found.append(label)
    return found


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


def _i(val, default=0):
    n = _int_or_none(val)
    if n is None:
        return default
    return n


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


# Same visibility as the involvement dashboard: active orgs, LimitToRole, OrgLeadersOnly.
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
                "SELECT TOP 1 UserId FROM dbo.Users WHERE PeopleId = @pid ORDER BY UserId",
                p))
            if rows:
                uid = _i(_row_val(rows[0], 'UserId'), 0)
        except:
            uid = 0
    return {'people_id': pid, 'user_id': uid, 'olo': 1 if olo else 0}


def _search_involvements(term):
    """Active involvements whose name contains the term, or an exact id."""
    text = _s(term)
    if len(text) < 2:
        return []
    sql = """
SELECT TOP 30
    o.OrganizationId,
    o.OrganizationName,
    ISNULL(d.Name, '') AS DivisionName,
    ISNULL(p.Name, '') AS ProgramName
FROM Organizations o
LEFT JOIN Division d ON o.DivisionId = d.Id
LEFT JOIN Program p ON d.ProgId = p.Id
WHERE o.OrganizationStatusId = 30
  AND (
        o.OrganizationName LIKE '%' + @term + '%'
        OR (@orgIdTerm > 0 AND o.OrganizationId = @orgIdTerm)
      )
""" + _ORG_ACCESS_SQL + """
ORDER BY
    CASE WHEN o.OrganizationName LIKE @term + '%' THEN 0 ELSE 1 END,
    o.OrganizationName
"""
    auth = _auth_context()
    params = model.DynamicData()
    params.term = text
    params.orgIdTerm = _i(text, 0)
    params.userId = auth['user_id']
    params.pid = auth['people_id']
    params.olo = auth['olo']
    rows = list(q.QuerySql(sql, params))
    found = []
    for row in rows:
        found.append({
            'id': _i(_row_val(row, 'OrganizationId'), 0),
            'name': _s(_row_val(row, 'OrganizationName')),
            'division': _s(_row_val(row, 'DivisionName')),
            'program': _s(_row_val(row, 'ProgramName')),
        })
    return found


def _like_term(text):
    """Keep % and _ as literal characters inside a LIKE pattern."""
    return _s(text).replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')


def _search_templates(term):
    """Synced SignatureTemplates whose title contains the term, or an exact template id."""
    text = _s(term)
    if len(text) < 2:
        return []
    sql = """
SELECT TOP 30
    TemplateId,
    Title,
    ExternalId,
    SignerRoles,
    IsDeleted
FROM dbo.SignatureTemplates
WHERE Title LIKE '%' + @term + '%'
   OR (@templateId > 0 AND TemplateId = @templateId)
ORDER BY
    CASE WHEN ISNULL(IsDeleted, 0) = 0 THEN 0 ELSE 1 END,
    CASE WHEN Title LIKE @term + '%' THEN 0 ELSE 1 END,
    Title
"""
    params = model.DynamicData()
    params.term = _like_term(text)
    params.templateId = _i(text, 0)
    found = []
    for row in q.QuerySql(sql, params):
        found.append({
            'id': _i(_row_val(row, 'TemplateId'), 0),
            'name': _s(_row_val(row, 'Title')),
            'external_id': _s(_row_val(row, 'ExternalId')),
            'roles': _role_names(_row_val(row, 'SignerRoles')),
            'deleted': _is_true(_row_val(row, 'IsDeleted')),
        })
    return found


def _org_visible(org_id):
    """True when this user may open the involvement. Raw SQL ignores OrgLeadersOnly."""
    if not org_id:
        return False
    sql = """
SELECT TOP 1 o.OrganizationId
FROM dbo.Organizations o
WHERE o.OrganizationId = @OrgId
""" + _ORG_ACCESS_SQL
    auth = _auth_context()
    params = model.DynamicData()
    params.OrgId = org_id
    params.userId = auth['user_id']
    params.pid = auth['people_id']
    params.olo = auth['olo']
    rows = list(q.QuerySql(sql, params))
    return bool(rows)


def _row_val(row, name, default=None):
    try:
        return getattr(row, name)
    except:
        return default


def _unwrap(val):
    if val is None:
        return ''
    if isinstance(val, bool):
        return 'Yes' if val else 'No'
    s = _s(val)
    if not s or s.lower() == 'null':
        return ''
    if s[:1] in ('"', '[', '{'):
        try:
            parsed = json.loads(s)
        except:
            parsed = None
        if isinstance(parsed, basestring):
            text = _s(parsed)
            if text.lower() == 'null':
                return ''
            return text
        if isinstance(parsed, list):
            parts = []
            for item in parsed:
                text = _unwrap(item)
                if text and text.lower() != 'null':
                    parts.append(text)
            return ' '.join(parts)
    return s


def _first_label(answer_map, csv):
    for label in _labels(csv):
        text = _s(answer_map.get(label.lower()))
        if text:
            return text
    return ''


def _valid_email(email):
    text = _s(email).replace('\r', '').replace('\n', '').replace(' ', '')
    if text.count('@') != 1:
        return False
    local, host = text.split('@')
    if not local or not host or '.' not in host:
        return False
    return True


def _clean_email(email):
    return _s(email).replace('\r', '').replace('\n', '').replace(' ', '')


def _age_from_birth(row):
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
        if int(today.Month) < month or (int(today.Month) == month and int(today.Day) < day):
            age = age - 1
        if age < 0:
            return None
        return age
    except:
        return None


def _query_org(sql, org_id):
    p = model.DynamicData()
    p.OrgId = org_id
    return q.QuerySql(sql, p)


def _query_template(sql, template_id):
    p = model.DynamicData()
    p.TemplateId = template_id
    return q.QuerySql(sql, p)


def _query_signatures(sql, org_id, minor_id, adult_id):
    p = model.DynamicData()
    p.OrgId = org_id
    p.MinorId = minor_id
    p.AdultId = adult_id
    return q.QuerySql(sql, p)


def _runtime_ids():
    """Query string wins. Constants are only the first-open default."""
    org_raw = _get('orgId')
    if org_raw is None:
        org_raw = _get('OrgId')
    if org_raw is None:
        return ORG_ID if ORG_ID > 0 else 0, MINOR_TEMPLATE_ID if MINOR_TEMPLATE_ID > 0 else 0, ADULT_TEMPLATE_ID if ADULT_TEMPLATE_ID > 0 else 0
    return _int_or_none(org_raw) or 0, _int_or_none(_get('minorId')) or 0, _int_or_none(_get('adultId')) or 0


def _template_id_in(value, depth=0):
    if depth > 4 or value is None:
        return None
    if isinstance(value, dict):
        found = _int_or_none(value.get('templateId') or value.get('TemplateId'))
        if found:
            return found
        for key in ('Text', 'text', 'Value', 'value'):
            if key in value:
                found = _template_id_in(value.get(key), depth + 1)
                if found:
                    return found
        return None
    if isinstance(value, list):
        for item in value:
            found = _template_id_in(item, depth + 1)
            if found:
                return found
        return None
    text = _s(value)
    if text[:1] in ('{', '['):
        try:
            return _template_id_in(json.loads(text), depth + 1)
        except:
            return None
    return None


def _templates_on_involvement(org_id):
    """Dropbox Sign questions on this involvement, active questions first."""
    sql = """
SELECT Label, Options, IsDisabled
FROM dbo.RegQuestion
WHERE OrganizationId = @OrgId
  AND QuestionTypeId = 15
ORDER BY ISNULL(IsDisabled, 0), [Order]
"""
    found = []
    seen = {}
    for row in _query_org(sql, org_id):
        template_id = _template_id_in(_row_val(row, 'Options'))
        if not template_id or seen.get(template_id):
            continue
        seen[template_id] = True
        found.append({
            'template_id': template_id,
            'label': _s(_row_val(row, 'Label')) or 'Dropbox Sign question',
        })
    return found


def _templates_used(org_id):
    """Template ids already stored on signature requests for this involvement."""
    sql = """
SELECT r.TemplateId, MAX(t.Title) AS Title
FROM dbo.PeopleSignatureRequests r
LEFT JOIN dbo.SignatureTemplates t ON t.TemplateId = r.TemplateId
WHERE r.OrganizationId = @OrgId
  AND ISNULL(r.IsDeleted, 0) = 0
  AND r.TemplateId > 0
GROUP BY r.TemplateId
"""
    used = {}
    for row in _query_org(sql, org_id):
        tid = _i(_row_val(row, 'TemplateId'), 0)
        if tid > 0:
            used[tid] = _s(_row_val(row, 'Title'))
    return used


def _template_label(template_id):
    row = _load_template(template_id)
    if row is None:
        return 'not found'
    title = _s(_row_val(row, 'Title')) or 'Untitled'
    if _is_true(_row_val(row, 'IsDeleted')):
        title = title + ' (deleted)'
    return title


def _review_templates(org_id, minor_id, adult_id):
    """Notes for a known template. Blocks when a typed id is not tied to this involvement."""
    question_ids = {}
    for item in _templates_on_involvement(org_id):
        question_ids[item['template_id']] = item['label']
    used = _templates_used(org_id)
    notes = []
    blocks = []
    prior = []
    for tid in used:
        prior.append('{0} ({1})'.format(tid, used[tid] or 'Untitled'))
    prior_text = '; '.join(prior)
    for kind, tid in (('Minor', minor_id), ('Adult', adult_id)):
        if not tid or tid <= 0:
            continue
        if tid in question_ids:
            continue
        title = _template_label(tid)
        if tid in used:
            notes.append(
                '{0} template {1} ({2}) matches waivers already sent for this involvement.'.format(
                    kind, tid, title))
            continue
        if used:
            blocks.append(
                '{0} template {1} ({2}) has not been sent for this involvement. Waivers already sent here used {3}.'.format(
                    kind, tid, title, prior_text))
        else:
            blocks.append(
                '{0} template {1} ({2}) is not on a Dropbox Sign question, and this involvement has no waivers sent from TouchPoint.'.format(
                    kind, tid, title))
    return notes, blocks


def _read_template_map():
    """involvement id -> (minor template id, adult template id)."""
    text = ''
    try:
        text = model.TextContent(TEMPLATE_MAP_NAME) or ''
    except:
        text = ''
    found = {}
    for line in _s(text).splitlines():
        row = line.strip()
        if not row or row.startswith('#'):
            continue
        parts = row.split(',')
        if len(parts) < 3:
            continue
        oid = _int_or_none(parts[0])
        if not oid:
            continue
        found[oid] = (_int_or_none(parts[1]) or 0, _int_or_none(parts[2]) or 0)
    return found


def _write_template_map(org_id, minor_id, adult_id):
    """Replace this involvement's line in the shared template list."""
    if not org_id or ((minor_id or 0) <= 0 and (adult_id or 0) <= 0):
        return
    current = _read_template_map()
    current[int(org_id)] = (int(minor_id or 0), int(adult_id or 0))
    org_ids = list(current.keys())
    org_ids.sort()
    lines = [
        '# involvementId,minorTemplateId,adultTemplateId',
        '# The waiver backfill updates this list. One line per involvement.',
    ]
    for oid in org_ids:
        minor, adult = current[oid]
        lines.append('{0},{1},{2}'.format(int(oid), int(minor), int(adult)))
    model.WriteContent(TEMPLATE_MAP_NAME, '\n'.join(lines) + '\n')


def _saved_templates(org_id):
    pair = _read_template_map().get(int(org_id or 0))
    if not pair:
        return 0, 0
    if pair[0] <= 0 and pair[1] <= 0:
        return 0, 0
    return pair


def _page_url(org_id, minor_id, adult_id, action=None, external_id='', confirm=False):
    parts = []
    if org_id:
        parts.append('orgId=' + str(int(org_id)))
        parts.append('minorId=' + str(int(minor_id or 0)))
        parts.append('adultId=' + str(int(adult_id or 0)))
    if external_id:
        parts.append('externalId=' + external_id)
    if action:
        parts.append('action=' + action)
    if confirm:
        parts.append('confirmTemplates=1')
    if not parts:
        return _script_url()
    return _script_url() + '?' + '&'.join(parts)


def _clean_external_id(raw):
    text = _s(raw).replace(' ', '').replace('\r', '').replace('\n', '')
    if len(text) >= 2 and text[0] in ('"', "'") and text[-1] == text[0]:
        text = text[1:-1]
    return text


def _hex_ok(text):
    if not text or len(text) > 80:
        return False
    for ch in text.lower():
        if ch not in '0123456789abcdef':
            return False
    return True


def _role_names(raw):
    try:
        roles = json.loads(raw) if raw else []
    except:
        return ''
    if not isinstance(roles, list):
        return ''
    names = []
    for role in roles:
        if not isinstance(role, dict):
            continue
        name = _s(role.get('name') or role.get('Name'))
        if name:
            names.append(name)
    return ', '.join(names)


def _find_templates(raw):
    """TouchPoint template id for a Dropbox document id (SignatureTemplates.ExternalId)."""
    external_id = _clean_external_id(raw)
    if not _hex_ok(external_id):
        return '', [], 'Document id should be the Dropbox id: letters a-f and numbers only.'
    sql = """
SELECT TemplateId, Title, ExternalId, SignerRoles, IsDeleted
FROM dbo.SignatureTemplates
WHERE ExternalId = @ExternalId
"""
    p = model.DynamicData()
    p.ExternalId = external_id
    found = []
    for row in q.QuerySql(sql, p):
        found.append({
            'template_id': _int_or_none(_row_val(row, 'TemplateId')),
            'title': _s(_row_val(row, 'Title')),
            'external_id': _s(_row_val(row, 'ExternalId')),
            'roles': _role_names(_row_val(row, 'SignerRoles')),
            'deleted': _is_true(_row_val(row, 'IsDeleted')),
        })
    if not found:
        return external_id, [], 'No template found for that document id.'
    return external_id, found, ''


def _load_org(org_id):
    sql = """
SELECT OrganizationId, OrganizationName
FROM dbo.Organizations
WHERE OrganizationId = @OrgId
"""
    rows = _query_org(sql, org_id)
    for row in rows:
        return row
    return None


def _load_members(org_id):
    sql = """
SELECT
    om.PeopleId,
    p.Name,
    p.FirstName,
    p.LastName,
    p.EmailAddress,
    p.EmailAddress2,
    p.Age,
    p.BirthYear,
    p.BirthMonth,
    p.BirthDay,
    p.IsDeceased,
    om.RegisterEmail,
    lat.RegPeopleId
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People p ON p.PeopleId = om.PeopleId
LEFT JOIN (
    SELECT PeopleId, RegPeopleId
    FROM (
        SELECT
            rp.PeopleId,
            rp.RegPeopleId,
            ROW_NUMBER() OVER (
                PARTITION BY rp.PeopleId
                ORDER BY r.CreatedDate DESC, rp.RegPeopleId DESC
            ) AS rn
        FROM dbo.RegPeople rp
        INNER JOIN dbo.Registration r ON r.RegistrationId = rp.RegistrationId
        WHERE r.OrganizationId = @OrgId
          AND rp.PeopleId IS NOT NULL
    ) ranked
    WHERE ranked.rn = 1
) lat ON lat.PeopleId = om.PeopleId
WHERE om.OrganizationId = @OrgId
  AND ISNULL(om.Pending, 0) = 0
  AND om.InactiveDate IS NULL
ORDER BY p.LastName, p.FirstName, om.PeopleId
"""
    return list(_query_org(sql, org_id))


def _load_answers(org_id):
    """people_id -> reg_people_id -> {label_lower: text} for the latest reg only is applied later."""
    sql = """
SELECT rp.PeopleId, rp.RegPeopleId, rq.Label, ra.AnswerValue
FROM dbo.RegAnswer ra
INNER JOIN dbo.RegPeople rp ON rp.RegPeopleId = ra.RegPeopleId
INNER JOIN dbo.RegQuestion rq ON rq.RegQuestionId = ra.RegQuestionId
INNER JOIN dbo.Registration r ON r.RegistrationId = rp.RegistrationId
WHERE r.OrganizationId = @OrgId
  AND rp.PeopleId IS NOT NULL
"""
    grouped = {}
    for row in _query_org(sql, org_id):
        people_id = _int_or_none(_row_val(row, 'PeopleId'))
        reg_id = _s(_row_val(row, 'RegPeopleId')).lower()
        label = _s(_row_val(row, 'Label')).lower()
        text = _unwrap(_row_val(row, 'AnswerValue'))
        if people_id is None or not reg_id or not label or not text:
            continue
        by_reg = grouped.get(people_id)
        if by_reg is None:
            by_reg = {}
            grouped[people_id] = by_reg
        answers = by_reg.get(reg_id)
        if answers is None:
            answers = {}
            by_reg[reg_id] = answers
        if label not in answers:
            answers[label] = text
    return grouped


def _date_label(val):
    if val is None or _s(val) == '':
        return ''
    try:
        return _s(val.ToString('MMM d, yyyy'))
    except:
        return _s(val)[:10]


def _remember(existing, people_id, rec):
    if people_id is None:
        return
    found = existing.get(people_id)
    if found is None:
        found = []
        existing[people_id] = found
    found.append(rec)


def _parse_signers(raw):
    text = _s(raw)
    if not text or text[:1] != '[':
        return []
    try:
        parsed = json.loads(text)
    except:
        return []
    if not isinstance(parsed, list):
        return []
    return parsed


def _signers_completed(signers):
    """Same rule as the registration Download button: every signer is signed."""
    saw = False
    signed_label = ''
    request_id = None
    for signer in signers:
        if not isinstance(signer, dict):
            continue
        if request_id is None:
            request_id = _int_or_none(signer.get('requestId') or signer.get('RequestId'))
        status = _s(signer.get('status') or signer.get('Status')).lower()
        if not status:
            continue
        saw = True
        if status not in SIGNED_STATUSES:
            return False, '', None
        if not signed_label:
            signed_label = _json_date_label(signer.get('signedDate') or signer.get('SignedDate'))
    if not saw:
        return False, '', None
    return True, signed_label, request_id


def _json_date_label(val):
    text = _s(val)
    if len(text) >= 10 and text[4:5] == '-' and text[7:8] == '-':
        return text[:10]
    return ''


def _load_existing(org_id, minor_id, adult_id):
    """Completed and open waivers for current members.

    Includes this involvement, the same template on any involvement, a
    request stored only on RegPeopleId, a signed signer row, and the
    signature answer that powers the registration download button.
    """
    sql = """
SELECT
    COALESCE(r.PeopleId, rp.PeopleId) AS PeopleId,
    r.RequestId,
    r.TemplateId,
    r.Status,
    r.SignedDate,
    r.OrganizationId,
    t.Title,
    signer.Status AS SignerStatus,
    signer.SignedDate AS SignerSignedDate
FROM dbo.PeopleSignatureRequests r
LEFT JOIN dbo.SignatureTemplates t ON t.TemplateId = r.TemplateId
LEFT JOIN dbo.RegPeople rp ON rp.RegPeopleId = r.RegPeopleId
OUTER APPLY (
    SELECT TOP 1 s.Status, s.SignedDate
    FROM dbo.PeopleSignatureRequestSignatures s
    WHERE s.RequestId = r.RequestId
      AND ISNULL(s.IsDeleted, 0) = 0
      AND LOWER(s.Status) IN ('signed', 'all_signed', 'success', 'signature_request_all_signed')
    ORDER BY s.SignedDate DESC
) signer
WHERE ISNULL(r.IsDeleted, 0) = 0
  AND COALESCE(r.PeopleId, rp.PeopleId) IS NOT NULL
  AND (
        r.OrganizationId = @OrgId
        OR (
            (
                (@MinorId > 0 AND r.TemplateId = @MinorId)
                OR (@AdultId > 0 AND r.TemplateId = @AdultId)
            )
            AND EXISTS (
                SELECT 1
                FROM dbo.OrganizationMembers om
                WHERE om.OrganizationId = @OrgId
                  AND om.PeopleId = COALESCE(r.PeopleId, rp.PeopleId)
                  AND ISNULL(om.Pending, 0) = 0
                  AND om.InactiveDate IS NULL
            )
        )
      )
"""
    existing = {}
    for row in _query_signatures(sql, org_id, minor_id, adult_id):
        people_id = _int_or_none(_row_val(row, 'PeopleId'))
        template_id = _int_or_none(_row_val(row, 'TemplateId'))
        if people_id is None or template_id is None:
            continue
        signed_label = _date_label(_row_val(row, 'SignedDate'))
        if not signed_label:
            signed_label = _date_label(_row_val(row, 'SignerSignedDate'))
        _remember(existing, people_id, {
            'request_id': _int_or_none(_row_val(row, 'RequestId')),
            'template_id': template_id,
            'status': _s(_row_val(row, 'Status')).lower(),
            'signer_status': _s(_row_val(row, 'SignerStatus')).lower(),
            'title': _s(_row_val(row, 'Title')),
            'signed_label': signed_label,
            'organization_id': _int_or_none(_row_val(row, 'OrganizationId')),
        })
    _load_answer_signatures(org_id, existing)
    return existing


def _load_answer_signatures(org_id, existing):
    """Signature question answers. QuestionTypeId 15 is Esignature."""
    sql = """
SELECT rp.PeopleId, rq.Label, ra.AnswerValue
FROM dbo.RegAnswer ra
INNER JOIN dbo.RegPeople rp ON rp.RegPeopleId = ra.RegPeopleId
INNER JOIN dbo.RegQuestion rq ON rq.RegQuestionId = ra.RegQuestionId
INNER JOIN dbo.Registration r ON r.RegistrationId = rp.RegistrationId
WHERE r.OrganizationId = @OrgId
  AND rq.QuestionTypeId = 15
  AND rp.PeopleId IS NOT NULL
"""
    for row in _query_org(sql, org_id):
        people_id = _int_or_none(_row_val(row, 'PeopleId'))
        completed, signed_label, request_id = _signers_completed(_parse_signers(_row_val(row, 'AnswerValue')))
        if not completed:
            continue
        _remember(existing, people_id, {
            'request_id': request_id,
            'template_id': 0,
            'status': 'all_signed',
            'signer_status': 'signed',
            'title': _s(_row_val(row, 'Label')) or 'Registration answer',
            'signed_label': signed_label,
            'organization_id': org_id,
        })


def _is_on_file(rec):
    if rec.get('signer_status') in SIGNED_STATUSES:
        return True
    if rec.get('status') in SIGNED_STATUSES:
        return True
    return False


def _on_file_reason(rec):
    parts = ['Signature on file']
    if rec.get('title'):
        parts.append(rec['title'])
    if rec.get('signed_label'):
        parts.append(rec['signed_label'])
    return ' — '.join(parts)


def _load_template(template_id):
    sql = """
SELECT TemplateId, Title, SignerRoles, ExpirationDays, IsDeleted
FROM dbo.SignatureTemplates
WHERE TemplateId = @TemplateId
"""
    rows = _query_template(sql, template_id)
    for row in rows:
        return row
    return None


def _role_for_template(row, preferred_name):
    raw = _s(_row_val(row, 'SignerRoles'))
    try:
        roles = json.loads(raw) if raw else []
    except Exception, ex:
        return None, 'SignerRoles JSON could not be read: {0}'.format(ex)
    if not isinstance(roles, list) or len(roles) == 0:
        return None, 'Template {0} has no signer roles.'.format(_row_val(row, 'TemplateId'))

    names = []
    matched = None
    for role in roles:
        if not isinstance(role, dict):
            continue
        name = _s(role.get('name') or role.get('Name'))
        if not name:
            continue
        names.append(name)
        order = _int_or_none(role.get('order'))
        if order is None:
            order = _int_or_none(role.get('Order'))
        if order is None:
            order = 0
        if matched is None:
            matched = {'name': name, 'order': order}

    if len(names) != 1 or matched is None:
        listed = ', '.join(names) if names else '(none)'
        return None, 'Template {0} must have exactly one signer role. Found: {1}.'.format(
            _row_val(row, 'TemplateId'), listed)
    chosen = _s(preferred_name)
    if chosen and matched['name'].lower() != chosen.lower():
        return None, 'Template {0} role is "{1}", not "{2}".'.format(
            _row_val(row, 'TemplateId'), matched['name'], chosen)
    return matched, ''


def _prepare_template(template_id, role_name):
    if template_id <= 0:
        return None, 'Template id is not set.'
    row = _load_template(template_id)
    if row is None:
        return None, 'Signature template {0} was not found.'.format(template_id)
    if _is_true(_row_val(row, 'IsDeleted')):
        return None, 'Signature template {0} is deleted.'.format(template_id)
    role, err = _role_for_template(row, role_name)
    if err:
        return None, err
    expiration = _int_or_none(_row_val(row, 'ExpirationDays')) or 0
    return {
        'template_id': template_id,
        'title': _s(_row_val(row, 'Title')),
        'role': role,
        'expiration': expiration,
    }, ''


def _person_name(row):
    name = _s(_row_val(row, 'Name'))
    if name:
        return name
    return _s((_s(_row_val(row, 'FirstName')) + ' ' + _s(_row_val(row, 'LastName'))).strip())


def _answers_for(grouped, people_id, reg_people_id):
    by_reg = grouped.get(people_id) or {}
    return by_reg.get(_s(reg_people_id).lower()) or {}


def _classify(row, answers, existing, minor_template, adult_template):
    people_id = _int_or_none(_row_val(row, 'PeopleId'))
    name = _person_name(row)
    item = {
        'people_id': people_id,
        'name': name,
        'age': None,
        'kind': '',
        'template_id': 0,
        'template_title': '',
        'signer_name': '',
        'signer_email': '',
        'role': None,
        'expiration': 0,
        'request_id': 0,
        'state': 'skip',
        'reason': '',
    }
    records = existing.get(people_id) or []
    on_file = []
    for rec in records:
        if _is_on_file(rec):
            on_file.append(rec)
    if on_file:
        chosen = on_file[0]
        for rec in on_file:
            chosen_id = chosen.get('request_id')
            rec_id = rec.get('request_id')
            if rec_id and not chosen_id:
                chosen = rec
            elif rec.get('signed_label') and not chosen.get('signed_label') and (rec_id or not chosen_id):
                chosen = rec
        item['state'] = 'onfile'
        item['request_id'] = chosen.get('request_id') or 0
        item['kind'] = chosen.get('title') or ''
        item['reason'] = _on_file_reason(chosen)
        return item
    if _is_true(_row_val(row, 'IsDeceased')):
        item['reason'] = 'Deceased'
        return item
    reg_id = _row_val(row, 'RegPeopleId')
    has_reg = bool(_s(reg_id))
    answer_map = _answers_for(answers, people_id, reg_id) if has_reg else {}
    age = _int_or_none(_row_val(row, 'Age'))
    if age is None:
        age = _age_from_birth(row)
    if age is None and _s(AGE_LABEL):
        age = _int_or_none(_first_label(answer_map, AGE_LABEL))
    item['age'] = age
    if age is None:
        item['reason'] = 'No age or birth year'
        return item
    if not has_reg and age < ADULT_MIN_AGE:
        item['reason'] = 'Add registration form and involvement.'
        return item

    is_minor = age < ADULT_MIN_AGE
    if is_minor:
        prepared = minor_template
        item['kind'] = 'minor'
        signer_name = _first_label(answer_map, PARENT_NAME_LABELS)
        if not signer_name:
            first = _first_label(answer_map, PARENT_FIRST_LABELS)
            last = _first_label(answer_map, PARENT_LAST_LABELS)
            signer_name = _s((first + ' ' + last).strip())
        signer_email = _clean_email(_first_label(answer_map, PARENT_EMAIL_LABELS))
        who = 'parent/guardian'
    else:
        prepared = adult_template
        item['kind'] = 'adult'
        signer_name = name
        signer_email = _clean_email(_row_val(row, 'EmailAddress')) or _clean_email(_row_val(row, 'EmailAddress2'))
        if not _valid_email(signer_email):
            signer_email = _clean_email(_first_label(answer_map, ADULT_EMAIL_LABELS))
        if not _valid_email(signer_email):
            signer_email = _clean_email(_row_val(row, 'RegisterEmail'))
        who = 'registrant'

    item['signer_name'] = signer_name
    item['signer_email'] = signer_email
    if prepared is None:
        if is_minor:
            item['reason'] = 'Minor template is not ready'
        else:
            item['reason'] = 'Adult template is not set or not ready'
        return item
    if prepared.get('error'):
        item['reason'] = prepared['error']
        return item

    item['template_id'] = prepared['template_id']
    item['template_title'] = prepared['title']
    item['role'] = prepared['role']
    item['expiration'] = prepared['expiration']

    if not signer_name:
        item['reason'] = 'No {0} name'.format(who)
        return item
    if not _valid_email(signer_email):
        item['reason'] = 'No valid {0} email'.format(who)
        return item

    for rec in records:
        if rec.get('template_id') != prepared['template_id']:
            continue
        if rec.get('status') in WAITING_STATUSES:
            item['state'] = 'already'
            item['reason'] = 'Waiting for signature'
            if rec.get('title'):
                item['reason'] = 'Waiting for signature — {0}'.format(rec['title'])
            return item

    item['state'] = 'ready'
    item['reason'] = 'Will send'
    return item


def _post_json(url, body):
    """POST JSON and return the response text, including HTTP error bodies."""
    from System.Net import HttpWebRequest, WebException
    from System.Text import Encoding
    from System.IO import StreamReader
    data = Encoding.UTF8.GetBytes(body)
    req = HttpWebRequest.Create(url)
    req.Method = 'POST'
    req.ContentType = 'application/json'
    req.Timeout = 60000
    req.ReadWriteTimeout = 60000
    req.ContentLength = data.Length
    stream = req.GetRequestStream()
    stream.Write(data, 0, data.Length)
    stream.Close()
    try:
        resp = req.GetResponse()
    except WebException, ex:
        message = _s(ex.Message) or 'Signature API call failed.'
        try:
            if ex.Response is not None:
                reader = StreamReader(ex.Response.GetResponseStream())
                message = _s(reader.ReadToEnd()) or message
                reader.Close()
        except:
            pass
        return message
    reader = StreamReader(resp.GetResponseStream())
    text = reader.ReadToEnd()
    reader.Close()
    resp.Close()
    return _s(text)


def _send_one(org_id, item):
    role = item['role']
    signers = [{
        'name': role['name'],
        'personName': item['signer_name'],
        'email': item['signer_email'],
        'order': role['order'],
    }]
    payload = {
        'templateId': int(item['template_id']),
        'signerRolesJson': json.dumps(signers),
        'organizationId': int(org_id),
        'peopleId': int(item['people_id']),
        'expirationDays': str(item['expiration'] or 0),
    }
    url = _s(model.CmsHost).rstrip('/') + '/api/v1/ESignature/RequestSignatures'
    text = _post_json(url, json.dumps(payload))
    if not text:
        return False, 'Signature API returned an empty response.'
    try:
        data = json.loads(text)
    except:
        return False, 'Signature API returned: {0}'.format(text[:300])
    if not isinstance(data, dict):
        return False, 'Signature API returned: {0}'.format(text[:300])
    response = _s(data.get('response') or data.get('Response'))
    if response.lower() == 'success':
        request_id = _s(data.get('signatureRequestId') or data.get('SignatureRequestId'))
        return True, request_id or 'success'
    if not response:
        response = text[:300]
    return False, response


def _settings_error():
    if not _is_true(model.Setting('UseDropboxSign', '')):
        return 'Use Dropbox Sign is off.'
    if not _is_true(model.Setting('DropboxSignSendRequests', '')):
        return 'Dropbox Sign Send Requests is off. A send from here would not email anyone.'
    return ''


def _build_plan(org_id, minor_id, adult_id):
    org = _load_org(org_id)
    if org is None:
        return None, 'Involvement {0} was not found.'.format(org_id)
    template_source = ''
    if minor_id <= 0 or adult_id <= 0:
        found = _templates_on_involvement(org_id)
        if minor_id <= 0 and found:
            minor_id = found[0]['template_id']
            template_source = found[0]['label']
        if adult_id <= 0 and len(found) > 1 and found[1]['template_id'] != minor_id:
            adult_id = found[1]['template_id']
    setting_error = _settings_error()
    if minor_id <= 0:
        minor_err = 'No Dropbox Sign question on this involvement. Enter the minor template id.'
        minor = {'error': minor_err, 'template_id': 0, 'title': '', 'role': None, 'expiration': 0}
    else:
        minor, minor_err = _prepare_template(minor_id, MINOR_ROLE_NAME)
        if minor_err:
            minor = {'error': minor_err, 'template_id': minor_id, 'title': '', 'role': None, 'expiration': 0}
    adult = None
    adult_err = ''
    if adult_id > 0:
        adult, adult_err = _prepare_template(adult_id, ADULT_ROLE_NAME)
        if adult_err:
            adult = {'error': adult_err, 'template_id': adult_id, 'title': '', 'role': None, 'expiration': 0}
    members = _load_members(org_id)
    answers = _load_answers(org_id)
    existing = _load_existing(org_id, minor_id, adult_id)
    items = []
    for row in members:
        items.append(_classify(row, answers, existing, minor, adult))
    items.sort(key=_sort_key)
    return {
        'org': org,
        'org_id': org_id,
        'minor_id': minor_id,
        'adult_id': adult_id,
        'template_source': template_source,
        'items': items,
        'setting_error': setting_error,
        'minor_error': minor_err if minor_err else '',
        'adult_error': adult_err if adult_err else '',
    }, ''


def _sort_key(item):
    order = {'onfile': 0, 'already': 1, 'ready': 2, 'sent': 3, 'failed': 4, 'skip': 5}
    return (order.get(item['state'], 9), _s(item['name']).lower())


def _counts(items):
    counts = {'ready': 0, 'already': 0, 'onfile': 0, 'skip': 0, 'sent': 0, 'failed': 0}
    for item in items:
        state = item['state']
        if state in counts:
            counts[state] += 1
    return counts


def _brand_css():
    # Read FccBrandStyle. The page stylesheet keeps the User Tool hex.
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
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: #001429;
}
.selector-card, .section {
    background: white;
    padding: 25px;
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    margin-bottom: 20px;
}
.selector-card h2, .section-title {
    margin: 0 0 20px 0;
    color: #1e293b;
    font-size: 24px;
    font-weight: 600;
}
.pw-doc-card { position: relative; }
.pw-doc-check {
    position: absolute;
    opacity: 0;
    width: 0;
    height: 0;
    margin: 0;
    pointer-events: none;
}
.pw-doc-label {
    display: block;
    margin: 0;
    cursor: pointer;
    color: #1e293b;
    font-size: 24px;
    font-weight: 600;
    line-height: 1.2;
}
.pw-doc-label .fa {
    display: inline-block;
    width: 1.1em;
    color: #012b58;
    text-align: center;
}
.pw-doc-label .pw-caret-open { display: none; }
.pw-doc-check:checked + .pw-doc-label .pw-caret-closed { display: none; }
.pw-doc-check:checked + .pw-doc-label .pw-caret-open { display: inline-block; }
.pw-doc-body { display: none; margin-top: 20px; }
.pw-doc-check:checked ~ .pw-doc-body { display: block; }
details.pw-org-details > summary { list-style: none; cursor: pointer; }
details.pw-org-details > summary::-webkit-details-marker { display: none; }
details.pw-org-details > summary .pw-caret-open { display: none; }
details.pw-org-details[open] > summary .pw-caret-closed { display: none; }
details.pw-org-details[open] > summary .pw-caret-open { display: inline-block; }
details.pw-org-details:not([open]) > #pw-load-form { display: none !important; }
.pw-doc-lead { margin: 0 0 12px 0; color: #1e293b; font-size: 15px; line-height: 1.45; }
.pw-confirm-check { display: flex; gap: 10px; align-items: flex-start; font-weight: 600; color: #001429; margin: 16px 0; }
.pw-confirm-check input { margin-top: 4px; }
.section-title { font-size: 20px; }
.selector-card input[type="text"],
.section input[type="text"],
.template-row input[type="text"] {
    width: 100%;
    padding: 12px 14px;
    font-size: 16px;
    border: 2px solid #e2e8f0;
    border-radius: 8px;
    box-sizing: border-box;
    color: #001429;
}
.selector-card input[type="text"]:focus,
.section input[type="text"]:focus,
.template-row input[type="text"]:focus {
    outline: none;
    border-color: #019cff;
}
.search-wrap { position: relative; }
.search-row { display: flex; gap: 10px; align-items: stretch; }
.search-row input[type="text"] { flex: 1; min-width: 0; margin: 0; }
.btn-search, .btn-send, .btn-quiet {
    flex-shrink: 0;
    border: none;
    border-radius: 8px;
    padding: 12px 22px;
    font-size: 16px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    text-decoration: none;
    display: inline-block;
    line-height: 1.2;
}
.btn-search { background: #012b58; color: #fff; }
.btn-search:hover { opacity: 0.92; color: #fff; }
.btn-search:disabled { opacity: 0.55; cursor: not-allowed; }
.btn-send { background: #E52300; color: #fff; }
.btn-send:hover { opacity: 0.92; color: #fff; }
.btn-quiet { background: #fff; color: #012b58; border: 2px solid #e2e8f0; }
.btn-quiet:hover { border-color: #019cff; color: #012b58; }
.search-results {
    display: none;
    position: absolute;
    left: 0;
    right: 0;
    top: 100%;
    z-index: 20;
    background: white;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
    max-height: 320px;
    overflow-y: auto;
    margin-top: 4px;
}
.search-results.visible { display: block; }
.search-result-item { padding: 12px 14px; cursor: pointer; border-bottom: 1px solid #f1f5f9; }
.search-result-item:last-child { border-bottom: none; }
.search-result-item:hover, .search-result-item.active { background: #f8fafc; }
.search-result-name { font-weight: 600; color: #1e293b; }
.search-result-meta { font-size: 12px; color: #64748b; margin-top: 2px; }
.search-hint, .finance-drill-hint { font-size: 13px; color: #64748b; margin-top: 8px; }
.search-empty { padding: 14px; color: #64748b; font-size: 14px; }
.template-row { display: flex; gap: 12px; align-items: flex-end; flex-wrap: wrap; margin-top: 18px; }
.template-row label { display: flex; flex-direction: column; gap: 6px; color: #475569; font-size: 13px; font-weight: 600; min-width: 180px; }
.template-row input[type="text"] { width: 180px; }
.dashboard-header {
    background: linear-gradient(135deg, #012b58 0%, #012b58 25%, #019cff 100%);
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
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 20px; }
.stat-card { background: white; padding: 25px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); text-align: center; }
.stat-card-clickable { cursor: pointer; border: 2px solid transparent; transition: box-shadow 0.15s ease, transform 0.15s ease, border-color 0.15s ease; }
.stat-card-clickable:hover { box-shadow: 0 4px 14px rgba(1, 43, 88, 0.15); transform: translateY(-1px); border-color: #019cff; }
.stat-card-clickable.active { border-color: #012b58; background: #eef6ff; }
.stat-value { font-size: 36px; font-weight: bold; color: #012b58; margin: 10px 0; }
.stat-label { color: #64748b; font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; }
.stat-drill-hint { font-size: 11px; color: #64748b; margin-top: 4px; }
.roster-tools { display: flex; gap: 12px; align-items: flex-end; flex-wrap: wrap; margin-bottom: 16px; }
.roster-tools .search-wrap { flex: 1; min-width: 240px; }
.roster-tools select { padding: 12px 14px; font-size: 16px; border: 2px solid #e2e8f0; border-radius: 8px; color: #001429; background: #fff; }
.roster-tools label { display: flex; flex-direction: column; gap: 6px; color: #475569; font-size: 13px; font-weight: 600; }
.people-table { width: 100%; border-collapse: collapse; }
.people-table th, .people-table td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
.people-table th { color: #64748b; font-size: 12px; text-transform: uppercase; letter-spacing: 0.4px; font-weight: 600; }
.people-table a { color: #019cff; font-weight: 600; text-decoration: none; }
.people-table a:hover { text-decoration: underline; }
.pw-ready, .pw-onfile, .pw-sent { color: #005C3B; }
.pw-already { color: #012b58; }
.pw-skip, .pw-failed { color: #801D13; }
.pw-sent { font-weight: bold; }
.pw-note { padding: 14px 16px; margin: 0 0 20px 0; background: #CCEBFF; color: #012b58; border-radius: 8px; }
.pw-note.bad { background: #F5F4E8; color: #801D13; border: 1px solid #E52300; }
.pw-inline-note { color: #64748b; font-size: 13px; }
.doc-actions { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-top: 12px; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]:after { content: " \\2191"; }
.col-sort[data-dir="desc"]:after { content: " \\2193"; }
.list-actions { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin: 0 0 12px; flex-wrap: wrap; }
.list-actions p { margin: 0; color: #64748b; font-size: 13px; }
.btn-tag-add { background: #fff; color: #012b58; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; }
.table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
.tag-modal-overlay { display: none; position: fixed; inset: 0; background: rgba(0,20,41,0.45); z-index: 40; align-items: center; justify-content: center; }
.tag-modal-overlay.visible { display: flex; }
.tag-modal { background: #fff; border-radius: 12px; width: 420px; max-width: calc(100% - 32px); box-shadow: 0 8px 24px rgba(0,0,0,0.2); }
.tag-modal-header { padding: 16px 18px; font-weight: 700; color: #1e293b; border-bottom: 1px solid #e2e8f0; }
.tag-modal-body { padding: 16px 18px; }
.tag-modal-body label { display: block; margin: 10px 0; color: #1e293b; }
.tag-modal-body input[type="text"] { width: 100%; margin-top: 6px; }
.tag-modal-footer { padding: 12px 18px 16px; display: flex; gap: 8px; justify-content: flex-end; }
.tag-modal-note { color: #801D13; min-height: 1.2em; }
@media (max-width: 720px) {
    .dashboard-container { padding: 10px; }
    .search-row { flex-direction: column; }
    .btn-search, .btn-send, .btn-tag-add { width: 100%; }
    .dashboard-header h1 { font-size: 24px; }
    .stats-grid { grid-template-columns: 1fr; }
    .roster-tools { flex-direction: column; align-items: stretch; }
    .people-table { font-size: 12px; }
    .list-actions { flex-direction: column; align-items: stretch; }
}
</style>
"""


def _page_script():
    return """
<script>
var pwScriptUrl = '""" + _html(_script_url()) + """';
function pwParseDoc(text) {
  var data = null;
  try { data = JSON.parse(text); } catch (e) { data = null; }
  if (typeof data === 'string') {
    try { data = JSON.parse(data); } catch (e2) { data = null; }
  }
  if (!data) return '';
  return data.file_url || data.fileUrl || '';
}
function pwGetFile(requestId, done, fail) {
  var xhr = new XMLHttpRequest();
  xhr.open('GET', '/api/v1/ESignature/GetDocument/' + requestId, true);
  xhr.onload = function() {
    var url = pwParseDoc(xhr.responseText || '');
    if (!url) { fail('No file for request ' + requestId); return; }
    done(url);
  };
  xhr.onerror = function() { fail('Could not reach the signature service.'); };
  xhr.send();
}
function pwDownloadOne(requestId) {
  pwGetFile(requestId, function(url) { window.open(url, '_blank'); }, function(msg) { alert(msg); });
}
function pwQuery() {
  var box = document.getElementById('pw-search');
  if (!box) return '';
  return (box.value || '').replace(/^\\s+|\\s+$/g, '');
}
function pwRowVisible(row) {
  var pick = document.getElementById('pw-filter');
  var value = pick ? pick.value : '';
  if (value && row.getAttribute('data-state') !== value) return false;
  var q = pwQuery().toLowerCase();
  if (!q) return true;
  var hay = (row.getAttribute('data-find') || '').toLowerCase();
  return hay.indexOf(q) >= 0;
}
function pwSetFilter(value) {
  var pick = document.getElementById('pw-filter');
  if (pick) pick.value = value || '';
  pwFilter();
}
function pwFilter() {
  var rows = document.querySelectorAll('#pw-roster tr[data-state]');
  var shown = 0;
  for (var i = 0; i < rows.length; i++) {
    var show = pwRowVisible(rows[i]);
    rows[i].style.display = show ? '' : 'none';
    if (show) shown += 1;
  }
  var pick = document.getElementById('pw-filter');
  var value = pick ? pick.value : '';
  var cards = document.querySelectorAll('.stat-card-clickable');
  for (var c = 0; c < cards.length; c++) {
    var on = value && cards[c].getAttribute('data-filter') === value;
    if (cards[c].classList) cards[c].classList.toggle('active', !!on);
  }
  var q = pwQuery();
  var note = document.getElementById('pw-search-note');
  if (note) {
    if (q && rows.length && !shown) note.innerHTML = 'No people match that search.';
    else if (q) note.innerHTML = shown + ' shown';
    else note.innerHTML = '';
  }
  var clearBtn = document.getElementById('pw-search-clear');
  if (clearBtn) clearBtn.style.display = q ? 'inline-block' : 'none';
  pwSyncTagIds();
}
function pwClearSearch() {
  var box = document.getElementById('pw-search');
  if (box) box.value = '';
  pwFilter();
}
function pwDownloadVisible() {
  var rows = document.querySelectorAll('#pw-roster tr[data-state="onfile"]');
  var ids = [];
  for (var i = 0; i < rows.length; i++) {
    if (rows[i].style.display === 'none') continue;
    var id = rows[i].getAttribute('data-request');
    if (id && ids.indexOf(id) < 0) ids.push(id);
  }
  if (!ids.length) { alert('No signed waivers in the current list.'); return; }
  var note = document.getElementById('pw-download-note');
  var n = 0;
  function next() {
    if (n >= ids.length) {
      if (note) note.innerHTML = 'Opened ' + ids.length + ' waiver' + (ids.length === 1 ? '' : 's') + '.';
      return;
    }
    if (note) note.innerHTML = 'Opening ' + (n + 1) + ' of ' + ids.length + '...';
    pwGetFile(ids[n], function(url) {
      window.open(url, '_blank');
      n += 1;
      setTimeout(next, 700);
    }, function(msg) {
      if (note) note.innerHTML = msg;
    });
  }
  next();
}
function pwEsc(text) {
  return String(text == null ? '' : text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
function pwHideOrgResults() {
  var box = document.getElementById('pw-org-results');
  if (!box) return;
  box.className = 'search-results';
  box.innerHTML = '';
}
function pwRenderOrgs(items) {
  var box = document.getElementById('pw-org-results');
  if (!box) return;
  if (!items || !items.length) {
    box.innerHTML = '<div class="search-empty">No matching involvements found.</div>';
    box.className = 'search-results visible';
    return;
  }
  var html = '';
  for (var i = 0; i < items.length; i++) {
    var org = items[i];
    var meta = [];
    if (org.program) meta.push(org.program);
    if (org.division) meta.push(org.division);
    meta.push('ID ' + org.id);
    html += '<div class="search-result-item" onclick="pwChooseOrg(' + Number(org.id) + ')">';
    html += '<div class="search-result-name">' + pwEsc(org.name) + '</div>';
    html += '<div class="search-result-meta">' + pwEsc(meta.join(' · ')) + '</div>';
    html += '</div>';
  }
  box.innerHTML = html;
  box.className = 'search-results visible';
}
function pwHideTemplateResults() {
  var box = document.getElementById('pw-template-results');
  if (!box) return;
  box.className = 'search-results';
  box.innerHTML = '';
}
function pwChooseTemplate(item) {
  var chosen = document.getElementById('pw-template-chosen');
  var input = document.getElementById('pw-template-search');
  pwHideTemplateResults();
  if (!item) return;
  if (input) input.value = item.name || '';
  if (!chosen) return;
  var html = '<p><strong>Template id ' + Number(item.id) + '</strong>';
  if (item.name) html += ' — ' + pwEsc(item.name);
  html += '</p>';
  if (item.deleted) html += '<p class="pw-skip">This template is deleted.</p>';
  if (item.roles) html += '<p class="search-hint">Signer role: ' + pwEsc(item.roles) + '</p>';
  chosen.innerHTML = html;
}
function pwRenderTemplates(items) {
  var box = document.getElementById('pw-template-results');
  if (!box) return;
  if (!items || !items.length) {
    box.innerHTML = '<div class="search-empty">No matching waivers found.</div>';
    box.className = 'search-results visible';
    return;
  }
  var html = '';
  for (var i = 0; i < items.length; i++) {
    var item = items[i];
    var meta = ['Template id ' + item.id];
    if (item.deleted) meta.push('Deleted');
    html += '<div class="search-result-item" data-index="' + i + '">';
    html += '<div class="search-result-name">' + pwEsc(item.name) + '</div>';
    html += '<div class="search-result-meta">' + pwEsc(meta.join(' · ')) + '</div>';
    html += '</div>';
  }
  box.innerHTML = html;
  box.className = 'search-results visible';
  box._pwItems = items;
}
function pwField(name) {
  var form = document.getElementById('pw-load-form');
  if (!form) return '';
  var fields = form.getElementsByTagName('input');
  for (var i = 0; i < fields.length; i++) {
    if (fields[i].getAttribute('name') === name) return fields[i].value || '';
  }
  return '';
}
function pwSetField(name, value) {
  var form = document.getElementById('pw-load-form');
  if (!form) return;
  var fields = form.getElementsByTagName('input');
  for (var i = 0; i < fields.length; i++) {
    if (fields[i].getAttribute('name') === name) fields[i].value = value || '';
  }
}
function pwPost(fields, done) {
  var xhr = new XMLHttpRequest();
  xhr.open('POST', pwScriptUrl, true);
  xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
  xhr.onload = function() {
    var data = null;
    try { data = JSON.parse(xhr.responseText || ''); } catch (e) { data = null; }
    done(data);
  };
  xhr.onerror = function() { done(null); };
  var parts = [];
  for (var key in fields) {
    if (!fields.hasOwnProperty(key)) continue;
    parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(fields[key] == null ? '' : fields[key]));
  }
  xhr.send(parts.join('&'));
}
var pwConfirmed = false;
function pwApplyResult(data) {
  var box = document.getElementById('pw-result');
  if (!box) return;
  if (!data) {
    box.innerHTML = '<div class="pw-note bad">The page could not read that response.</div>';
    return;
  }
  if (data.error && !data.html) {
    box.innerHTML = '<div class="pw-note bad">' + pwEsc(data.error) + '</div>';
    return;
  }
  box.innerHTML = data.html || '';
  if (data.orgId) {
    var hidden = document.getElementById('pw-org-id');
    if (hidden) hidden.value = String(data.orgId);
  }
  if (data.orgName) {
    var search = document.getElementById('pw-org-search');
    if (search) search.value = data.orgName;
  }
  if (data.minorId || data.minorId === 0) pwSetField('minorId', data.minorId ? String(data.minorId) : '');
  if (data.adultId || data.adultId === 0) pwSetField('adultId', data.adultId ? String(data.adultId) : '');
  pwConfirmed = !!data.confirmed;
  pwCollapseLoadedOrg();
  pwFilter();
  pwSyncTagIds();
}
function pwLoadRoster(action) {
  var orgId = pwField('orgId');
  if (!orgId) {
    var hidden = document.getElementById('pw-org-id');
    orgId = hidden ? hidden.value : '';
  }
  if (!orgId) return;
  var box = document.getElementById('pw-result');
  if (box) box.innerHTML = '<div class="pw-note">Loading the roster...</div>';
  pwPost({
    action: action || 'load_roster',
    orgId: orgId,
    minorId: pwField('minorId'),
    adultId: pwField('adultId'),
    confirmTemplates: action === 'confirm_templates' ? '1' : (pwConfirmed ? '1' : '')
  }, pwApplyResult);
}
function pwChooseOrg(id) {
  var hidden = document.getElementById('pw-org-id');
  if (!hidden || !id) return;
  hidden.value = String(id);
  pwSetField('minorId', '');
  pwSetField('adultId', '');
  pwConfirmed = false;
  pwHideOrgResults();
  pwLoadRoster('load_roster');
}
function pwSend() {
  var btn = document.getElementById('pw-send');
  var text = btn ? (btn.getAttribute('data-confirm') || 'Send these waivers?') : 'Send these waivers?';
  if (!window.confirm(text)) return;
  var box = document.getElementById('pw-result');
  if (box) box.innerHTML = '<div class="pw-note">Sending waivers...</div>';
  pwPost({
    action: 'send',
    orgId: pwField('orgId') || (document.getElementById('pw-org-id') || {}).value || '',
    minorId: pwField('minorId'),
    adultId: pwField('adultId'),
    confirmTemplates: pwConfirmed ? '1' : '',
    confirmSend: '1'
  }, pwApplyResult);
}
function pwFindTemplate() {
  var input = document.getElementById('pw-external-id');
  var box = document.getElementById('pw-lookup-result');
  if (box) box.innerHTML = '<p class="search-hint">Looking up that document...</p>';
  pwPost({ action: 'find_template', externalId: input ? input.value : '' }, function(data) {
    if (!box) return;
    if (!data) {
      box.innerHTML = '<p class="pw-skip">The page could not read that response.</p>';
      return;
    }
    box.innerHTML = data.html || ('<p class="pw-skip">' + pwEsc(data.error || 'No template found.') + '</p>');
    var check = document.getElementById('pw-doc-open');
    if (check) check.checked = true;
  });
}
function pwSortTable(th) {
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
    if (body.rows[i].getAttribute('data-state')) rows.push(body.rows[i]);
  }
  var numeric = th.getAttribute('data-sort') === 'num';
  rows.sort(function(a, b) {
    var av = (a.children[idx] && (a.children[idx].getAttribute('data-value') || a.children[idx].textContent)) || '';
    var bv = (b.children[idx] && (b.children[idx].getAttribute('data-value') || b.children[idx].textContent)) || '';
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
function pwSyncTagIds() {
  var btn = document.getElementById('pw-tag-add');
  if (!btn) return;
  var rows = document.querySelectorAll('#pw-roster tr[data-state]');
  var ids = [];
  for (var i = 0; i < rows.length; i++) {
    if (rows[i].style.display === 'none') continue;
    var id = rows[i].getAttribute('data-people');
    if (id && ids.indexOf(id) < 0) ids.push(id);
  }
  btn.setAttribute('data-people-ids', ids.join(','));
}
function pwOpenTag() {
  pwSyncTagIds();
  var btn = document.getElementById('pw-tag-add');
  var ids = btn ? (btn.getAttribute('data-people-ids') || '') : '';
  var n = ids ? ids.split(',').length : 0;
  var count = document.getElementById('pw-tag-count');
  if (count) count.innerHTML = n + (n === 1 ? ' person will be added.' : ' people will be added.');
  var name = document.getElementById('pw-tag-name');
  if (name) name.value = btn ? (btn.getAttribute('data-tag-suggest') || 'Waiver roster') : 'Waiver roster';
  var err = document.getElementById('pw-tag-error');
  if (err) err.innerHTML = '';
  var modal = document.getElementById('pw-tag-modal');
  if (modal) modal.className = 'tag-modal-overlay visible';
}
function pwCloseTag() {
  var modal = document.getElementById('pw-tag-modal');
  if (modal) modal.className = 'tag-modal-overlay';
}
function pwConfirmTag() {
  var btn = document.getElementById('pw-tag-add');
  var ids = btn ? (btn.getAttribute('data-people-ids') || '') : '';
  var name = document.getElementById('pw-tag-name');
  var clear = document.getElementById('pw-tag-clear');
  var open = document.getElementById('pw-tag-open');
  pwPost({
    action: 'add_to_tag',
    people_ids: ids,
    tag_name: name ? name.value : '',
    clear_first: clear && clear.checked ? '1' : '0'
  }, function(data) {
    var err = document.getElementById('pw-tag-error');
    if (!data || data.error) {
      if (err) err.innerHTML = pwEsc((data && data.error) || 'Those people could not be added to the tag.');
      return;
    }
    pwCloseTag();
    if (open && open.checked && data.tag_url) window.open(data.tag_url, '_blank');
  });
}
var pwOrgTimer = null;
var pwOrgReq = 0;
function pwSearchOrgs(immediate) {
  var input = document.getElementById('pw-org-search');
  var term = input ? (input.value || '').replace(/^\\s+|\\s+$/g, '') : '';
  clearTimeout(pwOrgTimer);
  if (term.length < 2) {
    pwHideOrgResults();
    if (immediate) {
      var box = document.getElementById('pw-org-results');
      if (box) {
        box.innerHTML = '<div class="search-empty">Enter at least 2 characters to search.</div>';
        box.className = 'search-results visible';
      }
    }
    return;
  }
  var run = function() {
    var reqId = ++pwOrgReq;
    var btn = document.getElementById('pw-org-search-btn');
    if (btn) btn.disabled = true;
    var xhr = new XMLHttpRequest();
    xhr.open('POST', pwScriptUrl, true);
    xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
    xhr.onload = function() {
      if (reqId !== pwOrgReq) return;
      var data = null;
      try { data = JSON.parse(xhr.responseText || ''); } catch (e) { data = null; }
      if (!data) {
        var bad = document.getElementById('pw-org-results');
        if (bad) {
          bad.innerHTML = '<div class="search-empty">Search returned an unreadable response.</div>';
          bad.className = 'search-results visible';
        }
        return;
      }
      if (data.error) {
        var box = document.getElementById('pw-org-results');
        if (box) {
          box.innerHTML = '<div class="search-empty">' + pwEsc(data.error) + '</div>';
          box.className = 'search-results visible';
        }
        return;
      }
      pwRenderOrgs(data);
    };
    xhr.onerror = function() {
      var box = document.getElementById('pw-org-results');
      if (box) {
        box.innerHTML = '<div class="search-empty">Could not search involvements.</div>';
        box.className = 'search-results visible';
      }
    };
    xhr.onloadend = function() {
      if (btn) btn.disabled = false;
    };
    xhr.send('ajax=true&action=search_involvements&term=' + encodeURIComponent(term));
  };
  if (immediate) run();
  else pwOrgTimer = setTimeout(run, 250);
}
var pwTemplateTimer = null;
var pwTemplateReq = 0;
function pwSearchTemplates(immediate) {
  var input = document.getElementById('pw-template-search');
  var term = input ? (input.value || '').replace(/^\\s+|\\s+$/g, '') : '';
  clearTimeout(pwTemplateTimer);
  if (term.length < 2) {
    pwHideTemplateResults();
    if (immediate) {
      var box = document.getElementById('pw-template-results');
      if (box) {
        box.innerHTML = '<div class="search-empty">Enter at least 2 characters to search.</div>';
        box.className = 'search-results visible';
      }
    }
    return;
  }
  var run = function() {
    var reqId = ++pwTemplateReq;
    var btn = document.getElementById('pw-template-search-btn');
    if (btn) btn.disabled = true;
    var xhr = new XMLHttpRequest();
    xhr.open('POST', pwScriptUrl, true);
    xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
    xhr.onload = function() {
      if (reqId !== pwTemplateReq) return;
      var data = null;
      try { data = JSON.parse(xhr.responseText || ''); } catch (e) { data = null; }
      var box = document.getElementById('pw-template-results');
      if (!data) {
        if (box) {
          box.innerHTML = '<div class="search-empty">Search returned an unreadable response.</div>';
          box.className = 'search-results visible';
        }
        return;
      }
      if (data.error) {
        if (box) {
          box.innerHTML = '<div class="search-empty">' + pwEsc(data.error) + '</div>';
          box.className = 'search-results visible';
        }
        return;
      }
      pwRenderTemplates(data);
    };
    xhr.onerror = function() {
      var box = document.getElementById('pw-template-results');
      if (box) {
        box.innerHTML = '<div class="search-empty">Could not search waivers.</div>';
        box.className = 'search-results visible';
      }
    };
    xhr.onloadend = function() {
      if (btn) btn.disabled = false;
    };
    xhr.send('ajax=true&action=search_templates&term=' + encodeURIComponent(term));
  };
  if (immediate) run();
  else pwTemplateTimer = setTimeout(run, 250);
}
var pwTemplateBound = false;
function pwBindTemplateSearch() {
  if (pwTemplateBound) return;
  var input = document.getElementById('pw-template-search');
  var btn = document.getElementById('pw-template-search-btn');
  var box = document.getElementById('pw-template-results');
  if (!input) return;
  pwTemplateBound = true;
  input.oninput = function() { pwSearchTemplates(false); };
  input.onkeydown = function(e) {
    e = e || window.event;
    var key = e.keyCode || e.which;
    if (key === 27) pwHideTemplateResults();
    if (key === 13) {
      if (e.preventDefault) e.preventDefault();
      pwSearchTemplates(true);
      return false;
    }
  };
  if (btn) btn.onclick = function() { pwSearchTemplates(true); };
  if (box) {
    box.onclick = function(e) {
      e = e || window.event;
      var target = e.target || e.srcElement;
      while (target && target !== box) {
        if (target.getAttribute && target.getAttribute('data-index') !== null && target.getAttribute('data-index') !== '') break;
        target = target.parentNode;
      }
      if (!target || target === box) return;
      var index = Number(target.getAttribute('data-index'));
      var items = box._pwItems || [];
      if (items[index]) pwChooseTemplate(items[index]);
    };
  }
}
var pwOrgBound = false;
function pwBindOrgSearch() {
  if (pwOrgBound) return;
  var input = document.getElementById('pw-org-search');
  var btn = document.getElementById('pw-org-search-btn');
  if (!input) return;
  pwOrgBound = true;
  if (input) {
    input.oninput = function() { pwSearchOrgs(false); };
    input.onkeydown = function(e) {
      e = e || window.event;
      var key = e.keyCode || e.which;
      if (key === 27) pwHideOrgResults();
      if (key === 13) {
        if (e.preventDefault) e.preventDefault();
        pwSearchOrgs(true);
        return false;
      }
    };
  }
  if (btn) btn.onclick = function() { pwSearchOrgs(true); };
  if (document.addEventListener) {
    document.addEventListener('click', function(e) {
      var target = e.target || e.srcElement;
      var wrap = document.getElementById('pw-org-wrap');
      if (wrap && target && !wrap.contains(target)) pwHideOrgResults();
      var templateWrap = document.getElementById('pw-template-wrap');
      if (templateWrap && target && !templateWrap.contains(target)) pwHideTemplateResults();
    });
  }
}
function pwCollapseLoadedOrg() {
  var box = document.getElementById('pw-org-details');
  var org = document.getElementById('pw-org-id');
  if (!box || !org || !org.value) return;
  box.removeAttribute('open');
}
function pwBindPage() {
  var form = document.getElementById('pw-load-form');
  if (form && !form._pwBound) {
    form._pwBound = true;
    form.onsubmit = function(e) {
      e = e || window.event;
      if (e.preventDefault) e.preventDefault();
      pwLoadRoster('load_roster');
      return false;
    };
  }
  var find = document.getElementById('pw-find-form');
  if (find && !find._pwBound) {
    find._pwBound = true;
    find.onsubmit = function(e) {
      e = e || window.event;
      if (e.preventDefault) e.preventDefault();
      pwFindTemplate();
      return false;
    };
  }
}
function pwQueryValue(name) {
  var search = window.location.search || '';
  var parts = search.replace(/^\?/, '').split('&');
  for (var i = 0; i < parts.length; i++) {
    var pair = parts[i].split('=');
    if (decodeURIComponent(pair[0] || '') === name) return decodeURIComponent((pair[1] || '').replace(/\+/g, ' '));
  }
  return '';
}
pwBindOrgSearch();
pwBindTemplateSearch();
pwBindPage();
pwCollapseLoadedOrg();
if (document.addEventListener) {
  document.addEventListener('DOMContentLoaded', function() {
    pwBindOrgSearch();
    pwBindTemplateSearch();
    pwBindPage();
    pwCollapseLoadedOrg();
  });
  document.addEventListener('submit', function(e) {
    var form = e.target || e.srcElement;
    if (form && form.id === 'pw-confirm-form') {
      if (e.preventDefault) e.preventDefault();
      pwLoadRoster('confirm_templates');
    }
  });
  document.addEventListener('click', function(e) {
    var target = e.target || e.srcElement;
    while (target && target !== document) {
      if (target.className && String(target.className).indexOf('col-sort') >= 0) {
        pwSortTable(target);
        return;
      }
      target = target.parentNode;
    }
  });
  window.addEventListener('pageshow', pwCollapseLoadedOrg);
}
(function() {
  var orgId = pwQueryValue('orgId');
  if (!orgId) return;
  var hidden = document.getElementById('pw-org-id');
  if (hidden) hidden.value = orgId;
  var minor = pwQueryValue('minorId');
  var adult = pwQueryValue('adultId');
  if (minor) pwSetField('minorId', minor);
  if (adult) pwSetField('adultId', adult);
  pwLoadRoster('load_roster');
})();
</script>
"""


def _table(items):
    parts = ['<div class="table-scroll"><table class="people-table" id="pw-roster"><thead><tr>']
    parts.append('<th class="col-sort" data-sort="text">Person</th>')
    parts.append('<th class="col-sort" data-sort="num">Age</th>')
    parts.append('<th class="col-sort" data-sort="text">Waiver</th>')
    parts.append('<th class="col-sort" data-sort="text">Signer</th>')
    parts.append('<th class="col-sort" data-sort="text">Email</th>')
    parts.append('<th class="col-sort" data-sort="text">Result</th>')
    parts.append('<th class="col-sort" data-sort="text">File</th>')
    parts.append('</tr></thead><tbody>')
    if not items:
        parts.append('<tr><td colspan="7">No current members on this involvement.</td></tr>')
    for item in items:
        state = item['state']
        age = '' if item['age'] is None else str(item['age'])
        kind = item['kind']
        if item['template_title']:
            kind = (kind + ' — ' + item['template_title']).strip(' —')
        request_id = _int_or_none(item.get('request_id')) or 0
        find = ' '.join([
            _s(item['name']),
            str(item['people_id'] or ''),
            _s(item.get('signer_name')),
            _s(item.get('signer_email')),
        ]).lower()
        row = ['<tr data-state="' + _html(state) + '" data-find="' + _html(find) + '"']
        row.append(' data-people="' + str(int(item['people_id'] or 0)) + '"')
        if request_id:
            row.append(' data-request="' + str(request_id) + '"')
        row.append('>')
        row.append('<td data-value="' + _html(item['name']) + '"><a href="/Person2/' + str(item['people_id']) + '" target="_blank" rel="noopener">')
        row.append(_html(item['name']) + '</a><br />#' + str(item['people_id']) + '</td>')
        row.append('<td data-value="' + _html(age) + '">' + _html(age) + '</td>')
        row.append('<td data-value="' + _html(kind) + '">' + _html(kind) + '</td>')
        row.append('<td data-value="' + _html(item['signer_name']) + '">' + _html(item['signer_name']) + '</td>')
        row.append('<td data-value="' + _html(item['signer_email']) + '">' + _html(item['signer_email']) + '</td>')
        row.append('<td class="pw-' + _html(state) + '" data-value="' + _html(item['reason']) + '">' + _html(item['reason']) + '</td>')
        row.append('<td data-value="' + ('Download' if state == 'onfile' and request_id else '') + '">')
        if state == 'onfile' and request_id:
            row.append('<button type="button" class="btn-quiet" onclick="pwDownloadOne(' + str(request_id) + ')">Download</button>')
        row.append('</td></tr>')
        parts.append(''.join(row))
    parts.append('</tbody></table></div>')
    return ''.join(parts)


def _hidden(name, value):
    text = _s(value)
    if text == '' or text == '0':
        return ''
    return '<input type="hidden" name="' + name + '" value="' + _html(text) + '" />'


def _org_name(org_id):
    if not org_id:
        return ''
    try:
        rows = list(_query_org(
            'SELECT TOP 1 OrganizationName FROM dbo.Organizations WHERE OrganizationId = @OrgId',
            org_id))
    except:
        return ''
    if not rows:
        return ''
    return _s(_row_val(rows[0], 'OrganizationName'))


def _document_form(external_id, templates, lookup_error, org_id, minor_id, adult_id):
    opened = bool(_s(external_id) or templates or lookup_error)
    html = '<form id="pw-find-form" method="post" action="' + _html(_script_url()) + '" class="selector-card pw-doc-card">'
    html += _hidden('orgId', org_id)
    html += _hidden('minorId', minor_id)
    html += _hidden('adultId', adult_id)
    html += '<input type="checkbox" id="pw-doc-open" class="pw-doc-check"'
    if opened:
        html += ' checked="checked"'
    html += ' />'
    html += '<label class="pw-doc-label" for="pw-doc-open">'
    html += '<i class="fa fa-caret-right pw-caret-closed"></i>'
    html += '<i class="fa fa-caret-down pw-caret-open"></i>'
    html += '<i class="fa fa-file-text-o pw-doc-icon"></i>'
    html += ' Look up a Template ID</label>'
    html += '<div id="pw-doc-body" class="pw-doc-body">'
    html += '<p class="pw-doc-lead">Find Template ID by searching the waiver name or the Dropbox ID, '
    html += 'or select all templates to view the list of current synced templates.</p>'
    html += '<div class="search-wrap" id="pw-template-wrap">'
    html += '<div class="search-row">'
    html += '<input type="text" id="pw-template-search" placeholder="Type a waiver name..." autocomplete="off" />'
    html += '<button type="button" class="btn-search" id="pw-template-search-btn">'
    html += '<i class="fa fa-search"></i> Search</button>'
    html += '</div>'
    html += '<div class="search-results" id="pw-template-results"></div>'
    html += '</div>'
    html += '<div id="pw-template-chosen"></div>'
    html += '<div class="search-hint">Matches are synced TouchPoint templates. Click one to show its template id.</div>'
    html += '<input type="text" id="pw-external-id" name="externalId" value="' + _html(external_id) + '" '
    html += 'placeholder="Dropbox document id" autocomplete="off" />'
    html += '<div class="doc-actions">'
    html += '<button class="btn-search" type="submit">Find template</button>'
    html += '<a class="btn-quiet" href="/RunScript/' + _html(TEMPLATE_LIST_SCRIPT)
    html += '" target="_blank" rel="noopener">All templates</a>'
    html += '</div>'
    html += '<div id="pw-lookup-result">'
    if lookup_error:
        html += '<p class="pw-skip">' + _html(lookup_error) + '</p>'
    for row in templates or []:
        html += '<p><strong>Template id ' + _html(row.get('template_id')) + '</strong>'
        if row.get('title'):
            html += ' — ' + _html(row.get('title'))
        html += '</p>'
        if row.get('deleted'):
            html += '<p class="pw-skip">This template is deleted.</p>'
        if row.get('roles'):
            html += '<p class="search-hint">Signer role: ' + _html(row.get('roles')) + '</p>'
    html += '</div></div></form>'
    return html


def _lookup_form(org_id, minor_id, adult_id, external_id, org_name):
    html = '<details id="pw-org-details" class="selector-card pw-org-details"'
    if not org_id:
        html += ' open="open"'
    html += '>'
    html += '<summary class="pw-doc-label">'
    html += '<i class="fa fa-caret-right pw-caret-closed"></i>'
    html += '<i class="fa fa-caret-down pw-caret-open"></i>'
    html += '<i class="fa fa-search"></i>'
    html += ' Find Involvement</summary>'
    html += '<form id="pw-load-form" method="post" action="' + _html(_script_url()) + '">'
    html += _hidden('externalId', external_id)
    html += '<div class="search-wrap" id="pw-org-wrap" style="margin-top:20px">'
    html += '<div class="search-row">'
    html += '<input type="text" id="pw-org-search" placeholder="Type an involvement name..." autocomplete="off" '
    html += 'value="' + _html(org_name) + '" />'
    html += '<button type="button" class="btn-search" id="pw-org-search-btn">'
    html += '<i class="fa fa-search"></i> Search</button>'
    html += '</div>'
    html += '<div class="search-results" id="pw-org-results"></div>'
    html += '</div>'
    html += '<div class="search-hint">Enter at least 2 characters. Matches appear as you type. '
    html += 'Click a result to load that involvement. Each result shows its id. '
    html += 'A new search clears the template ids so the saved list or the Dropbox question can fill them.</div>'
    html += '<input type="hidden" name="orgId" id="pw-org-id" value="'
    html += (_html(org_id) if org_id else '') + '" />'
    html += '<div class="template-row">'
    html += '<label>Minor template id'
    html += '<input type="text" name="minorId" value="' + (_html(minor_id) if minor_id else '') + '" inputmode="numeric" />'
    html += '</label>'
    html += '<label>Adult template id'
    html += '<input type="text" name="adultId" value="' + (_html(adult_id) if adult_id else '') + '" inputmode="numeric" />'
    html += '</label>'
    html += '<button class="btn-search" type="submit">Load</button>'
    html += '</div>'
    html += '<div class="search-hint">Leave the template ids blank to use the Dropbox Sign question on that involvement. '
    html += 'Template ids are the TouchPoint template numbers, not the Dropbox id.</div>'
    html += '</form></details>'
    return html


def _js_text(val):
    return _s(val).replace('\\', '\\\\').replace("'", "\\'").replace('\r', ' ').replace('\n', ' ')


def _confirm_card(org_id, org_name, minor_id, adult_id, external_id, blocks):
    html = '<div class="section">'
    html += '<h2 class="section-title">Confirm the template</h2>'
    html += '<p>The roster for <strong>' + _html(org_name or ('involvement ' + str(org_id)))
    html += '</strong> stays hidden until you confirm the template.</p>'
    for line in blocks:
        html += '<p class="pw-skip">' + _html(line) + '</p>'
    html += '<form id="pw-confirm-form" method="post" action="' + _html(_script_url()) + '">'
    html += _hidden('orgId', org_id)
    html += _hidden('minorId', minor_id)
    html += _hidden('adultId', adult_id)
    html += _hidden('externalId', external_id)
    html += '<label class="pw-confirm-check">'
    html += '<input type="checkbox" name="confirmTemplates" value="1" required="required" />'
    html += '<span>I confirm these templates belong to ' + _html(org_name or 'this involvement') + '.</span>'
    html += '</label>'
    html += '<button class="btn-search" type="submit">Load roster</button>'
    html += '</form></div>'
    return html


def _send_confirm_text(org_name, minor_id, adult_id, count):
    parts = []
    if minor_id:
        parts.append('minor template {0} ({1})'.format(minor_id, _template_label(minor_id)))
    if adult_id:
        parts.append('adult template {0} ({1})'.format(adult_id, _template_label(adult_id)))
    which = ' and '.join(parts) or 'the selected template'
    return 'Send {0} to {1} people on {2}? This emails the signers.'.format(
        which, count, org_name or 'this involvement')


def _stat_card(label, count, filt):
    html = '<a class="stat-card stat-card-clickable" href="#drill-list" data-filter="' + _html(filt) + '" '
    html += 'onclick="pwSetFilter(\'' + _html(filt) + '\')">'
    html += '<div class="stat-label">' + _html(label) + '</div>'
    html += '<div class="stat-value">' + str(count) + '</div>'
    html += '<div class="stat-drill-hint">Click to show these people</div>'
    html += '</a>'
    return html


def _page(plan, error, sent, org_id, minor_id, adult_id, external_id='', templates=None, lookup_error='', review_blocks=None, review_notes=None, confirmed=False):
    org_name = ''
    if plan is not None:
        org_name = _s(_row_val(plan['org'], 'OrganizationName'))
    elif org_id:
        org_name = _org_name(org_id)
    html = ''
    if error:
        html += '<div class="pw-note bad">' + _html(error) + '</div>'
    if review_blocks and plan is None:
        html += _confirm_card(org_id, org_name, minor_id, adult_id, external_id, review_blocks)
    if plan is None:
        return html

    org = plan['org']
    items = plan['items']
    counts = _counts(items)
    oid = plan['org_id']
    html += '<div class="dashboard-header">'
    html += '<h1><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
    html += _html(_row_val(org, 'OrganizationName')) + '</a></h1>'
    html += '<p>ID ' + str(oid)
    if plan['template_source']:
        html += ' · Minor template ' + str(plan['minor_id'])
        html += ' from "' + _html(plan['template_source']) + '"'
    elif plan['minor_id']:
        html += ' · Minor template ' + str(plan['minor_id'])
    if plan['adult_id']:
        html += ' · Adult template ' + str(plan['adult_id'])
    html += '</p></div>'
    if plan['setting_error']:
        html += '<div class="pw-note bad">' + _html(plan['setting_error']) + '</div>'
    if plan['minor_error']:
        html += '<div class="pw-note bad">' + _html(plan['minor_error']) + '</div>'
    if plan['adult_error']:
        html += '<div class="pw-note bad">' + _html(plan['adult_error']) + '</div>'
    for note in review_notes or []:
        html += '<div class="pw-note">' + _html(note) + '</div>'
    html += '<div class="stats-grid">'
    html += _stat_card('Signature on file', counts['onfile'], 'onfile')
    html += _stat_card('Waiting for signature', counts['already'], 'already')
    html += _stat_card('Ready to send', counts['ready'], 'ready')
    html += _stat_card('Skipped', counts['skip'], 'skip')
    if sent:
        html += _stat_card('Sent', counts['sent'], 'sent')
        html += _stat_card('Failed', counts['failed'], 'failed')
    html += '</div>'
    html += '<div class="section" id="drill-list">'
    html += '<h2 class="section-title"><i class="fa fa-list"></i> Current members</h2>'
    html += '<p class="finance-drill-hint">Age 17 and under uses the minor template and the Parent/Guardian answers. '
    html += 'Age 18 and older uses the adult template and the profile email. '
    html += 'Nothing is emailed until you confirm Send.</p>'
    html += '<div class="roster-tools">'
    html += '<div class="search-wrap"><label>Find person'
    html += '<input id="pw-search" type="text" placeholder="Search by name or People ID..." autocomplete="off" onkeyup="pwFilter()" />'
    html += '</label></div>'
    html += '<label>Show<select id="pw-filter" onchange="pwFilter()">'
    html += '<option value="">All</option>'
    html += '<option value="onfile">Signature on file</option>'
    html += '<option value="already">Waiting for signature</option>'
    html += '<option value="ready">Ready to send</option>'
    html += '<option value="skip">Skipped</option>'
    if sent:
        html += '<option value="sent">Sent</option>'
        html += '<option value="failed">Failed</option>'
    html += '</select></label>'
    html += '<button type="button" id="pw-search-clear" class="btn-quiet" onclick="pwClearSearch()" style="display:none">Clear</button>'
    if counts['onfile']:
        html += '<button type="button" class="btn-search" onclick="pwDownloadVisible()">Download signed waivers</button>'
    html += '</div>'
    html += '<p class="pw-inline-note"><span id="pw-search-note"></span> <span id="pw-download-note"></span></p>'
    html += '<div class="list-actions"><p>' + str(len(items)) + ' people. Click a header to sort.</p>'
    if items:
        html += '<button type="button" class="btn-tag-add" id="pw-tag-add" data-people-ids="" '
        html += 'data-tag-suggest="' + _html('Waiver roster ' + str(oid)) + '" onclick="pwOpenTag()">Add to Tag</button>'
    html += '</div>'
    html += _table(items)
    if counts['ready'] and not plan['setting_error'] and not sent:
        html += '<p style="margin-top:18px"><button type="button" class="btn-send" id="pw-send" data-confirm="'
        html += _html(_send_confirm_text(
            _row_val(org, 'OrganizationName'), plan['minor_id'], plan['adult_id'], counts['ready']))
        html += '" onclick="pwSend()">Send '
        html += str(counts['ready']) + '</button></p>'
    if sent:
        html += '<p style="margin-top:18px"><button type="button" class="btn-quiet" onclick="pwLoadRoster(\'load_roster\')">Back to preview</button></p>'
    html += '</div>'
    return html


def _apply_sends(plan):
    for item in plan['items']:
        if item['state'] != 'ready':
            continue
        try:
            ok, detail = _send_one(plan['org_id'], item)
        except Exception, ex:
            ok = False
            detail = _s(ex)
        if ok:
            item['state'] = 'sent'
            item['reason'] = 'Sent ({0})'.format(detail)
        else:
            item['state'] = 'failed'
            item['reason'] = detail


def _tag_modal():
    parts = ['<div class="tag-modal-overlay" id="pw-tag-modal"><div class="tag-modal">']
    parts.append('<div class="tag-modal-header">Add to tag</div><div class="tag-modal-body">')
    parts.append('<p id="pw-tag-count"></p>')
    parts.append('<label>Tag name<input type="text" id="pw-tag-name" maxlength="50" /></label>')
    parts.append('<label><input type="checkbox" id="pw-tag-clear" /> Clear the tag first</label>')
    parts.append('<label><input type="checkbox" id="pw-tag-open" /> Open the tag when finished</label>')
    parts.append('<p class="tag-modal-note" id="pw-tag-error"></p></div>')
    parts.append('<div class="tag-modal-footer">')
    parts.append('<button type="button" class="btn-quiet" onclick="pwCloseTag()">Cancel</button>')
    parts.append('<button type="button" class="btn-search" onclick="pwConfirmTag()">Add</button>')
    parts.append('</div></div></div>')
    return ''.join(parts)


def _shell():
    # GET paints the search shell only. The roster loads on POST.
    org_raw = _get('orgId')
    if org_raw is None:
        org_raw = _get('OrgId')
    org_id = _int_or_none(org_raw) or 0
    parts = [_brand_css(), _styles(), '<div class="dashboard-container">']
    parts.append(_document_form('', [], '', org_id, 0, 0))
    parts.append(_lookup_form(org_id, 0, 0, '', ''))
    parts.append('<div id="pw-result"></div>')
    parts.append(_tag_modal())
    parts.append('</div>')
    return ''.join(parts)


def _denied():
    return '<div class="dashboard-container"><p>You do not have access to this page.</p></div>'


def _page_payload(html, error, org_id, minor_id, adult_id, org_name, confirmed):
    _json_out({
        'html': html or '',
        'error': error or '',
        'orgId': int(org_id or 0),
        'minorId': int(minor_id or 0),
        'adultId': int(adult_id or 0),
        'orgName': org_name or '',
        'confirmed': bool(confirmed),
    })


def _lookup_html(templates, lookup_error):
    parts = []
    if lookup_error:
        parts.append('<p class="pw-skip">' + _html(lookup_error) + '</p>')
    for row in templates or []:
        parts.append('<p><strong>Template id ' + _html(row.get('template_id')) + '</strong>')
        if row.get('title'):
            parts.append(' — ' + _html(row.get('title')))
        parts.append('</p>')
        if row.get('deleted'):
            parts.append('<p class="pw-skip">This template is deleted.</p>')
        if row.get('roles'):
            parts.append('<p class="search-hint">Signer role: ' + _html(row.get('roles')) + '</p>')
    return ''.join(parts)


def _post_search_orgs():
    _json_out(_search_involvements(_get('term')))


def _post_search_templates():
    _json_out(_search_templates(_get('term')))


def _post_find_template():
    external_id, templates, lookup_error = _find_templates(_get('externalId'))
    _json_out({
        'html': _lookup_html(templates, lookup_error),
        'error': lookup_error or '',
        'externalId': external_id,
    })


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
    people_ids = []
    seen = {}
    for part in _s(_get('people_ids')).split(','):
        pid = _i(part, 0)
        if pid > 0 and pid not in seen:
            seen[pid] = 1
            people_ids.append(pid)
    if not people_ids:
        _json_out({'error': 'No people to add to the tag.'})
        return
    clear = _s(_get('clear_first')).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + ','.join([str(pid) for pid in people_ids]) + "'"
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


def _post_roster(do_send, do_confirm):
    org_id, minor_id, adult_id = _runtime_ids()
    if org_id <= 0:
        _json_out({'error': 'Choose an involvement.'})
        return
    if not _org_visible(org_id):
        _json_out({'error': 'That involvement is not available.'})
        return
    confirmed = _s(_get('confirmTemplates')) == '1'
    from_saved = False
    if minor_id <= 0 and adult_id <= 0:
        saved_minor, saved_adult = _saved_templates(org_id)
        if saved_minor or saved_adult:
            minor_id = saved_minor
            adult_id = saved_adult
            from_saved = True
    notes, blocks = _review_templates(org_id, minor_id, adult_id)
    if from_saved:
        notes.insert(0, 'Template ids were filled from the saved list for this involvement.')
    trusted = confirmed or from_saved
    org_name = _org_name(org_id)
    if blocks and not trusted:
        html = _page(None, '', False, org_id, minor_id, adult_id, '', None, '', blocks)
        _page_payload(html, '', org_id, minor_id, adult_id, org_name, False)
        return
    write_error = ''
    if do_confirm:
        if not confirmed:
            _json_out({'error': 'Confirm the template before loading the roster.'})
            return
        try:
            _write_template_map(org_id, minor_id, adult_id)
        except Exception, ex:
            write_error = 'The template list could not be saved: {0}'.format(ex)
    plan, error = _build_plan(org_id, minor_id, adult_id)
    sent = False
    if do_send and plan and not error:
        if _s(_get('confirmSend')) != '1':
            error = 'Confirm Send before any waiver is emailed.'
        elif blocks and not trusted:
            error = 'Confirm the template before sending.'
        elif plan['setting_error']:
            error = plan['setting_error']
        else:
            _apply_sends(plan)
            sent = True
    if write_error:
        error = (error + ' ' if error else '') + write_error
    html = _page(plan, error, sent, org_id, minor_id, adult_id, '', None, '', None, notes, trusted or not blocks)
    _page_payload(html, error, org_id, minor_id, adult_id, org_name, trusted or not blocks)


def _post_load_roster():
    _post_roster(False, False)


def _post_confirm_templates():
    _post_roster(False, True)


def _post_send():
    _post_roster(True, False)


POST_ACTIONS = {
    'search_involvements': _post_search_orgs,
    'search_templates': _post_search_templates,
    'find_template': _post_find_template,
    'load_roster': _post_load_roster,
    'confirm_templates': _post_confirm_templates,
    'send': _post_send,
    'add_to_tag': _post_add_to_tag,
}


model.Header = 'eSignature Document Management'

try:
    if not _role_ok():
        if _is_post():
            _json_out({'error': 'Not authorized'})
        else:
            model.Form = _denied()
    elif _is_post():
        action = _s(_get('action'))
        handler = POST_ACTIONS.get(action)
        if handler:
            handler()
        else:
            _json_out({'error': 'Unknown request.'})
    else:
        model.Form = _shell()
        model.Script = _page_script()
except Exception:
    if _is_post():
        _json_out({'error': 'That request could not be completed.'})
    else:
        model.Form = _denied()
