#Roles=Admin
# Script: participationWaiverBackfill.py
# Purpose: One-time send of Dropbox Sign waivers to people already enrolled
#   in an involvement. Uses the same parent-question and template rules as
#   participationWaiverOnEnroll. Preview is the default. Nothing is emailed
#   until an admin confirms Send.
# Author: Jake Pierson
# Date: 2026-11-18
#
# Install: Special Content -> Python Scripts -> name participationWaiverBackfill
# Run: /PyScriptForm/participationWaiverBackfill
#
# Enter an involvement number on the page. Leave the template ids blank
# to use the Dropbox Sign question saved on that involvement. Type them
# when that question has been removed. The document-id box looks up
# SignatureTemplates.TemplateId from a Dropbox ExternalId.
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
# PyScriptForm: model.Form on GET, print the page on POST.

import json
import sys

SCRIPT_PATH = '/PyScriptForm/participationWaiverBackfill'
SCRIPT = 'participation_waiver_backfill'

# Special Content SQL script. The button opens /RunScript/<this name>.
TEMPLATE_LIST_SCRIPT = 'DropboxTemplates'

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
            .replace('"', '&quot;'))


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


def _is_admin():
    try:
        return bool(model.UserIsInRole('Admin'))
    except:
        return False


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


def _page_url(org_id, minor_id, adult_id, action=None, external_id=''):
    parts = []
    if org_id:
        parts.append('orgId=' + str(int(org_id)))
        parts.append('minorId=' + str(int(minor_id or 0)))
        parts.append('adultId=' + str(int(adult_id or 0)))
    if external_id:
        parts.append('externalId=' + external_id)
    if action:
        parts.append('action=' + action)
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


def _styles():
    return """
<style>
.pw-root { font-family: Arial, Helvetica, sans-serif; color: #001429; max-width: 1100px; }
.pw-root h1 { color: #012B58; font-size: 22px; margin: 0 0 8px 0; }
.pw-root p { margin: 0 0 10px 0; line-height: 1.45; }
.pw-card { background: #F5F4E8; border: 1px solid #CCEBFF; padding: 14px 16px; margin: 0 0 14px 0; }
.pw-note { padding: 10px 12px; margin: 0 0 14px 0; background: #CCEBFF; color: #012B58; }
.pw-note.bad { background: #F5F4E8; color: #801D13; border: 1px solid #E52300; }
.pw-meta { color: #012B58; }
.pw-table { width: 100%; border-collapse: collapse; background: #fff; }
.pw-table th { text-align: left; background: #012B58; color: #F5F4E8; padding: 8px; font-weight: normal; }
.pw-table td { padding: 8px; border-bottom: 1px solid #CCEBFF; vertical-align: top; }
.pw-ready { color: #005C3B; }
.pw-onfile { color: #005C3B; }
.pw-already { color: #012B58; }
.pw-skip, .pw-failed { color: #801D13; }
.pw-sent { color: #005C3B; font-weight: bold; }
.pw-btn { background: #012B58; color: #F5F4E8; border: 0; padding: 8px 14px; cursor: pointer; }
.pw-btn-go { background: #E52300; }
.pw-field { display: inline-block; margin: 0 16px 8px 0; color: #012B58; vertical-align: bottom; }
.pw-field input { display: block; width: 150px; margin-top: 4px; padding: 6px 8px; border: 1px solid #012B58; color: #001429; }
.pw-field-wide input { width: 440px; }
.pw-field select { display: block; margin-top: 4px; padding: 6px 8px; border: 1px solid #012B58; color: #001429; background: #fff; }
a { color: #019CFF; }
</style>
"""


def _download_script():
    return """
<script>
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
function pwFilter() {
  var pick = document.getElementById('pw-filter');
  var value = pick ? pick.value : '';
  var rows = document.querySelectorAll('#pw-roster tr[data-state]');
  for (var i = 0; i < rows.length; i++) {
    var show = !value || rows[i].getAttribute('data-state') === value;
    rows[i].style.display = show ? '' : 'none';
  }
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
</script>
"""


def _table(items):
    html = '<table class="pw-table" id="pw-roster"><thead><tr>'
    html += '<th>Person</th><th>Age</th><th>Waiver</th><th>Signer</th><th>Email</th><th>Result</th><th>File</th>'
    html += '</tr></thead><tbody>'
    if not items:
        html += '<tr><td colspan="7">No current members on this involvement.</td></tr>'
    for item in items:
        state = item['state']
        age = '' if item['age'] is None else str(item['age'])
        kind = item['kind']
        if item['template_title']:
            kind = (kind + ' — ' + item['template_title']).strip(' —')
        request_id = _int_or_none(item.get('request_id')) or 0
        html += '<tr data-state="' + _html(state) + '"'
        if request_id:
            html += ' data-request="' + str(request_id) + '"'
        html += '>'
        html += '<td><a href="/Person2/' + str(item['people_id']) + '" target="_blank" rel="noopener">'
        html += _html(item['name']) + '</a><br />#' + str(item['people_id']) + '</td>'
        html += '<td>' + _html(age) + '</td>'
        html += '<td>' + _html(kind) + '</td>'
        html += '<td>' + _html(item['signer_name']) + '</td>'
        html += '<td>' + _html(item['signer_email']) + '</td>'
        html += '<td class="pw-' + _html(state) + '">' + _html(item['reason']) + '</td>'
        html += '<td>'
        if state == 'onfile' and request_id:
            html += '<button type="button" class="pw-btn" onclick="pwDownloadOne(' + str(request_id) + ')">Download</button>'
        html += '</td>'
        html += '</tr>'
    html += '</tbody></table>'
    return html


def _hidden(name, value):
    text = _s(value)
    if text == '' or text == '0':
        return ''
    return '<input type="hidden" name="' + name + '" value="' + _html(text) + '" />'


def _document_form(external_id, templates, lookup_error, org_id, minor_id, adult_id):
    html = '<form method="get" action="' + _html(_script_url()) + '" class="pw-card">'
    html += _hidden('orgId', org_id)
    html += _hidden('minorId', minor_id)
    html += _hidden('adultId', adult_id)
    html += '<label class="pw-field pw-field-wide">Document id'
    html += '<input name="externalId" value="' + _html(external_id) + '" />'
    html += '</label>'
    html += '<button class="pw-btn" type="submit">Find template</button>'
    html += '<a class="pw-btn" style="display:inline-block;text-decoration:none;margin-left:8px" href="/RunScript/'
    html += _html(TEMPLATE_LIST_SCRIPT) + '" target="_blank" rel="noopener">All templates</a>'
    html += '<p>Paste the Dropbox document id. This returns the TouchPoint template id to use below. '
    html += 'All templates opens the DropboxTemplates SQL script.</p>'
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
            html += '<p class="pw-meta">Signer role: ' + _html(row.get('roles')) + '</p>'
    html += '</form>'
    return html


def _lookup_form(org_id, minor_id, adult_id, external_id):
    html = '<form method="get" action="' + _html(_script_url()) + '" class="pw-card">'
    html += _hidden('externalId', external_id)
    html += '<label class="pw-field">Involvement number'
    html += '<input name="orgId" value="' + (_html(org_id) if org_id else '') + '" inputmode="numeric" />'
    html += '</label>'
    html += '<label class="pw-field">Minor template id'
    html += '<input name="minorId" value="' + (_html(minor_id) if minor_id else '') + '" inputmode="numeric" />'
    html += '</label>'
    html += '<label class="pw-field">Adult template id'
    html += '<input name="adultId" value="' + (_html(adult_id) if adult_id else '') + '" inputmode="numeric" />'
    html += '</label>'
    html += '<button class="pw-btn" type="submit">Load</button>'
    html += '<p>Leave the template ids blank to use the Dropbox Sign question on that involvement. '
    html += 'Template ids are the TouchPoint template numbers, not the Dropbox id.</p>'
    html += '</form>'
    return html


def _page(plan, error, sent, org_id, minor_id, adult_id, external_id='', templates=None, lookup_error=''):
    html = _styles()
    html += '<div class="pw-root">'
    html += _document_form(external_id, templates, lookup_error, org_id, minor_id, adult_id)
    html += '<h1>Send waivers to current registrants</h1>'
    html += '<p>Enter an involvement number and load its current members. '
    html += 'Age 17 and under uses the minor template and the Parent/Guardian answers. '
    html += 'Age 18 and older uses the adult template and the profile email. '
    html += 'This page does not email anyone until you confirm Send.</p>'
    html += _lookup_form(org_id, minor_id, adult_id, external_id)
    if error:
        html += '<div class="pw-note bad">' + _html(error) + '</div>'
    if plan is None:
        html += '</div>'
        return html

    org = plan['org']
    items = plan['items']
    counts = _counts(items)
    oid = plan['org_id']
    html += '<div class="pw-card">'
    html += '<p class="pw-meta"><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
    html += _html(_row_val(org, 'OrganizationName')) + '</a> (#' + str(oid) + ')</p>'
    html += '<p>Signature on file: <strong>' + str(counts['onfile']) + '</strong>'
    html += ' &nbsp; Waiting for signature: <strong>' + str(counts['already']) + '</strong>'
    html += ' &nbsp; Ready to send: <strong>' + str(counts['ready']) + '</strong>'
    html += ' &nbsp; Skipped: <strong>' + str(counts['skip']) + '</strong>'
    if sent:
        html += ' &nbsp; Sent: <strong>' + str(counts['sent']) + '</strong>'
        html += ' &nbsp; Failed: <strong>' + str(counts['failed']) + '</strong>'
    html += '</p>'
    if plan['template_source']:
        html += '<p class="pw-meta">Minor template ' + str(plan['minor_id'])
        html += ' from the question "' + _html(plan['template_source']) + '".</p>'
    elif plan['minor_id']:
        html += '<p class="pw-meta">Minor template ' + str(plan['minor_id']) + '.</p>'
    if plan['adult_id']:
        html += '<p class="pw-meta">Adult template ' + str(plan['adult_id']) + '.</p>'
    if plan['setting_error']:
        html += '<p class="pw-skip">' + _html(plan['setting_error']) + '</p>'
    if plan['minor_error']:
        html += '<p class="pw-skip">' + _html(plan['minor_error']) + '</p>'
    if plan['adult_error']:
        html += '<p class="pw-skip">' + _html(plan['adult_error']) + '</p>'
    html += '</div>'
    html += '<p><label class="pw-field">Show<select id="pw-filter" onchange="pwFilter()">'
    html += '<option value="">All</option>'
    html += '<option value="onfile">Signature on file</option>'
    html += '<option value="already">Waiting for signature</option>'
    html += '<option value="ready">Ready to send</option>'
    html += '<option value="skip">Skipped</option>'
    html += '</select></label> '
    if counts['onfile']:
        html += '<button type="button" class="pw-btn" onclick="pwDownloadVisible()">Download signed waivers</button>'
    html += ' <span id="pw-download-note" class="pw-meta"></span></p>'
    html += _table(items)
    html += _download_script()
    if counts['ready'] and not plan['setting_error'] and not sent:
        html += '<p style="margin-top:14px"><a class="pw-btn pw-btn-go" style="display:inline-block;text-decoration:none" href="'
        html += _page_url(oid, plan['minor_id'], plan['adult_id'], 'send', external_id)
        html += '" onclick="return confirm(\'Send Dropbox Sign waivers to '
        html += str(counts['ready']) + ' people? This emails the signers.\');">Send '
        html += str(counts['ready']) + '</a></p>'
    if sent:
        html += '<p style="margin-top:14px"><a href="'
        html += _page_url(oid, plan['minor_id'], plan['adult_id'], None, external_id) + '">Back to preview</a></p>'
    html += '</div>'
    return html


def _show(html):
    # GET renders model.Form inside the TouchPoint layout.
    # POST returns only what was printed, and discards model.Form.
    # Print on both so a send cannot come back as an empty page.
    try:
        model.Form = html
    except:
        pass
    print html
    try:
        sys.stdout.flush()
    except:
        pass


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


model.Header = 'Send participation waivers'

try:
    org_id, minor_id, adult_id = _runtime_ids()
    external_id = ''
    templates = []
    lookup_error = ''
    if not _is_admin():
        _show(_page(None, 'Admin role is required.', False, org_id, minor_id, adult_id))
    else:
        if _s(_get('externalId')):
            external_id, templates, lookup_error = _find_templates(_get('externalId'))
        if org_id <= 0:
            _show(_page(None, '', False, 0, minor_id, adult_id, external_id, templates, lookup_error))
        else:
            plan, error = _build_plan(org_id, minor_id, adult_id)
            sent = False
            if plan and not error and _s(_get('action')) == 'send':
                if plan['setting_error']:
                    error = plan['setting_error']
                else:
                    _apply_sends(plan)
                    sent = True
            _show(_page(plan, error, sent, org_id, minor_id, adult_id, external_id, templates, lookup_error))
except Exception, ex:
    _show(_page(None, '{0}: {1}'.format(SCRIPT, ex), False, 0, 0, 0))
