# Script: participationWaiverOnEnroll.py
# Purpose: Temporary OnEnroll workaround. After a person record exists, send a
#   Dropbox Sign waiver through TouchPoint's signature API. Age 17 and under
#   gets the minor template (parent/guardian signs). Age 18 and older gets
#   the adult template (the registrant signs).
# Author: Jake Pierson
# Date: 2026-11-18
#
# Install: Special Content > Python Scripts. Set the involvement's Registration
#   "OnEnroll Script Name" to this script's Name. Duplicate the script content
#   per involvement and set the constants below. This is not one script for
#   every event.
#
# Remove the Dropbox Sign question from that registration form. New profiles
# cannot sign inside the form session, and leaving the question on the form
# still blocks them.
#
# An adult signer uses the registrant's name and email. Parent/Guardian
# questions are used only for the minor template. Leave MINOR_TEMPLATE_ID
# at 0 when this registration has no parent questions.
#
# Runtime: TouchPoint IronPython 2.7 (no f-strings, no except/as)

import json

# --- Config (set these for each involvement before installing) ---

# Involvement this copy is attached to. Any other OrganizationId is ignored.
ORG_ID = 0

# SignatureTemplates.TemplateId values (TouchPoint ids, not Dropbox ids).
# SELECT TemplateId, Title, SignerRoles
# FROM dbo.SignatureTemplates
# WHERE IsDeleted = 0
# ORDER BY Title
# Set a template to 0 when this involvement does not use that signer.
ADULT_TEMPLATE_ID = 0
MINOR_TEMPLATE_ID = 0

# This age and older uses the adult template. Younger uses the minor template.
ADULT_MIN_AGE = 18

# Dropbox Sign role name. Must match SignerRoles "name" on that template.
# Leave blank when the template has exactly one role.
ADULT_ROLE_NAME = ''
MINOR_ROLE_NAME = ''

# Minor signer only. First non-blank match wins.
# Comma-separated. Matched to the question Label, ignoring case.
PARENT_NAME_LABELS = 'Parent/Guardian Name, Parent Name'
PARENT_EMAIL_LABELS = 'Parent/Guardian Email, Parent Email'
# Used only when PARENT_NAME_LABELS does not match an answer.
PARENT_FIRST_LABELS = ''
PARENT_LAST_LABELS = ''

# Adult signer uses the registrant name and email on the profile.
# This label is used only when EmailAddress, EmailAddress2, and the
# enrollment RegisterEmail are all blank.
ADULT_EMAIL_LABELS = ''

# Used when People.Age is empty (no birth year on the profile).
AGE_LABEL = ''

# Staff person who receives the email when a waiver cannot be sent.
NOTIFY_PEOPLE_ID = 834
QUEUED_BY = 834
EMAIL_FROM_ADDRESS = ''
EMAIL_FROM_NAME = 'Registration Waiver'

SCRIPT = 'participation_waiver_on_enroll'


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


def _log(message):
    print '{0}: {1}'.format(SCRIPT, message)


def _unwrap(val):
    """Turn a Data value or a JSON AnswerValue into plain text."""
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


def _data_value(label):
    if not label:
        return ''
    try:
        direct = _unwrap(Data.GetValue(label))
        if direct:
            return direct
    except:
        pass
    try:
        wanted = label.lower()
        for key in Data.Keys():
            if _s(key).lower() == wanted:
                return _unwrap(Data.GetValue(key))
    except:
        pass
    return ''


def _first_answer(answers, csv):
    for label in _labels(csv):
        text = _s(answers.get(label.lower()))
        if text:
            return text
        text = _data_value(label)
        if text:
            return text
    return ''


def _load_answers(people_id, org_id):
    """Latest registration answers for this person, keyed by lower-case label."""
    answers = {}
    try:
        p = model.DynamicData()
        p.PeopleId = people_id
        p.OrgId = org_id
        sql = """
;WITH Ranked AS (
    SELECT
        rp.RegPeopleId,
        ROW_NUMBER() OVER (
            ORDER BY r.CreatedDate DESC, rp.RegPeopleId DESC
        ) AS rn
    FROM dbo.RegPeople rp
    INNER JOIN dbo.Registration r ON r.RegistrationId = rp.RegistrationId
    WHERE r.OrganizationId = @OrgId
      AND rp.PeopleId = @PeopleId
)
SELECT rq.Label, ra.AnswerValue
FROM Ranked rk
INNER JOIN dbo.RegAnswer ra ON ra.RegPeopleId = rk.RegPeopleId
INNER JOIN dbo.RegQuestion rq ON rq.RegQuestionId = ra.RegQuestionId
WHERE rk.rn = 1
"""
        rows = q.QuerySql(sql, p)
        for row in rows:
            label = _s(row.Label).lower()
            if not label:
                continue
            text = _unwrap(row.AnswerValue)
            if text and label not in answers:
                answers[label] = text
    except Exception, ex:
        _log('answer lookup error: {0}'.format(ex))
    return answers


def _load_person(people_id, org_id):
    p = model.DynamicData()
    p.PeopleId = people_id
    p.OrgId = org_id
    sql = """
SELECT
    p.Name,
    p.FirstName,
    p.LastName,
    p.EmailAddress,
    p.EmailAddress2,
    p.Age,
    p.BirthYear,
    p.BirthMonth,
    p.BirthDay,
    om.RegisterEmail
FROM dbo.People p
LEFT JOIN dbo.OrganizationMembers om
    ON om.PeopleId = p.PeopleId
   AND om.OrganizationId = @OrgId
WHERE p.PeopleId = @PeopleId
"""
    rows = q.QuerySql(sql, p)
    for row in rows:
        return row
    return None


def _age_from_birth(row):
    year = _int_or_none(row.BirthYear)
    if year is None:
        return None
    month = _int_or_none(row.BirthMonth) or 1
    day = _int_or_none(row.BirthDay) or 1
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
    except Exception, ex:
        _log('age calculation error: {0}'.format(ex))
        return None


def _valid_email(email):
    text = _s(email)
    if ' ' in text or text.count('@') != 1:
        return False
    local, host = text.split('@')
    if not local or not host or '.' not in host:
        return False
    return True


def _notify(people_id, org_id, reason):
    """Email staff. Failures here are logged and do not stop registration."""
    try:
        notify_id = _int_or_none(NOTIFY_PEOPLE_ID) or 0
        if notify_id <= 0:
            notify_id = _int_or_none(Data.OnlineNotifyId) or 0
        if notify_id <= 0:
            _log('no notify person; {0}'.format(reason))
            return

        from_address = _s(EMAIL_FROM_ADDRESS)
        if not _valid_email(from_address):
            from_address = _s(Data.OnlineNotifyEmail)
        if not _valid_email(from_address):
            try:
                staff = model.GetPerson(notify_id)
                if staff is not None:
                    from_address = _s(staff.EmailAddress) or _s(staff.EmailAddress2)
            except:
                pass
        if not _valid_email(from_address):
            _log('no from address; {0}'.format(reason))
            return

        queued_by = _int_or_none(QUEUED_BY) or notify_id
        person_name = 'PeopleId {0}'.format(people_id)
        org_name = 'Organization {0}'.format(org_id)
        try:
            person = model.GetPerson(people_id)
            if person is not None:
                person_name = _s(person.Name, person_name)
        except:
            pass
        try:
            org = model.GetOrganization(org_id)
            if org is not None:
                org_name = _s(org.OrganizationName, _s(org.name, org_name))
        except:
            pass

        host = _s(model.CmsHost).rstrip('/')
        subject = 'Waiver not sent: {0}'.format(person_name)
        body = (
            '<div style="font-family:Arial,Helvetica,sans-serif;font-size:14px;'
            'color:#001429;line-height:1.5;">'
            '<p>A registration finished, but the participation waiver was not sent.</p>'
            '<p><strong>{0}</strong></p>'
            '<p>Person: <a href="{1}/Person2/{2}">{3}</a> (#{2})<br />'
            'Involvement: <a href="{1}/Org/{4}">{5}</a> (#{4})</p>'
            '</div>'
        ).format(
            _html(reason),
            host,
            people_id,
            _html(person_name),
            org_id,
            _html(org_name),
        )
        model.Transactional = True
        model.Email(
            notify_id,
            queued_by,
            from_address,
            _s(EMAIL_FROM_NAME, 'Registration Waiver'),
            subject,
            body,
        )
    except Exception, ex:
        _log('notify email failed: {0}'.format(ex))


def _fail(people_id, org_id, reason):
    _log(reason)
    _notify(people_id, org_id, reason)


def _registrant_name(person):
    """Adult signer name: profile name, then the name passed into OnEnroll."""
    name = _s(person.Name)
    if name:
        return name
    first = _s(person.FirstName) or _data_value('FirstName')
    last = _s(person.LastName) or _data_value('LastName')
    return _s((first + ' ' + last).strip())


def _registrant_email(person, answers):
    """Adult signer email: profile, then the email captured at enrollment."""
    candidates = [
        _s(person.EmailAddress),
        _s(person.EmailAddress2),
        _s(person.RegisterEmail),
        _first_answer(answers, ADULT_EMAIL_LABELS),
    ]
    for email in candidates:
        cleaned = email.replace(' ', '')
        if _valid_email(cleaned):
            return cleaned
    return ''


def _load_template(template_id):
    p = model.DynamicData()
    p.TemplateId = template_id
    sql = """
SELECT TemplateId, Title, SignerRoles, ExpirationDays, IsDeleted
FROM dbo.SignatureTemplates
WHERE TemplateId = @TemplateId
"""
    rows = q.QuerySql(sql, p)
    for row in rows:
        return row
    return None


def _role_for_template(row, preferred_name):
    """One signer only. Dropbox requires every role on the template to be filled."""
    raw = _s(row.SignerRoles)
    try:
        roles = json.loads(raw) if raw else []
    except Exception, ex:
        return None, 'SignerRoles JSON could not be read: {0}'.format(ex)
    if not isinstance(roles, list) or len(roles) == 0:
        return None, 'Template {0} has no signer roles.'.format(row.TemplateId)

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
        return None, (
            'Template {0} must have exactly one signer role. Found: {1}.'
        ).format(row.TemplateId, listed)

    chosen = _s(preferred_name)
    if chosen and matched['name'].lower() != chosen.lower():
        return None, (
            'Template {0} role is "{1}", not "{2}".'
        ).format(row.TemplateId, matched['name'], chosen)
    return matched, ''


def _send(people_id, org_id, template_id, role, signer_name, signer_email, expiration_days):
    signers = [{
        'name': role['name'],
        'personName': signer_name,
        'email': signer_email,
        'order': role['order'],
    }]
    payload = {
        'templateId': int(template_id),
        'signerRolesJson': json.dumps(signers),
        'organizationId': int(org_id),
        'peopleId': int(people_id),
        'expirationDays': str(expiration_days or 0),
    }
    url = _s(model.CmsHost).rstrip('/') + '/api/v1/ESignature/RequestSignatures'
    headers = {'Content-Type': 'application/json'}
    raw = model.RestPost(url, headers, json.dumps(payload))
    text = _s(raw)
    if not text:
        return False, 'Signature API returned an empty response.'
    try:
        data = json.loads(text)
    except:
        return False, 'Signature API returned: {0}'.format(text[:400])
    if not isinstance(data, dict):
        return False, 'Signature API returned: {0}'.format(text[:400])
    response = _s(data.get('response') or data.get('Response'))
    if response.lower() == 'success':
        request_id = _s(data.get('signatureRequestId') or data.get('SignatureRequestId'))
        return True, request_id
    if not response:
        response = text[:400]
    return False, response


def _run():
    try:
        people_id = int(Data.PeopleId)
        org_id = int(Data.OrganizationId)
    except:
        _notify(0, 0, 'Script ran, but PeopleId or OrganizationId was missing.')
        return

    if people_id <= 0:
        _notify(people_id, org_id, 'Script ran, but PeopleId was missing.')
        return

    if ORG_ID <= 0 or (ADULT_TEMPLATE_ID <= 0 and MINOR_TEMPLATE_ID <= 0):
        _fail(
            people_id,
            org_id,
            'Script config is incomplete. Set ORG_ID and at least one template id.',
        )
        return

    if org_id != ORG_ID:
        _fail(
            people_id,
            org_id,
            'OrganizationId {0} does not match ORG_ID {1}, so the waiver was not sent.'.format(org_id, ORG_ID),
        )
        return

    if not _is_true(model.Setting('UseDropboxSign', '')):
        _fail(people_id, org_id, 'Use Dropbox Sign is off, so the waiver was not sent.')
        return
    if not _is_true(model.Setting('DropboxSignSendRequests', '')):
        _fail(
            people_id,
            org_id,
            'Dropbox Sign Send Requests is off. TouchPoint would not send a real waiver.',
        )
        return

    person = _load_person(people_id, org_id)
    if person is None:
        _fail(people_id, org_id, 'Person record was not found.')
        return

    answers = _load_answers(people_id, org_id)
    age = _int_or_none(person.Age)
    if age is None:
        age = _age_from_birth(person)
    if age is None and _s(AGE_LABEL):
        age = _int_or_none(_first_answer(answers, AGE_LABEL))
    if age is None and ADULT_TEMPLATE_ID > 0 and MINOR_TEMPLATE_ID > 0:
        _fail(
            people_id,
            org_id,
            'No age or birth year on the profile, so adult vs minor could not be chosen.',
        )
        return

    # One template means that signer. Both templates split on age.
    if ADULT_TEMPLATE_ID > 0 and MINOR_TEMPLATE_ID <= 0:
        is_minor = False
    elif MINOR_TEMPLATE_ID > 0 and ADULT_TEMPLATE_ID <= 0:
        is_minor = True
    else:
        is_minor = age < ADULT_MIN_AGE

    if is_minor:
        template_id = MINOR_TEMPLATE_ID
        role_name = MINOR_ROLE_NAME
        signer_name = _first_answer(answers, PARENT_NAME_LABELS)
        if not signer_name:
            first = _first_answer(answers, PARENT_FIRST_LABELS)
            last = _first_answer(answers, PARENT_LAST_LABELS)
            signer_name = _s((first + ' ' + last).strip())
        signer_email = _first_answer(answers, PARENT_EMAIL_LABELS).replace(' ', '')
        who = 'parent/guardian'
    else:
        template_id = ADULT_TEMPLATE_ID
        role_name = ADULT_ROLE_NAME
        signer_name = _registrant_name(person)
        signer_email = _registrant_email(person, answers)
        who = 'registrant'

    if not signer_name:
        _fail(
            people_id,
            org_id,
            'No {0} name for the {1} waiver (age {2}).'.format(who, 'minor' if is_minor else 'adult', age),
        )
        return
    if not _valid_email(signer_email):
        _fail(
            people_id,
            org_id,
            'No valid {0} email for the {1} waiver (age {2}).'.format(
                who, 'minor' if is_minor else 'adult', age
            ),
        )
        return

    template = _load_template(template_id)
    if template is None:
        _fail(people_id, org_id, 'Signature template {0} was not found.'.format(template_id))
        return
    if _is_true(template.IsDeleted):
        _fail(people_id, org_id, 'Signature template {0} is deleted.'.format(template_id))
        return

    role, role_error = _role_for_template(template, role_name)
    if role_error:
        _fail(people_id, org_id, role_error)
        return

    expiration = _int_or_none(template.ExpirationDays) or 0
    ok, detail = _send(
        people_id,
        org_id,
        template_id,
        role,
        signer_name,
        signer_email,
        expiration,
    )
    if not ok:
        _fail(people_id, org_id, 'Dropbox Sign request failed: {0}'.format(detail))
        return

    kind = 'minor' if is_minor else 'adult'
    _log(
        'sent {0} template {1} for PeopleId {2} age {3} to {4} ({5}) request {6}'.format(
            kind, template_id, people_id, age, signer_email, role['name'], detail
        )
    )


try:
    _run()
except Exception, ex:
    _log('unexpected error: {0}'.format(ex))
    try:
        _notify(int(Data.PeopleId), int(Data.OrganizationId), 'Unexpected error: {0}'.format(ex))
    except:
        pass
