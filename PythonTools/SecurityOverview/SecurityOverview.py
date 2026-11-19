#Roles=Admin
# Script: SecurityOverview.py
# Purpose: Checklist of church-controlled TouchPoint security, plus the cleanup
#   steps an administrator can take from the results.
#   Does not grant or remove roles, does not change passwords, and does not
#   turn two-factor on. The person finishes two-factor during sign-in.
#   This page can email a setup notice and clear a two-factor opt-out.
#   It does not merge or delete logins, and it does not rewrite scripts.
# Author: Jake Pierson
# Date: 2026-11-19
#
# Install: Special Content -> Python Scripts -> name SecurityOverview
# Run: /PyScriptForm/SecurityOverview
#
# Admin only. Role changes belong in RoleAccessManagement. This page links
# there, and to the person record, when a change is needed.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - Use print without parentheses; except Exception, ex
#   - Put the UI in model.Form on GET. Print the HTML on POST.
#   - SQL parameters go through model.DynamicData(). Never concatenate
#     user input into SQL.
#   - Do not assign to q. q is TouchPoint's query object. A search string
#     named q replaces it and QuerySql breaks.
#   - Links on this page use model.ScriptName. Hardcoding this script name
#     sends those links to a blank page.
#
# Columns never selected: Users.Password, Users.Secret, Users.ResetPasswordCode,
# UserTokens.Token, and any Setting value that is a password, API key, or token.
# Content.Body is not selected. A SQL expression only returns whether a script
# starts with the roles gate.

import traceback
import urllib

# Install name of the other tool. This script's own links use model.ScriptName.
ROLE_ACCESS_PATH = '/PyScriptForm/RoleAccessManagement'
ROLE_MEMBER_CAP = 500

# Logins holding any of these roles are the privileged review list.
PRIVILEGED_ROLES = (
    'Admin',
    'Developer',
    'Delete',
    'Finance',
    'FinanceAdmin',
    'FinanceDataEntry',
    'Membership',
    'BackgroundCheck',
    'MemberDocs',
    'SpecialContentFull',
    'ApiOnly',
    'ApiWrite',
    'McpAccess',
    'ManageTransactions',
)

# Morning batch callout. Listed in the order the review should read them.
BATCH_CALLOUT = ('Finance', 'Admin', 'Developer')

# Church setting names only. Do not add password, API key, or token settings.
SETTING_NAMES = (
    'TwoFactorAuthEnabled',
    'TwoFactorAuthRequiredRoles',
    'TwoFactorAuthExpirationDays',
    'PasswordMinLength',
    'PasswordRequireOneNumber',
    'PasswordRequireOneUpper',
    'PasswordRequireSpecialCharacter',
    'MorningBatchUsername',
)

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

SCRIPT_PATH = '/PyScriptForm/SecurityOverview'
CURRENT_TAB = 'home'

# Home holds the needs-review summary. The other ids are the detail tabs.
TABS = (
    ('home', 'Home'),
    ('privileged', 'Privileged logins'),
    ('stale', 'Stale logins'),
    ('twofactor', 'Two-factor'),
    ('policy', 'Policy'),
    ('hygiene', 'Account hygiene'),
    ('content', 'Special content'),
    ('tokens', 'Access tokens'),
    ('batch', 'Morning batch'),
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


def _raw(val):
    # Keep surrounding space. TouchPoint treats a setting as true only when
    # the stored text lowercases to exactly "true".
    if _is_null(val):
        return ''
    try:
        return unicode(val)
    except:
        try:
            return str(val)
        except:
            return ''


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


def _bit(row, name):
    return _i(_row(row, name), 0) == 1


def _esc(text):
    s = _raw(text)
    return (s.replace('&', '&amp;')
             .replace('<', '&lt;')
             .replace('>', '&gt;')
             .replace('"', '&quot;'))


def _html(val):
    return _esc(_s(val))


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


def _is_post():
    try:
        return _s(model.HttpMethod).lower() == 'post'
    except:
        return False


def _param_str(val):
    if val is None:
        return ''
    try:
        return str(val)
    except:
        try:
            return unicode(val).encode('utf-8')
        except:
            return ''


def _query(sql, pairs=None):
    # q is TouchPoint's query object. Do not assign to it.
    if not pairs:
        rows = q.QuerySql(sql)
    else:
        p = model.DynamicData()
        for name, val in pairs:
            p.AddValue(name, _param_str(val))
        rows = q.QuerySql(sql, p)
    if rows is None:
        return []
    return list(rows)


def _row(row, name, default=None):
    try:
        v = getattr(row, name)
    except:
        return default
    if _is_null(v):
        return default
    return v


def _ex_msg(ex):
    try:
        msg = _s(ex.Message)
        if msg:
            return msg
    except:
        pass
    return _s(ex)


def _when(val):
    if _is_null(val):
        return ''
    try:
        return val.ToString('yyyy-MM-dd HH:mm')
    except:
        return _s(val)


def _named_params(prefix, values):
    pairs = []
    bits = []
    i = 0
    for value in values:
        key = prefix + str(i)
        bits.append('@' + key)
        pairs.append((key, value))
        i += 1
    return ', '.join(bits), pairs


def _bind_script_path():
    # /PyScriptForm/{ScriptName}. A hardcoded name here opens a blank page
    # when the installed script name differs.
    global SCRIPT_PATH
    name = ''
    try:
        name = _s(model.ScriptName)
    except:
        name = ''
    if not name:
        name = 'SecurityOverview'
    try:
        safe = urllib.quote(name.encode('utf-8'))
    except:
        safe = urllib.quote(name)
    SCRIPT_PATH = '/PyScriptForm/' + safe


def _bind_tab():
    # Posted and linked as tab=, not as a page anchor.
    global CURRENT_TAB
    name = _form_val('tab')
    for key, label in TABS:
        if name == key:
            CURRENT_TAB = key
            return
    CURRENT_TAB = 'home'


def _tab_link(key, label):
    return '<a href="#" onclick="soTab(\'' + key + '\'); return false;">' + _html(label) + '</a>'


def _link_role(role_id):
    return SCRIPT_PATH + '/role/' + str(int(role_id))


def _link_person(user_id):
    return SCRIPT_PATH + '/person/' + str(int(user_id))


def _role_access_href(user_id):
    return ROLE_ACCESS_PATH + '/person/' + str(int(user_id))


def _view():
    # /PyScriptForm/Name/role/12 sets p1=role and p2=12.
    # Forms and query strings can also send view, roleid, and user.
    p1 = _form_val('p1')
    if p1 in ('role', 'person'):
        return p1
    v = _form_val('view')
    if v in ('role', 'person'):
        return v
    return 'home'


def _requested_role_id():
    if _form_val('p1') == 'role':
        rid = _i(_form_val('p2'), 0)
        if rid > 0:
            return rid
    return _i(_form_val('roleid'), 0)


def _requested_user_id():
    if _form_val('p1') == 'person':
        uid = _i(_form_val('p2'), 0)
        if uid > 0:
            return uid
    uid = _i(_form_val('user'), 0)
    if uid <= 0:
        uid = _i(_form_val('userid'), 0)
    return uid


def _styles():
    css = """
<style>
.so-root { max-width: 1200px; margin: 0 auto; padding: 16px 20px 48px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: {{black-pearl}}; background: {{linen}}; box-sizing: border-box; }
.so-root * { box-sizing: border-box; }
.so-head { background: {{downriver}}; color: #ffffff; border-radius: 10px; padding: 18px 20px; margin-bottom: 16px; }
.so-head h1 { margin: 0 0 6px; font-size: 22px; font-weight: 650; }
.so-head p { margin: 0; font-size: 14px; line-height: 1.45; color: {{hawkes}}; }
.so-nav { margin-top: 10px !important; }
.so-nav a { color: #ffffff; margin-right: 14px; }
.so-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 14px; }
.so-tab { font: inherit; border: 1px solid {{hawkes}}; background: #ffffff; color: {{downriver}}; border-radius: 999px; padding: 8px 14px; cursor: pointer; }
.so-tab.on { background: {{downriver}}; color: #ffffff; border-color: {{downriver}}; }
.so-panel { display: none; }
.so-panel.on { display: block; }
.so-card { background: #ffffff; border: 1px solid {{hawkes}}; border-left: 4px solid {{downriver}}; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
.so-card h2 { margin: 0 0 8px; font-size: 18px; color: {{downriver}}; }
.so-card h3 { margin: 16px 0 8px; font-size: 15px; color: {{downriver}}; }
.so-meta { font-size: 14px; margin: 0 0 10px; line-height: 1.45; }
.so-meta a, .so-card a, table.so a { color: {{azure}}; text-decoration: none; }
.so-note { border-radius: 8px; padding: 10px 12px; margin: 0 0 12px; font-size: 14px; line-height: 1.45; }
.so-note.ok { background: {{hawkes}}; color: {{forest}}; }
.so-note.bad { background: {{linen}}; color: {{deep-copper}}; border-left: 4px solid {{vermillion}}; }
.so-note.info { background: {{linen}}; color: {{downriver}}; }
.so-findings { margin: 0; padding-left: 18px; }
.so-findings li { margin: 4px 0; }
.so-table-wrap { overflow-x: auto; }
table.so { width: 100%; border-collapse: collapse; font-size: 13px; background: #ffffff; }
table.so-wide { min-width: 960px; }
table.so th, table.so td { text-align: left; padding: 8px 8px; border-bottom: 1px solid {{hawkes}}; vertical-align: top; }
table.so th { font-size: 12px; color: {{downriver}}; }
table.so tr.so-flag td { background: {{linen}}; }
.so-sub { margin-top: 4px; font-size: 12px; }
.so-pill { display: inline-block; border-radius: 999px; padding: 1px 8px; font-size: 11px; margin: 0 4px 4px 0; background: {{linen}}; }
.so-pill.bad { color: {{vermillion}}; }
.so-pill.warn { color: {{crusta}}; }
.so-pill.ok { color: {{forest}}; }
.so-pill.call { color: {{deep-copper}}; }
.so-muted { color: {{downriver}}; opacity: 0.7; }
.so-actions form { display: inline; margin: 0 6px 6px 0; }
.so-btn { font: inherit; border: 0; border-radius: 999px; padding: 6px 12px; cursor: pointer; background: {{downriver}}; color: #ffffff; }
.so-btn.warn { background: {{deep-copper}}; color: #ffffff; }
.so-bad { color: {{vermillion}}; }
.so-ok { color: {{forest}}; }
.so-value { max-width: 320px; word-break: break-word; white-space: pre-wrap; }
.so-filter { margin: 0 0 8px; font-size: 13px; }
.so-filter input { font: inherit; color: {{black-pearl}}; border: 1px solid {{hawkes}}; border-radius: 6px; padding: 7px 9px; min-width: 16em; background: #ffffff; }
code.so { font-size: 12px; color: {{downriver}}; }
</style>
"""
    for key in BRAND.keys():
        css = css.replace('{{' + key + '}}', BRAND[key])
    return css


def _script():
    return """
<script>
function soFilter(input, tableId) {
  var text = (input.value || '').toLowerCase();
  var table = document.getElementById(tableId);
  if (!table) return;
  var bodies = table.getElementsByTagName('tbody');
  if (!bodies.length) return;
  var rows = bodies[0].getElementsByTagName('tr');
  for (var i = 0; i < rows.length; i++) {
    var name = (rows[i].getAttribute('data-name') || '').toLowerCase();
    rows[i].style.display = name.indexOf(text) < 0 ? 'none' : '';
  }
}
function soPost(form) {
  var msg = form.getAttribute('data-confirm') || '';
  if (!msg) return true;
  return confirm(msg);
}
function soTab(id) {
  var panels = document.getElementsByClassName('so-panel');
  var tabs = document.getElementsByClassName('so-tab');
  var fields = document.getElementsByName('tab');
  var i, on;
  for (i = 0; i < panels.length; i++) {
    on = panels[i].id === 'so-panel-' + id;
    panels[i].className = on ? 'so-panel on' : 'so-panel';
  }
  for (i = 0; i < tabs.length; i++) {
    on = tabs[i].id === 'so-tab-' + id;
    tabs[i].className = on ? 'so-tab on' : 'so-tab';
  }
  for (i = 0; i < fields.length; i++) fields[i].value = id;
  return false;
}
</script>
"""


def _ext(href, label):
    return '<a href="' + href + '" target="_blank" rel="noopener">' + label + '</a>'


def _n(count, singular, plural):
    if count == 1:
        return '1 ' + singular
    return str(count) + ' ' + plural


def _login_flags(row):
    flags = []
    if _bit(row, 'IsLockedOut'):
        flags.append(('bad', 'Locked'))
    if not _bit(row, 'IsApproved'):
        flags.append(('bad', 'Not approved'))
    if _bit(row, 'MustChangePassword'):
        flags.append(('warn', 'Must change password'))
    if not _bit(row, 'MFAEnabled'):
        flags.append(('warn', 'Two-factor off'))
    stale = _i(_row(row, 'StaleLogin'), 0)
    if stale > 0:
        flags.append(('warn', 'No login in 90 days'))
    return flags


def _role_pairs(raw):
    pairs = []
    text = _s(raw)
    if not text:
        return pairs
    for part in text.split('|'):
        if not part:
            continue
        cut = part.find(':')
        if cut <= 0:
            pairs.append((0, part))
        else:
            pairs.append((_i(part[:cut], 0), part[cut + 1:]))
    return pairs


def _role_anchor(role_id, name):
    label = _html(name)
    if role_id > 0:
        return '<a href="' + _link_role(role_id) + '">' + label + '</a>'
    return label


def _role_links(raw):
    parts = []
    for role_id, name in _role_pairs(raw):
        parts.append(_role_anchor(role_id, name))
    if not parts:
        return '<span class="so-muted">None</span>'
    return ', '.join(parts)


def _name_cell(row):
    label = _html(_row(row, 'DisplayName'))
    uid = _i(_row(row, 'UserId'), 0)
    pid = _i(_row(row, 'PeopleId'), 0)
    if pid > 0:
        html = _ext('/Person2/' + str(pid), label)
    else:
        html = label
    if uid > 0:
        html += '<div class="so-sub">'
        html += '<a href="' + _link_person(uid) + '">This login</a>'
        html += ' &middot; '
        html += _ext(_role_access_href(uid), 'Role access')
        html += '</div>'
    return html


def _people_cell(row):
    pid = _i(_row(row, 'PeopleId'), 0)
    if pid <= 0:
        return '<span class="so-muted">None</span>'
    return _ext('/Person2/' + str(pid), str(pid))


def _login_when(row):
    if _i(_row(row, 'StaleLogin'), 0) == 2:
        return 'Never'
    text = _when(_row(row, 'LastLoginDate'))
    if not text:
        return '<span class="so-muted">None</span>'
    return _html(text)


def _yn(row, name):
    if _bit(row, name):
        return 'Yes'
    return 'No'


def _flags_cell(flags):
    if not flags:
        return '<span class="so-muted">None</span>'
    html = ''
    for kind, label in flags:
        html += '<span class="so-pill ' + kind + '">' + _html(label) + '</span>'
    return html


def _filter_attr(row):
    bits = [
        _s(_row(row, 'DisplayName')),
        _s(_row(row, 'Username')),
        _s(_row(row, 'PrivilegedRoles')),
    ]
    return _html(' '.join(bits))


def _login_table(rows, table_id):
    html = '<div class="so-filter"><label>Filter <input type="text" onkeyup="soFilter(this, \'' + table_id + '\')" /></label></div>'
    html += '<div class="so-table-wrap"><table class="so so-wide" id="' + table_id + '"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>People ID</th><th>Roles held</th><th>Last login</th>'
    html += '<th>IsApproved</th><th>IsLockedOut</th><th>MustChangePassword</th><th>MFAEnabled</th><th>Flags</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        flags = _login_flags(row)
        klass = ''
        if flags:
            klass = ' class="so-flag"'
        html += '<tr' + klass + ' data-name="' + _filter_attr(row) + '">'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _people_cell(row) + '</td>'
        html += '<td>' + _role_links(_row(row, 'PrivilegedRoles')) + '</td>'
        html += '<td>' + _login_when(row) + '</td>'
        html += '<td>' + _yn(row, 'IsApproved') + '</td>'
        html += '<td>' + _yn(row, 'IsLockedOut') + '</td>'
        html += '<td>' + _yn(row, 'MustChangePassword') + '</td>'
        html += '<td>' + _yn(row, 'MFAEnabled') + '</td>'
        html += '<td>' + _flags_cell(flags) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _short_people(rows):
    html = '<div class="so-table-wrap"><table class="so"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>People ID</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        html += '<tr data-name="' + _filter_attr(row) + '">'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _people_cell(row) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _login_rows(where_sql, extra_pairs=None, order_sql='DisplayName, u.Username, u.UserId', top_n=0):
    # where_sql, order_sql, and top_n are fixed in this file. User input
    # arrives only through extra_pairs, which DynamicData binds.
    in_sql, pairs = _named_params('R', PRIVILEGED_ROLES)
    if extra_pairs:
        for pair in extra_pairs:
            pairs.append(pair)
    top_sql = ''
    if top_n:
        top_sql = ' TOP ' + str(int(top_n))
    sql = """
SELECT{{TOP}}
    u.UserId,
    u.PeopleId,
    u.Username,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), NULLIF(LTRIM(RTRIM(u.Name2)), ''), u.Username) AS DisplayName,
    CASE WHEN ISNULL(u.IsApproved, 0) = 1 THEN 1 ELSE 0 END AS IsApproved,
    CASE WHEN ISNULL(u.IsLockedOut, 0) = 1 THEN 1 ELSE 0 END AS IsLockedOut,
    CASE WHEN ISNULL(u.MustChangePassword, 0) = 1 THEN 1 ELSE 0 END AS MustChangePassword,
    CASE WHEN ISNULL(u.MFAEnabled, 0) = 1 THEN 1 ELSE 0 END AS MFAEnabled,
    u.LastLoginDate,
    u.CreationDate,
    u.LastActivityDate,
    (SELECT COUNT(*) FROM dbo.UserRole urc WHERE urc.UserId = u.UserId) AS RoleCount,
    CASE
        WHEN u.LastLoginDate IS NULL THEN 2
        WHEN u.LastLoginDate < DATEADD(day, -90, GETDATE()) THEN 1
        ELSE 0
    END AS StaleLogin,
    STUFF((
        SELECT '|' + CAST(r.RoleId AS varchar(12)) + ':' + r.RoleName
        FROM dbo.UserRole ur
        INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
        WHERE ur.UserId = u.UserId
          AND r.RoleName IN ({{IN}})
        ORDER BY r.RoleName
        FOR XML PATH(''), TYPE
    ).value('.', 'nvarchar(max)'), 1, 1, '') AS PrivilegedRoles
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE {{WHERE}}
ORDER BY {{ORDER}}
"""
    # {{IN}} inside where_sql is the same @R0 list bound above.
    sql = (sql.replace('{{TOP}}', top_sql)
              .replace('{{WHERE}}', where_sql)
              .replace('{{IN}}', in_sql)
              .replace('{{ORDER}}', order_sql))
    return _query(sql, pairs)


def _privileged_logins():
    where = (
        "EXISTS (SELECT 1 FROM dbo.UserRole urp "
        "INNER JOIN dbo.Roles rp ON rp.RoleId = urp.RoleId "
        "WHERE urp.UserId = u.UserId AND rp.RoleName IN ({{IN}}))"
    )
    return _login_rows(where)


def _duplicate_logins():
    where = (
        "u.PeopleId IS NOT NULL AND u.PeopleId IN ("
        "SELECT d.PeopleId FROM dbo.Users d "
        "WHERE d.PeopleId IS NOT NULL "
        "GROUP BY d.PeopleId HAVING COUNT(*) > 1)"
    )
    return _login_rows(where, None, 'u.PeopleId, DisplayName, u.Username, u.UserId')


def _orphan_logins():
    return _login_rows('u.PeopleId IS NULL')


def _holders(role_name):
    where = (
        "EXISTS (SELECT 1 FROM dbo.UserRole urh "
        "INNER JOIN dbo.Roles rh ON rh.RoleId = urh.RoleId "
        "WHERE urh.UserId = u.UserId AND rh.RoleName = @HoldRole)"
    )
    return _login_rows(where, [('HoldRole', role_name)])


def _role_by_id(role_id):
    rows = _query("""
SELECT TOP 1 r.RoleId, r.RoleName
FROM dbo.Roles r
WHERE r.RoleId = CAST(@RoleId AS int)
""", [('RoleId', int(role_id))])
    if not rows:
        return None
    return rows[0]


def _role_member_count(role_id):
    rows = _query("""
SELECT COUNT(*) AS Cnt
FROM dbo.UserRole ur
WHERE ur.RoleId = CAST(@RoleId AS int)
""", [('RoleId', int(role_id))])
    if not rows:
        return 0
    return _i(_row(rows[0], 'Cnt'), 0)


def _role_members(role_id):
    where = (
        "EXISTS (SELECT 1 FROM dbo.UserRole hold "
        "WHERE hold.UserId = u.UserId AND hold.RoleId = CAST(@RoleId AS int))"
    )
    return _login_rows(where, [('RoleId', int(role_id))], top_n=ROLE_MEMBER_CAP)


def _login_by_id(user_id):
    rows = _login_rows('u.UserId = CAST(@UserId AS int)', [('UserId', int(user_id))])
    if not rows:
        return None
    return rows[0]


def _all_roles(user_id):
    return _query("""
SELECT r.RoleId, r.RoleName
FROM dbo.UserRole ur
INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
WHERE ur.UserId = CAST(@UserId AS int)
ORDER BY r.RoleName
""", [('UserId', int(user_id))])


def _settings():
    in_sql, pairs = _named_params('S', SETTING_NAMES)
    rows = _query(
        "SELECT s.Id AS SettingId, s.[Setting] AS SettingValue "
        "FROM dbo.Setting s WHERE s.Id IN (" + in_sql + ")",
        pairs)
    found = {}
    for row in rows:
        found[_raw(_row(row, 'SettingId'))] = _raw(_row(row, 'SettingValue'))
    return found


def _setting_get(found, name):
    want = name.lower()
    for key in found:
        if _s(key).lower() == want:
            return True, found[key]
    return False, ''


def _is_true_setting(value):
    return _raw(value).lower() == 'true'


def _parse_int_setting(value):
    # Match .NET int.TryParse: whole string, optional sign, surrounding space.
    s = _raw(value).strip()
    if not s:
        return None
    try:
        return int(s)
    except:
        return None


def _role_tokens(value):
    parts = []
    for chunk in _raw(value).replace(';', ',').split(','):
        name = chunk.strip()
        if name:
            parts.append(name)
    return parts


def _has_exact(tokens, expected):
    for name in tokens:
        if name == expected:
            return True
    return False


def _has_ci(tokens, expected):
    want = expected.lower()
    for name in tokens:
        if name.lower() == want:
            return True
    return False


def _shown_setting(present, value):
    if not present:
        return 'missing'
    if _raw(value).strip() == '':
        return 'blank'
    return _raw(value)


def _policy_row(setting, value, ok, detail):
    return {'setting': setting, 'value': value, 'ok': ok, 'detail': detail}


def _policy_rows(found):
    rows = []
    present, value = _setting_get(found, 'TwoFactorAuthEnabled')
    shown = _shown_setting(present, value)
    if _is_true_setting(value) and present:
        rows.append(_policy_row('TwoFactorAuthEnabled', shown, True, 'TwoFactorAuthEnabled is true.'))
    elif not present:
        rows.append(_policy_row('TwoFactorAuthEnabled', shown, False, 'TwoFactorAuthEnabled is missing, so it is not true.'))
    else:
        rows.append(_policy_row('TwoFactorAuthEnabled', shown, False, 'TwoFactorAuthEnabled is not true.'))

    present, value = _setting_get(found, 'TwoFactorAuthRequiredRoles')
    tokens = _role_tokens(value if present else '')
    missing = []
    casing = []
    for expected in ('Admin', 'Finance'):
        if _has_exact(tokens, expected):
            continue
        missing.append(expected)
        if _has_ci(tokens, expected):
            casing.append(expected)
    shown = _shown_setting(present, value)
    if missing:
        detail = 'TwoFactorAuthRequiredRoles does not include ' + ' and '.join(missing) + '.'
        if casing:
            detail += ' The casing does not match, and TouchPoint compares the role name exactly.'
        rows.append(_policy_row('TwoFactorAuthRequiredRoles', shown, False, detail))
    else:
        rows.append(_policy_row('TwoFactorAuthRequiredRoles', shown, True, 'TwoFactorAuthRequiredRoles includes Admin and Finance.'))

    present, value = _setting_get(found, 'TwoFactorAuthExpirationDays')
    shown = _shown_setting(present, value)
    number = _parse_int_setting(value) if present else None
    if not present or _raw(value).strip() == '':
        rows.append(_policy_row('TwoFactorAuthExpirationDays', 'missing', False, 'TwoFactorAuthExpirationDays is missing.'))
    elif number is None:
        rows.append(_policy_row('TwoFactorAuthExpirationDays', shown, False, 'TwoFactorAuthExpirationDays is not a number.'))
    elif number > 30:
        rows.append(_policy_row('TwoFactorAuthExpirationDays', str(number), False, 'TwoFactorAuthExpirationDays is ' + str(number) + ', greater than 30.'))
    else:
        rows.append(_policy_row('TwoFactorAuthExpirationDays', str(number), True, 'TwoFactorAuthExpirationDays is ' + str(number) + '.'))

    present, value = _setting_get(found, 'PasswordMinLength')
    shown = _shown_setting(present, value)
    number = _parse_int_setting(value) if present else None
    if not present or _raw(value).strip() == '':
        rows.append(_policy_row('PasswordMinLength', 'missing', False, 'PasswordMinLength is missing.'))
    elif number is None:
        rows.append(_policy_row('PasswordMinLength', shown, False, 'PasswordMinLength is not a number.'))
    elif number < 12:
        rows.append(_policy_row('PasswordMinLength', str(number), False, 'PasswordMinLength is ' + str(number) + ', under 12.'))
    else:
        rows.append(_policy_row('PasswordMinLength', str(number), True, 'PasswordMinLength is ' + str(number) + '.'))

    for name in ('PasswordRequireOneNumber', 'PasswordRequireOneUpper', 'PasswordRequireSpecialCharacter'):
        present, value = _setting_get(found, name)
        shown = _shown_setting(present, value)
        if _is_true_setting(value) and present:
            rows.append(_policy_row(name, shown, True, name + ' is true.'))
        elif not present:
            rows.append(_policy_row(name, shown, False, name + ' is missing, so it is not true.'))
        else:
            rows.append(_policy_row(name, shown, False, name + ' is not true.'))
    return rows


def _id_csv(ids):
    # Digits only. Built from ints, then spliced into IN (...).
    parts = []
    for n in ids:
        if n > 0:
            parts.append(str(int(n)))
    return ','.join(parts)


def _user_ids(rows):
    ids = []
    seen = {}
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        if uid > 0 and uid not in seen:
            seen[uid] = 1
            ids.append(uid)
    return ids


def _contacts_for(ids):
    found = {}
    csv = _id_csv(ids)
    if not csv:
        return found
    rows = _query("""
SELECT
    u.UserId,
    u.PeopleId,
    CASE
        WHEN p.EmailAddress LIKE '%@%'
         AND (ISNULL(p.SendEmailAddress1, 1) = 1 OR ISNULL(p.SendEmailAddress2, 0) = 1)
        THEN p.EmailAddress
        ELSE NULL
    END AS NotifyEmail,
    CASE WHEN EXISTS (
        SELECT 1 FROM dbo.PeopleExtra e
        WHERE e.PeopleId = u.PeopleId
          AND e.Field = 'TwoFactorAuthSetupRequired'
          AND ISNULL(e.BitValue, 1) = 0
    ) THEN 1 ELSE 0 END AS MfaOptOut
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE u.UserId IN (""" + csv + ")")
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        found[uid] = row
    return found


def _all_role_names(ids):
    found = {}
    csv = _id_csv(ids)
    if not csv:
        return found
    rows = _query("""
SELECT ur.UserId, r.RoleName
FROM dbo.UserRole ur
INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
WHERE ur.UserId IN (""" + csv + """)
ORDER BY r.RoleName
""")
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        name = _s(_row(row, 'RoleName'))
        if uid not in found:
            found[uid] = []
        if name:
            found[uid].append(name)
    return found


def _church_mfa(settings):
    present, enabled = _setting_get(settings, 'TwoFactorAuthEnabled')
    on = present and _is_true_setting(enabled)
    present, raw = _setting_get(settings, 'TwoFactorAuthRequiredRoles')
    tokens = _role_tokens(raw if present else '')
    return on, tokens


def _role_is_required(names, tokens):
    for name in names:
        if _has_exact(tokens, name):
            return True
    return False


def _mfa_next(row, contact, names, church_on, tokens):
    # Returns (summary, can_email, can_clear_optout).
    if _bit(row, 'MFAEnabled'):
        return 'Two-factor is already on.', False, False
    optout = False
    email = ''
    if contact is not None:
        optout = _bit(contact, 'MfaOptOut')
        email = _s(_row(contact, 'NotifyEmail'))
    if optout:
        summary = 'Opted out by the people extra TwoFactorAuthSetupRequired set to false. Sign-in will not require setup until that opt-out is cleared.'
        if not church_on:
            summary += ' TwoFactorAuthEnabled is also not true, so setup will not open until that setting is true.'
        return summary, bool(email) and church_on, True
    if not church_on:
        return 'TwoFactorAuthEnabled is not true, so the setup page will not open.', False, False
    if not _role_is_required(names, tokens):
        return 'Sign-in will not require setup. None of this login\'s roles are in TwoFactorAuthRequiredRoles. The person can still open setup while the church switch is on.', bool(email), False
    if not email:
        return 'Sign-in will require setup. This login has no primary email address to notify.', False, False
    return 'Sign-in will require setup.', True, False


def _cms_host():
    try:
        return _s(model.CmsHost).rstrip('/')
    except:
        return ''


def _sender_ready():
    try:
        pid = _i(model.UserPeopleId, 0)
    except:
        pid = 0
    try:
        admin_mail = _s(model.Setting('AdminMail', ''))
    except:
        admin_mail = ''
    if pid <= 0:
        return 'Your login has no people record, so TouchPoint cannot queue this notice.'
    if not admin_mail or '@' not in admin_mail:
        return 'Set the AdminMail setting to a real email address before sending from this page.'
    rows = _query("""
SELECT TOP 1 EmailAddress
FROM dbo.People
WHERE PeopleId = CAST(@PeopleId AS int)
""", [('PeopleId', pid)])
    if not rows or '@' not in _s(_row(rows[0], 'EmailAddress')):
        return 'Your people record needs a primary email address. TouchPoint uses that address as the sender of a queued notice.'
    return ''


def _mfa_email_body():
    host = _cms_host()
    setup = host + '/AuthSetup' if host else '/AuthSetup'
    try:
        church = _s(model.Setting('NameOfChurch', ''))
    except:
        church = ''
    if not church:
        church = 'your church'
    body = '<p>' + _html(church) + ' uses two-factor authentication on TouchPoint.</p>'
    body += '<p>Sign in, then open <a href="' + _html(setup) + '">two-factor setup</a> '
    body += 'and finish the prompt in your authenticator app.</p>'
    body += '<p>An administrator cannot turn this on for you. The setup code has to come from your phone.</p>'
    return body


def _queue_mfa_email(people_ids):
    ready = _sender_ready()
    if ready:
        return '', ready
    ids = []
    for pid in people_ids:
        n = int(pid)
        if n > 0:
            ids.append(str(n))
    if not ids:
        return '', 'Nobody in that list has a people record to email.'
    if len(ids) > 100:
        ids = ids[:100]
        clipped = True
    else:
        clipped = False
    try:
        pid = _i(model.UserPeopleId, 0)
        admin_mail = _s(model.Setting('AdminMail', ''))
        church = _s(model.Setting('NameOfChurch', 'TouchPoint'))
        if not church:
            church = 'TouchPoint'
        model.Transactional = True
        model.Email(
            'peopleids=(' + ','.join(ids) + ')',
            pid,
            admin_mail,
            church,
            'Set up two-factor for TouchPoint',
            _mfa_email_body())
    except Exception, ex:
        return '', _ex_msg(ex)
    msg = 'Queued a two-factor setup notice for ' + _n(len(ids), 'person', 'people') + '.'
    if clipped:
        msg += ' Only the first 100 were queued. Run it again for the rest.'
    return msg, ''


def _mfa_off_rows(rows):
    found = []
    for row in rows:
        if not _bit(row, 'MFAEnabled'):
            found.append(row)
    return found


def _notify_mfa(user_id):
    if user_id <= 0:
        return '', 'Choose a login first.'
    row = _login_by_id(user_id)
    if row is None or not _s(_row(row, 'PrivilegedRoles')):
        return '', 'That login is not on the privileged list.'
    if _bit(row, 'MFAEnabled'):
        return '', 'Two-factor is already on for that login.'
    settings = _settings()
    church_on, tokens = _church_mfa(settings)
    if not church_on:
        return '', 'TwoFactorAuthEnabled is not true. The setup page will not open until that setting is true.'
    contacts = _contacts_for([user_id])
    contact = contacts.get(user_id)
    pid = _i(_row(contact, 'PeopleId'), 0) if contact is not None else 0
    email = _s(_row(contact, 'NotifyEmail')) if contact is not None else ''
    if pid <= 0 or not email:
        return '', 'That login has no primary email address TouchPoint can queue.'
    return _queue_mfa_email([pid])


def _notify_mfa_all():
    settings = _settings()
    church_on, tokens = _church_mfa(settings)
    if not church_on:
        return '', 'TwoFactorAuthEnabled is not true. The setup page will not open until that setting is true.'
    rows = _mfa_off_rows(_privileged_logins())
    contacts = _contacts_for(_user_ids(rows))
    people_ids = []
    seen = {}
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        contact = contacts.get(uid)
        if contact is None:
            continue
        pid = _i(_row(contact, 'PeopleId'), 0)
        email = _s(_row(contact, 'NotifyEmail'))
        if pid <= 0 or not email or pid in seen:
            continue
        seen[pid] = 1
        people_ids.append(pid)
    if not people_ids:
        return '', 'No privileged login without two-factor has a primary email address.'
    return _queue_mfa_email(people_ids)


def _clear_mfa_optout(user_id):
    if user_id <= 0:
        return '', 'Choose a login first.'
    row = _login_by_id(user_id)
    if row is None or not _s(_row(row, 'PrivilegedRoles')):
        return '', 'That login is not on the privileged list.'
    contacts = _contacts_for([user_id])
    contact = contacts.get(user_id)
    if contact is None or not _bit(contact, 'MfaOptOut'):
        return '', 'That person does not have a two-factor opt-out.'
    pid = _i(_row(contact, 'PeopleId'), 0)
    if pid <= 0:
        return '', 'That login has no people record.'
    try:
        model.DeleteExtraValue('peopleids=(' + str(pid) + ')', 'TwoFactorAuthSetupRequired')
    except Exception, ex:
        return '', _ex_msg(ex)
    return 'Cleared the two-factor opt-out. The next sign-in requires setup when TwoFactorAuthEnabled is true and one of their roles is listed in TwoFactorAuthRequiredRoles.', ''


def _post_form(action, user_id, label, confirm, warn=False):
    klass = 'so-btn'
    if warn:
        klass = 'so-btn warn'
    html = '<form method="post" action="' + SCRIPT_PATH + '" data-confirm="' + _html(confirm) + '" onsubmit="return soPost(this);">'
    html += '<input type="hidden" name="view" value="home" />'
    html += '<input type="hidden" name="tab" value="' + _html(CURRENT_TAB) + '" />'
    html += '<input type="hidden" name="action" value="' + _html(action) + '" />'
    if user_id:
        html += '<input type="hidden" name="userid" value="' + str(int(user_id)) + '" />'
    html += '<button type="submit" class="' + klass + '">' + _html(label) + '</button></form>'
    return html


def _stamp(val):
    return _s(_when(val))


def _keep_key(row):
    stale = _i(_row(row, 'StaleLogin'), 0)
    last = _stamp(_row(row, 'LastLoginDate'))
    if stale == 0 and last:
        freshness = 2
    elif stale == 1:
        freshness = 1
    else:
        freshness = 0
    return (
        freshness,
        last,
        _stamp(_row(row, 'LastActivityDate')),
        _i(_row(row, 'RoleCount'), 0),
        -_i(_row(row, 'UserId'), 0),
    )


def _dupe_groups(rows):
    groups = []
    current = None
    bucket = None
    for row in rows:
        pid = _i(_row(row, 'PeopleId'), 0)
        if bucket is None or pid != current:
            bucket = []
            groups.append((pid, bucket))
            current = pid
        bucket.append(row)
    return groups


def _choose_keep(rows):
    keep = None
    best = None
    for row in rows:
        key = _keep_key(row)
        if best is None or key > best:
            best = key
            keep = row
    return keep


def _same_name(a, b):
    return _s(a).lower() == _s(b).lower()


def _special_content():
    # Body is not returned. The bits read a short prefix only.
    # Python limits the script when the body starts with #Roles= (no trim).
    # SQL limits it when the trimmed body starts with #Roles= or --Roles.
    return _query("""
SELECT
    c.Id AS ContentId,
    c.Name,
    c.TypeID,
    CASE WHEN c.Archived IS NULL THEN 0 ELSE 1 END AS IsArchived,
    CASE
        WHEN c.Body IS NOT NULL AND LOWER(LEFT(c.Body, 7)) = '#roles=' THEN 1
        ELSE 0
    END AS StartsWithRoles,
    CASE
        WHEN c.TypeID <> 4 OR c.Body IS NULL THEN 0
        WHEN LOWER(LEFT(LTRIM(REPLACE(REPLACE(REPLACE(LEFT(c.Body, 40), CHAR(9), ' '), CHAR(10), ' '), CHAR(13), ' ')), 7)) IN ('#roles=', '--roles') THEN 1
        ELSE 0
    END AS SqlGate
FROM dbo.Content c
WHERE c.TypeID IN (4, 5)
ORDER BY c.TypeID, c.Name
""")


def _open_tokens():
    # Token is never selected. Count and list identity and dates only.
    return _query("""
SELECT
    u.UserId,
    u.Username,
    t.CreatedDate,
    t.Expiration
FROM dbo.UserTokens t
LEFT JOIN dbo.Users u ON u.UserId = t.UserId
WHERE t.Expiration IS NULL OR t.Expiration > GETDATE()
ORDER BY CASE WHEN t.Expiration IS NULL THEN 0 ELSE 1 END, t.Expiration, u.Username
""")


def _batch_rows(username):
    return _query("""
SELECT
    u.UserId,
    u.PeopleId,
    u.Username,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), NULLIF(LTRIM(RTRIM(u.Name2)), ''), u.Username) AS DisplayName,
    CASE WHEN ISNULL(u.IsApproved, 0) = 1 THEN 1 ELSE 0 END AS IsApproved,
    CASE WHEN ISNULL(u.IsLockedOut, 0) = 1 THEN 1 ELSE 0 END AS IsLockedOut,
    r.RoleId,
    r.RoleName
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
LEFT JOIN dbo.UserRole ur ON ur.UserId = u.UserId
LEFT JOIN dbo.Roles r ON r.RoleId = ur.RoleId
WHERE u.Username = @Username
ORDER BY u.UserId, r.RoleName
""", [('Username', username)])


def _group_batch(rows):
    order = []
    users = {}
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        if uid not in users:
            users[uid] = {'row': row, 'roles': []}
            order.append(uid)
        rid = _i(_row(row, 'RoleId'), 0)
        name = _s(_row(row, 'RoleName'))
        if rid > 0 and name:
            users[uid]['roles'].append((rid, name))
    grouped = []
    for uid in order:
        grouped.append(users[uid])
    return grouped


def _flag_counts(rows):
    counts = {'locked': 0, 'unapproved': 0, 'must': 0, 'mfa': 0, 'stale': 0}
    for row in rows:
        if _bit(row, 'IsLockedOut'):
            counts['locked'] += 1
        if not _bit(row, 'IsApproved'):
            counts['unapproved'] += 1
        if _bit(row, 'MustChangePassword'):
            counts['must'] += 1
        if not _bit(row, 'MFAEnabled'):
            counts['mfa'] += 1
        if _i(_row(row, 'StaleLogin'), 0) > 0:
            counts['stale'] += 1
    return counts


def _people_id_count(rows):
    seen = {}
    for row in rows:
        seen[_i(_row(row, 'PeopleId'), 0)] = 1
    return len(seen)


def _content_counts(rows):
    sql_n = 0
    python_n = 0
    ungated = 0
    for row in rows:
        type_id = _i(_row(row, 'TypeID'), 0)
        if type_id == 4:
            sql_n += 1
        elif type_id == 5:
            python_n += 1
        starts = _bit(row, 'StartsWithRoles')
        sql_gate = _bit(row, 'SqlGate')
        if starts:
            continue
        if type_id == 4 and sql_gate:
            continue
        ungated += 1
    return sql_n, python_n, ungated


def _token_open_ended(rows):
    n = 0
    for row in rows:
        if _row(row, 'Expiration') is None:
            n += 1
    return n


def _callout_names(roles):
    have = {}
    for role_id, name in roles:
        have[name] = 1
    found = []
    for name in BATCH_CALLOUT:
        if name in have:
            found.append(name)
    return found


def _is_privileged_name(name):
    for role in PRIVILEGED_ROLES:
        if role == name:
            return True
    return False


def _load_home():
    settings = _settings()
    present, batch_value = _setting_get(settings, 'MorningBatchUsername')
    batch_users = []
    if present and _raw(batch_value).strip():
        batch_users = _group_batch(_batch_rows(batch_value))
    return {
        'settings': settings,
        'policy': _policy_rows(settings),
        'privileged': _privileged_logins(),
        'dupes': _duplicate_logins(),
        'orphans': _orphan_logins(),
        'content': _special_content(),
        'editors': _holders('SpecialContentFull'),
        'tokens': _open_tokens(),
        'batch_present': present,
        'batch_value': batch_value,
        'batch_users': batch_users,
    }


def _findings(data):
    items = []
    counts = _flag_counts(data['privileged'])
    if counts['locked']:
        items.append(('privileged', _n(counts['locked'], 'privileged login is locked.', 'privileged logins are locked.')))
    if counts['unapproved']:
        items.append(('privileged', _n(counts['unapproved'], 'privileged login is not approved.', 'privileged logins are not approved.')))
    if counts['must']:
        items.append(('privileged', _n(counts['must'], 'privileged login must change its password.', 'privileged logins must change their password.')))
    if counts['mfa']:
        items.append(('twofactor', _n(counts['mfa'], 'privileged login has two-factor off.', 'privileged logins have two-factor off.')))
    if counts['stale']:
        items.append(('stale', _n(counts['stale'], 'privileged login has no login in 90 days.', 'privileged logins have no login in 90 days.')))
    for row in data['policy']:
        if not row['ok']:
            items.append(('policy', row['detail']))
    people_n = _people_id_count(data['dupes'])
    if people_n == 1:
        items.append(('hygiene', '1 person has more than one login.'))
    elif people_n:
        items.append(('hygiene', str(people_n) + ' people have more than one login.'))
    if data['orphans']:
        items.append(('hygiene', _n(len(data['orphans']), 'login has no people record.', 'logins have no people record.')))
    sql_n, python_n, ungated = _content_counts(data['content'])
    if ungated:
        items.append(('content', _n(ungated, 'SQL or Python script is not limited by a roles line.', 'SQL or Python scripts are not limited by a roles line.')))
    open_ended = _token_open_ended(data['tokens'])
    if open_ended:
        items.append(('tokens', _n(open_ended, 'access token has no expiration.', 'access tokens have no expiration.')))
    if not data['batch_present']:
        items.append(('batch', 'MorningBatchUsername is missing.'))
    elif _raw(data['batch_value']).strip() == '':
        items.append(('batch', 'MorningBatchUsername is blank.'))
    elif not data['batch_users']:
        items.append(('batch', 'MorningBatchUsername is set, and no login has that username.'))
    else:
        called = []
        for user in data['batch_users']:
            for name in _callout_names(user['roles']):
                if name not in called:
                    called.append(name)
            if not _bit(user['row'], 'IsApproved'):
                items.append(('batch', 'The morning batch login ' + _s(_row(user['row'], 'Username')) + ' is not approved.'))
            if _bit(user['row'], 'IsLockedOut'):
                items.append(('batch', 'The morning batch login ' + _s(_row(user['row'], 'Username')) + ' is locked.'))
        if called:
            items.append(('batch', 'The morning batch login has ' + _join_and(called) + '.'))
    return items


def _finding_list(items):
    if not items:
        return '<div class="so-note ok">These checks did not find a problem. Open a tab to see the evidence.</div>'
    html = '<div class="so-note bad"><p class="so-meta">Needs review</p><ul class="so-findings">'
    for key, text in items:
        html += '<li>' + _tab_link(key, text) + '</li>'
    html += '</ul></div>'
    return html


def _privileged_section(rows):
    html = '<div class="so-card" id="privileged"><h2>Privileged logins (' + str(len(rows)) + ')</h2>'
    html += '<p class="so-meta">One row per login that holds any of: ' + _html(', '.join(PRIVILEGED_ROLES)) + '. '
    html += 'Roles held are from that list. The name opens the person record. '
    html += 'Role access is where a role is changed. '
    html += 'Flagged: locked, not approved, must change password, two-factor off, and no login in 90 days. '
    html += 'What to do next is on the ' + _tab_link('stale', 'Stale logins')
    html += ' and ' + _tab_link('twofactor', 'Two-factor') + ' tabs.</p>'
    if not rows:
        html += '<p class="so-meta">No login holds one of these roles.</p></div>'
        return html
    flagged = 0
    for row in rows:
        if _login_flags(row):
            flagged += 1
    if flagged:
        html += '<p class="so-meta">' + _n(flagged, 'login is flagged.', 'logins are flagged.') + '</p>'
    else:
        html += '<p class="so-meta">No logins are flagged.</p>'
    html += _login_table(rows, 'so-priv')
    html += '</div>'
    return html


def _policy_section(policy):
    html = '<div class="so-card" id="policy"><h2>Policy</h2>'
    html += '<p class="so-meta">Each row is a church setting. TouchPoint treats a boolean setting as true only when the stored value lowercases to the word true.</p>'
    html += '<div class="so-table-wrap"><table class="so"><thead><tr>'
    html += '<th>Setting</th><th>Value</th><th>Review</th>'
    html += '</tr></thead><tbody>'
    for row in policy:
        klass = 'so-ok'
        if not row['ok']:
            klass = 'so-bad'
        html += '<tr>'
        html += '<td><code class="so">' + _html(row['setting']) + '</code></td>'
        html += '<td class="so-value">' + _esc(row['value']) + '</td>'
        html += '<td class="' + klass + '">' + _esc(row['detail']) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    html += '<div class="so-note info">Account lockout is 15 failures in 10 minutes. '
    html += 'That limit is in TouchPoint\'s web.config (maxInvalidPasswordAttempts and passwordAttemptWindow). '
    html += 'It is not a church setting, and this page does not change it.</div>'
    html += '</div>'
    return html


def _dupe_advice(row, keep, batch_name):
    uid = _i(_row(row, 'UserId'), 0)
    keep_id = _i(_row(keep, 'UserId'), 0)
    if batch_name and _same_name(_row(row, 'Username'), batch_name):
        return 'Morning batch login. Do not delete this username.'
    if uid == keep_id:
        return 'Keep. This is the login to continue using.'
    freshness = _keep_key(row)[0]
    advice = ''
    if freshness == 2:
        advice = 'Also signed in recently. Do not delete it until you know which username people use.'
    elif freshness == 1:
        advice = 'No login in 90 days. Review it before deleting.'
    else:
        advice = 'No login on record. Delete candidate after any roles are copied to the login you are keeping.'
    keep_roles = {}
    for role_id, name in _role_pairs(_row(keep, 'PrivilegedRoles')):
        if name:
            keep_roles[name] = 1
    extra = []
    for role_id, name in _role_pairs(_row(row, 'PrivilegedRoles')):
        if name and name not in keep_roles:
            extra.append(name)
    if extra:
        advice += ' Copy these privileged roles onto the kept login first: ' + ', '.join(extra) + '.'
    return advice


def _dupe_block(rows, batch_name):
    html = '<div class="so-note info">'
    html += '<p class="so-meta">TouchPoint does not merge two logins. The people record stays, and each username is separate. '
    html += 'Giving and attendance stay on the person. To retire a username: open User accounts, '
    html += 'Copy Roles from the login you are retiring, Paste Roles onto the login you are keeping, '
    html += 'then Delete User Account on the unused username. Delete runs PurgeUser. '
    html += 'That removes the login, its roles, its access tokens, and that login\'s activity log. '
    html += 'It does not delete the person.</p></div>'
    for pid, group in _dupe_groups(rows):
        keep = _choose_keep(group)
        label = _s(_row(group[0], 'DisplayName'))
        html += '<h3>' + _html(label) + ' &middot; people ' + str(pid) + ' &middot; ' + _n(len(group), 'login', 'logins') + '</h3>'
        if pid > 0:
            html += '<p class="so-meta">' + _ext('/Person2/' + str(pid) + '#tab-user', 'User accounts')
            html += ' is where copy, paste, and delete happen.</p>'
        html += '<div class="so-table-wrap"><table class="so so-wide"><thead><tr>'
        html += '<th>Username</th><th>Last login</th><th>Created</th><th>Roles</th><th>What to do</th>'
        html += '</tr></thead><tbody>'
        for row in group:
            uid = _i(_row(row, 'UserId'), 0)
            created = _stamp(_row(row, 'CreationDate'))
            html += '<tr>'
            html += '<td>' + _html(_row(row, 'Username'))
            html += '<div class="so-sub"><a href="' + _link_person(uid) + '">This login</a>'
            html += ' &middot; ' + _ext(_role_access_href(uid), 'Role access') + '</div></td>'
            html += '<td>' + _login_when(row) + '</td>'
            html += '<td>' + (_html(created) if created else '<span class="so-muted">None</span>') + '</td>'
            html += '<td>' + str(_i(_row(row, 'RoleCount'), 0)) + ' total<br />' + _role_links(_row(row, 'PrivilegedRoles')) + '</td>'
            html += '<td>' + _html(_dupe_advice(row, keep, batch_name)) + '</td>'
            html += '</tr>'
        html += '</tbody></table></div>'
    return html


def _hygiene_section(dupes, orphans, privileged, batch_name):
    html = '<div class="so-card" id="hygiene"><h2>Account hygiene</h2>'
    people_n = _people_id_count(dupes)
    html += '<h3>More than one login on the same people record (' + str(people_n) + ')</h3>'
    if not dupes:
        html += '<p class="so-meta">No people record has more than one login.</p>'
    else:
        html += '<p class="so-meta">' + _n(len(dupes), 'login', 'logins') + ' across ' + _n(people_n, 'people record', 'people records') + '. '
        html += 'Keep is the login with the most recent sign-in. A login with no sign-in is the one to consider deleting, after its roles are copied.</p>'
        html += _dupe_block(dupes, batch_name)
    html += '<h3>Logins with no people record (' + str(len(orphans)) + ')</h3>'
    if not orphans:
        html += '<p class="so-meta">Every login has a people id.</p>'
    else:
        html += '<p class="so-meta">These logins are not on a people record, so they cannot be merged or deleted from User accounts. '
        html += 'If one has not been used, remove it in ' + _ext('/Users', 'Manage Users') + '. That also runs PurgeUser.</p>'
        html += _login_table(orphans, 'so-orphan')
    bad = []
    for row in privileged:
        if _bit(row, 'IsLockedOut') or not _bit(row, 'IsApproved'):
            bad.append(row)
    html += '<h3>Privileged logins not approved or locked (' + str(len(bad)) + ')</h3>'
    if not bad:
        html += '<p class="so-meta">No privileged login has IsApproved = 0 or IsLockedOut = 1.</p>'
    else:
        html += '<p class="so-meta">These rows are also in Privileged logins.</p>'
        html += _login_table(bad, 'so-bad-priv')
    html += '</div>'
    return html


def _type_name(type_id):
    if type_id == 4:
        return 'SQL'
    if type_id == 5:
        return 'Python'
    return str(type_id)


def _content_section(rows, editors):
    sql_n, python_n, ungated = _content_counts(rows)
    html = '<div class="so-card" id="content"><h2>Special content (' + str(sql_n) + ' SQL, ' + str(python_n) + ' Python)</h2>'
    html += '<p class="so-meta">Type 4 is SQL and type 5 is Python. '
    html += 'Starts with #Roles= is whether the body starts with that text, with no trimming. '
    html += 'Python uses that test. SQL also limits a script when the trimmed body starts with #Roles= or --Roles. '
    html += 'Admin and SpecialContentFull can edit these scripts. SpecialContentBasic cannot. '
    html += 'Script source is not shown. Archived rows are included in the count.</p>'
    html += '<div class="so-note info"><p class="so-meta">To limit a script, open it from the Edit link and save one line at the top. '
    html += 'This page does not rewrite script source.</p>'
    html += '<p class="so-meta">Python: the first characters must be <code class="so">#Roles=</code> and a comma-separated role list. '
    html += 'Example: <code class="so">#Roles=Admin,Finance</code>. A blank line or a space before that line means the script is not limited. '
    html += 'A person with none of those roles cannot run it. My Data accounts have no roles, so leave the line off when every signed-in person should run the script.</p>'
    html += '<p class="so-meta">SQL: after leading spaces, tabs, and blank lines are removed, the body must start with '
    html += '<code class="so">#Roles=</code> or <code class="so">--Roles=</code>. Example: <code class="so">--Roles=Finance</code>.</p></div>'
    html += '<p class="so-meta">' + _n(ungated, 'script is not limited by a roles line.', 'scripts are not limited by a roles line.') + '</p>'
    if not rows:
        html += '<p class="so-meta">No SQL or Python content rows.</p>'
    else:
        html += '<div class="so-filter"><label>Filter <input type="text" onkeyup="soFilter(this, \'so-content\')" /></label></div>'
        html += '<div class="so-table-wrap"><table class="so" id="so-content"><thead><tr>'
        html += '<th>Name</th><th>Type</th><th>Archived</th><th>Starts with #Roles=</th><th>SQL gate</th><th>Action</th>'
        html += '</tr></thead><tbody>'
        for row in rows:
            type_id = _i(_row(row, 'TypeID'), 0)
            name = _s(_row(row, 'Name'))
            starts = _bit(row, 'StartsWithRoles')
            sql_gate = _bit(row, 'SqlGate')
            html += '<tr data-name="' + _html(name) + '">'
            html += '<td>' + _html(name) + '</td>'
            html += '<td>' + _type_name(type_id) + '</td>'
            html += '<td>' + ('Yes' if _bit(row, 'IsArchived') else 'No') + '</td>'
            html += '<td>' + ('Yes' if starts else 'No') + '</td>'
            if type_id == 4:
                html += '<td>' + ('Yes' if sql_gate else 'No') + '</td>'
            else:
                html += '<td><span class="so-muted">-</span></td>'
            limited = starts or (type_id == 4 and sql_gate)
            content_id = _i(_row(row, 'ContentId'), 0)
            if limited or content_id <= 0:
                html += '<td><span class="so-muted">None</span></td>'
            else:
                html += '<td>' + _ext('/Display/ContentEdit/' + str(content_id), 'Edit') + '</td>'
            html += '</tr>'
        html += '</tbody></table></div>'
    html += '<h3>Who holds SpecialContentFull (' + str(len(editors)) + ')</h3>'
    if not editors:
        html += '<p class="so-meta">Nobody has SpecialContentFull. Admin can still edit these scripts.</p>'
    else:
        html += _short_people(editors)
    html += '</div>'
    return html


def _token_section(rows):
    open_ended = _token_open_ended(rows)
    html = '<div class="so-card" id="tokens"><h2>Access tokens (' + str(len(rows)) + ')</h2>'
    html += '<p class="so-meta">Count of UserTokens rows with no expiration, or an expiration still in the future. '
    html += 'Rows that already expired are omitted. The token value is not shown. '
    html += str(open_ended) + ' of these have no expiration.</p>'
    if not rows:
        html += '<p class="so-meta">No open access tokens.</p></div>'
        return html
    html += '<div class="so-table-wrap"><table class="so"><thead><tr>'
    html += '<th>Username</th><th>CreatedDate</th><th>Expiration</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        username = _html(_row(row, 'Username'))
        if not _s(_row(row, 'Username')):
            username = '<span class="so-muted">Unknown login</span>'
        elif uid > 0:
            username = '<a href="' + _link_person(uid) + '">' + username + '</a>'
        html += '<tr>'
        html += '<td>' + username + '</td>'
        created = _when(_row(row, 'CreatedDate'))
        html += '<td>' + (_html(created) if created else '<span class="so-muted">None</span>') + '</td>'
        if _row(row, 'Expiration') is None:
            html += '<td>None <span class="so-pill bad">No expiration</span></td>'
        else:
            html += '<td>' + _html(_when(_row(row, 'Expiration'))) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div></div>'
    return html


def _join_and(names):
    if not names:
        return ''
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return names[0] + ' and ' + names[1]
    return ', '.join(names[:-1]) + ', and ' + names[-1]


def _batch_user_block(user):
    row = user['row']
    html = '<div class="so-meta">' + _name_cell(row) + '</div>'
    html += '<p class="so-meta">Username ' + _html(_row(row, 'Username'))
    html += ' &middot; IsApproved ' + _yn(row, 'IsApproved')
    html += ' &middot; IsLockedOut ' + _yn(row, 'IsLockedOut')
    html += '</p>'
    called = _callout_names(user['roles'])
    if called:
        html += '<div class="so-note bad">Call out: this login has ' + _html(_join_and(called)) + '.</div>'
    else:
        html += '<div class="so-note ok">This login does not have Finance, Admin, or Developer.</div>'
    if not user['roles']:
        html += '<p class="so-meta">This login has no roles.</p>'
        return html
    html += '<p class="so-meta">Roles: '
    parts = []
    for role_id, name in user['roles']:
        label = _role_anchor(role_id, name)
        if name in BATCH_CALLOUT:
            label += ' <span class="so-pill call">Call out</span>'
        parts.append(label)
    html += ', '.join(parts)
    html += '</p>'
    return html


def _batch_section(data):
    html = '<div class="so-card" id="batch"><h2>Morning batch</h2>'
    present = data['batch_present']
    value = data['batch_value']
    if not present:
        html += '<p class="so-meta"><code class="so">MorningBatchUsername</code> is missing. There is no batch login to list.</p></div>'
        return html
    if _raw(value).strip() == '':
        html += '<p class="so-meta"><code class="so">MorningBatchUsername</code> is blank. There is no batch login to list.</p></div>'
        return html
    html += '<p class="so-meta"><code class="so">MorningBatchUsername</code> is ' + _esc(value) + '.</p>'
    if not data['batch_users']:
        html += '<p class="so-meta">No login has that username.</p></div>'
        return html
    for user in data['batch_users']:
        html += _batch_user_block(user)
    html += '</div>'
    return html


def _stale_section(rows, batch_name):
    stale_rows = []
    for row in rows:
        if _i(_row(row, 'StaleLogin'), 0) > 0:
            stale_rows.append(row)
    html = '<div class="so-card" id="stale"><h2>Stale privileged logins (' + str(len(stale_rows)) + ')</h2>'
    html += '<p class="so-meta">These privileged logins have no sign-in in 90 days, or have never signed in. '
    html += 'This page does not remove their roles and does not delete the login.</p>'
    html += '<div class="so-note info"><p class="so-meta">For each person, do one of these:</p>'
    html += '<ul class="so-findings">'
    html += '<li>They still need access: leave the login, and remove only the privileged roles they should not keep. That edit is in Role access.</li>'
    html += '<li>They have another username that is still in use: copy roles onto that username, then delete this one from User accounts. See ' + _tab_link('hygiene', 'Account hygiene') + '.</li>'
    html += '<li>This is their only login and it should be closed: delete it from User accounts. Do not delete the morning batch username.</li>'
    html += '</ul></div>'
    if not stale_rows:
        html += '<p class="so-meta">Every privileged login has signed in within 90 days.</p></div>'
        return html
    html += '<div class="so-table-wrap"><table class="so so-wide"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>Last login</th><th>Roles held</th><th>What to do</th>'
    html += '</tr></thead><tbody>'
    for row in stale_rows:
        uid = _i(_row(row, 'UserId'), 0)
        pid = _i(_row(row, 'PeopleId'), 0)
        html += '<tr class="so-flag">'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _login_when(row) + '</td>'
        html += '<td>' + _role_links(_row(row, 'PrivilegedRoles')) + '</td>'
        html += '<td>'
        if batch_name and _same_name(_row(row, 'Username'), batch_name):
            html += 'Morning batch login. Do not delete this username. Remove roles only if the batch job no longer needs them.'
        else:
            html += _ext(_role_access_href(uid), 'Review roles')
            if pid > 0:
                html += '<div class="so-sub">' + _ext('/Person2/' + str(pid) + '#tab-user', 'User accounts') + '</div>'
            else:
                html += '<div class="so-sub">No people record, so this login cannot be deleted from a person. ' + _ext('/Users', 'Manage Users') + ' can remove it.</div>'
        html += '</td></tr>'
    html += '</tbody></table></div></div>'
    return html


def _twofactor_section(rows, settings):
    church_on, tokens = _church_mfa(settings)
    off = _mfa_off_rows(rows)
    contacts = _contacts_for(_user_ids(off))
    names = _all_role_names(_user_ids(off))
    html = '<div class="so-card" id="twofactor"><h2>Two-factor (' + str(len(off)) + ' privileged without it)</h2>'
    html += '<p class="so-meta">An administrator cannot turn two-factor on for someone else. '
    html += 'TouchPoint marks it on only after that person finishes '
    html += _ext('/AuthSetup', 'AuthSetup') + ' with a code from their phone. '
    html += 'This page can email that notice, and it can clear an opt-out that stops sign-in from requiring setup.</p>'
    if church_on:
        html += '<p class="so-meta">TwoFactorAuthEnabled is true. '
    else:
        html += '<p class="so-meta">TwoFactorAuthEnabled is not true, so the setup page will not open and notices are not sent. '
    if tokens:
        html += 'TwoFactorAuthRequiredRoles is ' + _html(', '.join(tokens)) + '. '
    else:
        html += 'TwoFactorAuthRequiredRoles is empty, so sign-in will not require setup. '
    html += 'Change those on ' + _ext('/Settings', 'Settings') + '. This page does not change them.</p>'
    eligible = 0
    for row in off:
        uid = _i(_row(row, 'UserId'), 0)
        contact = contacts.get(uid)
        summary, can_email, can_clear = _mfa_next(row, contact, names.get(uid, []), church_on, tokens)
        if can_email:
            eligible += 1
    if church_on and eligible:
        html += '<div class="so-actions">'
        html += _post_form(
            'notify2faall',
            0,
            'Email all ' + str(eligible) + ' who can be notified',
            'Email a two-factor setup notice to ' + str(eligible) + ' people?',
            False)
        html += '</div>'
    if not off:
        html += '<p class="so-meta">Every privileged login has two-factor on.</p></div>'
        return html
    html += '<div class="so-table-wrap"><table class="so so-wide"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>Next sign-in</th><th>Action</th>'
    html += '</tr></thead><tbody>'
    for row in off:
        uid = _i(_row(row, 'UserId'), 0)
        contact = contacts.get(uid)
        held = names.get(uid, [])
        summary, can_email, can_clear = _mfa_next(row, contact, held, church_on, tokens)
        who = _s(_row(row, 'DisplayName'))
        html += '<tr>'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _html(summary) + '</td>'
        html += '<td><div class="so-actions">'
        if can_email:
            html += _post_form(
                'notify2fa',
                uid,
                'Email setup notice',
                'Email a two-factor setup notice to ' + who + '?',
                False)
        if can_clear:
            html += _post_form(
                'clear2faoptout',
                uid,
                'Require setup on next sign-in',
                'Clear the two-factor opt-out for ' + who + '? The next sign-in will require setup when the church switch is on and one of their roles is required.',
                True)
        if not can_email and not can_clear:
            html += '<span class="so-muted">No email action</span>'
        html += '</div></td></tr>'
    html += '</tbody></table></div></div>'
    return html


def _home_page():
    data = _load_home()
    batch_name = ''
    if data['batch_present']:
        batch_name = data['batch_value']
    html = _tab_bar()
    html += _panel('home', _finding_list(_findings(data)))
    html += _panel('privileged', _privileged_section(data['privileged']))
    html += _panel('stale', _stale_section(data['privileged'], batch_name))
    html += _panel('twofactor', _twofactor_section(data['privileged'], data['settings']))
    html += _panel('policy', _policy_section(data['policy']))
    html += _panel('hygiene', _hygiene_section(data['dupes'], data['orphans'], data['privileged'], batch_name))
    html += _panel('content', _content_section(data['content'], data['editors']))
    html += _panel('tokens', _token_section(data['tokens']))
    html += _panel('batch', _batch_section(data))
    return html


def _tab_bar():
    html = '<div class="so-tabs">'
    for key, label in TABS:
        klass = 'so-tab'
        if key == CURRENT_TAB:
            klass += ' on'
        html += '<button type="button" class="' + klass + '" id="so-tab-' + key + '" onclick="soTab(\'' + key + '\')">'
        html += _html(label) + '</button>'
    html += '</div>'
    return html


def _panel(key, inner):
    klass = 'so-panel'
    if key == CURRENT_TAB:
        klass += ' on'
    return '<div class="' + klass + '" id="so-panel-' + key + '">' + inner + '</div>'


def _role_page(role_id):
    if role_id <= 0:
        return '<div class="so-card"><p class="so-meta">Open a role from the privileged list.</p></div>'
    role = _role_by_id(role_id)
    if role is None:
        return '<div class="so-card"><p class="so-meta">That role does not exist.</p></div>'
    name = _s(_row(role, 'RoleName'))
    total = _role_member_count(role_id)
    members = _role_members(role_id)
    html = '<div class="so-card"><h2>Who has ' + _html(name) + '</h2>'
    html += '<p class="so-meta">' + _n(total, 'login', 'logins') + '. '
    html += _ext('/Roles/' + str(int(role_id)), 'Role settings')
    html += ' shows what this role can do. This page does not add or remove it. '
    html += 'Use <a href="' + ROLE_ACCESS_PATH + '">Role access</a> to change who has it.</p>'
    if _is_privileged_name(name):
        html += '<p class="so-meta">This role is on the privileged list.</p>'
    else:
        html += '<p class="so-meta">This role is outside the privileged list. The roles column still shows privileged roles held by each login.</p>'
    if total > len(members):
        html += '<p class="so-meta">Showing the first ' + str(len(members)) + ' of ' + str(total) + ', alphabetically.</p>'
    if not members:
        html += '<p class="so-meta">Nobody has this role.</p>'
    else:
        html += _login_table(members, 'so-role')
    html += '</div>'
    return html


def _person_page(user_id):
    if user_id <= 0:
        return '<div class="so-card"><p class="so-meta">Open a login from the overview.</p></div>'
    user = _login_by_id(user_id)
    if user is None:
        return '<div class="so-card"><p class="so-meta">That login does not exist.</p></div>'
    uid = _i(_row(user, 'UserId'), 0)
    html = '<div class="so-card"><h2>' + _html(_row(user, 'DisplayName')) + '</h2>'
    html += '<p class="so-meta">This page does not change this login. '
    html += _ext(_role_access_href(uid), 'Role access')
    html += ' changes roles. The person record is where password, lockout, and two-factor are changed.</p>'
    html += '<p class="so-meta">Username ' + _html(_row(user, 'Username'))
    html += ' &middot; User ID ' + str(uid)
    pid = _i(_row(user, 'PeopleId'), 0)
    if pid > 0:
        html += ' &middot; People ID ' + _ext('/Person2/' + str(pid), str(pid))
    else:
        html += ' &middot; No people record'
    html += '<br />Last login ' + _login_when(user)
    html += '<br />IsApproved ' + _yn(user, 'IsApproved')
    html += ' &middot; IsLockedOut ' + _yn(user, 'IsLockedOut')
    html += ' &middot; MustChangePassword ' + _yn(user, 'MustChangePassword')
    html += ' &middot; MFAEnabled ' + _yn(user, 'MFAEnabled')
    html += '</p>'
    html += '<p class="so-meta">' + _flags_cell(_login_flags(user)) + '</p>'
    html += '<h3>Roles</h3>'
    roles = _all_roles(uid)
    if not roles:
        html += '<p class="so-meta">This login has no roles.</p>'
    else:
        html += '<ul class="so-findings">'
        for row in roles:
            rid = _i(_row(row, 'RoleId'), 0)
            name = _s(_row(row, 'RoleName'))
            html += '<li>' + _role_anchor(rid, name)
            if _is_privileged_name(name):
                html += ' <span class="so-pill call">Privileged</span>'
            html += '</li>'
        html += '</ul>'
    html += '</div>'
    return html


def _head():
    html = '<div class="so-head"><h1>Security overview</h1>'
    html += '<p>Church-controlled logins, password rules, special content, and access tokens. '
    html += 'This tool does not change roles or passwords, and it does not turn two-factor on. '
    html += 'It can email a setup notice and clear a two-factor opt-out. '
    html += 'Logins are not merged or deleted here.</p>'
    html += '<p class="so-nav">'
    html += '<a href="' + SCRIPT_PATH + '">Overview</a>'
    html += '<a href="' + ROLE_ACCESS_PATH + '">Role access</a>'
    html += '</p></div>'
    return html


def _page(notice, error, body):
    html = _styles()
    html += '<div class="so-root">'
    html += _head()
    if error:
        html += '<div class="so-note bad">' + _html(error) + '</div>'
    if notice:
        html += '<div class="so-note ok">' + _html(notice) + '</div>'
    html += body
    html += _script()
    html += '</div>'
    return html


def _show(html):
    if _is_post():
        print html
    else:
        model.Form = html


def _error_page(ex):
    html = _styles()
    html += '<div class="so-root"><div class="so-head"><h1>Security overview</h1>'
    html += '<p>The page failed before it could finish.</p></div>'
    html += '<div class="so-card"><pre style="white-space:pre-wrap;font-size:12px">'
    try:
        html += _html(traceback.format_exc())
    except:
        html += _html(_ex_msg(ex))
    html += '</pre></div></div>'
    return html


model.Header = 'Security overview'
model.Title = 'Security overview'

try:
    _bind_script_path()
    if not _is_admin():
        _show(_styles() + '<div class="so-root"><div class="so-note bad">Admin role is required.</div></div>')
    else:
        notice = ''
        error = ''
        action = ''
        if _is_post():
            action = _form_val('action')
        if action == 'notify2fa':
            notice, error = _notify_mfa(_requested_user_id())
        elif action == 'notify2faall':
            notice, error = _notify_mfa_all()
        elif action == 'clear2faoptout':
            notice, error = _clear_mfa_optout(_requested_user_id())
        elif action:
            error = 'This page does not change roles or passwords, and it does not turn two-factor on for someone.'
        _bind_tab()
        view = _view()
        if view == 'role':
            body = _role_page(_requested_role_id())
        elif view == 'person':
            body = _person_page(_requested_user_id())
        else:
            body = _home_page()
        _show(_page(notice, error, body))
except Exception, ex:
    _show(_error_page(ex))
