#Roles=Admin
# Script: faithworksMagicToolJson.py
# Purpose: Run FaithWorksMagicToolSQL and print one JSON object an external
#   app can read. Does not render a page.
# Author: Jake Pierson
# Date: 2026-10-29
#
# Install:
#   1. Special Content -> SQL Scripts -> name FaithWorksMagicToolSQL
#      Paste SQLqueries/FaithWorksMagicToolSQL.sql. Not a Python script.
#   2. Special Content -> Python Scripts -> name faithworksMagicToolJson
#      Paste this file.
#
# App call (raw JSON body, Admin session required):
#   POST /PyScriptForm/faithworksMagicToolJson
# A browser GET wraps the same JSON in the TouchPoint page layout.
#
# IronPython 2.7: no f-strings, no except/as.

SQL_CONTENT = 'FaithWorksMagicToolSQL'

# SQL column alias -> JSON name. Age has no alias, so the column is Age.
COLUMNS = (
    ('minorOrAdult', 'Minor or Adult'),
    ('registrationOrganizationId', 'Registration OrganizationId'),
    ('peopleId', 'People ID'),
    ('first', 'First'),
    ('last', 'Last'),
    ('goesBy', 'Goes By'),
    ('age', 'Age'),
    ('cellPhone', 'CellPhone'),
    ('email', 'Email'),
    ('joinDate', 'Join Date'),
    ('joinTime', 'Join Time'),
    ('mon', 'Mon'),
    ('tue', 'Tue'),
    ('wed', 'Wed'),
    ('thu', 'Thu'),
    ('fri', 'Fri'),
    ('proSkill', 'Pro Skill'),
    ('licensed', 'Licensed'),
    ('intSkill', 'Int Skill'),
    ('novSkill', 'Nov Skill'),
    ('mc', 'MC'),
    ('mcProject', 'MC Project'),
)

NUMBER_FIELDS = ('registrationOrganizationId', 'peopleId', 'age')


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
        text = unicode(val).strip()
    except:
        try:
            text = str(val).strip()
        except:
            return default
    if text == '' or text == 'None':
        return default
    return text


def _lookup():
    found = {}
    for json_name, alias in COLUMNS:
        found[alias.lower()] = json_name
    return found


def _row_items(row):
    """DapperRow is an IDictionary. Fall back to attributes for simple names."""
    items = []
    try:
        for key in row.Keys:
            items.append((_s(key), row[key]))
        if items:
            return items
    except:
        pass
    for json_name, alias in COLUMNS:
        if ' ' in alias or alias.lower() != alias:
            continue
        try:
            items.append((alias, getattr(row, alias)))
        except:
            pass
    return items


def _number(val):
    if _is_null(val):
        return None
    if isinstance(val, bool):
        return None
    try:
        if isinstance(val, (int, long)):
            return int(val)
    except:
        pass
    text = _s(val)
    if text == '':
        return None
    try:
        return int(text)
    except:
        try:
            return int(float(text))
        except:
            return None


def _value(json_name, val):
    if json_name in NUMBER_FIELDS:
        return _number(val)
    text = _s(val)
    if text == '':
        return None
    return text


def _volunteers(rows):
    lookup = _lookup()
    people = []
    seen_columns = {}
    for row in rows:
        item = {}
        for json_name, _alias in COLUMNS:
            item[json_name] = None
        for key, val in _row_items(row):
            seen_columns[key] = 1
            json_name = lookup.get(key.lower())
            if json_name:
                item[json_name] = _value(json_name, val)
        people.append(item)
    if rows and 'peopleId' not in lookup.values():
        pass
    if rows and people and people[0].get('peopleId') is None and people[0].get('first') is None:
        names = ', '.join(sorted(seen_columns.keys()))
        raise Exception('The SQL columns did not match the JSON map. Columns: {0}'.format(names or '(none)'))
    return people


def _sql_text():
    try:
        body = model.SqlContent(SQL_CONTENT)
    except:
        body = None
    text = _s(body)
    if text == '':
        raise Exception(
            'SQL Special Content "{0}" was not found. Paste FaithWorksMagicToolSQL.sql there. Do not paste this Python file into the SQL script.'.format(SQL_CONTENT))
    return body


def _payload():
    import json
    rows = list(q.QuerySql(_sql_text()))
    people = _volunteers(rows)
    text = json.dumps({'count': len(people), 'volunteers': people})
    if not isinstance(text, unicode):
        try:
            text = text.decode('utf-8')
        except:
            text = unicode(text)
    return text


try:
    print _payload()
except Exception, ex:
    import json
    message = _s(getattr(ex, 'Message', None)) or _s(ex)
    print json.dumps({'error': message or 'FaithWorks JSON failed.'})
