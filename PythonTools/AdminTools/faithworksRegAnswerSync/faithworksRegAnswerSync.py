#Roles=Admin
# Script: faithworksRegAnswerSync.py
# Purpose: Edit one FaithWorks registrant's form answers and the matching
#   subgroups in the same save. Use this instead of the member-dialog pencil.
#   The pencil writes RegAnswer only. FaithWorksMagicToolSQL reads subgroups
#   for day, skill, and MC columns, and RegAnswer for the MC project text.
# Author: Jake Pierson
# Date: 2026-10-29
#
# Install: Special Content -> Python Scripts -> name faithworksRegAnswerSync
# Run: /PyScriptForm/faithworksRegAnswerSync
#
# Finds the same row the SQL query keeps: latest completed registration across
# adult 1865 and minor 1878, and only if they are still a current member of
# that involvement (not pending, not InActive 230, not Prospect 311).
#
# Choice answers are stored as JSON, the same way the registration form stores
# them. The subgroup written is the option Value when one is set (Mon00,
# PRO_Carpentry), otherwise the option text.
#
# IronPython 2.7: no f-strings, no except/as.
# PyScriptForm: model.Form on GET, print the page on POST.

import json

SCRIPT_PATH = '/PyScriptForm/faithworksRegAnswerSync'

ORG_ADULT = 1865
ORG_MINOR = 1878

TYPE_TEXT = 1
TYPE_SINGLE = 2
TYPE_MULTI = 3
TYPE_DROPDOWN = 6
SUB_MENU = 1
SUB_MEETINGS = 9
SAVE_SUBGROUP = 1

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
    if s == '' or s == 'None':
        return default
    return s


def _html(val):
    s = _s(val)
    return (s.replace('&', '&amp;')
             .replace('<', '&lt;')
             .replace('>', '&gt;')
             .replace('"', '&quot;'))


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


def _get(name, default=None):
    try:
        v = Data.GetValue(name)
    except:
        v = None
    if _is_null(v):
        return default
    return v


def _form_val(name, default=''):
    v = _get(name, None)
    if v is None:
        return default
    return _s(v, default)


def _is_admin():
    try:
        return bool(model.UserIsInRole('Admin'))
    except:
        return False


def _ex_msg(ex):
    try:
        msg = _s(ex.Message)
        if msg:
            return msg
    except:
        pass
    return _s(ex)


def _row_val(row, name, default=None):
    try:
        return getattr(row, name)
    except:
        return default


def _dd():
    return model.DynamicData()


def _query(sql, **kwargs):
    p = _dd()
    for key in kwargs:
        setattr(p, key, kwargs[key])
    return list(q.QuerySql(sql, p))


def _script_url():
    name = _s(model.ScriptName)
    if not name:
        return SCRIPT_PATH
    return '/PyScriptForm/' + name


def _like(term):
    s = _s(term)
    s = s.replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')
    return '%' + s + '%'


def _jget(obj, *names):
    if not isinstance(obj, dict):
        return ''
    lowered = {}
    for key in obj.keys():
        lowered[_s(key).lower()] = obj[key]
    for name in names:
        if name.lower() in lowered and not _is_null(lowered[name.lower()]):
            return lowered[name.lower()]
    return ''


def _json_text(obj):
    text = json.dumps(obj, ensure_ascii=False)
    if not isinstance(text, unicode):
        try:
            text = text.decode('utf-8')
        except:
            text = unicode(text)
    return text


def _parse_answer(raw):
    if _is_null(raw):
        return None
    s = _s(raw)
    if s == '' or s.lower() == 'null':
        return None
    try:
        val = json.loads(s)
    except:
        return s
    if isinstance(val, basestring):
        t = val.strip()
        if t[:1] in ('[', '{', '"'):
            try:
                return json.loads(t)
            except:
                return val
        return val
    return val


def _as_list(parsed):
    if parsed is None:
        return []
    if isinstance(parsed, list):
        found = []
        for item in parsed:
            text = _s(item)
            if text and text.lower() != 'null':
                found.append(text)
        return found
    text = _s(parsed)
    if not text or text.lower() == 'null':
        return []
    return [text]


def _opt_text(opt):
    return _s(_jget(opt, 'text', 'Text'))


def _opt_value(opt):
    return _s(_jget(opt, 'value', 'Value'))


def _opt_lookup(opt):
    return _s(_jget(opt, 'lookup', 'Lookup'))


def _is_other(opt):
    raw = _jget(opt, 'other', 'Other')
    if raw is True:
        return True
    return _s(raw).lower() in ('true', '1')


def _stored_choice(opt, question_type):
    """Value the registration form writes into RegAnswer."""
    if question_type == TYPE_DROPDOWN:
        return _opt_lookup(opt) or _opt_value(opt) or _opt_text(opt)
    return _opt_text(opt) or _opt_value(opt)


def _tag_name(opt, write_in=''):
    """Subgroup name TouchPoint writes when the question saves as a subgroup."""
    if _is_other(opt):
        name = _opt_value(opt) or _s(write_in) or _opt_text(opt)
    else:
        name = _opt_value(opt) or _opt_text(opt)
    name = name.strip()
    if len(name) > 200:
        name = name[:200]
    return name


def _option_keys(opt):
    keys = []
    for text in (_opt_text(opt), _opt_value(opt), _opt_lookup(opt)):
        if text and text not in keys:
            keys.append(text)
    return keys


def _option_selected(opt, parsed):
    chosen = _as_list(parsed)
    keys = _option_keys(opt)
    for item in chosen:
        if item in keys:
            return True
    return False


def _parse_options(raw):
    s = _s(raw)
    if not s:
        return []
    try:
        data = json.loads(s)
    except:
        return []
    if isinstance(data, basestring):
        try:
            data = json.loads(data)
        except:
            return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _editable(question):
    if question['disabled']:
        return False
    if question['type'] not in (TYPE_TEXT, TYPE_SINGLE, TYPE_MULTI, TYPE_DROPDOWN):
        return False
    if question['subtype'] in (SUB_MENU, SUB_MEETINGS):
        return False
    return True


def _syncs_subgroups(question):
    return (_editable(question)
            and question['save_as'] == SAVE_SUBGROUP
            and question['type'] != TYPE_TEXT)


def _type_label(question):
    names = {
        TYPE_TEXT: 'Text',
        TYPE_SINGLE: 'Single choice',
        TYPE_MULTI: 'Multiple choice',
        TYPE_DROPDOWN: 'Dropdown',
    }
    label = names.get(question['type'], 'Other')
    if question['save_as'] == SAVE_SUBGROUP and question['type'] != TYPE_TEXT:
        label += ', saves a subgroup'
    elif question['save_as'] == 2:
        label += ', saves an extra value'
    return label


def _lookup_sql():
    return """
SELECT
    p.PeopleId,
    p.Name,
    p.Age,
    rr.RegPeopleId,
    rr.OrganizationId,
    rr.CompletedDate,
    o.OrganizationName,
    CASE rr.OrganizationId
        WHEN @AdultOrgId THEN 'Adult'
        WHEN @MinorOrgId THEN 'Minor'
        ELSE 'Unknown'
    END AS RegKind
FROM (
    SELECT
        rp.PeopleId,
        rp.RegPeopleId,
        rp.CompletedDate,
        cr.OrganizationId,
        ROW_NUMBER() OVER (PARTITION BY rp.PeopleId ORDER BY rp.CompletedDate DESC) AS rn
    FROM dbo.RegPeople rp
    INNER JOIN (
        SELECT DISTINCT r.RegistrationId, r.OrganizationId
        FROM dbo.Registration r
        WHERE r.OrganizationId IN (@AdultOrgId, @MinorOrgId)
            AND r.CreatedDate <= GETDATE()
    ) cr ON cr.RegistrationId = rp.RegistrationId
    WHERE rp.CompletedDate IS NOT NULL
        AND rp.CompletedDate <= GETDATE()
        AND rp.PeopleId IS NOT NULL
) rr
INNER JOIN dbo.People p ON p.PeopleId = rr.PeopleId
INNER JOIN dbo.Organizations o ON o.OrganizationId = rr.OrganizationId
CROSS APPLY (
    SELECT TOP 1 om.EnrollmentDate
    FROM dbo.OrganizationMembers om
    WHERE om.PeopleId = p.PeopleId
        AND om.OrganizationId = rr.OrganizationId
        AND ISNULL(om.Pending, 0) = 0
        AND om.MemberTypeId NOT IN (230, 311)
        AND om.EnrollmentDate <= GETDATE()
    ORDER BY om.EnrollmentDate DESC
) enrolled
WHERE rr.rn = 1
    AND (
        @All = 1
        OR (@PeopleId > 0 AND p.PeopleId = @PeopleId)
        OR (@PeopleId = 0 AND @Like <> '' AND (
            p.LastName LIKE @Like
            OR p.FirstName LIKE @Like
            OR p.Name LIKE @Like
            OR p.PreferredName LIKE @Like
        ))
    )
ORDER BY
    CASE rr.OrganizationId
        WHEN @AdultOrgId THEN 0
        WHEN @MinorOrgId THEN 1
        ELSE 2
    END,
    p.LastName,
    p.FirstName,
    p.PeopleId
"""


def _questions_sql():
    return """
SELECT
    rq.RegQuestionId,
    rq.Label,
    rq.QuestionTypeId,
    rq.QuestionSubTypeId,
    rq.SaveValueAs,
    rq.IsDisabled,
    rq.[Order] AS SortOrder,
    rq.Options,
    ra.AnswerValue
FROM dbo.RegQuestion rq
LEFT JOIN dbo.RegAnswer ra
    ON ra.RegQuestionId = rq.RegQuestionId
    AND ra.RegPeopleId = CAST(@RegPeopleId AS uniqueidentifier)
WHERE rq.OrganizationId = @OrgId
ORDER BY rq.[Order], rq.Label
"""


def _tags_sql():
    return """
SELECT mt.Name
FROM dbo.OrgMemMemTags omm
INNER JOIN dbo.MemberTags mt ON mt.Id = omm.MemberTagId AND mt.OrgId = omm.OrgId
WHERE omm.OrgId = @OrgId
    AND omm.PeopleId = @PeopleId
ORDER BY mt.Name
"""


def _person_sql():
    return """
SELECT TOP 1 p.PeopleId, p.Name
FROM dbo.People p
WHERE p.PeopleId = @PeopleId
"""


def _load_person(lookup):
    text = _s(lookup)
    people_id = _i(text, 0) if text.isdigit() else 0
    like = '' if people_id > 0 else _like(text)
    if people_id <= 0 and _s(text) == '':
        return [], ''
    rows = _query(
        _lookup_sql(),
        AdultOrgId=ORG_ADULT,
        MinorOrgId=ORG_MINOR,
        PeopleId=people_id,
        Like=like,
        All=0)
    if rows:
        return rows, ''
    if people_id > 0:
        found = _query(_person_sql(), PeopleId=people_id)
        if found:
            name = _s(_row_val(found[0], 'Name'))
            return [], (
                '{0} (#{1}) is not on the FaithWorks list. The API only includes '
                'a current member of adult {2} or minor {3} with a completed registration.'
            ).format(name or 'That person', people_id, ORG_ADULT, ORG_MINOR)
    return [], (
        'No current FaithWorks registration matched. The API only includes '
        'current members of adult {0} or minor {1} with a completed registration.'
    ).format(ORG_ADULT, ORG_MINOR)


def _load_roster():
    """Everyone the FaithWorks query returns, adult then minor, then name."""
    return _query(
        _lookup_sql(),
        AdultOrgId=ORG_ADULT,
        MinorOrgId=ORG_MINOR,
        PeopleId=0,
        Like='',
        All=1)


def _load_questions(org_id, reg_people_id):
    rows = _query(_questions_sql(), OrgId=int(org_id), RegPeopleId=_s(reg_people_id))
    grouped = []
    index = {}
    for row in rows:
        qid = _s(_row_val(row, 'RegQuestionId'))
        if qid in index:
            grouped[index[qid]]['answer_rows'] += 1
            continue
        question = {
            'id': qid,
            'label': _s(_row_val(row, 'Label')),
            'type': _i(_row_val(row, 'QuestionTypeId'), 0),
            'subtype': _i(_row_val(row, 'QuestionSubTypeId'), 0),
            'save_as': _i(_row_val(row, 'SaveValueAs'), 0),
            'disabled': _s(_row_val(row, 'IsDisabled')).lower() in ('true', '1'),
            'options': _parse_options(_row_val(row, 'Options')),
            'answer': _row_val(row, 'AnswerValue'),
            'answer_rows': 1 if _s(_row_val(row, 'AnswerValue')) or _row_val(row, 'AnswerValue') is not None else 0,
        }
        # A left join with no answer still returns the question. AnswerValue is null.
        if _is_null(_row_val(row, 'AnswerValue')):
            question['answer_rows'] = 0
            question['answer'] = None
        index[qid] = len(grouped)
        grouped.append(question)
    return grouped


def _load_tags(org_id, people_id):
    rows = _query(_tags_sql(), OrgId=int(org_id), PeopleId=int(people_id))
    names = []
    for row in rows:
        name = _s(_row_val(row, 'Name'))
        if name:
            names.append(name)
    return names


def _unmatched(question, parsed):
    chosen = _as_list(parsed)
    loose = []
    for item in chosen:
        matched = False
        for opt in question['options']:
            if item in _option_keys(opt):
                matched = True
                break
        if not matched:
            loose.append(item)
    return loose


def _clip_tag(name):
    name = _s(name)
    if len(name) > 200:
        return name[:200]
    return name


def _add_tag(bucket, name):
    name = _clip_tag(name)
    if name and name not in bucket:
        bucket.append(name)


def _question_tags(question, parsed):
    """Tags this question owns, and the tags the new answer should have.

    Owned includes every option tag plus any previous write-in, so an old
    subgroup is removed when the answer no longer uses it. A write-in is its
    own subgroup only when the Other option has no Value. When Value is set
    (Mon00, PRO_Name), that Value is the subgroup, matching registration.
    """
    owned = []
    desired = []
    new_loose = _unmatched(question, parsed)
    old_loose = _unmatched(question, _parse_answer(question['answer']))
    other_has_value = False
    for opt in question['options']:
        if _is_other(opt) and _opt_value(opt):
            other_has_value = True
        _add_tag(owned, _tag_name(opt, ''))
        selected = _option_selected(opt, parsed)
        if _is_other(opt) and new_loose:
            selected = True
        if selected:
            sample = new_loose[0] if new_loose else ''
            _add_tag(desired, _tag_name(opt, sample if _is_other(opt) else ''))
    for text in old_loose:
        _add_tag(owned, text)
    if not other_has_value:
        for text in new_loose:
            _add_tag(owned, text)
            _add_tag(desired, text)
    return owned, desired


def _posted_answer(question, index, keep_write_in):
    if question['type'] == TYPE_TEXT:
        return _json_text(_form_val('q{0}'.format(index)))
    if question['type'] == TYPE_MULTI:
        chosen = []
        for opt_i, opt in enumerate(question['options']):
            if _form_val('c{0}_{1}'.format(index, opt_i)) == '1':
                stored = _stored_choice(opt, question['type'])
                if _is_other(opt):
                    typed = _form_val('w{0}_{1}'.format(index, opt_i))
                    stored = typed or stored
                if stored:
                    chosen.append(stored)
        if keep_write_in:
            for text in _unmatched(question, _parse_answer(question['answer'])):
                if text not in chosen:
                    chosen.append(text)
        return _json_text(chosen)
    # Single choice and dropdown post the option index, or blank to clear.
    raw = _form_val('q{0}'.format(index))
    if raw == '':
        if keep_write_in:
            loose = _unmatched(question, _parse_answer(question['answer']))
            if loose:
                return _json_text(loose[0])
        return u'null'
    opt_i = _i(raw, -1)
    if opt_i < 0 or opt_i >= len(question['options']):
        raise Exception('Option for "{0}" is no longer on the form. Reload and try again.'.format(question['label'] or question['id']))
    opt = question['options'][opt_i]
    stored = _stored_choice(opt, question['type'])
    if _is_other(opt):
        typed = _form_val('w{0}_{1}'.format(index, opt_i))
        stored = typed or stored
    if not stored:
        return u'null'
    return _json_text(stored)


def _canonical(raw):
    """Comparable form of an answer. Blank, null, and an empty list match."""
    if raw is None:
        return 'empty'
    if isinstance(raw, basestring) and _s(raw).lower() in ('', 'null', '[]'):
        return 'empty'
    parsed = raw if not isinstance(raw, basestring) else _parse_answer(raw)
    if parsed is None:
        return 'empty'
    if isinstance(parsed, list):
        items = []
        for item in parsed:
            text = _s(item)
            if text and text.lower() != 'null':
                items.append(text)
        if not items:
            return 'empty'
        return _json_text(items)
    if _s(parsed) == '':
        return 'empty'
    return _json_text(_s(parsed))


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


def _save_answer(db, reg_people_id, question_id, answer_json):
    updated = db.ExecuteCommand(
        "UPDATE dbo.RegAnswer SET AnswerValue = {0} "
        "WHERE RegPeopleId = CAST({1} AS uniqueidentifier) "
        "AND RegQuestionId = CAST({2} AS uniqueidentifier)",
        answer_json, reg_people_id, question_id)
    if int(updated) > 0:
        return int(updated)
    from System import Guid
    db.ExecuteCommand(
        "INSERT INTO dbo.RegAnswer (RegAnswerId, RegPeopleId, RegQuestionId, AnswerValue) "
        "VALUES ({0}, CAST({1} AS uniqueidentifier), CAST({2} AS uniqueidentifier), {3})",
        Guid.NewGuid(), reg_people_id, question_id, answer_json)
    return 1


def _apply(person, questions, current_tags):
    people_id = _i(_row_val(person, 'PeopleId'))
    org_id = _i(_row_val(person, 'OrganizationId'))
    reg_people_id = _s(_row_val(person, 'RegPeopleId'))
    posted_ids = [part for part in _form_val('qids').split('|') if part]
    if len(posted_ids) != len(questions):
        raise Exception('The form changed. Reload this person and try again.')
    for i, question in enumerate(questions):
        if posted_ids[i].lower() != question['id'].lower():
            raise Exception('The form changed. Reload this person and try again.')

    answer_count = 0
    owned = []
    desired = []
    for i, question in enumerate(questions):
        if not _editable(question):
            continue
        keep = _form_val('keep{0}'.format(i)) == '1'
        new_json = _posted_answer(question, i, keep)
        parsed = _parse_answer(new_json)
        stored_key = _canonical(question['answer'])
        posted_key = _canonical(new_json)
        if stored_key != posted_key:
            answer_count += 1
            question['_new_json'] = new_json
        else:
            question['_new_json'] = None
        # A blank answer with no stored answer must not clear subgroups.
        # An answer that is present is the source for that question's tags,
        # including a repair when the pencil changed the answer and left the tags.
        if not _syncs_subgroups(question):
            continue
        if stored_key == 'empty' and posted_key == 'empty':
            continue
        question_owned, question_desired = _question_tags(question, parsed)
        for name in question_owned:
            if name not in owned:
                owned.append(name)
        for name in question_desired:
            if name not in desired:
                desired.append(name)

    remove = [name for name in owned if name not in desired and name in current_tags]
    add = [name for name in desired if name not in current_tags]

    # Subgroups first. Day, skill, and MC columns read those tags. Save again
    # if the answer write fails after the tags are already current.
    for name in remove:
        model.RemoveSubGroup(people_id, org_id, name)
    for name in add:
        model.AddSubGroup(people_id, org_id, name)

    db = None
    try:
        db = _writable_db()
        for question in questions:
            if question.get('_new_json') is None:
                continue
            _save_answer(db, reg_people_id, question['id'], question['_new_json'])
    finally:
        if db is not None:
            db.Dispose()

    return answer_count, add, remove


def _styles():
    return """
<style>
.fw-root { font-family: Arial, Helvetica, sans-serif; color: #001429; max-width: 1400px; }
.fw-root h1 { color: #012B58; font-size: 22px; margin: 0 0 8px 0; }
.fw-root h2 { color: #012B58; font-size: 16px; margin: 0 0 8px 0; }
.fw-root p { margin: 0 0 10px 0; line-height: 1.45; }
.fw-card { background: #F5F4E8; border: 1px solid #CCEBFF; padding: 14px 16px; margin: 0 0 14px 0; }
.fw-q { background: #fff; border: 1px solid #CCEBFF; padding: 12px 14px; margin: 0 0 10px 0; }
.fw-note { padding: 10px 12px; margin: 0 0 14px 0; background: #CCEBFF; color: #012B58; }
.fw-note.bad { background: #F5F4E8; color: #801D13; border: 1px solid #E52300; }
.fw-note.ok { background: #F5F4E8; color: #005C3B; border: 1px solid #005C3B; }
.fw-meta { color: #012B58; font-size: 13px; }
.fw-opt { display: block; margin: 4px 0; }
.fw-tag { color: #012B58; font-size: 12px; }
.fw-btn { background: #012B58; color: #F5F4E8; border: 0; padding: 8px 14px; cursor: pointer; }
.fw-field { margin-right: 8px; padding: 6px 8px; }
.fw-text { width: 100%; max-width: 640px; min-height: 64px; }
.fw-table { width: 100%; border-collapse: collapse; background: #fff; }
.fw-table th { text-align: left; background: #012B58; color: #F5F4E8; padding: 8px; font-weight: normal; }
.fw-table td { padding: 8px; border-bottom: 1px solid #CCEBFF; vertical-align: middle; }
.fw-open { background: #CCEBFF; }
.fw-match { background: #F5F4E8; }
.fw-btn-small { background: #012B58; color: #F5F4E8; border: 0; padding: 4px 10px; cursor: pointer; }
a { color: #019CFF; }
</style>
"""


def _search_form(lookup):
    html = '<form method="post" action="' + _html(_script_url()) + '">'
    html += '<input type="hidden" name="action" value="find" />'
    html += '<div class="fw-card"><label>People ID or name '
    html += '<input class="fw-field" type="text" name="lookup" value="' + _html(lookup) + '" />'
    html += '</label> <button class="fw-btn" type="submit">Find</button></div></form>'
    return html


def _roster_counts(rows):
    adult = 0
    minor = 0
    for row in rows:
        kind = _s(_row_val(row, 'RegKind'))
        if kind == 'Adult':
            adult += 1
        elif kind == 'Minor':
            minor += 1
    return adult, minor


def _roster_table(rows, active_id, match_ids):
    adult, minor = _roster_counts(rows)
    html = '<h2>Master roster</h2>'
    html += '<p class="fw-meta">{0} current volunteers · {1} adult · {2} minor. '.format(
        len(rows), adult, minor)
    html += 'Same people the FaithWorks query returns.</p>'
    if not rows:
        html += '<div class="fw-card"><p>No current volunteers.</p></div>'
        return html
    html += '<table class="fw-table"><thead><tr>'
    html += '<th>Name</th><th>People ID</th><th>Age</th><th>Registration</th><th>Completed</th><th></th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        pid = _i(_row_val(row, 'PeopleId'))
        css = ''
        if active_id and pid == active_id:
            css = ' class="fw-open"'
        elif pid in match_ids:
            css = ' class="fw-match"'
        age = _s(_row_val(row, 'Age'))
        html += '<tr' + css + '>'
        html += '<td>' + _html(_row_val(row, 'Name')) + '</td>'
        html += '<td>' + str(pid) + '</td>'
        html += '<td>' + _html(age) + '</td>'
        html += '<td>' + _html(_row_val(row, 'RegKind')) + '</td>'
        html += '<td>' + _html(_row_val(row, 'CompletedDate')) + '</td>'
        html += '<td><form method="post" action="' + _html(_script_url()) + '" style="margin:0">'
        html += '<input type="hidden" name="action" value="find" />'
        html += '<input type="hidden" name="lookup" value="' + str(pid) + '" />'
        html += '<button class="fw-btn-small" type="submit">Open</button></form></td>'
        html += '</tr>'
    html += '</tbody></table>'
    return html


def _option_html(question, index, opt_i, opt, parsed):
    selected = _option_selected(opt, parsed)
    tag = _tag_name(opt)
    stored = _stored_choice(opt, question['type'])
    label = _opt_text(opt) or stored or tag or 'Option {0}'.format(opt_i + 1)
    tag_html = ''
    if _syncs_subgroups(question) and tag and tag != label:
        tag_html = ' <span class="fw-tag">subgroup ' + _html(tag) + '</span>'
    if question['type'] == TYPE_MULTI:
        checked = ' checked' if selected else ''
        html = '<label class="fw-opt"><input type="checkbox" name="c{0}_{1}" value="1"{2}/> '.format(index, opt_i, checked)
        html += _html(label) + tag_html + '</label>'
        if _is_other(opt):
            current = ''
            if selected:
                for item in _as_list(parsed):
                    if item not in _option_keys(opt):
                        current = item
            html += '<input class="fw-field" type="text" name="w{0}_{1}" value="{2}" placeholder="Write-in" />'.format(
                index, opt_i, _html(current))
        return html
    checked = ' checked' if selected else ''
    html = '<label class="fw-opt"><input type="radio" name="q{0}" value="{1}"{2}/> '.format(index, opt_i, checked)
    html += _html(label) + tag_html + '</label>'
    if _is_other(opt):
        current = ''
        if selected:
            for item in _as_list(parsed):
                if item not in _option_keys(opt):
                    current = item
        html += '<input class="fw-field" type="text" name="w{0}_{1}" value="{2}" placeholder="Write-in" />'.format(
            index, opt_i, _html(current))
    return html


def _question_html(question, index, current_tags):
    parsed = _parse_answer(question['answer'])
    html = '<div class="fw-q"><h2>' + _html(question['label'] or 'Question') + '</h2>'
    html += '<p class="fw-meta">' + _html(_type_label(question)) + '</p>'
    if question.get('answer_rows', 0) > 1:
        html += '<p class="fw-meta">More than one stored answer. Save writes the same value to each.</p>'
    if not _editable(question):
        shown = ', '.join(_as_list(parsed)) if _as_list(parsed) else _s(question['answer'])
        html += '<p>Not edited here. Current answer: ' + _html(shown or 'blank') + '</p></div>'
        return html
    if question['type'] == TYPE_TEXT:
        text = parsed if isinstance(parsed, basestring) else _s(question['answer'])
        if isinstance(parsed, list):
            text = '\n'.join(_as_list(parsed))
        html += '<textarea class="fw-text" name="q{0}">{1}</textarea>'.format(index, _html(text))
        html += '</div>'
        return html
    if question['type'] == TYPE_DROPDOWN:
        matched = False
        for opt in question['options']:
            if _option_selected(opt, parsed):
                matched = True
                break
        html += '<select name="q{0}"><option value=""{1}>Blank</option>'.format(
            index, '' if matched else ' selected')
        for opt_i, opt in enumerate(question['options']):
            label = _opt_text(opt) or _stored_choice(opt, question['type'])
            selected = ' selected' if _option_selected(opt, parsed) else ''
            html += '<option value="{0}"{1}>{2}</option>'.format(opt_i, selected, _html(label))
        html += '</select>'
    else:
        if question['type'] == TYPE_SINGLE:
            cleared = '' if _as_list(parsed) else ' checked'
            html += '<label class="fw-opt"><input type="radio" name="q{0}" value=""{1}/> Blank</label>'.format(index, cleared)
        for opt_i, opt in enumerate(question['options']):
            html += _option_html(question, index, opt_i, opt, parsed)
    if _syncs_subgroups(question):
        owned, _desired = _question_tags(question, parsed)
        on_member = [name for name in owned if name in current_tags]
        html += '<p class="fw-tag">On the member now: ' + _html(', '.join(on_member) if on_member else 'none of these') + '</p>'
    loose = _unmatched(question, parsed)
    if loose:
        html += '<label class="fw-opt"><input type="checkbox" name="keep{0}" value="1" checked/> Keep write-in: {1}</label>'.format(
            index, _html(', '.join(loose)))
    html += '</div>'
    return html


def _editor(person, questions, current_tags, lookup):
    pid = _i(_row_val(person, 'PeopleId'))
    oid = _i(_row_val(person, 'OrganizationId'))
    html = '<div class="fw-card">'
    html += '<p><a href="/Person2/' + str(pid) + '" target="_blank" rel="noopener">'
    html += _html(_row_val(person, 'Name')) + '</a> #' + str(pid)
    html += ' · age ' + _html(_row_val(person, 'Age')) + '</p>'
    html += '<p class="fw-meta"><a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">'
    html += _html(_row_val(person, 'OrganizationName')) + '</a>'
    html += ' · ' + _html(_row_val(person, 'RegKind'))
    html += ' · completed ' + _html(_row_val(person, 'CompletedDate')) + '</p>'
    html += '<p class="fw-meta">This is the registration the FaithWorks query keeps. '
    html += 'Save writes the answer and the matching subgroups for questions that changed. '
    html += 'If an answer is already stored and its subgroups disagree, Save corrects the subgroups. '
    html += 'A question with no answer is left alone. Do not also use the pencil.</p>'
    html += '</div>'
    html += '<form method="post" action="' + _html(_script_url()) + '" '
    html += 'onsubmit="return confirm(\'Update this registration and its subgroups? The FaithWorks API will use the new subgroups immediately.\');">'
    html += '<input type="hidden" name="action" value="save" />'
    html += '<input type="hidden" name="lookup" value="' + str(pid) + '" />'
    html += '<input type="hidden" name="regpeopleid" value="' + _html(_row_val(person, 'RegPeopleId')) + '" />'
    ids = [question['id'] for question in questions]
    html += '<input type="hidden" name="qids" value="' + _html('|'.join(ids)) + '" />'
    for i, question in enumerate(questions):
        html += _question_html(question, i, current_tags)
    html += '<p><button class="fw-btn" type="submit">Save answers and subgroups</button></p>'
    html += '</form>'
    return html


def _result_note(answer_count, added, removed):
    if answer_count == 0 and not added and not removed:
        return 'No changes. Answers and subgroups already matched.'
    parts = ['Saved {0} answer{1}.'.format(answer_count, '' if answer_count == 1 else 's')]
    if added:
        parts.append('Subgroups added: {0}.'.format(', '.join(added)))
    if removed:
        parts.append('Subgroups removed: {0}.'.format(', '.join(removed)))
    if not added and not removed:
        parts.append('Subgroups already matched.')
    return ' '.join(parts)


def _page(lookup, rows, questions, tags, notice, error, roster=None):
    roster = roster or []
    active_id = 0
    match_ids = []
    if rows and len(rows) == 1 and questions is not None:
        active_id = _i(_row_val(rows[0], 'PeopleId'))
    elif rows and len(rows) > 1:
        for row in rows:
            match_ids.append(_i(_row_val(row, 'PeopleId')))
    html = _styles()
    html += '<div class="fw-root">'
    html += '<h1>FaithWorks registration answers</h1>'
    html += '<p>Updates the registration answer and the subgroup together for one current '
    html += 'adult ({0}) or minor ({1}) volunteer. The FaithWorks query reads those subgroups '
    html += 'for days, skills, and MC, and reads the answer text for the MC project.</p>'.format(ORG_ADULT, ORG_MINOR)
    if error:
        html += '<div class="fw-note bad">' + _html(error) + '</div>'
    if notice:
        html += '<div class="fw-note ok">' + _html(notice) + '</div>'
    html += _search_form(lookup)
    if rows and len(rows) > 1 and not questions:
        html += '<div class="fw-note">{0} names matched. They are marked in the roster.</div>'.format(len(rows))
    elif rows and questions is not None:
        html += _editor(rows[0], questions, tags or [], lookup)
    html += _roster_table(roster, active_id, match_ids)
    html += '</div>'
    return html


def _show(html):
    try:
        model.Form = html
    except:
        pass
    print html


model.Header = 'FaithWorks registration answers'
model.Title = 'FaithWorks registration answers'

try:
    if not _is_admin():
        _show(_page('', None, None, None, '', 'Admin role is required.'))
    else:
        lookup = _form_val('lookup')
        action = _form_val('action')
        notice = ''
        error = ''
        rows = []
        questions = None
        tags = []
        try:
            roster = _load_roster()
        except Exception, ex:
            roster = []
            error = _ex_msg(ex)
        if action in ('find', 'save') and lookup:
            rows, error = _load_person(lookup)
            if len(rows) == 1 and not error:
                person = rows[0]
                posted_reg = _form_val('regpeopleid')
                current_reg = _s(_row_val(person, 'RegPeopleId'))
                if action == 'save' and posted_reg and posted_reg.lower() != current_reg.lower():
                    error = 'A newer completed registration exists. Reload this person. Nothing was saved.'
                else:
                    questions = _load_questions(_i(_row_val(person, 'OrganizationId')), current_reg)
                    tags = _load_tags(_i(_row_val(person, 'OrganizationId')), _i(_row_val(person, 'PeopleId')))
                    if action == 'save' and not error:
                        try:
                            answer_count, added, removed = _apply(person, questions, tags)
                            notice = _result_note(answer_count, added, removed)
                            questions = _load_questions(_i(_row_val(person, 'OrganizationId')), current_reg)
                            tags = _load_tags(_i(_row_val(person, 'OrganizationId')), _i(_row_val(person, 'PeopleId')))
                        except Exception, ex:
                            error = _ex_msg(ex)
                            questions = _load_questions(_i(_row_val(person, 'OrganizationId')), current_reg)
                            tags = _load_tags(_i(_row_val(person, 'OrganizationId')), _i(_row_val(person, 'PeopleId')))
            elif len(rows) > 1:
                questions = None
        elif action in ('find', 'save'):
            error = 'Enter a People ID or a name.'
        _show(_page(lookup, rows, questions, tags, notice, error, roster))
except Exception, ex:
    _show(_page('', None, None, None, '', _ex_msg(ex)))
