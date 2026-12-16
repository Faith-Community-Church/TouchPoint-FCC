#Roles=Admin
# Script: RoleAccessManagement.py
# Purpose: Bird's-eye view of TouchPoint logins and roles, with grant, remove,
#   and bulk updates for existing logins. Search people and involvements
#   as you type (2 characters). An involvement lists current members and
#   the roles on their logins.
# Author: Jake Pierson
# Date: 2026-11-13
#
# Install: Special Content -> Python Scripts -> name RoleAccessManagement
# Run: /PyScriptForm/RoleAccessManagement
#
# Admin only. Does not create logins. Does not edit what a role is allowed
# to do (that stays on Admin -> Roles).
#
# Python cannot grant the same sensitive roles model.AddRole refuses:
# Admin, Developer, Finance, FinanceAdmin, Delete, BackgroundCheck,
# Membership, ManageTransactions, MemberDocs, Manager, Manager2,
# ManageApplication. Remove still works. Grant those on Manage Users.
#
# Admin cannot be removed from the login you are using, and the church
# must keep at least one Admin login.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - Use print without parentheses; except Exception, ex
#   - Put UI in model.Form on GET (PyScriptForm ignores Output)
#   - SQL params via model.DynamicData()
#   - model.ExecuteSql is debug-only. Role rows are written with
#     CMSDataContext.ExecuteCommand, then the CmsApi role cache is cleared
#     so the change applies on the next request.
#   - model.AddRole / model.RemoveRole update only the person's first login
#     and AddRole will create a login when one is missing. This script
#     targets UserId and only touches logins that already exist.

import traceback
import urllib

SCRIPT_PATH = '/PyScriptForm/RoleAccessManagement'
BATCH_CAP = 500
SEARCH_CAP = 40

# Same names PythonModel.AddRole refuses, compared case-insensitively.
BLOCKED_GRANT = {
    'admin': 1,
    'manageapplication': 1,
    'backgroundcheck': 1,
    'delete': 1,
    'developer': 1,
    'finance': 1,
    'financeadmin': 1,
    'manager': 1,
    'manager2': 1,
    'membership': 1,
    'managetransactions': 1,
    'memberdocs': 1,
}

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

USER_COLS = """
    u.UserId,
    u.PeopleId,
    u.Username,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), NULLIF(LTRIM(RTRIM(u.Name2)), ''), u.Username) AS DisplayName,
    CASE WHEN ISNULL(u.IsApproved, 0) = 1 THEN 1 ELSE 0 END AS IsApproved,
    CASE WHEN ISNULL(u.IsLockedOut, 0) = 1 THEN 1 ELSE 0 END AS IsLockedOut
"""

GRANT_SQL = (
    "INSERT INTO dbo.UserRole (UserId, RoleId) "
    "SELECT {0}, r.RoleId FROM dbo.Roles r "
    "WHERE r.RoleName = {1} "
    "AND NOT EXISTS ("
    "SELECT 1 FROM dbo.UserRole ur WHERE ur.UserId = {0} AND ur.RoleId = r.RoleId)"
)

REVOKE_SQL = (
    "DELETE ur FROM dbo.UserRole ur "
    "INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId "
    "WHERE ur.UserId = {0} AND r.RoleName = {1}"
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


def _flag(val):
    if val is True or val is False:
        return bool(val)
    s = _s(val).lower()
    return s in ('1', 'true', 'yes')


def _html(val):
    s = _s(val)
    return (s.replace('&', '&amp;')
             .replace('<', '&lt;')
             .replace('>', '&gt;')
             .replace('"', '&quot;'))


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


def _dd():
    return model.DynamicData()


def _ex_msg(ex):
    try:
        msg = _s(ex.Message)
        if msg:
            return msg
    except:
        pass
    return _s(ex)


def _row(row, name, default=None):
    try:
        v = getattr(row, name)
    except:
        return default
    if _is_null(v):
        return default
    return v


def _actor():
    try:
        name = _s(model.UserName)
    except:
        name = ''
    if not name:
        return 'admin'
    return name


def _blocked(role_name):
    # Compare one name at a time. A dict lookup with a non-ASCII role name
    # can throw on IronPython 2.7.
    key = _s(role_name).lower()
    for name in BLOCKED_GRANT:
        if key == name:
            return True
    return False


def _query(sql, pairs=None):
    # q is TouchPoint's query object. Do not assign to q anywhere in this
    # script; a search string named q replaces it and QuerySql disappears.
    if not pairs:
        return list(q.QuerySql(sql))
    p = _dd()
    for name, val in pairs:
        p.AddValue(name, '' if val is None else str(val))
    return list(q.QuerySql(sql, p))


def _bind_script_path():
    # Links must stay on this Special Content script. A hardcoded name sends
    # role clicks to a different page, which comes back blank.
    global SCRIPT_PATH
    name = ''
    try:
        name = _s(model.ScriptName)
    except:
        name = ''
    if not name:
        name = 'RoleAccessManagement'
    try:
        safe = urllib.quote(name.encode('utf-8'))
    except:
        safe = urllib.quote(name)
    SCRIPT_PATH = '/PyScriptForm/' + safe


def _link_role(role_id):
    return SCRIPT_PATH + '/role/' + str(int(role_id))


def _link_person(user_id):
    return SCRIPT_PATH + '/person/' + str(int(user_id))


def _link_empty():
    return SCRIPT_PATH + '/empty'


def _link_org(org_id):
    return SCRIPT_PATH + '/org/' + str(int(org_id))


def _requested_org_id():
    if _form_val('p1') == 'org':
        oid = _i(_form_val('p2'), 0)
        if oid > 0:
            return oid
    return _i(_form_val('orgid'), 0)


def _view():
    # /PyScriptForm/Name/role/12 sets p1=role and p2=12. Forms also post view=.
    p1 = _form_val('p1')
    if p1 in ('role', 'person', 'empty', 'org'):
        return p1
    v = _form_val('view')
    if v in ('role', 'person', 'empty', 'org'):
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
    if uid <= 0 and _is_post():
        uid = _i(_form_val('userid'), 0)
    return uid


def _action():
    if not _is_post():
        return ''
    a = _form_val('action')
    if a in ('grant', 'revoke', 'grantfrom', 'grantroles', 'revokeroles'):
        return a
    return ''


def _parse_ids(name):
    raw = _s(_get(name, ''))
    ids = []
    seen = {}
    for part in raw.replace(';', ',').split(','):
        n = _i(part, 0)
        if n > 0 and n not in seen:
            seen[n] = 1
            ids.append(n)
    return ids


def _id_csv(ids):
    # Digits only. Built from ints parsed above, then spliced into IN (...).
    parts = []
    for n in ids:
        if n > 0:
            parts.append(str(int(n)))
    return ','.join(parts)


def _like_term(text):
    s = _s(text)
    s = s.replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')
    return '%' + s + '%'


def _search_error(text):
    s = _s(text)
    if not s:
        return ''
    if s.isdigit():
        return ''
    if len(s) < 2:
        return 'Enter at least 2 characters, or a people id or user id.'
    return ''


def _href(pairs):
    bits = []
    for key, val in pairs:
        if val is None or _s(val) == '':
            continue
        try:
            qv = urllib.quote(_s(val).encode('utf-8'))
        except:
            qv = urllib.quote(_s(val))
        bits.append(urllib.quote(str(key)) + '=' + qv)
    if not bits:
        return SCRIPT_PATH
    return SCRIPT_PATH + '?' + '&'.join(bits)


def _styles():
    css = """
<style>
.ra-root { max-width: 1100px; margin: 0 auto; padding: 16px 20px 48px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: {{black-pearl}}; background: #f5f5f5; box-sizing: border-box; }
.ra-root * { box-sizing: border-box; }
.ra-head { background: {{downriver}}; color: #fff; border-radius: 10px; padding: 18px 20px; margin-bottom: 16px; }
.ra-head h1 { margin: 0 0 6px; font-size: 22px; font-weight: 650; }
.ra-head p { margin: 0; font-size: 14px; line-height: 1.45; color: {{hawkes}}; }
.ra-nav { margin-top: 10px !important; }
.ra-nav a { color: #fff; margin-right: 14px; }
.ra-card { background: #fff; border: 1px solid #e4e2d6; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
.ra-card h2 { margin: 0 0 8px; font-size: 18px; color: {{downriver}}; }
.ra-tiles { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 14px; }
.ra-tile { background: #fff; border: 1px solid #e4e2d6; border-radius: 10px; padding: 12px 16px; min-width: 150px; text-decoration: none; color: inherit; }
.ra-tile b { display: block; font-size: 22px; color: {{downriver}}; }
.ra-tile span { font-size: 13px; }
.ra-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; }
.ra-field { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.ra-field input, .ra-field select { font: inherit; color: {{black-pearl}}; border: 1px solid #cfcabb; border-radius: 6px; padding: 7px 9px; min-width: 14em; background: #fff; }
.ra-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.ra-btn { font: inherit; border: 0; border-radius: 999px; padding: 8px 16px; cursor: pointer; }
.ra-btn-primary { background: {{downriver}}; color: #fff; }
.ra-btn-go { background: {{forest}}; color: #fff; }
.ra-btn-danger { background: {{vermillion}}; color: #fff; }
.ra-note { border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 14px; }
.ra-note.ok { background: #e7f5ee; color: {{forest}}; }
.ra-note.bad { background: #fdecea; color: {{deep-copper}}; }
.ra-meta { font-size: 14px; margin: 0 0 10px; }
.ra-meta a, .ra-card a, table.ra a { color: {{azure}}; text-decoration: none; }
.ra-table-wrap { overflow-x: auto; }
table.ra { width: 100%; border-collapse: collapse; font-size: 14px; }
table.ra th, table.ra td { text-align: left; padding: 8px 8px; border-bottom: 1px solid #eee; vertical-align: top; }
table.ra th { font-size: 12px; letter-spacing: .02em; color: {{downriver}}; }
.ra-pill { display: inline-block; border-radius: 999px; padding: 1px 8px; font-size: 11px; margin-left: 6px; }
.ra-pill.lock { background: {{linen}}; color: {{crusta}}; }
.ra-pill.off { background: #fdecea; color: {{deep-copper}}; }
.ra-pill.block { background: {{hawkes}}; color: {{downriver}}; }
.ra-muted { color: #667; }
.ra-results { margin: 8px 0 0; padding-left: 18px; }
.ra-results li { margin: 2px 0; }
.ra-checks { display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 8px 0 12px; }
.ra-checks label { min-width: 220px; font-size: 14px; }
.ra-filter { margin: 0 0 10px; position: relative; }
.ra-filter input, .ra-field input { font: inherit; border: 1px solid #cfcabb; border-radius: 6px; padding: 7px 9px; min-width: 16em; }
.ra-suggest { margin-top: 8px; border: 1px solid #e4e2d6; border-radius: 8px; background: #fff; max-height: 280px; overflow: auto; }
.ra-suggest a { display: block; padding: 8px 12px; border-bottom: 1px solid #eee; color: {{black-pearl}}; text-decoration: none; }
.ra-suggest a:hover { background: {{hawkes}}; }
.ra-suggest .sub { display: block; color: #667; font-size: 12px; margin-top: 2px; }
</style>
"""
    for key in BRAND.keys():
        css = css.replace('{{' + key + '}}', BRAND[key])
    return css


def _script():
    js = """
<script>
function raCount(cls) {
  var boxes = document.getElementsByClassName(cls);
  var n = 0;
  for (var i = 0; i < boxes.length; i++) {
    if (boxes[i].checked && !boxes[i].disabled) n++;
  }
  return n;
}
function raAll(src, cls) {
  var boxes = document.getElementsByClassName(cls);
  for (var i = 0; i < boxes.length; i++) {
    var el = boxes[i];
    if (el.disabled) continue;
    var row = el;
    while (row && row.tagName !== 'TR' && row.tagName !== 'LABEL') row = row.parentNode;
    if (row && row.style && row.style.display === 'none') continue;
    el.checked = src.checked;
  }
}
function raNeed(cls, msg) {
  if (!raCount(cls)) { alert(msg); return false; }
  return true;
}
function raRevoke(cls, isAdmin) {
  var n = raCount(cls);
  if (!n) { alert('Select at least one.'); return false; }
  var msg = 'Remove this role from ' + n + ' login' + (n === 1 ? '' : 's') + '?';
  if (isAdmin) msg += ' Your own Admin login stays, and the last Admin cannot be removed.';
  return confirm(msg);
}
function raGrant(cls, roleName) {
  var n = raCount(cls);
  if (!n) { alert('Select at least one login.'); return false; }
  return confirm('Grant ' + roleName + ' to ' + n + ' login' + (n === 1 ? '' : 's') + '?');
}
function raGrantRoles(cls) {
  var n = raCount(cls);
  if (!n) { alert('Select at least one role.'); return false; }
  return confirm('Grant ' + n + ' role' + (n === 1 ? '' : 's') + ' to this login?');
}
function raRevokeRoles(cls) {
  var n = raCount(cls);
  if (!n) { alert('Select at least one role.'); return false; }
  return confirm('Remove ' + n + ' role' + (n === 1 ? '' : 's') + ' from this login?');
}
function raGrantFrom(sel, roleName) {
  var opt = sel.options[sel.selectedIndex];
  if (!opt || !opt.value) { alert('Pick a role to copy from.'); return false; }
  var fromName = opt.getAttribute('data-name') || opt.text;
  return confirm('Grant ' + roleName + ' to every login in ' + fromName + ' that does not already have it? At most 500 are updated each time.');
}
function raNoEnter(e) {
  e = e || window.event;
  var code = e.keyCode || e.which;
  if (code === 13) {
    if (e.preventDefault) e.preventDefault();
    return false;
  }
  return true;
}
function raQuery(raw) {
  return (raw || '').replace(/^\\s+|\\s+$/g, '');
}
function raReady(raw) {
  var text = raQuery(raw);
  if (text.length >= 2) return text;
  return '';
}
function raFilter(input, tableId) {
  var q = raReady(input.value).toLowerCase();
  var table = document.getElementById(tableId);
  if (!table) return;
  var rows = table.getElementsByTagName('tr');
  for (var i = 1; i < rows.length; i++) {
    var t = (rows[i].getAttribute('data-name') || '').toLowerCase();
    rows[i].style.display = q && t.indexOf(q) < 0 ? 'none' : '';
  }
}
function raFilterLabels(input, boxId) {
  var q = raReady(input.value).toLowerCase();
  var box = document.getElementById(boxId);
  if (!box) return;
  var labels = box.getElementsByTagName('label');
  for (var i = 0; i < labels.length; i++) {
    var t = (labels[i].getAttribute('data-name') || '').toLowerCase();
    labels[i].style.display = q && t.indexOf(q) < 0 ? 'none' : '';
  }
}
var RA_PATH = '__RA_PATH__';
function raFetch(kind, text, roleId, box) {
  var seq = (box._seq || 0) + 1;
  box._seq = seq;
  var body = 'ajax=1&kind=' + encodeURIComponent(kind) + '&q=' + encodeURIComponent(text);
  if (roleId) body += '&roleid=' + encodeURIComponent(roleId);
  var xhr = new XMLHttpRequest();
  xhr.open('POST', RA_PATH, true);
  xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded');
  xhr.onreadystatechange = function() {
    if (xhr.readyState !== 4 || box._seq !== seq) return;
    box.innerHTML = xhr.status === 200 ? xhr.responseText : '<p class="ra-meta">Search failed.</p>';
  };
  xhr.send(body);
}
function raBindLive(input, boxId, kind) {
  if (!input) return;
  input.oninput = function() {
    var box = document.getElementById(boxId);
    if (!box) return;
    var text = raReady(input.value);
    if (input._raTimer) clearTimeout(input._raTimer);
    if (!text) {
      box.innerHTML = '';
      return;
    }
    input._raTimer = setTimeout(function() {
      raFetch(kind, text, input.getAttribute('data-roleid') || '', box);
    }, 250);
  };
}
function raInitLive() {
  raBindLive(document.getElementById('ra-find-person'), 'ra-people-live', 'people');
  raBindLive(document.getElementById('ra-find-org'), 'ra-org-live', 'orgs');
  raBindLive(document.getElementById('ra-find-grant'), 'ra-grant-live', 'grant');
}
raInitLive();
</script>
"""
    return js.replace('__RA_PATH__', SCRIPT_PATH)


def _self_user_id():
    name = ''
    try:
        name = _s(model.UserName)
    except:
        name = ''
    if not name:
        return 0
    rows = _query(
        "SELECT TOP 1 UserId FROM dbo.Users WHERE Username = @Username",
        [('Username', name)])
    if not rows:
        return 0
    return _i(_row(rows[0], 'UserId'), 0)


def _admin_id_set():
    rows = _query("""
SELECT ur.UserId
FROM dbo.UserRole ur
INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
WHERE r.RoleName = 'Admin'
""")
    found = {}
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        if uid > 0:
            found[uid] = 1
    return found


def _admin_revoke_block(user_ids, self_id):
    if self_id <= 0:
        return 'Could not identify your login, so Admin was not changed.'
    for uid in user_ids:
        if uid == self_id:
            return 'This tool will not remove Admin from the login you are using.'
    admins = _admin_id_set()
    drop = {}
    for uid in user_ids:
        drop[uid] = 1
    left = 0
    for uid in admins:
        if uid not in drop:
            left += 1
    if left < 1:
        return 'That would remove every Admin login. Leave at least one.'
    return ''


def _stats():
    rows = _query("""
SELECT
  (SELECT COUNT(*) FROM dbo.Users) AS LoginCount,
  (SELECT COUNT(*) FROM dbo.Roles) AS RoleCount,
  (SELECT COUNT(*) FROM dbo.Users u
    WHERE NOT EXISTS (SELECT 1 FROM dbo.UserRole ur WHERE ur.UserId = u.UserId)) AS EmptyCount
""")
    if not rows:
        return {'logins': 0, 'roles': 0, 'empty': 0}
    row = rows[0]
    return {
        'logins': _i(_row(row, 'LoginCount'), 0),
        'roles': _i(_row(row, 'RoleCount'), 0),
        'empty': _i(_row(row, 'EmptyCount'), 0),
    }


def _all_roles():
    return _query("""
SELECT r.RoleId, r.RoleName, COUNT(ur.UserId) AS LoginCount
FROM dbo.Roles r
LEFT JOIN dbo.UserRole ur ON ur.RoleId = r.RoleId
GROUP BY r.RoleId, r.RoleName
ORDER BY r.RoleName
""")


def _role_by_id(role_id):
    if role_id <= 0:
        return None
    rows = _query("""
SELECT TOP 1 r.RoleId, r.RoleName,
  (SELECT COUNT(*) FROM dbo.UserRole ur WHERE ur.RoleId = r.RoleId) AS LoginCount
FROM dbo.Roles r
WHERE r.RoleId = CAST(@RoleId AS int)
""", [('RoleId', role_id)])
    if not rows:
        return None
    return rows[0]


def _users_by_ids(ids):
    csv = _id_csv(ids)
    if not csv:
        return []
    sql = """
SELECT
""" + USER_COLS + """
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE u.UserId IN (""" + csv + """)
ORDER BY DisplayName, u.Username, u.UserId
"""
    return list(q.QuerySql(sql))


def _user_by_id(user_id):
    if user_id <= 0:
        return None
    rows = _query("""
SELECT TOP 1
""" + USER_COLS + """
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE u.UserId = CAST(@UserId AS int)
""", [('UserId', user_id)])
    if not rows:
        return None
    return rows[0]


def _role_members(role_id):
    total_rows = _query("""
SELECT COUNT(*) AS Cnt
FROM dbo.UserRole ur
WHERE ur.RoleId = CAST(@RoleId AS int)
""", [('RoleId', role_id)])
    total = _i(_row(total_rows[0], 'Cnt'), 0) if total_rows else 0
    rows = _query("""
SELECT TOP """ + str(BATCH_CAP) + """
""" + USER_COLS + """
FROM dbo.UserRole ur
INNER JOIN dbo.Users u ON u.UserId = ur.UserId
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE ur.RoleId = CAST(@RoleId AS int)
ORDER BY DisplayName, u.Username, u.UserId
""", [('RoleId', role_id)])
    return rows, total


def _search_logins(text, role_id):
    term = _s(text)[:80]
    rows = _query("""
SELECT TOP """ + str(SEARCH_CAP) + """
""" + USER_COLS + """,
  CASE WHEN EXISTS (
    SELECT 1 FROM dbo.UserRole ur
    WHERE ur.UserId = u.UserId AND ur.RoleId = CAST(@RoleId AS int)
  ) THEN 1 ELSE 0 END AS HasRole,
  STUFF((
    SELECT ', ' + r.RoleName
    FROM dbo.UserRole ur
    INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
    WHERE ur.UserId = u.UserId
    ORDER BY r.RoleName
    FOR XML PATH(''), TYPE
  ).value('.', 'nvarchar(max)'), 1, 2, '') AS RoleList
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE u.Username LIKE @Like
   OR p.Name LIKE @Like
   OR p.Name2 LIKE @Like
   OR u.Name LIKE @Like
   OR u.Name2 LIKE @Like
   OR CAST(u.UserId AS varchar(20)) = @Exact
   OR CAST(ISNULL(u.PeopleId, 0) AS varchar(20)) = @Exact
ORDER BY DisplayName, u.Username, u.UserId
""", [('Like', _like_term(term)), ('Exact', term), ('RoleId', role_id if role_id > 0 else 0)])
    return rows


def _search_orgs(text):
    term = _s(text)[:80]
    # Active involvements match the name. An id match also finds an inactive one.
    return _query("""
SELECT TOP 20
    o.OrganizationId,
    o.OrganizationName,
    o.OrganizationStatusId,
    d.Name AS DivisionName,
    g.Name AS ProgramName
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON d.Id = o.DivisionId
LEFT JOIN dbo.Program g ON g.Id = d.ProgId
WHERE (
        o.OrganizationStatusId = 30
        AND o.OrganizationName LIKE @Like
      )
   OR CAST(o.OrganizationId AS varchar(20)) = @Exact
ORDER BY o.OrganizationName, o.OrganizationId
""", [('Like', _like_term(term)), ('Exact', term)])


def _load_org(org_id):
    if org_id <= 0:
        return None
    rows = _query("""
SELECT TOP 1
    o.OrganizationId,
    o.OrganizationName,
    o.OrganizationStatusId,
    d.Name AS DivisionName,
    g.Name AS ProgramName
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON d.Id = o.DivisionId
LEFT JOIN dbo.Program g ON g.Id = d.ProgId
WHERE o.OrganizationId = CAST(@OrgId AS int)
""", [('OrgId', org_id)])
    if not rows:
        return None
    return rows[0]


def _org_members(org_id):
    total_rows = _query("""
SELECT COUNT(*) AS Cnt
FROM dbo.OrganizationMembers om
WHERE om.OrganizationId = CAST(@OrgId AS int)
  AND om.InactiveDate IS NULL
  AND ISNULL(om.Pending, 0) = 0
""", [('OrgId', org_id)])
    total = _i(_row(total_rows[0], 'Cnt'), 0) if total_rows else 0
    rows = _query("""
SELECT TOP """ + str(BATCH_CAP) + """
    p.PeopleId,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), p.Name, '') AS DisplayName,
    u.UserId,
    u.Username,
    CASE WHEN ISNULL(u.IsApproved, 0) = 1 THEN 1 ELSE 0 END AS IsApproved,
    CASE WHEN ISNULL(u.IsLockedOut, 0) = 1 THEN 1 ELSE 0 END AS IsLockedOut,
    CASE WHEN u.UserId IS NULL THEN NULL ELSE STUFF((
        SELECT ', ' + r.RoleName
        FROM dbo.UserRole ur
        INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
        WHERE ur.UserId = u.UserId
        ORDER BY r.RoleName
        FOR XML PATH(''), TYPE
    ).value('.', 'nvarchar(max)'), 1, 2, '') END AS RoleList
FROM dbo.OrganizationMembers om
INNER JOIN dbo.People p ON p.PeopleId = om.PeopleId
LEFT JOIN dbo.Users u ON u.PeopleId = p.PeopleId
WHERE om.OrganizationId = CAST(@OrgId AS int)
  AND om.InactiveDate IS NULL
  AND ISNULL(om.Pending, 0) = 0
ORDER BY DisplayName, p.PeopleId, u.UserId
""", [('OrgId', org_id)])
    return rows, total


def _org_suggest_html(rows):
    if not rows:
        return '<p class="ra-meta">No involvements matched.</p>'
    html = '<div class="ra-suggest">'
    for row in rows:
        oid = _i(_row(row, 'OrganizationId'), 0)
        bits = []
        program = _s(_row(row, 'ProgramName'))
        division = _s(_row(row, 'DivisionName'))
        if program:
            bits.append(program)
        if division:
            bits.append(division)
        bits.append('#' + str(oid))
        if _i(_row(row, 'OrganizationStatusId'), 0) != 30:
            bits.append('Inactive')
        html += '<a href="' + _link_org(oid) + '">' + _html(_row(row, 'OrganizationName'))
        html += '<span class="sub">' + _html(' · '.join(bits)) + '</span></a>'
    html += '</div>'
    return html


def _empty_logins():
    total_rows = _query("""
SELECT COUNT(*) AS Cnt
FROM dbo.Users u
WHERE NOT EXISTS (SELECT 1 FROM dbo.UserRole ur WHERE ur.UserId = u.UserId)
""")
    total = _i(_row(total_rows[0], 'Cnt'), 0) if total_rows else 0
    rows = _query("""
SELECT TOP """ + str(BATCH_CAP) + """
""" + USER_COLS + """
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE NOT EXISTS (SELECT 1 FROM dbo.UserRole ur WHERE ur.UserId = u.UserId)
ORDER BY DisplayName, u.Username, u.UserId
""")
    return rows, total


def _held_roles(user_id):
    return _query("""
SELECT r.RoleId, r.RoleName
FROM dbo.UserRole ur
INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
WHERE ur.UserId = CAST(@UserId AS int)
ORDER BY r.RoleName
""", [('UserId', user_id)])


def _missing_from_role(from_id, target_id):
    total_rows = _query("""
SELECT COUNT(*) AS Cnt
FROM dbo.UserRole ur
WHERE ur.RoleId = CAST(@FromId AS int)
  AND NOT EXISTS (
    SELECT 1 FROM dbo.UserRole has
    WHERE has.UserId = ur.UserId AND has.RoleId = CAST(@TargetId AS int)
  )
""", [('FromId', from_id), ('TargetId', target_id)])
    total = _i(_row(total_rows[0], 'Cnt'), 0) if total_rows else 0
    rows = _query("""
SELECT TOP """ + str(BATCH_CAP) + """
""" + USER_COLS + """
FROM dbo.UserRole ur
INNER JOIN dbo.Users u ON u.UserId = ur.UserId
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
WHERE ur.RoleId = CAST(@FromId AS int)
  AND NOT EXISTS (
    SELECT 1 FROM dbo.UserRole has
    WHERE has.UserId = u.UserId AND has.RoleId = CAST(@TargetId AS int)
  )
ORDER BY DisplayName, u.Username, u.UserId
""", [('FromId', from_id), ('TargetId', target_id)])
    return rows, total


def _writable_db():
    # model.ExecuteSql only runs when TouchPoint is in debug.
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


def _log_change(db, actor, verb, role_name, row):
    who = _s(_row(row, 'Username'), 'user ' + str(_i(_row(row, 'UserId'), 0)))
    text = 'RoleAccess: ' + actor + ' ' + verb + ' ' + role_name + ' for ' + who
    if len(text) > 180:
        text = text[:180]
    try:
        db.LogActivity(text)
    except:
        pass


def _clear_user_caches(db, user_ids):
    # Same call PythonModel uses after AddRole / RemoveRole. Queued, so a
    # failed clear is logged in Elmah and the role row is still saved.
    unique = []
    seen = {}
    for uid in user_ids:
        if uid > 0 and uid not in seen:
            seen[uid] = 1
            unique.append(uid)
    if not unique:
        return ''
    try:
        import clr
        clr.AddReference('System.Configuration')
        clr.AddReference('CmsData')
        from System.Configuration import ConfigurationManager
        from CmsData.Extensions import UseCmsApi
        cms = _s(ConfigurationManager.AppSettings['CmsApiUrl'])
    except Exception, ex:
        return 'Saved. The role cache was not cleared (' + _ex_msg(ex) + '). They may keep the old roles until that cache expires.'
    if not cms:
        return 'Saved. CmsApiUrl is not set, so the role cache was not cleared.'
    if cms[-1:] != '/':
        cms = cms + '/'
    failed = 0
    for uid in unique:
        try:
            UseCmsApi.UseCmsApiHelperQueued(
                db, cms + 'api/v1/Cache/Clear/Users/' + str(int(uid)), 'POST', '')
        except:
            failed += 1
    if failed:
        return 'Saved. Cache clear failed for ' + str(failed) + ' login(s). They may keep the old roles until the cache expires.'
    return ''


def _apply(db, mode, role_name, rows, actor):
    changed_ids = []
    changed = []
    already = []
    errors = []
    sql = GRANT_SQL if mode == 'grant' else REVOKE_SQL
    verb = 'granted' if mode == 'grant' else 'removed'
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        label = _person_label(row)
        if uid <= 0:
            continue
        try:
            n = db.ExecuteCommand(sql, int(uid), role_name)
        except Exception, ex:
            errors.append(label + ' (' + _ex_msg(ex) + ')')
            continue
        if n > 0:
            changed_ids.append(uid)
            changed.append(label)
            _log_change(db, actor, verb, role_name, row)
        else:
            already.append(label)
    cache_note = _clear_user_caches(db, changed_ids) if changed_ids else ''
    return changed, already, errors, cache_note


def _person_label(row):
    name = _s(_row(row, 'DisplayName'), '')
    user = _s(_row(row, 'Username'), '')
    if name and user and name != user:
        return name + ' (' + user + ')'
    if name:
        return name
    if user:
        return user
    return 'user ' + str(_i(_row(row, 'UserId'), 0))


def _list_note(kind, lead, bits):
    if not bits and not lead:
        return ''
    html = '<div class="ra-note ' + kind + '">' + _html(lead)
    if bits:
        shown = bits[:15]
        html += '<ul class="ra-results">'
        for bit in shown:
            html += '<li>' + _html(bit) + '</li>'
        extra = len(bits) - len(shown)
        if extra > 0:
            html += '<li>and ' + str(extra) + ' more</li>'
        html += '</ul>'
    html += '</div>'
    return html


def _run_writes(plans):
    # plans: list of (mode, role_name, rows)
    db = None
    notes = []
    try:
        db = _writable_db()
        actor = _actor()
        for mode, role_name, rows in plans:
            if not rows:
                continue
            changed, already, errors, cache_note = _apply(db, mode, role_name, rows, actor)
            if mode == 'grant':
                if changed:
                    notes.append(_list_note('ok', 'Granted ' + role_name + ' to ' + str(len(changed)) + '.', changed))
                if already:
                    notes.append(_list_note('ok', str(len(already)) + ' already had ' + role_name + '.', already))
            else:
                if changed:
                    notes.append(_list_note('ok', 'Removed ' + role_name + ' from ' + str(len(changed)) + '.', changed))
                if already:
                    notes.append(_list_note('ok', str(len(already)) + ' did not have ' + role_name + '.', already))
            if errors:
                notes.append(_list_note('bad', 'Could not update ' + str(len(errors)) + '.', errors))
            if cache_note:
                notes.append('<div class="ra-note bad">' + _html(cache_note) + '</div>')
    finally:
        if db is not None:
            db.Dispose()
    return ''.join(notes)


def _guarded_role(role_id):
    role = _role_by_id(role_id)
    if role is None:
        return None, 'That role does not exist.'
    return role, ''


def _prepare(action, self_id):
    # Returns (error, plans). plans is empty when there is nothing to write.
    if action == 'grant':
        role, err = _guarded_role(_i(_form_val('roleid'), 0))
        if err:
            return err, []
        name = _s(_row(role, 'RoleName'))
        if _blocked(name):
            return name + ' cannot be granted from this script. Use Manage Users.', []
        ids = _parse_ids('userids')
        if not ids:
            return 'Select at least one login.', []
        if len(ids) > BATCH_CAP:
            return 'Select at most ' + str(BATCH_CAP) + ' logins at a time.', []
        rows = _users_by_ids(ids)
        if not rows:
            return 'None of those logins exist.', []
        return '', [('grant', name, rows)]

    if action == 'revoke':
        role, err = _guarded_role(_i(_form_val('roleid'), 0))
        if err:
            return err, []
        name = _s(_row(role, 'RoleName'))
        ids = _parse_ids('userids')
        if not ids:
            return 'Select at least one login.', []
        if len(ids) > BATCH_CAP:
            return 'Select at most ' + str(BATCH_CAP) + ' logins at a time.', []
        if name.lower() == 'admin':
            block = _admin_revoke_block(ids, self_id)
            if block:
                return block, []
        rows = _users_by_ids(ids)
        if not rows:
            return 'None of those logins exist.', []
        return '', [('revoke', name, rows)]

    if action == 'grantfrom':
        role, err = _guarded_role(_i(_form_val('roleid'), 0))
        if err:
            return err, []
        name = _s(_row(role, 'RoleName'))
        if _blocked(name):
            return name + ' cannot be granted from this script. Use Manage Users.', []
        from_id = _i(_form_val('fromroleid'), 0)
        source, src_err = _guarded_role(from_id)
        if src_err:
            return 'Pick a role to copy from.', []
        if from_id == _i(_row(role, 'RoleId'), 0):
            return 'Pick a different role to copy from.', []
        rows, total = _missing_from_role(from_id, _i(_row(role, 'RoleId'), 0))
        src_name = _s(_row(source, 'RoleName'))
        if _i(_row(source, 'LoginCount'), 0) <= 0:
            return src_name + ' has no logins.', []
        if total <= 0:
            return 'Everyone in ' + src_name + ' already has ' + name + '.', []
        return '', [('grant', name, rows)]

    if action in ('grantroles', 'revokeroles'):
        user = _user_by_id(_i(_form_val('userid'), 0))
        if user is None:
            return 'That login does not exist.', []
        role_ids = _parse_ids('roleids')
        if not role_ids:
            return 'Select at least one role.', []
        if len(role_ids) > BATCH_CAP:
            return 'Select at most ' + str(BATCH_CAP) + ' roles at a time.', []
        uid = _i(_row(user, 'UserId'), 0)
        mode = 'grant' if action == 'grantroles' else 'revoke'
        plans = []
        refused = []
        for rid in role_ids:
            role, err = _guarded_role(rid)
            if err:
                refused.append('Role ' + str(rid) + ' does not exist.')
                continue
            name = _s(_row(role, 'RoleName'))
            if mode == 'grant' and _blocked(name):
                refused.append(name + ' cannot be granted from this script. Use Manage Users.')
                continue
            if mode == 'revoke' and name.lower() == 'admin':
                block = _admin_revoke_block([uid], self_id)
                if block:
                    refused.append(block)
                    continue
            plans.append((mode, name, [user]))
        if refused and not plans:
            return ' '.join(refused), []
        # Stash refused lines on the plans list by returning them as an error
        # only when nothing was granted. Mixed results are reported after write.
        return ('REFUSED:' + ' '.join(refused)) if refused else '', plans

    return '', []


def _head():
    html = '<div class="ra-head"><h1>Role access</h1>'
    html += '<p>See which logins hold which roles, then grant or remove them. '
    html += 'Bulk actions update existing logins only. '
    html += 'Admin stays on your own login, and the church keeps at least one Admin. '
    html += 'Sensitive roles such as Admin, Finance, and Developer are granted on Manage Users.</p>'
    html += '<p class="ra-nav">'
    html += '<a href="' + SCRIPT_PATH + '">All roles</a>'
    html += '<a href="' + _href([('view', 'person')]) + '">Find a login</a>'
    html += '<a href="' + _link_empty() + '">No roles</a>'
    html += '<a href="/Users" target="_blank" rel="noopener">Manage Users</a>'
    html += '</p></div>'
    return html


def _status_pills(row):
    html = ''
    if _flag(_row(row, 'IsLockedOut')):
        html += '<span class="ra-pill lock">Locked</span>'
    if not _flag(_row(row, 'IsApproved')):
        html += '<span class="ra-pill off">Not approved</span>'
    return html


def _people_cell(row):
    pid = _i(_row(row, 'PeopleId'), 0)
    if pid <= 0:
        return '<span class="ra-muted">—</span>'
    return '<a href="/Person2/' + str(pid) + '" target="_blank" rel="noopener">' + str(pid) + '</a>'


def _user_table(rows, box_class, protect_id=0, show_roles=False):
    table_id = (box_class + '-table') if box_class else 'ra-people'
    html = '<div class="ra-table-wrap"><table class="ra" id="' + table_id + '"><thead><tr>'
    if box_class:
        html += '<th><input type="checkbox" onclick="raAll(this, \'' + box_class + '\')" title="Select all" /></th>'
    html += '<th>Name</th><th>Username</th><th>People ID</th><th>Status</th>'
    if show_roles:
        html += '<th>Roles</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        label = _person_label(row)
        pills = _status_pills(row)
        html += '<tr data-name="' + _html(label + ' ' + _s(_row(row, 'Username'))) + '">'
        if box_class:
            disabled = ''
            if box_class == 'ra-has' and _flag(_row(row, 'HasRole')):
                disabled = ' disabled="disabled"'
            if protect_id > 0 and uid == protect_id:
                disabled = ' disabled="disabled"'
            html += '<td><input class="' + box_class + '" type="checkbox" name="userids" value="' + str(uid) + '"' + disabled + ' /></td>'
        html += '<td><a href="' + _link_person(uid) + '">' + _html(_row(row, 'DisplayName')) + '</a>'
        if protect_id > 0 and uid == protect_id:
            html += '<span class="ra-pill block">Your login</span>'
        if box_class == 'ra-has' and _flag(_row(row, 'HasRole')):
            html += '<span class="ra-pill block">Has role</span>'
        html += '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _people_cell(row) + '</td>'
        html += '<td>' + (pills if pills else '<span class="ra-muted">—</span>') + '</td>'
        if show_roles:
            roles = _s(_row(row, 'RoleList'))
            html += '<td>' + (_html(roles) if roles else '<span class="ra-muted">No roles</span>') + '</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html


def _home(stats, roles, find, matches):
    html = '<div class="ra-card">'
    html += '<h2>Find a person</h2>'
    html += '<p class="ra-meta">Type at least 2 characters. Results list the roles on each login. Open a name to add or remove roles.</p>'
    html += '<div class="ra-row">'
    html += '<label class="ra-field">Name, username, or id'
    html += '<input id="ra-find-person" type="text" autocomplete="off" value="' + _html(find) + '" placeholder="Smith, jsmith, or 12345" /></label>'
    html += '</div>'
    html += '<div id="ra-people-live">'
    if find:
        if not matches:
            html += '<p class="ra-meta">No logins matched.</p>'
        else:
            html += '<p class="ra-meta">' + str(len(matches)) + ' login' + ('' if len(matches) == 1 else 's') + '.</p>'
            html += _user_table(matches, '', 0, True)
    html += '</div></div>'
    html += '<div class="ra-card">'
    html += '<h2>Find an involvement</h2>'
    html += '<p class="ra-meta">Type at least 2 characters of the involvement name, or its number. Open one to see who is enrolled and which roles those logins hold.</p>'
    html += '<div class="ra-row">'
    html += '<label class="ra-field">Involvement<input id="ra-find-org" type="text" autocomplete="off" placeholder="Awana, choir, or 1234" /></label>'
    html += '</div>'
    html += '<div id="ra-org-live"></div>'
    html += '</div>'
    html += '<div class="ra-tiles">'
    html += '<div class="ra-tile"><b>' + str(stats['logins']) + '</b><span>Logins</span></div>'
    html += '<div class="ra-tile"><b>' + str(stats['roles']) + '</b><span>Roles</span></div>'
    html += '<a class="ra-tile" href="' + _link_empty() + '"><b>' + str(stats['empty']) + '</b><span>Logins with no roles</span></a>'
    html += '</div>'
    html += '<div class="ra-card">'
    html += '<h2>Roles</h2>'
    html += '<p class="ra-meta">Open a role to see who has it. From that list you can remove it in bulk, or grant it to other people. The filter starts after 2 characters.</p>'
    html += '<div class="ra-filter"><input type="text" placeholder="Filter roles" oninput="raFilter(this, \'ra-roles\')" /></div>'
    html += '<div class="ra-table-wrap"><table class="ra" id="ra-roles"><thead><tr>'
    html += '<th>Role</th><th>Logins</th></tr></thead><tbody>'
    for row in roles:
        rid = _i(_row(row, 'RoleId'), 0)
        name = _s(_row(row, 'RoleName'))
        html += '<tr data-name="' + _html(name) + '">'
        html += '<td><a href="' + _link_role(rid) + '">' + _html(name) + '</a>'
        if _blocked(name):
            html += '<span class="ra-pill block">Grant on Manage Users</span>'
        html += '</td>'
        html += '<td>' + str(_i(_row(row, 'LoginCount'), 0)) + '</td>'
        html += '</tr>'
    html += '</tbody></table></div></div>'
    return html


def _role_page(role, members, member_total, matches, q, roles, self_id):
    rid = _i(_row(role, 'RoleId'), 0)
    name = _s(_row(role, 'RoleName'))
    blocked = _blocked(name)
    is_admin_role = name.lower() == 'admin'
    protect_id = self_id if is_admin_role else 0
    html = '<div class="ra-card">'
    html += '<h2>Who has ' + _html(name) + '</h2>'
    html += '<p class="ra-meta">' + str(_i(_row(role, 'LoginCount'), 0)) + ' login'
    html += '' if _i(_row(role, 'LoginCount'), 0) == 1 else 's'
    html += '. <a href="/Roles/' + str(rid) + '" target="_blank" rel="noopener">Role settings</a>'
    html += ' shows what this role can do.</p>'
    if blocked:
        html += '<p class="ra-meta">This script will not grant ' + _html(name) + '. Use <a href="/Users" target="_blank" rel="noopener">Manage Users</a>. Removing it here is allowed.</p>'
    if member_total > len(members):
        html += '<p class="ra-meta">Showing the first ' + str(len(members)) + ' of ' + str(member_total) + ', alphabetically. Remove these, then open the role again for the rest.</p>'
    if not members:
        html += '<p class="ra-meta">Nobody has this role.</p>'
    else:
        html += '<form method="post" action="' + SCRIPT_PATH + '" onsubmit="return raRevoke(\'ra-mem\', ' + ('true' if is_admin_role else 'false') + ');">'
        html += '<input type="hidden" name="view" value="role" />'
        html += '<input type="hidden" name="action" value="revoke" />'
        html += '<input type="hidden" name="roleid" value="' + str(rid) + '" />'
        html += '<input type="hidden" name="q" value="' + _html(q) + '" />'
        html += '<div class="ra-filter"><input type="text" placeholder="Filter people" oninput="raFilter(this, \'ra-mem-table\')" onkeydown="return raNoEnter(event)" /></div>'
        html += _user_table(members, 'ra-mem', protect_id)
        html += '<div class="ra-actions" style="margin-top:12px">'
        html += '<button type="submit" class="ra-btn ra-btn-danger">Remove from selected</button>'
        html += '</div></form>'
    html += '</div>'

    html += '<div class="ra-card"><h2>Grant ' + _html(name) + '</h2>'
    if blocked:
        html += '<p class="ra-meta">Grant this role on <a href="/Users" target="_blank" rel="noopener">Manage Users</a>.</p>'
    else:
        html += '<p class="ra-meta">Type at least 2 characters. People who already have the role are marked and cannot be selected.</p>'
        html += '<div class="ra-row">'
        html += '<label class="ra-field">Find a login<input id="ra-find-grant" data-roleid="' + str(rid) + '" type="text" autocomplete="off" value="' + _html(q) + '" placeholder="Name, username, or id" /></label>'
        html += '</div>'
        html += '<form method="post" action="' + SCRIPT_PATH + '" style="margin-top:12px" data-role="' + _html(name) + '" onsubmit="return raGrant(\'ra-has\', this.getAttribute(\'data-role\'));">'
        html += '<input type="hidden" name="view" value="role" />'
        html += '<input type="hidden" name="action" value="grant" />'
        html += '<input type="hidden" name="roleid" value="' + str(rid) + '" />'
        html += '<div id="ra-grant-live">'
        if q:
            if not matches:
                html += '<p class="ra-meta">No logins matched.</p>'
            else:
                html += _user_table(matches, 'ra-has')
        html += '</div>'
        html += '<div class="ra-actions" style="margin-top:12px">'
        html += '<button type="submit" class="ra-btn ra-btn-go">Grant to selected</button>'
        html += '</div></form>'
        html += '<form method="post" action="' + SCRIPT_PATH + '" style="margin-top:16px" data-role="' + _html(name) + '" onsubmit="return raGrantFrom(this.fromroleid, this.getAttribute(\'data-role\'));">'
        html += '<input type="hidden" name="view" value="role" />'
        html += '<input type="hidden" name="action" value="grantfrom" />'
        html += '<input type="hidden" name="roleid" value="' + str(rid) + '" />'
        html += '<div class="ra-row">'
        html += '<label class="ra-field">Also grant to everyone in<select name="fromroleid">'
        html += '<option value="">Choose a role</option>'
        for other in roles:
            oid = _i(_row(other, 'RoleId'), 0)
            if oid == rid:
                continue
            oname = _s(_row(other, 'RoleName'))
            count = _i(_row(other, 'LoginCount'), 0)
            html += '<option value="' + str(oid) + '" data-name="' + _html(oname) + '">'
            html += _html(oname) + ' (' + str(count) + ')</option>'
        html += '</select></label>'
        html += '<div class="ra-actions"><button type="submit" class="ra-btn ra-btn-go">Grant to that role</button></div>'
        html += '</div>'
        html += '<p class="ra-meta">People who already have ' + _html(name) + ' are skipped. At most ' + str(BATCH_CAP) + ' logins are updated each time. Run it again if more remain.</p>'
        html += '</form>'
    html += '</div>'
    return html


def _role_checks(rows, box_class, box_id, disable_blocked, disable_admin, self_holds_admin):
    html = '<div class="ra-filter"><input type="text" placeholder="Filter roles" oninput="raFilterLabels(this, \'' + box_id + '\')" onkeydown="return raNoEnter(event)" /></div>'
    html += '<div class="ra-checks" id="' + box_id + '">'
    for row in rows:
        rid = _i(_row(row, 'RoleId'), 0)
        name = _s(_row(row, 'RoleName'))
        disabled = False
        extra = ''
        if disable_blocked and _blocked(name):
            disabled = True
            extra = '<span class="ra-pill block">Manage Users</span>'
        if disable_admin and name.lower() == 'admin' and self_holds_admin:
            disabled = True
            extra = '<span class="ra-pill block">Your login</span>'
        html += '<label data-name="' + _html(name) + '">'
        html += '<input class="' + box_class + '" type="checkbox" name="roleids" value="' + str(rid) + '"'
        if disabled:
            html += ' disabled="disabled"'
        html += ' /> ' + _html(name) + extra + '</label>'
    html += '</div>'
    return html


def _person_page(user, held, roles, q, self_id):
    html = '<div class="ra-card">'
    html += '<p class="ra-meta">Type at least 2 characters.</p>'
    html += '<div class="ra-row">'
    html += '<label class="ra-field">Find a login<input id="ra-find-person" type="text" autocomplete="off" value="' + _html(q) + '" placeholder="Name, username, or id" /></label>'
    html += '</div>'
    html += '<div id="ra-people-live"></div>'
    html += '</div>'
    if user is None:
        return html

    uid = _i(_row(user, 'UserId'), 0)
    html += '<div class="ra-card">'
    html += '<h2>' + _html(_row(user, 'DisplayName')) + '</h2>'
    html += '<p class="ra-meta">' + _html(_row(user, 'Username'))
    pid = _i(_row(user, 'PeopleId'), 0)
    if pid > 0:
        html += ' · <a href="/Person2/' + str(pid) + '" target="_blank" rel="noopener">People ' + str(pid) + '</a>'
    html += _status_pills(user)
    html += '</p>'

    held_ids = {}
    for row in held:
        held_ids[_i(_row(row, 'RoleId'), 0)] = 1

    html += '<h2>Roles they have</h2>'
    if not held:
        html += '<p class="ra-meta">This login has no roles.</p>'
    else:
        html += '<form method="post" action="' + SCRIPT_PATH + '" onsubmit="return raRevokeRoles(\'ra-held\');">'
        html += '<input type="hidden" name="view" value="person" />'
        html += '<input type="hidden" name="action" value="revokeroles" />'
        html += '<input type="hidden" name="userid" value="' + str(uid) + '" />'
        html += '<input type="hidden" name="q" value="' + _html(q) + '" />'
        self_holds = uid == self_id
        html += _role_checks(held, 'ra-held', 'ra-held-box', False, True, self_holds)
        html += '<div class="ra-actions"><button type="submit" class="ra-btn ra-btn-danger">Remove selected</button></div>'
        html += '</form>'

    others = []
    for row in roles:
        if _i(_row(row, 'RoleId'), 0) not in held_ids:
            others.append(row)
    html += '<h2 style="margin-top:18px">Add roles</h2>'
    if not others:
        html += '<p class="ra-meta">This login already has every role.</p>'
    else:
        html += '<form method="post" action="' + SCRIPT_PATH + '" onsubmit="return raGrantRoles(\'ra-add\');">'
        html += '<input type="hidden" name="view" value="person" />'
        html += '<input type="hidden" name="action" value="grantroles" />'
        html += '<input type="hidden" name="userid" value="' + str(uid) + '" />'
        html += '<input type="hidden" name="q" value="' + _html(q) + '" />'
        html += _role_checks(others, 'ra-add', 'ra-add-box', True, False, False)
        html += '<div class="ra-actions"><button type="submit" class="ra-btn ra-btn-go">Grant selected</button></div>'
        html += '</form>'
    html += '</div>'
    return html


def _person_results(rows, q):
    html = '<div class="ra-card">'
    html += '<p class="ra-meta">Type at least 2 characters. Open a name to add or remove roles.</p>'
    html += '<div class="ra-row">'
    html += '<label class="ra-field">Find a login<input id="ra-find-person" type="text" autocomplete="off" value="' + _html(q) + '" placeholder="Name, username, or id" /></label>'
    html += '</div>'
    html += '<div id="ra-people-live">'
    if not rows:
        html += '<p class="ra-meta">No logins matched.</p>'
    else:
        html += '<p class="ra-meta">' + str(len(rows)) + ' login' + ('' if len(rows) == 1 else 's') + '.</p>'
        html += _user_table(rows, '', 0, True)
    html += '</div></div>'
    return html


def _empty_page(rows, total, roles):
    html = '<div class="ra-card">'
    html += '<h2>Logins with no roles</h2>'
    if total <= 0:
        html += '<p class="ra-meta">Every login has at least one role.</p></div>'
        return html
    html += '<p class="ra-meta">' + str(total) + ' login' + ('' if total == 1 else 's') + ' with no roles.</p>'
    if total > len(rows):
        html += '<p class="ra-meta">Showing the first ' + str(len(rows)) + '. Grant a role, then open this page again for the rest.</p>'
    html += '<form method="post" action="' + SCRIPT_PATH + '" onsubmit="if(!this.roleid.value){alert(\'Choose a role.\');return false;}return raGrant(\'ra-empty\', this.roleid.options[this.roleid.selectedIndex].text);">'
    html += '<input type="hidden" name="view" value="empty" />'
    html += '<input type="hidden" name="action" value="grant" />'
    html += '<div class="ra-row" style="margin-bottom:12px">'
    html += '<label class="ra-field">Grant a role<select name="roleid">'
    html += '<option value="">Choose a role</option>'
    for row in roles:
        name = _s(_row(row, 'RoleName'))
        if _blocked(name):
            continue
        rid = _i(_row(row, 'RoleId'), 0)
        html += '<option value="' + str(rid) + '">' + _html(name) + '</option>'
    html += '</select></label></div>'
    html += '<div class="ra-filter"><input type="text" placeholder="Filter people" oninput="raFilter(this, \'ra-empty-table\')" onkeydown="return raNoEnter(event)" /></div>'
    html += _user_table(rows, 'ra-empty')
    html += '<div class="ra-actions" style="margin-top:12px">'
    html += '<button type="submit" class="ra-btn ra-btn-go">Grant to selected</button>'
    html += '</div></form></div>'
    return html


def _org_page(org, rows, total, roles):
    oid = _i(_row(org, 'OrganizationId'), 0)
    name = _s(_row(org, 'OrganizationName'))
    with_login = []
    without = []
    for row in rows:
        if _i(_row(row, 'UserId'), 0) > 0:
            with_login.append(row)
        else:
            without.append(row)
    place = []
    program = _s(_row(org, 'ProgramName'))
    division = _s(_row(org, 'DivisionName'))
    if program:
        place.append(program)
    if division:
        place.append(division)
    html = '<div class="ra-card">'
    html += '<h2>' + _html(name) + '</h2>'
    html += '<p class="ra-meta">'
    if place:
        html += _html(' · '.join(place)) + ' · '
    html += '<a href="/Org/' + str(oid) + '" target="_blank" rel="noopener">Involvement #' + str(oid) + '</a>'
    if _i(_row(org, 'OrganizationStatusId'), 0) != 30:
        html += '<span class="ra-pill off">Inactive</span>'
    html += '</p>'
    html += '<p class="ra-meta">' + str(total) + ' current member' + ('' if total == 1 else 's') + '. '
    html += str(len(with_login)) + ' login' + ('' if len(with_login) == 1 else 's')
    html += ' on this roster. Open a name to add or remove roles, or grant one role to the people you check.</p>'
    if total > len(rows):
        html += '<p class="ra-meta">Showing the first ' + str(len(rows)) + '.</p>'
    if not with_login:
        html += '<p class="ra-meta">Nobody on this roster has a login.</p>'
    else:
        html += '<form method="post" action="' + SCRIPT_PATH + '" onsubmit="if(!this.roleid.value){alert(\'Choose a role.\');return false;}return raGrant(\'ra-org\', this.roleid.options[this.roleid.selectedIndex].text);">'
        html += '<input type="hidden" name="view" value="org" />'
        html += '<input type="hidden" name="orgid" value="' + str(oid) + '" />'
        html += '<input type="hidden" name="action" value="grant" />'
        html += '<div class="ra-row" style="margin-bottom:12px">'
        html += '<label class="ra-field">Grant a role<select name="roleid">'
        html += '<option value="">Choose a role</option>'
        for role in roles:
            role_name = _s(_row(role, 'RoleName'))
            if _blocked(role_name):
                continue
            html += '<option value="' + str(_i(_row(role, 'RoleId'), 0)) + '">' + _html(role_name) + '</option>'
        html += '</select></label></div>'
        html += '<div class="ra-filter"><input type="text" placeholder="Filter people" oninput="raFilter(this, \'ra-org-table\')" onkeydown="return raNoEnter(event)" /></div>'
        html += _user_table(with_login, 'ra-org', 0, True)
        html += '<div class="ra-actions" style="margin-top:12px">'
        html += '<button type="submit" class="ra-btn ra-btn-go">Grant to selected</button>'
        html += '</div></form>'
    if without:
        html += '<p class="ra-meta" style="margin-top:14px">' + str(len(without)) + ' member'
        html += '' if len(without) == 1 else 's'
        html += ' have no login, so they cannot hold a role: '
        names = []
        for row in without[:12]:
            names.append(_s(_row(row, 'DisplayName'), 'person ' + str(_i(_row(row, 'PeopleId'), 0))))
        html += _html(', '.join(names))
        if len(without) > 12:
            html += ', and ' + str(len(without) - 12) + ' more'
        html += '.</p>'
    html += '</div>'
    return html


def _ajax_fragment():
    if not _is_admin():
        return '<p class="ra-meta">Admin role is required.</p>'
    term = _form_val('q')[:80]
    if _search_error(term):
        return ''
    kind = _form_val('kind')
    try:
        if kind == 'orgs':
            return _org_suggest_html(_search_orgs(term))
        if kind == 'people':
            rows = _search_logins(term, 0)
            if not rows:
                return '<p class="ra-meta">No logins matched.</p>'
            return '<p class="ra-meta">' + str(len(rows)) + ' login' + ('' if len(rows) == 1 else 's') + '.</p>' + _user_table(rows, '', 0, True)
        if kind == 'grant':
            rows = _search_logins(term, _i(_form_val('roleid'), 0))
            if not rows:
                return '<p class="ra-meta">No logins matched.</p>'
            return _user_table(rows, 'ra-has')
    except Exception, ex:
        return '<p class="ra-meta">' + _html(_ex_msg(ex)) + '</p>'
    return ''


def _page(view, notice, error, body):
    html = _styles()
    html += '<div class="ra-root">'
    html += _head()
    if error:
        html += '<div class="ra-note bad">' + _html(error) + '</div>'
    if notice:
        html += notice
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
    html += '<div class="ra-root"><div class="ra-head"><h1>Role access</h1>'
    html += '<p>The page failed before it could finish.</p></div>'
    html += '<div class="ra-card"><pre style="white-space:pre-wrap;font-size:12px">'
    try:
        html += _html(traceback.format_exc())
    except:
        html += _html(_ex_msg(ex))
    html += '</pre></div></div>'
    return html


model.Header = 'Role access'
model.Title = 'Role access'

try:
    _bind_script_path()
    if _form_val('ajax') == '1':
        print _ajax_fragment()
    elif not _is_admin():
        _show(_styles() + '<div class="ra-root"><div class="ra-note bad">Admin role is required.</div></div>')
    else:
        view = _view()
        action = _action()
        find = _form_val('q')[:80]
        notice = ''
        error = ''
        search_err = _search_error(find)
        if search_err and action == '':
            error = search_err
            find = ''
        if action:
            self_id = _self_user_id()
            err, plans = _prepare(action, self_id)
            refused = ''
            if err.startswith('REFUSED:'):
                refused = err[8:]
                err = ''
            if err:
                error = err
            elif plans:
                notice = _run_writes(plans)
                if action == 'grantfrom':
                    try:
                        role = _role_by_id(_i(_form_val('roleid'), 0))
                        source = _role_by_id(_i(_form_val('fromroleid'), 0))
                        if role is not None and source is not None:
                            _left_rows, left = _missing_from_role(
                                _i(_row(source, 'RoleId'), 0), _i(_row(role, 'RoleId'), 0))
                            if left > 0:
                                notice += '<div class="ra-note ok">' + str(left) + ' login'
                                notice += '' if left == 1 else 's'
                                notice += ' in ' + _html(_s(_row(source, 'RoleName'))) + ' still do not have '
                                notice += _html(_s(_row(role, 'RoleName'))) + '. Run it again to continue.</div>'
                    except:
                        pass
            if refused:
                notice += '<div class="ra-note bad">' + _html(refused) + '</div>'

        self_id = _self_user_id()
        if view == 'role':
            role = _role_by_id(_requested_role_id())
            if role is None:
                body = '<div class="ra-card"><p class="ra-meta">That role does not exist.</p></div>'
            else:
                members, member_total = _role_members(_i(_row(role, 'RoleId'), 0))
                matches = []
                if find and not _blocked(_s(_row(role, 'RoleName'))):
                    matches = _search_logins(find, _i(_row(role, 'RoleId'), 0))
                body = _role_page(role, members, member_total, matches, find, _all_roles(), self_id)
        elif view == 'person':
            user_id = _requested_user_id()
            if user_id > 0:
                user = _user_by_id(user_id)
                if user is None:
                    if not error:
                        error = 'That login does not exist.'
                    body = _person_page(None, [], [], find, self_id)
                else:
                    held = _held_roles(user_id)
                    body = _person_page(user, held, _all_roles(), find, self_id)
            elif find:
                matches = _search_logins(find, 0)
                body = _person_results(matches, find)
            else:
                body = _person_page(None, [], [], '', self_id)
        elif view == 'org':
            org = _load_org(_requested_org_id())
            if org is None:
                body = '<div class="ra-card"><p class="ra-meta">That involvement does not exist.</p></div>'
            else:
                members, member_total = _org_members(_i(_row(org, 'OrganizationId'), 0))
                body = _org_page(org, members, member_total, _all_roles())
        elif view == 'empty':
            rows, total = _empty_logins()
            body = _empty_page(rows, total, _all_roles())
        else:
            home_matches = _search_logins(find, 0) if find else []
            body = _home(_stats(), _all_roles(), find, home_matches)
        _show(_page(view, notice, error, body))
except Exception, ex:
    _show(_error_page(ex))
