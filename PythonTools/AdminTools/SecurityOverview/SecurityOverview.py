#Roles=Admin
# Category: Admin Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Look: Standards/StyleGuides/ADMIN_TOOL_STANDARD.md
# Script: SecurityOverview.py
# Purpose: Checklist of church-controlled TouchPoint security, plus the cleanup
#   steps an administrator can take from the results.
#   Look up an involvement and see which current members have a login.
#   Read the last 72 hours of sign-in activity. Does not unlock an account
#   or block an address.
#   List open personal registration links that can sign someone in as a
#   privileged login. Does not open those links and does not mark them used.
#   Does not grant or remove roles, does not change passwords, and does not
#   turn two-factor on. The person finishes two-factor during sign-in.
#   This page can email a setup notice and clear a two-factor opt-out.
#   It does not merge or delete logins, and it does not rewrite scripts.
# Author: Jake Pierson
# Date: 2026-12-23
#
# Install: Special Content -> Python Scripts -> name SecurityOverview
# Run: /PyScriptForm/SecurityOverview
#
# Admin only. Role changes belong in RoleAccessManagement. This page links
# there, and to the person record, when a change is needed.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - Use print without parentheses; except Exception, ex
#   - GET paints the shell only (PAGE-02). Each section is its own POST tile.
#   - A write is its own POST and asks before it runs (SEC-09).
#   - SQL parameters go through model.DynamicData(). Never concatenate
#     user input into SQL.
#   - Do not assign to q. q is TouchPoint's query object. A search string
#     named q replaces it and QuerySql breaks.
#   - Links on this page use model.ScriptName. Hardcoding this script name
#     sends those links to a blank page.
#
# Columns never selected: Users.Password, Users.Secret, Users.ResetPasswordCode,
# UserTokens.Token, and any Setting value that is a password, API key, or token.
# Access tokens also lists PAT activity from the activity log. A delete entry
# stores a masked token. That mask is removed before the row is shown.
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

# Home holds the needs-review summary. Access Review holds the login checks.
TABS = (
    ('home', 'Home'),
    ('involvement', 'Involvement'),
    ('access', 'Access Review'),
    ('register', 'Registration links'),
    ('policy', 'Policy'),
    ('hygiene', 'Account hygiene'),
    ('content', 'Special content'),
    ('tokens', 'Access tokens'),
    ('batch', 'Morning batch'),
)

ACCESS_SECTIONS = (
    ('privileged', 'Privileged logins'),
    ('signin', 'Sign-in activity'),
    ('twofactor', 'Two-factor'),
    ('stale', 'Stale logins'),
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
    for key, label in ACCESS_SECTIONS:
        if name == key:
            CURRENT_TAB = 'access'
            return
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
.page-header { display: none !important; }
.so-root { max-width: 1400px; margin: 0 auto; padding: 16px 20px 40px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: {{black-pearl}}; background: #F5F5F5; box-sizing: border-box; }
.so-root * { box-sizing: border-box; }
.so-head { background: {{downriver}}; color: #ffffff; border-radius: 10px; padding: 18px 20px; margin-bottom: 16px; }
.so-head h1 { margin: 0; font-size: 22px; font-weight: 700; }
.so-head p { margin: 0; font-size: 14px; line-height: 1.5; color: {{hawkes}}; }
.so-nav { margin-top: 12px !important; }
.so-nav a { color: #ffffff; margin-right: 16px; font-weight: 600; }
.so-tabs-bar { background: #ffffff; border: 1px solid {{hawkes}}; border-radius: 12px; padding: 8px; margin: 0 0 16px; }
.so-tabs { display: flex; flex-wrap: wrap; gap: 4px; margin: 0; }
.so-tab { font: inherit; font-weight: 600; border: 0; background: transparent; color: {{downriver}}; border-radius: 8px; padding: 10px 14px; cursor: pointer; }
.so-tab.on { background: {{downriver}}; color: #ffffff; }
.so-panel { display: none; }
.so-panel.on { display: block; }
.so-access-panel { display: none; }
.so-access-panel.on { display: block; }
.so-subtabs { display: flex; flex-wrap: wrap; gap: 4px; margin: 0 0 14px; }
.so-subtab { font: inherit; font-weight: 600; border: 1px solid {{hawkes}}; background: #ffffff; color: {{downriver}}; border-radius: 8px; padding: 8px 12px; cursor: pointer; }
.so-subtab.on { background: {{downriver}}; color: #ffffff; border-color: {{downriver}}; }
.so-sign-filters { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
.so-sign-filters button { font: inherit; font-weight: 600; border: 1px solid {{hawkes}}; background: #ffffff; color: {{downriver}}; border-radius: 999px; padding: 6px 12px; cursor: pointer; }
.so-sign-filters button.on { background: {{downriver}}; color: #ffffff; border-color: {{downriver}}; }
.so-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin: 0 0 14px; }
button.so-kpi, .so-kpi { font: inherit; text-align: left; width: 100%; color: {{black-pearl}}; background: #ffffff; border: 1px solid {{hawkes}}; border-left: 4px solid {{downriver}}; border-radius: 12px; padding: 16px 18px; }
button.so-kpi { cursor: pointer; }
button.so-kpi:hover { background: {{linen}}; }
.so-kpi.ok { border-left-color: {{forest}}; }
.so-kpi.warn { border-left-color: {{crusta}}; }
.so-kpi.bad { border-left-color: {{vermillion}}; }
.so-kpi-label { font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: {{downriver}}; }
.so-kpi-value { font-size: 28px; font-weight: 700; line-height: 1.1; margin: 6px 0 4px; }
.so-kpi-sub { font-size: 13px; line-height: 1.35; color: {{downriver}}; }
.so-card { background: #ffffff; border: 1px solid #E4E2D6; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
.so-card h2 { margin: 0 0 8px; font-size: 18px; color: {{downriver}}; }
.so-card h3 { margin: 16px 0 8px; font-size: 15px; color: {{downriver}}; }
.so-meta { font-size: 14px; margin: 0 0 10px; line-height: 1.45; }
.so-meta a, .so-card a, table.so a { color: {{azure}}; text-decoration: none; }
.so-note { border-radius: 8px; padding: 10px 12px; margin: 0 0 12px; font-size: 14px; line-height: 1.45; }
.so-note.ok { background: #E7F5EE; color: {{forest}}; }
.so-note.bad { background: #FDECEA; color: {{deep-copper}}; border-left: 4px solid {{vermillion}}; }
.so-note.info { background: {{linen}}; color: {{downriver}}; }
.so-findings { margin: 0; padding-left: 18px; }
.so-findings li { margin: 4px 0; }
.so-table-wrap { overflow: auto; max-height: 520px; border: 1px solid #E4E2D6; border-radius: 8px; -webkit-overflow-scrolling: touch; }
table.so { width: 100%; border-collapse: collapse; font-size: 13px; background: #ffffff; }
table.so-wide { min-width: 960px; }
table.so th, table.so td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #EEEEEE; vertical-align: top; }
table.so th { font-size: 11px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: {{downriver}}; background: {{linen}}; position: sticky; top: 0; z-index: 1; }
table.so tbody tr:hover td { background: {{hawkes}}; }
table.so tr.so-flag td { background: {{linen}}; }
.so-activity { max-width: 420px; word-break: break-word; }
.so-sub { margin-top: 4px; font-size: 12px; }
.so-pill { display: inline-block; border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700; margin: 0 4px 4px 0; background: {{hawkes}}; color: {{downriver}}; }
.so-pill.bad { background: {{vermillion}}; color: #ffffff; }
.so-pill.warn { background: {{crusta}}; color: {{black-pearl}}; }
.so-pill.ok { background: {{forest}}; color: #ffffff; }
.so-pill.call { background: {{deep-copper}}; color: #ffffff; }
.so-muted { color: #666677; }
.so-actions form { display: inline; margin: 0 6px 6px 0; }
.so-btn { font: inherit; border: 0; border-radius: 999px; padding: 6px 12px; cursor: pointer; background: {{downriver}}; color: #ffffff; }
.so-btn.warn { background: {{deep-copper}}; color: #ffffff; }
.so-bad { color: {{vermillion}}; }
.so-ok { color: {{forest}}; }
.so-value { max-width: 320px; word-break: break-word; white-space: pre-wrap; }
.so-filter { margin: 0 0 8px; font-size: 13px; }
.so-filter input, .so-search input { font: inherit; color: {{black-pearl}}; border: 1px solid #CFCABB; border-radius: 6px; padding: 7px 9px; min-width: 16em; background: #ffffff; }
.so-search { position: relative; max-width: 36em; margin: 0 0 12px; }
.so-search input { width: 100%; box-sizing: border-box; }
.so-results { display: none; position: absolute; z-index: 5; left: 0; right: 0; max-height: 280px; overflow: auto; background: #ffffff; border: 1px solid {{hawkes}}; border-radius: 8px; margin-top: 4px; }
.so-results.on { display: block; }
.so-result { display: block; width: 100%; text-align: left; font: inherit; color: {{black-pearl}}; background: #ffffff; border: 0; border-bottom: 1px solid {{hawkes}}; padding: 8px 10px; cursor: pointer; }
.so-result:hover, .so-result:focus { background: {{linen}}; }
.so-result small { display: block; color: {{downriver}}; margin-top: 2px; }
.so-empty { padding: 8px 10px; color: {{downriver}}; font-size: 13px; }
code.so { font-size: 12px; color: {{downriver}}; }
@media (max-width: 720px) {
  .so-root { padding: 10px 10px 32px; }
  .so-kpis { grid-template-columns: 1fr; }
  .so-tabs { flex-wrap: nowrap; overflow-x: auto; }
  .so-tab { white-space: nowrap; }
  .so-search, .so-filter input, .so-search input, .so-btn { width: 100%; max-width: none; }
  table.so { font-size: 12px; }
}
</style>
"""
    for key in BRAND.keys():
        css = css.replace('{{' + key + '}}', BRAND[key])
    return css


def _script(boot, role_id, user_id, org_id):
    js = """
<script>
var soSignKind = 'all';
function soKindOk(row) {
  var kind = row.getAttribute('data-kind') || '';
  if (!kind || soSignKind === 'all') return true;
  if (soSignKind === 'invalid') return kind === 'invalid' || kind === 'mobile';
  return kind === soSignKind;
}
function soFilter(input, tableId) {
  var text = (input && input.value ? input.value : '').toLowerCase();
  var table = document.getElementById(tableId);
  if (!table) return;
  var bodies = table.getElementsByTagName('tbody');
  if (!bodies.length) return;
  var rows = bodies[0].getElementsByTagName('tr');
  var filtering = text.length >= 2;
  var i, name;
  for (i = 0; i < rows.length; i++) {
    name = (rows[i].getAttribute('data-name') || '').toLowerCase();
    if (soKindOk(rows[i]) && (!filtering || name.indexOf(text) >= 0)) rows[i].style.display = '';
    else rows[i].style.display = 'none';
  }
}
function soSignFilter(kind) {
  soSignKind = kind || 'all';
  var buttons = document.getElementsByClassName('so-sign-filter');
  var i, on;
  for (i = 0; i < buttons.length; i++) {
    on = buttons[i].getAttribute('data-kind') === soSignKind;
    buttons[i].className = on ? 'so-sign-filter on' : 'so-sign-filter';
  }
  var blocks = document.getElementsByClassName('so-sign-block');
  for (i = 0; i < blocks.length; i++) {
    var show = blocks[i].getAttribute('data-show') || 'all';
    if (show === 'always' || soSignKind === 'all' || show === soSignKind) blocks[i].style.display = '';
    else if (soSignKind === 'invalid' && show === 'failed') blocks[i].style.display = '';
    else blocks[i].style.display = 'none';
  }
  var input = document.getElementById('so-signin-filter');
  soFilter(input, 'so-signin');
}
function soPost(form) {
  var msg = form.getAttribute('data-confirm') || '';
  if (msg && !confirm(msg)) return false;
  var data = [];
  var fields = form.getElementsByTagName('input');
  var i;
  for (i = 0; i < fields.length; i++) {
    if (!fields[i].name) continue;
    data.push(encodeURIComponent(fields[i].name) + '=' + encodeURIComponent(fields[i].value || ''));
  }
  var xhr = new XMLHttpRequest();
  xhr.open('POST', soScriptUrl, true);
  xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
  xhr.onload = function() {
    var r = null;
    try { r = JSON.parse(xhr.responseText || ''); } catch (err) { r = null; }
    var box = document.getElementById('so-notices');
    if (!r) {
      if (box) box.innerHTML = '<div class="so-note bad">The action did not return a readable result.</div>';
      return;
    }
    var html = '';
    if (r.error) html += '<div class="so-note bad">' + soEsc(r.error) + '</div>';
    if (r.notice) html += '<div class="so-note ok">' + soEsc(r.notice) + '</div>';
    if (box) box.innerHTML = html;
    if (r.tile) soLoadTile(r.tile, true);
  };
  xhr.send(data.join('&'));
  return false;
}
function soAccessSection(id) {
  return id === 'privileged' || id === 'signin' || id === 'twofactor' || id === 'stale';
}
function soKnownTab(id) {
  return !!document.getElementById('so-tab-' + id) || soAccessSection(id);
}
function soShowAccess(section) {
  var panels = document.getElementsByClassName('so-access-panel');
  var tabs = document.getElementsByClassName('so-subtab');
  var i, on;
  for (i = 0; i < panels.length; i++) {
    on = panels[i].id === 'so-panel-' + section;
    panels[i].className = on ? 'so-access-panel on' : 'so-access-panel';
  }
  for (i = 0; i < tabs.length; i++) {
    on = tabs[i].id === 'so-subtab-' + section;
    tabs[i].className = on ? 'so-subtab on' : 'so-subtab';
  }
}
function soTab(id, keepHash) {
  if (!soKnownTab(id)) return false;
  var section = '';
  var top = id;
  if (soAccessSection(id)) {
    section = id;
    top = 'access';
  } else if (id === 'access') {
    section = 'privileged';
  }
  var panels = document.getElementsByClassName('so-panel');
  var tabs = document.getElementsByClassName('so-tab');
  var fields = document.getElementsByName('tab');
  var i, on;
  for (i = 0; i < panels.length; i++) {
    on = panels[i].id === 'so-panel-' + top;
    panels[i].className = on ? 'so-panel on' : 'so-panel';
  }
  for (i = 0; i < tabs.length; i++) {
    on = tabs[i].id === 'so-tab-' + top;
    tabs[i].className = on ? 'so-tab on' : 'so-tab';
  }
  if (section) soShowAccess(section);
  var hashId = section ? section : top;
  for (i = 0; i < fields.length; i++) fields[i].value = hashId;
  if (!keepHash) {
    try {
      if (window.history && window.history.replaceState) {
        window.history.replaceState(null, '', window.location.pathname + window.location.search + '#' + hashId);
      } else {
        window.location.hash = hashId;
      }
    } catch (err) {}
  }
  return false;
}
function soTabFromHash() {
  var hash = '';
  try { hash = (window.location.hash || '').substring(1); } catch (err) { hash = ''; }
  if (soKnownTab(hash)) soTab(hash, true);
}
if (window.addEventListener) window.addEventListener('hashchange', soTabFromHash);
soTabFromHash();
var soScriptUrl = '{{SCRIPT}}';
var soOrgTimer = null;
var soOrgReq = 0;
function soTrim(text) {
  var s = String(text || '');
  while (s.charAt(0) === ' ') s = s.substring(1);
  while (s.length && s.charAt(s.length - 1) === ' ') s = s.substring(0, s.length - 1);
  return s;
}
function soEsc(text) {
  return String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function soHideOrgResults() {
  var box = document.getElementById('so-org-results');
  if (!box) return;
  box.className = 'so-results';
  box.innerHTML = '';
}
function soChooseOrg(id) {
  if (!id) return;
  soOrgId = String(id);
  var hidden = document.getElementById('so-org-id');
  if (hidden) hidden.value = soOrgId;
  soHideOrgResults();
  try {
    var search = window.location.search || '';
    if (search.indexOf('orgid=') >= 0) search = search.replace(/orgid=[^&]*/, 'orgid=' + encodeURIComponent(soOrgId));
    else if (search.length) search += '&orgid=' + encodeURIComponent(soOrgId);
    else search = '?orgid=' + encodeURIComponent(soOrgId);
    if (search.indexOf('tab=') < 0) search += '&tab=involvement';
    if (window.history && window.history.replaceState) window.history.replaceState(null, '', window.location.pathname + search);
  } catch (err) {}
  soTab('involvement');
  soLoadTile('involvement', true);
}
function soOrgClick(e) {
  e = e || window.event;
  var target = e.target || e.srcElement;
  while (target && target.id !== 'so-org-results') {
    if (target.getAttribute && target.getAttribute('data-id')) {
      soChooseOrg(target.getAttribute('data-id'));
      return;
    }
    target = target.parentNode;
  }
}
function soRenderOrgs(items) {
  var box = document.getElementById('so-org-results');
  if (!box) return;
  if (!items || !items.length) {
    box.innerHTML = '<div class="so-empty">No matching involvements.</div>';
    box.className = 'so-results on';
    return;
  }
  var html = '';
  var i, item, meta;
  for (i = 0; i < items.length; i++) {
    item = items[i];
    meta = [];
    if (item.program) meta.push(item.program);
    if (item.division) meta.push(item.division);
    meta.push('Id ' + item.id);
    if (!item.active) meta.push('Not active');
    html += '<button type="button" class="so-result" data-id="' + item.id + '">';
    html += '<strong>' + soEsc(item.name) + '</strong>';
    html += '<small>' + soEsc(meta.join(' / ')) + '</small>';
    html += '</button>';
  }
  box.innerHTML = html;
  box.className = 'so-results on';
}
function soSearchOrgs(immediate) {
  var input = document.getElementById('so-org-search');
  var term = soTrim(input ? input.value : '');
  clearTimeout(soOrgTimer);
  if (term.length < 2) {
    soHideOrgResults();
    if (immediate) {
      var shortBox = document.getElementById('so-org-results');
      if (shortBox) {
        shortBox.innerHTML = '<div class="so-empty">Type at least 2 characters.</div>';
        shortBox.className = 'so-results on';
      }
    }
    return;
  }
  var run = function() {
    var reqId = ++soOrgReq;
    var xhr = new XMLHttpRequest();
    xhr.open('POST', soScriptUrl, true);
    xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
    xhr.onload = function() {
      if (reqId !== soOrgReq) return;
      var data = null;
      try { data = JSON.parse(xhr.responseText || ''); } catch (err) { data = null; }
      var box = document.getElementById('so-org-results');
      if (!box) return;
      if (!data) {
        box.innerHTML = '<div class="so-empty">Search returned an unreadable response.</div>';
        box.className = 'so-results on';
        return;
      }
      if (data.error) {
        box.innerHTML = '<div class="so-empty">' + soEsc(data.error) + '</div>';
        box.className = 'so-results on';
        return;
      }
      soRenderOrgs(data);
    };
    xhr.onerror = function() {
      var box = document.getElementById('so-org-results');
      if (!box) return;
      box.innerHTML = '<div class="so-empty">Could not search involvements.</div>';
      box.className = 'so-results on';
    };
    xhr.send('ajax=true&action=searchinvolvement&term=' + encodeURIComponent(term));
  };
  if (immediate) run();
  else soOrgTimer = setTimeout(run, 250);
}
function soBindOrg() {
  var input = document.getElementById('so-org-search');
  if (!input || input.getAttribute('data-bound') === '1') return;
  input.setAttribute('data-bound', '1');
  input.oninput = function() { soSearchOrgs(false); };
  input.onkeydown = function(e) {
    e = e || window.event;
    var key = e.keyCode || e.which;
    if (key === 27) soHideOrgResults();
    if (key === 13) {
      if (e.preventDefault) e.preventDefault();
      soSearchOrgs(true);
      return false;
    }
  };
  if (document.addEventListener && !window.soOrgDoc) {
    window.soOrgDoc = true;
    document.addEventListener('click', function(e) {
      var target = e.target || e.srcElement;
      var wrap = document.getElementById('so-org-wrap');
      if (wrap && target && wrap.contains && !wrap.contains(target)) soHideOrgResults();
    });
  }
}
var soBoot = '{{BOOT}}';
var soRoleId = '{{ROLEID}}';
var soUserId = '{{USERID}}';
var soOrgId = '{{ORGID}}';
var soTiles = ['privileged', 'signin', 'register', 'stale', 'twofactor', 'policy', 'hygiene', 'content', 'tokens', 'batch'];
var soFindingMap = {};
var soPending = 0;
function soFill(id, html) {
  var el = document.getElementById(id);
  if (el) el.innerHTML = html;
}
function soKpi(id, value, sub, tone) {
  var el = document.getElementById(id);
  if (!el) return;
  el.className = 'so-kpi ' + tone;
  var label = el.getAttribute('data-label') || '';
  el.innerHTML = '<div class="so-kpi-label">' + soEsc(label) + '</div><div class="so-kpi-value">' + soEsc(String(value)) + '</div><div class="so-kpi-sub">' + soEsc(sub) + '</div>';
}
function soRenderFindings() {
  var box = document.getElementById('so-findings');
  var items = [];
  var name, list, i;
  for (name in soFindingMap) {
    if (!soFindingMap.hasOwnProperty(name)) continue;
    list = soFindingMap[name] || [];
    for (i = 0; i < list.length; i++) items.push(list[i]);
  }
  soKpi('so-kpi-review', items.length, items.length ? 'Items below need a look' : 'Nothing is flagged', items.length ? 'bad' : 'ok');
  if (!box) return;
  if (!items.length) {
    box.innerHTML = '<div class="so-note ok">These checks did not find a problem. Open a tab to see the evidence.</div>';
    return;
  }
  var html = '<div class="so-note bad"><p class="so-meta">Needs review</p><ul class="so-findings">';
  for (i = 0; i < items.length; i++) {
    html += '<li><a href="#" onclick="soTab(\\'' + items[i].tab + '\\'); return false;">' + soEsc(items[i].text) + '</a></li>';
  }
  html += '</ul></div>';
  box.innerHTML = html;
}
function soApplyKpi(name, kpi) {
  if (!kpi) return;
  if (name === 'privileged') {
    var flagged = kpi.flagged || 0;
    soKpi('so-kpi-priv', kpi.logins || 0, flagged ? (flagged + ' flagged') : 'None flagged', flagged ? 'warn' : 'ok');
  }
  if (name === 'signin') {
    var failed = kpi.failed || 0;
    var multi = kpi.multi || 0;
    var tone = kpi.privFail ? 'bad' : (failed ? 'warn' : 'ok');
    soKpi('so-kpi-fail', failed, 'Invalid and mobile, 72 hours', tone);
    soKpi('so-kpi-ip', multi, 'Privileged logins, 72 hours', multi ? 'bad' : 'ok');
  }
}
function soLoadTile(name, quiet) {
  var xhr = new XMLHttpRequest();
  var body = 'tile=' + encodeURIComponent(name);
  if (name === 'role') body += '&roleid=' + encodeURIComponent(soRoleId);
  if (name === 'person') body += '&userid=' + encodeURIComponent(soUserId);
  if (name === 'involvement') body += '&orgid=' + encodeURIComponent(soOrgId);
  xhr.open('POST', soScriptUrl, true);
  xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8');
  xhr.onload = function() {
    var r = null;
    try { r = JSON.parse(xhr.responseText || ''); } catch (err) { r = null; }
    var target = 'so-panel-' + name;
    if (name === 'role' || name === 'person') target = 'so-drill';
    if (name === 'involvement') target = 'so-panel-involvement';
    if (!r || r.error && !r.html) {
      soFill(target, '<p class="so-meta">This section did not load.</p>');
    } else {
      soFill(target, r.html || '');
      if (name === 'involvement') soBindOrg();
      if (name === 'signin') soSignFilter(soSignKind);
    }
    if (r && r.findings) soFindingMap[name] = r.findings;
    soApplyKpi(name, r && r.kpi);
    if (!quiet) soPending -= 1;
    if (soPending <= 0) soRenderFindings();
  };
  xhr.onerror = function() {
    soFill('so-panel-' + name, '<p class="so-meta">This section did not load.</p>');
    if (!quiet) {
      soPending -= 1;
      if (soPending <= 0) soRenderFindings();
    }
  };
  xhr.send(body);
}
soBindOrg();
if (soBoot === 'role') soLoadTile('role', true);
else if (soBoot === 'person') soLoadTile('person', true);
else {
  soPending = soTiles.length;
  for (var soI = 0; soI < soTiles.length; soI++) soLoadTile(soTiles[soI], false);
  if (soOrgId && soOrgId !== '0') soLoadTile('involvement', true);
}
</script>
"""
    js = js.replace('{{SCRIPT}}', SCRIPT_PATH)
    js = js.replace('{{BOOT}}', boot)
    js = js.replace('{{ROLEID}}', str(int(role_id)))
    js = js.replace('{{USERID}}', str(int(user_id)))
    js = js.replace('{{ORGID}}', str(int(org_id)))
    return js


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


def _filter_box(table_id):
    return ('<div class="so-filter"><label>Filter '
            '<input type="text" id="' + table_id + '-filter" placeholder="Type at least 2 characters" '
            'onkeyup="soFilter(this, \'' + table_id + '\')" /></label></div>')


def _login_table(rows, table_id):
    html = _filter_box(table_id)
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
    t.TokenId,
    t.Name,
    CASE WHEN ISNULL(t.SearchBuilder, 0) = 1 THEN 1 ELSE 0 END AS SearchBuilder,
    u.UserId,
    u.Username,
    t.CreatedDate,
    t.Expiration
FROM dbo.UserTokens t
LEFT JOIN dbo.Users u ON u.UserId = t.UserId
WHERE t.Expiration IS NULL OR t.Expiration > GETDATE()
ORDER BY CASE WHEN t.Expiration IS NULL THEN 0 ELSE 1 END, t.Expiration, u.Username
""")


def _pat_activity():
    # Creates and deletes are written to the activity log. Token use is not.
    # The delete text includes a masked token. The query returns that text,
    # and the page removes the mask before it is shown.
    return _query("""
SELECT TOP 100
    a.ActivityDate,
    a.Activity,
    a.UserId,
    a.PeopleId,
    a.ClientIp,
    u.Username
FROM dbo.ActivityLog a
LEFT JOIN dbo.Users u ON u.UserId = a.UserId
WHERE a.ActivityDate >= DATEADD(day, -90, GETDATE())
  AND (
        a.Activity LIKE 'PAT token %'
        OR a.Activity = 'AI Search Builder MCP access token issued'
      )
ORDER BY a.ActivityDate DESC
""")


def _pat_kind(text):
    activity = _s(text)
    if activity.startswith('PAT token created'):
        return 'Created'
    if activity.startswith('PAT token ') and ' deleted ' in activity:
        return 'Deleted'
    if activity == 'AI Search Builder MCP access token issued':
        return 'Search Builder'
    return 'PAT'


def _pat_activity_display(text):
    # Delete entries look like: PAT token 12 (****abcd) deleted for User 5
    activity = _s(text)
    start = activity.find(' (')
    end = activity.find(') deleted')
    if start >= 0 and end > start and '*' in activity[start:end]:
        activity = activity[:start] + activity[end + 1:]
    return activity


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


def _signin_query(sql):
    # {{IN}} is the privileged role list. The activity text is not user input.
    in_sql, pairs = _named_params('R', PRIVILEGED_ROLES)
    return _query(sql.replace('{{IN}}', in_sql), pairs)


def _signin_counts():
    rows = _query("""
SELECT
    ISNULL(SUM(CASE WHEN Activity LIKE 'Invalid log in%' THEN 1 ELSE 0 END), 0) AS InvalidCount,
    ISNULL(SUM(CASE WHEN Activity LIKE 'Mobile: Failed password%' THEN 1 ELSE 0 END), 0) AS MobileFailCount,
    ISNULL(SUM(CASE WHEN Activity LIKE 'ForgotPassword%' THEN 1 ELSE 0 END), 0) AS ResetCount
FROM dbo.ActivityLog
WHERE ActivityDate >= DATEADD(hour, -72, GETDATE())
  AND (
        Activity LIKE 'Invalid log in%'
        OR Activity LIKE 'Mobile: Failed password%'
        OR Activity LIKE 'ForgotPassword%'
      )
""")
    if not rows:
        return 0, 0, 0
    row = rows[0]
    return (
        _i(_row(row, 'InvalidCount'), 0),
        _i(_row(row, 'MobileFailCount'), 0),
        _i(_row(row, 'ResetCount'), 0),
    )


def _signin_recent():
    # Failed web sign-ins do not store UserId. The username is in the text.
    return _query("""
SELECT TOP 100
    a.ActivityDate,
    a.Activity,
    a.PeopleId,
    a.UserId,
    a.ClientIp,
    u.Username
FROM dbo.ActivityLog a
LEFT JOIN dbo.Users u ON u.UserId = a.UserId
WHERE a.ActivityDate >= DATEADD(hour, -72, GETDATE())
  AND (
        a.Activity LIKE 'Invalid log in%'
        OR a.Activity LIKE 'Mobile: Failed password%'
        OR a.Activity LIKE 'ForgotPassword%'
      )
ORDER BY a.ActivityDate DESC
""")


def _privileged_signin_failures():
    # Match the username stored on the login. Invalid sign-ins end with (username).
    return _signin_query("""
SELECT
    u.UserId,
    u.Username,
    u.PeopleId,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), u.Username) AS DisplayName,
    COUNT(*) AS Failures,
    MAX(a.ActivityDate) AS LastFailure
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
INNER JOIN dbo.ActivityLog a
    ON a.ActivityDate >= DATEADD(hour, -72, GETDATE())
   AND (
        (a.Activity LIKE 'Invalid log in%'
            AND RIGHT(a.Activity, LEN(u.Username) + 2) = '(' + u.Username + ')')
        OR a.Activity = 'Mobile: Failed password by ' + u.Username
       )
WHERE ISNULL(u.Username, '') <> ''
  AND EXISTS (
        SELECT 1
        FROM dbo.UserRole ur
        INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
        WHERE ur.UserId = u.UserId
          AND r.RoleName IN ({{IN}})
      )
GROUP BY u.UserId, u.Username, u.PeopleId,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), u.Username)
ORDER BY COUNT(*) DESC, u.Username
""")


def _privileged_multi_ip():
    return _signin_query("""
SELECT
    u.UserId,
    u.Username,
    u.PeopleId,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), u.Username) AS DisplayName,
    COUNT(DISTINCT a.ClientIp) AS UniqueIps,
    COUNT(*) AS LoginCount,
    MAX(a.ActivityDate) AS LastSeen,
    STUFF((
        SELECT ', ' + x.ClientIp
        FROM (
            SELECT DISTINCT a2.ClientIp
            FROM dbo.ActivityLog a2
            WHERE a2.UserId = u.UserId
              AND a2.ActivityDate >= DATEADD(hour, -72, GETDATE())
              AND a2.Activity LIKE 'User % logged in'
              AND ISNULL(a2.ClientIp, '') <> ''
        ) x
        ORDER BY x.ClientIp
        FOR XML PATH(''), TYPE
    ).value('.', 'nvarchar(max)'), 1, 2, '') AS IpList
FROM dbo.Users u
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
INNER JOIN dbo.ActivityLog a ON a.UserId = u.UserId
WHERE a.ActivityDate >= DATEADD(hour, -72, GETDATE())
  AND a.Activity LIKE 'User % logged in'
  AND EXISTS (
        SELECT 1
        FROM dbo.UserRole ur
        INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
        WHERE ur.UserId = u.UserId
          AND r.RoleName IN ({{IN}})
      )
GROUP BY u.UserId, u.Username, u.PeopleId,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), u.Username)
HAVING COUNT(DISTINCT a.ClientIp) > 1
ORDER BY COUNT(DISTINCT a.ClientIp) DESC, u.Username
""")


def _signin_bundle():
    invalid_n, mobile_n, reset_n = _signin_counts()
    return {
        'invalid': invalid_n,
        'mobile': mobile_n,
        'resets': reset_n,
        'recent': _signin_recent(),
        'priv_fail': _privileged_signin_failures(),
        'multi_ip': _privileged_multi_ip(),
    }


def _activity_kind(text):
    activity = _s(text)
    if activity.startswith('Invalid log in'):
        return 'Invalid sign-in'
    if activity.startswith('Mobile: Failed password'):
        return 'Mobile failed password'
    if activity.startswith('ForgotPassword'):
        return 'Password reset'
    return 'Sign-in'


def _kpi(label, value, subtitle, tab, tone):
    html = '<button type="button" class="so-kpi ' + tone + '" onclick="soTab(\'' + tab + '\')">'
    html += '<div class="so-kpi-label">' + _html(label) + '</div>'
    html += '<div class="so-kpi-value">' + str(int(value)) + '</div>'
    html += '<div class="so-kpi-sub">' + subtitle + '</div>'
    html += '</button>'
    return html


def _home_kpis(data, items):
    sign = data['signin']
    flagged = 0
    for row in data['privileged']:
        if _login_flags(row):
            flagged += 1
    failed = sign['invalid'] + sign['mobile']
    if items:
        review_tone = 'bad'
        review_sub = 'Items below need a look'
    else:
        review_tone = 'ok'
        review_sub = 'Nothing is flagged'
    if flagged:
        priv_tone = 'warn'
        priv_sub = _n(flagged, 'login is flagged', 'logins are flagged')
    else:
        priv_tone = 'ok'
        priv_sub = 'None flagged'
    if sign['priv_fail']:
        fail_tone = 'bad'
    elif failed:
        fail_tone = 'warn'
    else:
        fail_tone = 'ok'
    if sign['multi_ip']:
        ip_tone = 'bad'
    else:
        ip_tone = 'ok'
    html = '<div class="so-kpis">'
    html += _kpi('Needs review', len(items), review_sub, 'home', review_tone)
    html += _kpi('Privileged logins', len(data['privileged']), priv_sub, 'privileged', priv_tone)
    html += _kpi('Failed sign-ins', failed, 'Invalid and mobile, 72 hours', 'signin', fail_tone)
    html += _kpi('More than one address', len(sign['multi_ip']), 'Privileged logins, 72 hours', 'signin', ip_tone)
    html += '</div>'
    return html


def _open_register_links():
    # Personal registration links store org id, people id, and queue id.
    # The people id is the second value. RSVP and other links are left out.
    # The link id is returned so an admin can find the row. It is not a URL.
    return _signin_query("""
SELECT TOP 200
    CAST(ot.Id AS varchar(36)) AS LinkId,
    CASE WHEN ot.Expires IS NULL THEN 1 ELSE 0 END AS NoExpiry,
    ot.Expires,
    CASE
        WHEN LOWER(ot.querystring) LIKE '%,%,%,supportlink%' THEN 'Support'
        ELSE 'Registration'
    END AS LinkKind,
    o.OrganizationId,
    o.OrganizationName,
    u.UserId,
    u.PeopleId,
    u.Username,
    COALESCE(NULLIF(LTRIM(RTRIM(p.Name2)), ''), u.Username) AS DisplayName
FROM dbo.OneTimeLinks ot
CROSS APPLY (
    SELECT CHARINDEX(',', ot.querystring) AS C1
) c1
CROSS APPLY (
    SELECT CHARINDEX(',', ot.querystring, c1.C1 + 1) AS C2
) c2
CROSS APPLY (
    SELECT
        SUBSTRING(ot.querystring, 1, c1.C1 - 1) AS OrgToken,
        SUBSTRING(ot.querystring, c1.C1 + 1, c2.C2 - c1.C1 - 1) AS PeopleToken
) parts
INNER JOIN dbo.Users u
    ON parts.PeopleToken NOT LIKE '%[^0-9]%'
   AND parts.PeopleToken <> ''
   AND u.PeopleId = CAST(parts.PeopleToken AS int)
LEFT JOIN dbo.People p ON p.PeopleId = u.PeopleId
LEFT JOIN dbo.Organizations o
    ON parts.OrgToken NOT LIKE '%[^0-9]%'
   AND parts.OrgToken <> ''
   AND o.OrganizationId = CAST(parts.OrgToken AS int)
WHERE ISNULL(ot.Used, 0) = 0
  AND (ot.Expires IS NULL OR ot.Expires > GETDATE())
  AND c1.C1 > 0
  AND c2.C2 > c1.C1
  AND (
        ot.querystring NOT LIKE '%,%,%,%'
        OR LOWER(ot.querystring) LIKE '%,%,%,registerlink%'
        OR LOWER(ot.querystring) LIKE '%,%,%,supportlink%'
      )
  AND EXISTS (
        SELECT 1
        FROM dbo.UserRole ur
        INNER JOIN dbo.Roles r ON r.RoleId = ur.RoleId
        WHERE ur.UserId = u.UserId
          AND r.RoleName IN ({{IN}})
      )
ORDER BY
    CASE WHEN ot.Expires IS NULL THEN 0 ELSE 1 END,
    ot.Expires,
    u.Username
""")


def _register_section(rows):
    html = '<div class="so-card" id="register"><h2>Registration links</h2>'
    html += '<p class="so-meta">A personal registration link signs the clicker in as the person the email was sent to, when that person has a login. '
    html += 'No password is asked, and two-factor is not challenged. '
    html += 'A different email typed on the registration form does not change the email on the profile.</p>'
    html += '<p class="so-meta">In mail people will forward, use the public registration address. '
    html += 'Keep the personal link for a message that person should not forward. '
    html += 'If one of these links was forwarded, reset that password from the person record, on the User Account tab. '
    html += 'This page does not open the link, does not mark it used, and does not change the password.</p>'
    html += '<p class="so-meta">The list is open links for a privileged login. '
    html += 'Open means not marked used, and not past an expiration date. '
    html += 'A link with no expiration stays valid until that registration is completed. '
    html += 'Any person with a login has the same exposure. This list is the privileged accounts.</p>'
    if not rows:
        html += '<p class="so-meta">No open registration link currently signs someone in as a privileged login.</p></div>'
        return html
    html += '<p class="so-meta">' + _n(len(rows), 'open link can sign someone in as a privileged login.', 'open links can sign someone in as a privileged login.')
    if len(rows) >= 200:
        html += ' Showing the first 200.'
    html += ' The link id finds the row. Do not send it to anyone.</p>'
    html += _filter_box('so-register')
    html += '<div class="so-table-wrap"><table class="so" id="so-register"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>Involvement</th><th>Kind</th><th>Expires</th><th>Link id</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        org_id = _i(_row(row, 'OrganizationId'), 0)
        org_name = _s(_row(row, 'OrganizationName'))
        if org_id > 0 and org_name:
            org_cell = _ext('/Org/' + str(org_id), _html(org_name))
        elif org_id > 0:
            org_cell = _ext('/Org/' + str(org_id), 'Involvement ' + str(org_id))
        else:
            org_cell = '<span class="so-muted">Not stored</span>'
        if _i(_row(row, 'NoExpiry'), 0) == 1:
            expires = '<span class="so-pill warn">No expiration</span>'
        else:
            expires = _html(_when(_row(row, 'Expires')))
        kind = _s(_row(row, 'LinkKind'))
        link_id = _s(_row(row, 'LinkId'))
        html += '<tr data-name="' + _filter_attr(row) + ' ' + _html(org_name) + ' ' + _html(kind) + '">'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + org_cell + '</td>'
        html += '<td>' + _html(kind) + '</td>'
        html += '<td>' + expires + '</td>'
        html += '<td><code class="so">' + _html(link_id) + '</code></td></tr>'
    html += '</tbody></table></div></div>'
    return html


def _signin_section(sign):
    failed = sign['invalid'] + sign['mobile']
    html = '<div class="so-kpis">'
    html += '<button type="button" class="so-kpi' + (' bad' if sign['invalid'] else ' ok') + '" onclick="soSignFilter(\'invalid\')">'
    html += '<div class="so-kpi-label">Invalid sign-ins</div>'
    html += '<div class="so-kpi-value">' + str(sign['invalid']) + '</div>'
    html += '<div class="so-kpi-sub">Web sign-in rejected, 72 hours</div></button>'
    html += '<div class="so-kpi' + (' bad' if sign['mobile'] else ' ok') + '">'
    html += '<div class="so-kpi-label">Mobile failed passwords</div>'
    html += '<div class="so-kpi-value">' + str(sign['mobile']) + '</div>'
    html += '<div class="so-kpi-sub">Mobile and check-in, 72 hours</div></div>'
    html += '<button type="button" class="so-kpi' + (' warn' if sign['resets'] else ' ok') + '" onclick="soSignFilter(\'reset\')">'
    html += '<div class="so-kpi-label">Password resets</div>'
    html += '<div class="so-kpi-value">' + str(sign['resets']) + '</div>'
    html += '<div class="so-kpi-sub">Reset requests, including ones that were sent</div></button>'
    html += '</div>'
    html += '<div class="so-card" id="signin"><h2>Sign-in activity</h2>'
    html += '<p class="so-meta">The last 72 hours from the activity log. '
    html += 'Invalid sign-ins and mobile failed passwords do not store a user id, so a privileged match uses the username in the text. '
    html += 'Password resets are counted on their own. A reset is not a failed password. '
    html += 'This page does not unlock an account and does not block an address. '
    html += 'Lockout after repeated failures is in web.config and is not changed here.</p>'
    html += '<div class="so-sign-filters">'
    html += '<button type="button" class="so-sign-filter on" data-kind="all" onclick="soSignFilter(\'all\')">All activity</button>'
    html += '<button type="button" class="so-sign-filter" data-kind="invalid" onclick="soSignFilter(\'invalid\')">Invalid sign-ins</button>'
    html += '<button type="button" class="so-sign-filter" data-kind="reset" onclick="soSignFilter(\'reset\')">Password resets</button>'
    html += '</div>'
    html += '<p class="so-meta">Invalid sign-ins includes mobile failed passwords. Password resets are listed on their own.</p>'
    html += '<div class="so-sign-block" data-show="failed">'
    html += '<h3>Privileged logins with a failed sign-in</h3>'
    if not sign['priv_fail']:
        html += '<p class="so-meta">No privileged login had an invalid sign-in or a mobile failed password in the last 72 hours.</p>'
    else:
        html += '<div class="so-table-wrap"><table class="so"><thead><tr>'
        html += '<th>Name</th><th>Username</th><th>Failures</th><th>Last failure</th>'
        html += '</tr></thead><tbody>'
        for row in sign['priv_fail']:
            html += '<tr class="so-flag">'
            html += '<td>' + _name_cell(row) + '</td>'
            html += '<td>' + _html(_row(row, 'Username')) + '</td>'
            html += '<td>' + str(_i(_row(row, 'Failures'), 0)) + '</td>'
            html += '<td>' + _html(_when(_row(row, 'LastFailure'))) + '</td></tr>'
        html += '</tbody></table></div>'
    html += '</div>'
    html += '<div class="so-sign-block" data-show="all">'
    html += '<h3>Privileged logins from more than one address</h3>'
    html += '<p class="so-meta">Successful sign-ins only. A phone and an office computer will appear here, so this is a review list.</p>'
    if not sign['multi_ip']:
        html += '<p class="so-meta">No privileged login signed in from more than one address in the last 72 hours.</p>'
    else:
        html += '<div class="so-table-wrap"><table class="so"><thead><tr>'
        html += '<th>Name</th><th>Username</th><th>Addresses</th><th>Sign-ins</th><th>Client addresses</th><th>Last sign-in</th>'
        html += '</tr></thead><tbody>'
        for row in sign['multi_ip']:
            html += '<tr>'
            html += '<td>' + _name_cell(row) + '</td>'
            html += '<td>' + _html(_row(row, 'Username')) + '</td>'
            html += '<td>' + str(_i(_row(row, 'UniqueIps'), 0)) + '</td>'
            html += '<td>' + str(_i(_row(row, 'LoginCount'), 0)) + '</td>'
            html += '<td class="so-activity">' + _html(_row(row, 'IpList')) + '</td>'
            html += '<td>' + _html(_when(_row(row, 'LastSeen'))) + '</td></tr>'
        html += '</tbody></table></div>'
    html += '</div>'
    html += '<div class="so-sign-block" data-show="always">'
    html += '<h3>Recent activity</h3>'
    html += '<p class="so-meta">' + _n(failed, 'failed sign-in', 'failed sign-ins')
    html += ' and ' + _n(sign['resets'], 'password reset', 'password resets')
    html += ' in 72 hours. The list shows the latest 100.</p>'
    if not sign['recent']:
        html += '<p class="so-meta">No invalid sign-ins, mobile failed passwords, or password resets in the last 72 hours.</p>'
    else:
        html += _filter_box('so-signin')
        html += '<div class="so-table-wrap"><table class="so" id="so-signin"><thead><tr>'
        html += '<th>When</th><th>Kind</th><th>Activity</th><th>Login</th><th>Address</th>'
        html += '</tr></thead><tbody>'
        for row in sign['recent']:
            kind = _activity_kind(_row(row, 'Activity'))
            kind_key = 'invalid'
            if kind == 'Mobile failed password':
                kind_key = 'mobile'
            elif kind == 'Password reset':
                kind_key = 'reset'
            username = _s(_row(row, 'Username'))
            ip = _s(_row(row, 'ClientIp'))
            pid = _i(_row(row, 'PeopleId'), 0)
            pill = 'bad'
            if kind == 'Password reset':
                pill = 'warn'
            html += '<tr data-kind="' + kind_key + '" data-name="' + _html(' '.join([kind, username, ip, _s(_row(row, 'Activity'))])) + '">'
            html += '<td>' + _html(_when(_row(row, 'ActivityDate'))) + '</td>'
            html += '<td><span class="so-pill ' + pill + '">' + _html(kind) + '</span></td>'
            html += '<td class="so-activity">' + _html(_row(row, 'Activity')) + '</td>'
            html += '<td>' + (_html(username) if username else '<span class="so-muted">Not stored</span>')
            if pid > 0:
                html += '<div class="so-sub">' + _ext('/Person2/' + str(pid), 'Person ' + str(pid)) + '</div>'
            html += '</td>'
            html += '<td>' + (_html(ip) if ip else '<span class="so-muted">None</span>') + '</td></tr>'
        html += '</tbody></table></div>'
    html += '</div>'
    html += '</div>'
    return html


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
        'pat_activity': _pat_activity(),
        'batch_present': present,
        'batch_value': batch_value,
        'batch_users': batch_users,
        'signin': _signin_bundle(),
        'register': _open_register_links(),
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
    sign = data['signin']
    if sign['priv_fail']:
        items.append(('signin', _n(len(sign['priv_fail']), 'privileged login had a failed sign-in in 72 hours.', 'privileged logins had a failed sign-in in 72 hours.')))
    if sign['multi_ip']:
        items.append(('signin', _n(len(sign['multi_ip']), 'privileged login signed in from more than one address in 72 hours.', 'privileged logins signed in from more than one address in 72 hours.')))
    if data['register']:
        items.append(('register', _n(len(data['register']), 'open registration link can sign someone in as a privileged login.', 'open registration links can sign someone in as a privileged login.')))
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
        html += _filter_box('so-content')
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


def _token_section(rows, activity):
    open_ended = _token_open_ended(rows)
    html = '<div class="so-card" id="tokens"><h2>Access tokens (' + str(len(rows)) + ')</h2>'
    html += '<p class="so-meta">Count of UserTokens rows with no expiration, or an expiration still in the future. '
    html += 'Rows that already expired are omitted. The token value is not shown. '
    html += str(open_ended) + ' of these have no expiration.</p>'
    if not rows:
        html += '<p class="so-meta">No open access tokens.</p>'
    else:
        html += '<div class="so-table-wrap"><table class="so"><thead><tr>'
        html += '<th>Name</th><th>Username</th><th>Created</th><th>Expiration</th>'
        html += '</tr></thead><tbody>'
        for row in rows:
            uid = _i(_row(row, 'UserId'), 0)
            username = _html(_row(row, 'Username'))
            if not _s(_row(row, 'Username')):
                username = '<span class="so-muted">Unknown login</span>'
            elif uid > 0:
                username = '<a href="' + _link_person(uid) + '">' + username + '</a>'
            name = _s(_row(row, 'Name'))
            name_cell = _html(name) if name else '<span class="so-muted">Unnamed</span>'
            if _i(_row(row, 'SearchBuilder'), 0) == 1:
                name_cell += ' <span class="so-pill call">Search Builder</span>'
            html += '<tr>'
            html += '<td>' + name_cell + '</td>'
            html += '<td>' + username + '</td>'
            created = _when(_row(row, 'CreatedDate'))
            html += '<td>' + (_html(created) if created else '<span class="so-muted">None</span>') + '</td>'
            if _row(row, 'Expiration') is None:
                html += '<td>None <span class="so-pill bad">No expiration</span></td>'
            else:
                html += '<td>' + _html(_when(_row(row, 'Expiration'))) + '</td>'
            html += '</tr>'
        html += '</tbody></table></div>'
    html += '<h3>PAT activity</h3>'
    html += '<p class="so-meta">The last 90 days from the activity log. '
    html += 'TouchPoint records a personal access token when it is created or deleted, and when AI Search Builder issues its hidden token. '
    html += 'Using a token does not write an activity row, so this list is not a record of API calls. '
    html += 'The token value is not shown. A delete entry stores a masked token, and that mask is removed here. '
    html += 'The list shows the latest 100.</p>'
    if not activity:
        html += '<p class="so-meta">No PAT activity in the last 90 days.</p></div>'
        return html
    html += _filter_box('so-pat')
    html += '<div class="so-table-wrap"><table class="so" id="so-pat"><thead><tr>'
    html += '<th>When</th><th>Kind</th><th>Activity</th><th>Login</th><th>Address</th>'
    html += '</tr></thead><tbody>'
    for row in activity:
        kind = _pat_kind(_row(row, 'Activity'))
        shown = _pat_activity_display(_row(row, 'Activity'))
        username = _s(_row(row, 'Username'))
        ip = _s(_row(row, 'ClientIp'))
        pill = 'warn'
        if kind == 'Deleted':
            pill = 'bad'
        elif kind == 'Created':
            pill = 'call'
        html += '<tr data-name="' + _html(' '.join([kind, username, ip, shown])) + '">'
        html += '<td>' + _html(_when(_row(row, 'ActivityDate'))) + '</td>'
        html += '<td><span class="so-pill ' + pill + '">' + _html(kind) + '</span></td>'
        html += '<td class="so-activity">' + _html(shown) + '</td>'
        html += '<td>' + (_html(username) if username else '<span class="so-muted">Not stored</span>') + '</td>'
        html += '<td>' + (_html(ip) if ip else '<span class="so-muted">None</span>') + '</td></tr>'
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


def _like_piece(text):
    # Keep % and _ as literal characters inside a LIKE pattern.
    piece = _s(text)
    piece = piece.replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')
    return piece


def _json_text(val):
    if val is None:
        return ''
    try:
        if isinstance(val, unicode):
            return val.encode('utf-8')
    except:
        pass
    try:
        return str(val)
    except:
        return ''


def _json_quote(val):
    text = _json_text(val)
    text = text.replace('\\', '\\\\').replace('"', '\\"')
    text = text.replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
    return '"' + text + '"'


def _json_dump(obj):
    if obj is None:
        return 'null'
    if obj is True or obj is False:
        if obj:
            return 'true'
        return 'false'
    if isinstance(obj, (int, long)):
        return str(int(obj))
    if isinstance(obj, dict):
        parts = []
        for key in obj:
            parts.append(_json_quote(key) + ':' + _json_dump(obj[key]))
        return '{' + ','.join(parts) + '}'
    if isinstance(obj, (list, tuple)):
        parts = []
        for item in obj:
            parts.append(_json_dump(item))
        return '[' + ','.join(parts) + ']'
    return _json_quote(obj)


def _json_out(obj):
    print _json_dump(obj)


def _search_involvements(term):
    # Active involvements sort first. A typed id matches that involvement exactly.
    text = _s(term)
    if len(text) < 2:
        return []
    if len(text) > 80:
        text = text[:80]
    sql = """
SELECT TOP 25
    o.OrganizationId,
    o.OrganizationName,
    ISNULL(d.Name, '') AS DivisionName,
    ISNULL(p.Name, '') AS ProgramName,
    CASE WHEN o.OrganizationStatusId = 30 THEN 1 ELSE 0 END AS IsActive
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON d.Id = o.DivisionId
LEFT JOIN dbo.Program p ON p.Id = d.ProgId
WHERE o.OrganizationName LIKE @Like
   OR CAST(o.OrganizationId AS varchar(20)) = @Exact
ORDER BY
    CASE WHEN o.OrganizationStatusId = 30 THEN 0 ELSE 1 END,
    CASE WHEN o.OrganizationName LIKE @Starts THEN 0 ELSE 1 END,
    o.OrganizationName
"""
    rows = _query(sql, [
        ('Like', '%' + _like_piece(text) + '%'),
        ('Starts', _like_piece(text) + '%'),
        ('Exact', text),
    ])
    found = []
    for row in rows:
        found.append({
            'id': _i(_row(row, 'OrganizationId'), 0),
            'name': _s(_row(row, 'OrganizationName')),
            'division': _s(_row(row, 'DivisionName')),
            'program': _s(_row(row, 'ProgramName')),
            'active': _i(_row(row, 'IsActive'), 0),
        })
    return found


def _org_by_id(org_id):
    if org_id <= 0:
        return None
    rows = _query("""
SELECT TOP 1
    o.OrganizationId,
    o.OrganizationName,
    o.OrganizationStatusId,
    o.LimitToRole,
    o.LeaderName,
    ISNULL(d.Name, '') AS DivisionName,
    ISNULL(p.Name, '') AS ProgramName
FROM dbo.Organizations o
LEFT JOIN dbo.Division d ON d.Id = o.DivisionId
LEFT JOIN dbo.Program p ON p.Id = d.ProgId
WHERE o.OrganizationId = CAST(@OrgId AS int)
""", [('OrgId', int(org_id))])
    if not rows:
        return None
    return rows[0]


def _role_id_by_name(name):
    text = _s(name)
    if not text:
        return 0
    rows = _query(
        "SELECT TOP 1 RoleId FROM dbo.Roles WHERE RoleName = @RoleName",
        [('RoleName', text)])
    if not rows:
        return 0
    return _i(_row(rows[0], 'RoleId'), 0)


def _involvement_logins(org_id):
    where_sql = """
EXISTS (
    SELECT 1
    FROM dbo.OrganizationMembers om
    INNER JOIN dbo.Users uu ON uu.PeopleId = om.PeopleId
    WHERE uu.UserId = u.UserId
      AND om.OrganizationId = CAST(@OrgId AS int)
      AND om.InactiveDate IS NULL
      AND ISNULL(om.Pending, 0) = 0
)
"""
    return _login_rows(where_sql, [('OrgId', int(org_id))], 'u.Username', 500)


def _involvement_member_meta(org_id):
    rows = _query("""
SELECT
    u.UserId,
    mt.Description AS MemberType,
    CASE WHEN ISNULL(mt.AttendanceTypeId, 0) = 10 THEN 1 ELSE 0 END AS IsLeader
FROM dbo.OrganizationMembers om
INNER JOIN dbo.Users u ON u.PeopleId = om.PeopleId
LEFT JOIN dbo.MemberType mt ON mt.Id = om.MemberTypeId
WHERE om.OrganizationId = CAST(@OrgId AS int)
  AND om.InactiveDate IS NULL
  AND ISNULL(om.Pending, 0) = 0
""", [('OrgId', int(org_id))])
    found = {}
    for row in rows:
        found[_i(_row(row, 'UserId'), 0)] = row
    return found


def _members_without_login(org_id):
    rows = _query("""
SELECT COUNT(*) AS MemberCount
FROM dbo.OrganizationMembers om
WHERE om.OrganizationId = CAST(@OrgId AS int)
  AND om.InactiveDate IS NULL
  AND ISNULL(om.Pending, 0) = 0
  AND NOT EXISTS (
      SELECT 1 FROM dbo.Users u WHERE u.PeopleId = om.PeopleId
  )
""", [('OrgId', int(org_id))])
    if not rows:
        return 0
    return _i(_row(rows[0], 'MemberCount'), 0)


def _involvement_section(shell_only=False):
    org_id = 0 if shell_only else _i(_form_val('orgid'), 0)
    chosen = ''
    html = '<div class="so-card" id="involvement"><h2>Lookup by involvement</h2>'
    html += '<p class="so-meta">Type at least 2 characters. Matches appear as you type. '
    html += 'Click a result to list current members who have a login, and the privileged roles on those logins. '
    html += 'Pending and inactive members are left out. This does not change the involvement.</p>'
    html += '<div class="so-search" id="so-org-wrap">'
    html += '<label for="so-org-search">Involvement</label><br />'
    if org_id > 0:
        org = _org_by_id(org_id)
        if org is not None:
            chosen = _s(_row(org, 'OrganizationName'))
    else:
        org = None
    html += '<input id="so-org-search" type="text" autocomplete="off" '
    html += 'placeholder="Type at least 2 characters" value="' + _html(chosen) + '" />'
    html += '<div id="so-org-results" class="so-results" onclick="soOrgClick(event)"></div>'
    html += '</div>'
    html += '<form id="so-org-form" method="get" action="' + SCRIPT_PATH + '">'
    html += '<input type="hidden" name="tab" value="involvement" />'
    html += '<input type="hidden" name="orgid" id="so-org-id" value="" />'
    html += '</form>'
    if org_id <= 0:
        html += '</div>'
        return html
    if org is None:
        html += '<p class="so-meta">That involvement does not exist.</p></div>'
        return html
    name = _s(_row(org, 'OrganizationName'))
    program = _s(_row(org, 'ProgramName'))
    division = _s(_row(org, 'DivisionName'))
    limit_role = _s(_row(org, 'LimitToRole'))
    leader = _s(_row(org, 'LeaderName'))
    active = _i(_row(org, 'OrganizationStatusId'), 0) == 30
    html += '<h3>' + _ext('/Org/' + str(org_id), _html(name)) + '</h3>'
    html += '<p class="so-meta">Involvement id ' + str(org_id)
    if program:
        html += ' &middot; ' + _html(program)
    if division:
        html += ' &middot; ' + _html(division)
    if active:
        html += ' &middot; Active'
    else:
        html += ' &middot; Not active'
    html += '</p>'
    if limit_role:
        role_id = _role_id_by_name(limit_role)
        html += '<p class="so-meta">Only the role '
        if role_id > 0:
            html += _role_anchor(role_id, limit_role)
        else:
            html += _html(limit_role)
        html += ' can open this involvement.</p>'
    else:
        html += '<p class="so-meta">No role limit is stored on this involvement.</p>'
    if leader:
        html += '<p class="so-meta">Listed leader: ' + _html(leader) + '.</p>'
    missing = _members_without_login(org_id)
    html += '<p class="so-meta">' + _n(missing, 'current member has no login.', 'current members have no login.') + '</p>'
    rows = _involvement_logins(org_id)
    meta = _involvement_member_meta(org_id)

    def _member_key(row):
        uid = _i(_row(row, 'UserId'), 0)
        info = meta.get(uid)
        is_leader = 0
        if info is not None and _i(_row(info, 'IsLeader'), 0) == 1:
            is_leader = 1
        privileged = 0
        if _s(_row(row, 'PrivilegedRoles')):
            privileged = 1
        return (-is_leader, -privileged, _s(_row(row, 'DisplayName')).lower(), _s(_row(row, 'Username')).lower())

    rows.sort(key=_member_key)
    if not rows:
        html += '<p class="so-meta">No current member has a login.</p></div>'
        return html
    html += '<p class="so-meta">' + _n(len(rows), 'login belongs to a current member.', 'logins belong to current members.')
    if len(rows) >= 500:
        html += ' Showing the first 500.'
    html += ' Leaders are member types whose attendance type is leader.</p>'
    html += _filter_box('so-org-members')
    html += '<div class="so-table-wrap"><table class="so so-wide" id="so-org-members"><thead><tr>'
    html += '<th>Name</th><th>Username</th><th>Member type</th><th>Roles held</th><th>Last login</th><th>Flags</th>'
    html += '</tr></thead><tbody>'
    for row in rows:
        uid = _i(_row(row, 'UserId'), 0)
        info = meta.get(uid)
        member_type = ''
        is_leader = False
        if info is not None:
            member_type = _s(_row(info, 'MemberType'))
            is_leader = _i(_row(info, 'IsLeader'), 0) == 1
        flags = _login_flags(row)
        klass = ''
        if flags:
            klass = ' class="bad"'
        html += '<tr' + klass + ' data-name="' + _filter_attr(row) + ' ' + _html(member_type) + '">'
        html += '<td>' + _name_cell(row) + '</td>'
        html += '<td>' + _html(_row(row, 'Username')) + '</td>'
        html += '<td>' + _html(member_type)
        if is_leader:
            html += ' <span class="so-pill call">Leader</span>'
        html += '</td>'
        html += '<td>' + _role_links(_row(row, 'PrivilegedRoles')) + '</td>'
        html += '<td>' + _login_when(row) + '</td>'
        html += '<td>' + _flags_cell(flags) + '</td></tr>'
    html += '</tbody></table></div></div>'
    return html


def _ajax():
    if not _is_admin():
        _json_out({'error': 'Admin role is required.'})
        return
    action = _form_val('action')
    if action != 'searchinvolvement':
        _json_out({'error': 'Unknown search.'})
        return
    try:
        _json_out(_search_involvements(_form_val('term')))
    except Exception, ex:
        _json_out({'error': 'Search failed.'})


def _home_page():
    data = _load_home()
    batch_name = ''
    if data['batch_present']:
        batch_name = data['batch_value']
    items = _findings(data)
    html = _tab_bar()
    html += _panel('home', _home_kpis(data, items) + _finding_list(items))
    html += _panel('involvement', _involvement_section())
    html += _panel('access', _access_view(
        _privileged_section(data['privileged']),
        _signin_section(data['signin']),
        _twofactor_section(data['privileged'], data['settings']),
        _stale_section(data['privileged'], batch_name),
    ))
    html += _panel('register', _register_section(data['register']))
    html += _panel('policy', _policy_section(data['policy']))
    html += _panel('hygiene', _hygiene_section(data['dupes'], data['orphans'], data['privileged'], batch_name))
    html += _panel('content', _content_section(data['content'], data['editors']))
    html += _panel('tokens', _token_section(data['tokens'], data['pat_activity']))
    html += _panel('batch', _batch_section(data))
    return html


def _tab_bar():
    html = '<div class="so-tabs-bar"><div class="so-tabs">'
    for key, label in TABS:
        klass = 'so-tab'
        if key == CURRENT_TAB:
            klass += ' on'
        html += '<button type="button" class="' + klass + '" id="so-tab-' + key + '" onclick="soTab(\'' + key + '\')">'
        html += _html(label) + '</button>'
    html += '</div></div>'
    return html


def _access_subnav():
    html = '<div class="so-subtabs">'
    first = True
    for key, label in ACCESS_SECTIONS:
        klass = 'so-subtab on' if first else 'so-subtab'
        first = False
        html += '<button type="button" class="' + klass + '" id="so-subtab-' + key + '" onclick="soTab(\'' + key + '\')">'
        html += _html(label) + '</button>'
    html += '</div>'
    return html


def _access_panel(key, inner):
    klass = 'so-access-panel on' if key == 'privileged' else 'so-access-panel'
    return '<div class="' + klass + '" id="so-panel-' + key + '">' + inner + '</div>'


def _access_view(privileged_html, signin_html, twofactor_html, stale_html):
    html = _access_subnav()
    html += _access_panel('privileged', privileged_html)
    html += _access_panel('signin', signin_html)
    html += _access_panel('twofactor', twofactor_html)
    html += _access_panel('stale', stale_html)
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
    html += _script('home', 0, 0, 0)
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


def _as_findings(pairs):
    found = []
    for tab, text in pairs:
        found.append({'tab': tab, 'text': text})
    return found


def _emit(html, findings=None, kpi=None):
    payload = {'html': html or '', 'findings': findings or []}
    if kpi:
        payload['kpi'] = kpi
    _json_out(payload)


def _placeholder(label):
    return '<p class="so-meta">Loading ' + _html(label) + '...</p>'


def _home_shell():
    html = '<div class="so-kpis">'
    html += '<button type="button" class="so-kpi" id="so-kpi-review" data-label="Needs review" onclick="soTab(\'home\')">'
    html += '<div class="so-kpi-label">Needs review</div><div class="so-kpi-value">...</div><div class="so-kpi-sub">Checking</div></button>'
    html += '<button type="button" class="so-kpi" id="so-kpi-priv" data-label="Privileged logins" onclick="soTab(\'privileged\')">'
    html += '<div class="so-kpi-label">Privileged logins</div><div class="so-kpi-value">...</div><div class="so-kpi-sub">Checking</div></button>'
    html += '<button type="button" class="so-kpi" id="so-kpi-fail" data-label="Failed sign-ins" onclick="soTab(\'signin\')">'
    html += '<div class="so-kpi-label">Failed sign-ins</div><div class="so-kpi-value">...</div><div class="so-kpi-sub">Checking</div></button>'
    html += '<button type="button" class="so-kpi" id="so-kpi-ip" data-label="More than one address" onclick="soTab(\'signin\')">'
    html += '<div class="so-kpi-label">More than one address</div><div class="so-kpi-value">...</div><div class="so-kpi-sub">Checking</div></button>'
    html += '</div><div id="so-findings"><p class="so-meta">Loading the checklist...</p></div>'
    return html


def _shell(boot):
    # PAGE-02: no query runs while this HTML is built.
    html = _styles()
    html += '<div class="so-root">'
    html += _head()
    html += '<div id="so-notices"></div>'
    if boot == 'role' or boot == 'person':
        html += '<div id="so-drill"><p class="so-meta">Loading...</p></div>'
    else:
        html += _tab_bar()
        html += _panel('home', _home_shell())
        html += _panel('involvement', _involvement_section(True))
        html += _panel('access', _access_view(
            _placeholder('Privileged logins'),
            _placeholder('Sign-in activity'),
            _placeholder('Two-factor'),
            _placeholder('Stale logins'),
        ))
        for key, label in TABS:
            if key == 'home' or key == 'involvement' or key == 'access':
                continue
            html += _panel(key, _placeholder(label))
    html += '</div>'
    script = _script(boot, _requested_role_id(), _requested_user_id(), _i(_form_val('orgid'), 0))
    return html, script


def _batch_pack():
    settings = _settings()
    present, batch_value = _setting_get(settings, 'MorningBatchUsername')
    batch_users = []
    if present and _raw(batch_value).strip():
        batch_users = _group_batch(_batch_rows(batch_value))
    return {
        'settings': settings,
        'batch_present': present,
        'batch_value': batch_value,
        'batch_users': batch_users,
    }


def tile_privileged():
    rows = _privileged_logins()
    counts = _flag_counts(rows)
    pairs = []
    if counts['locked']:
        pairs.append(('privileged', _n(counts['locked'], 'privileged login is locked.', 'privileged logins are locked.')))
    if counts['unapproved']:
        pairs.append(('privileged', _n(counts['unapproved'], 'privileged login is not approved.', 'privileged logins are not approved.')))
    if counts['must']:
        pairs.append(('privileged', _n(counts['must'], 'privileged login must change its password.', 'privileged logins must change their password.')))
    if counts['mfa']:
        pairs.append(('twofactor', _n(counts['mfa'], 'privileged login has two-factor off.', 'privileged logins have two-factor off.')))
    if counts['stale']:
        pairs.append(('stale', _n(counts['stale'], 'privileged login has no login in 90 days.', 'privileged logins have no login in 90 days.')))
    flagged = 0
    for row in rows:
        if _login_flags(row):
            flagged += 1
    _emit(_privileged_section(rows), _as_findings(pairs), {'logins': len(rows), 'flagged': flagged})


def tile_register():
    rows = _open_register_links()
    pairs = []
    if rows:
        pairs.append(('register', _n(len(rows), 'open registration link can sign someone in as a privileged login.', 'open registration links can sign someone in as a privileged login.')))
    _emit(_register_section(rows), _as_findings(pairs))


def tile_signin():
    sign = _signin_bundle()
    pairs = []
    if sign['priv_fail']:
        pairs.append(('signin', _n(len(sign['priv_fail']), 'privileged login had a failed sign-in in 72 hours.', 'privileged logins had a failed sign-in in 72 hours.')))
    if sign['multi_ip']:
        pairs.append(('signin', _n(len(sign['multi_ip']), 'privileged login signed in from more than one address in 72 hours.', 'privileged logins signed in from more than one address in 72 hours.')))
    _emit(_signin_section(sign), _as_findings(pairs), {
        'failed': sign['invalid'] + sign['mobile'],
        'multi': len(sign['multi_ip']),
        'privFail': 1 if sign['priv_fail'] else 0,
    })


def tile_stale():
    pack = _batch_pack()
    name = pack['batch_value'] if pack['batch_present'] else ''
    _emit(_stale_section(_privileged_logins(), name))


def tile_twofactor():
    _emit(_twofactor_section(_privileged_logins(), _settings()))


def tile_policy():
    policy = _policy_rows(_settings())
    pairs = []
    for row in policy:
        if not row['ok']:
            pairs.append(('policy', row['detail']))
    _emit(_policy_section(policy), _as_findings(pairs))


def tile_hygiene():
    dupes = _duplicate_logins()
    orphans = _orphan_logins()
    pack = _batch_pack()
    name = pack['batch_value'] if pack['batch_present'] else ''
    pairs = []
    people_n = _people_id_count(dupes)
    if people_n == 1:
        pairs.append(('hygiene', '1 person has more than one login.'))
    elif people_n:
        pairs.append(('hygiene', str(people_n) + ' people have more than one login.'))
    if orphans:
        pairs.append(('hygiene', _n(len(orphans), 'login has no people record.', 'logins have no people record.')))
    _emit(_hygiene_section(dupes, orphans, _privileged_logins(), name), _as_findings(pairs))


def tile_content():
    rows = _special_content()
    editors = _holders('SpecialContentFull')
    sql_n, python_n, ungated = _content_counts(rows)
    pairs = []
    if ungated:
        pairs.append(('content', _n(ungated, 'SQL or Python script is not limited by a roles line.', 'SQL or Python scripts are not limited by a roles line.')))
    _emit(_content_section(rows, editors), _as_findings(pairs))


def tile_tokens():
    rows = _open_tokens()
    open_ended = _token_open_ended(rows)
    pairs = []
    if open_ended:
        pairs.append(('tokens', _n(open_ended, 'access token has no expiration.', 'access tokens have no expiration.')))
    _emit(_token_section(rows, _pat_activity()), _as_findings(pairs))


def tile_batch():
    pack = _batch_pack()
    pairs = []
    if not pack['batch_present']:
        pairs.append(('batch', 'MorningBatchUsername is missing.'))
    elif _raw(pack['batch_value']).strip() == '':
        pairs.append(('batch', 'MorningBatchUsername is blank.'))
    elif not pack['batch_users']:
        pairs.append(('batch', 'MorningBatchUsername is set, and no login has that username.'))
    else:
        called = []
        for user in pack['batch_users']:
            for name in _callout_names(user['roles']):
                if name not in called:
                    called.append(name)
            if not _bit(user['row'], 'IsApproved'):
                pairs.append(('batch', 'The morning batch login ' + _s(_row(user['row'], 'Username')) + ' is not approved.'))
            if _bit(user['row'], 'IsLockedOut'):
                pairs.append(('batch', 'The morning batch login ' + _s(_row(user['row'], 'Username')) + ' is locked.'))
        if called:
            pairs.append(('batch', 'The morning batch login has ' + _join_and(called) + '.'))
    _emit(_batch_section(pack), _as_findings(pairs))


def tile_involvement():
    _emit(_involvement_section())


def tile_role():
    _emit(_role_page(_requested_role_id()))


def tile_person():
    _emit(_person_page(_requested_user_id()))


TILES = {
    'privileged': tile_privileged,
    'signin': tile_signin,
    'register': tile_register,
    'stale': tile_stale,
    'twofactor': tile_twofactor,
    'policy': tile_policy,
    'hygiene': tile_hygiene,
    'content': tile_content,
    'tokens': tile_tokens,
    'batch': tile_batch,
    'involvement': tile_involvement,
    'role': tile_role,
    'person': tile_person,
}


def _run_tile(name):
    fn = TILES.get(name)
    if not fn:
        _json_out({'error': 'unknown tile', 'html': '<p class="so-meta">Unknown section.</p>', 'findings': []})
        return
    try:
        fn()
    except Exception, ex:
        _json_out({'error': 'tile failed', 'html': '<p class="so-meta">This section did not load.</p>', 'findings': []})


model.Header = 'Security overview'
model.Title = 'Security overview'

try:
    _bind_script_path()
    if not _is_admin():
        # SEC-01: before any query, on GET and POST.
        if _is_post():
            print '{"error": "not authorized"}'
        else:
            model.Form = _styles() + '<div class="so-root"><div class="so-note bad">Admin role is required.</div></div>'
    elif _form_val('ajax').lower() == 'true':
        _ajax()
    elif not _is_post():
        _bind_tab()
        view = _view()
        if view == 'role':
            boot = 'role'
        elif view == 'person':
            boot = 'person'
        else:
            boot = 'home'
        model.Form, model.Script = _shell(boot)
    else:
        action = _form_val('action')
        if action == 'notify2fa':
            notice, error = _notify_mfa(_requested_user_id())
            _json_out({'notice': notice, 'error': error, 'tile': 'twofactor'})
        elif action == 'notify2faall':
            notice, error = _notify_mfa_all()
            _json_out({'notice': notice, 'error': error, 'tile': 'twofactor'})
        elif action == 'clear2faoptout':
            notice, error = _clear_mfa_optout(_requested_user_id())
            _json_out({'notice': notice, 'error': error, 'tile': 'twofactor'})
        elif action:
            _json_out({'error': 'This page does not change roles or passwords, and it does not turn two-factor on for someone.'})
        else:
            _run_tile(_form_val('tile'))
except Exception, ex:
    if _is_post():
        print '{"error": "tile failed"}'
    else:
        _show(_error_page(ex))
