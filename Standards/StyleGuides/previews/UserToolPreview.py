#Roles=Admin
# Category: User Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: UserToolPreview.py
# Purpose: Show the User Tool Standard inside TouchPoint's page,
#   using the same PyScriptForm chrome as the Involvement Dashboard.
# Author: Jake Pierson
# Date: 2026-12-16
#
# Install: Special Content -> Python Scripts -> name UserToolPreview
# Run: /PyScriptForm/UserToolPreview
#
# Placeholder content. Nothing is searched or saved.
# Brand colors load from Special Content text FccBrandStyle.

# Built-in palette. Declarations read from Special Content override these.
_BRAND_FALLBACK = (
    '--fcc-black-pearl:#001429;'
    '--fcc-downriver:#012B58;'
    '--fcc-azure:#019CFF;'
    '--fcc-hawkes:#CCEBFF;'
    '--fcc-linen:#F5F4E8;'
    '--fcc-light-gray:#F5F5F5;'
    '--fcc-forest:#005C3B;'
    '--fcc-deep-copper:#801D13;'
    '--fcc-vermillion:#E52300;'
    '--fcc-crusta:#FF7941;'
    '--fcc-white:#ffffff;'
    '--fcc-ink:var(--fcc-black-pearl);'
    '--fcc-header:var(--fcc-downriver, #012B58);'
    '--fcc-link:var(--fcc-azure, #019CFF);'
    '--fcc-fill:var(--fcc-light-gray);'
    '--fcc-chip:var(--fcc-hawkes, #CCEBFF);'
    '--fcc-ok:var(--fcc-forest);'
    '--fcc-alert:var(--fcc-vermillion);'
    '--fcc-warm:var(--fcc-crusta, #FF7941);'
)

def _brand_decls(css):
    decls = []
    i = 0
    n = len(css)
    while i < n:
        j = css.find('--fcc-', i)
        if j < 0:
            break
        k = css.find(';', j)
        if k < 0:
            break
        piece = css[j:k + 1]
        name, _, value = piece.partition(':')
        name = name.strip()
        if (not value) or ('<' in piece) or ('{' in piece) or ('}' in piece) or ('\n' in piece) or ('\r' in piece) or (' ' in name) or ('(' in name):
            i = j + 6
            continue
        decls.append(piece.strip())
        i = k + 1
    return decls

def _brand_css(scope):
    # TouchPoint only applies these variables when they are set on an element
    # the preview actually uses. Reading the text record and re-emitting the
    # declarations on :root and that element is what makes the injection show up.
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    try:
        css = unicode(css).strip()
    except:
        css = str(css).strip()
    extracted = ''.join(_brand_decls(css))
    note = ''
    if not extracted:
        note = '<p class="preview-note">FccBrandStyle was not read from Special Content. This preview is using the built-in palette.</p>'
    tokens = ':root,' + scope + '{' + _BRAND_FALLBACK + extracted + '}'
    raw = ''
    if css and '<' not in css:
        raw = css
    return note + '<style type="text/css">' + tokens + raw + '</style>'

model.Header = 'User Tool Preview'
model.Form = _brand_css('.dashboard-container') + r'''
<style>
.preview-note { font: 13px/1.4 -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif; background: #fff8e8; color: #1e293b; padding: 8px 16px; border-bottom: 1px solid #e2e8f0; margin: 0 0 12px; }
.preview-note a { color: #1e293b; }
.preview-label { font: 12px/1.4 -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: #64748b; margin: 8px 0; }
.dashboard-container { max-width: 1400px; margin: 0 auto; padding: 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
.selector-card, .section, .stat-card { background: white; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
.selector-card { padding: 25px; margin-bottom: 20px; }
.selector-card h2 { margin: 0 0 20px 0; color: #1e293b; font-size: 24px; }
.search-wrap { position: relative; }
.search-row { display: flex; gap: 10px; align-items: stretch; }
.search-row input[type="text"] { flex: 1; min-width: 0; margin: 0; width: 100%; padding: 12px 14px; font-size: 16px; border: 2px solid #e2e8f0; border-radius: 8px; box-sizing: border-box; }
.search-row input[type="text"]:focus { outline: none; border-color: var(--fcc-azure, #019CFF); }
.btn-search { flex-shrink: 0; background: var(--fcc-downriver, #012B58); color: #fff; border: none; border-radius: 8px; padding: 12px 22px; font-size: 16px; font-weight: 600; cursor: pointer; }
.search-results { position: relative; background: white; border: 1px solid #e2e8f0; border-radius: 8px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); margin-top: 4px; }
.search-result-item { padding: 12px 14px; border-bottom: 1px solid #f1f5f9; }
.search-result-item:last-child { border-bottom: none; }
.search-result-item.active { background: #f8fafc; }
.search-result-name { font-weight: 600; color: #1e293b; }
.search-result-meta { font-size: 12px; color: #64748b; margin-top: 2px; }
.search-hint { font-size: 13px; color: #64748b; margin-top: 8px; }
.dashboard-container .dashboard-header { background: linear-gradient(135deg, var(--fcc-downriver, #012B58) 0%, var(--fcc-downriver, #012B58) 25%, var(--fcc-azure, #019CFF) 100%); color: white; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(1, 43, 88, 0.35); overflow: hidden; }
.dashboard-header-graphic { background: #ffffff; text-align: center; padding: 16px 20px; }
.logo-slot { display: inline-block; color: var(--fcc-downriver, #012B58); font-weight: 700; letter-spacing: .12em; border: 1px solid #e2e8f0; border-radius: 8px; padding: 18px 28px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }
.dashboard-header-body { padding: 24px 30px 30px; display: flex; align-items: center; gap: 18px; }
.dashboard-header-badge { flex-shrink: 0; width: 64px; height: 64px; border-radius: 12px; background: rgba(255,255,255,.15); border: 2px solid rgba(255,255,255,.35); color: #fff; font-size: 12px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.dashboard-container .dashboard-header h1 { margin: 0 0 10px 0; font-size: 32px; color: #fff !important; }
.dashboard-container .dashboard-header p { margin: 0; opacity: 0.9; color: #fff; }
.dash-tabs { display: flex; gap: 8px; margin-bottom: 20px; flex-wrap: wrap; }
.dashboard-container .dash-tab, .dashboard-container .dash-tab-refresh { border: 2px solid #e2e8f0; background: white; color: #475569; padding: 10px 18px; border-radius: 8px; font-weight: 600; cursor: pointer; font: inherit; }
.dashboard-container .dash-tab.active { border-color: var(--fcc-downriver, #012B58); background: var(--fcc-downriver, #012B58); color: var(--fcc-linen, #F5F4E8); }
.dash-tab-refresh { margin-left: auto; padding: 10px 14px; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
.stats-grid > :only-child { max-width: 50%; }
.stat-card { padding: 25px; text-align: center; }
.stat-card-clickable { cursor: pointer; border: 2px solid transparent; }
.stat-card-clickable.active { border-color: var(--fcc-downriver, #012B58); background: #eef6ff; }
.stat-value { font-size: 36px; font-weight: bold; color: var(--fcc-downriver, #012B58); margin: 10px 0; }
.stat-label { color: #64748b; font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; }
.stat-drill-hint { font-size: 11px; color: #64748b; margin-top: 4px; }
.section { padding: 25px; margin-bottom: 20px; }
.section-title { font-size: 20px; font-weight: 600; margin: 0 0 20px 0; color: #1e293b; }
.chart-bar { display: flex; align-items: center; margin-bottom: 15px; }
.chart-label { width: 160px; font-size: 14px; color: #475569; }
.chart-bar-container { flex: 1; background: #f1f5f9; height: 30px; border-radius: 6px; overflow: hidden; margin: 0 15px; }
.chart-bar-fill { height: 100%; background: var(--fcc-downriver, #012B58); display: flex; align-items: center; justify-content: flex-end; padding-right: 10px; color: white; font-size: 12px; font-weight: 600; }
.chart-count { width: 60px; text-align: right; font-weight: 600; color: var(--fcc-downriver, #012B58); }
.subgroup-item { display: flex; justify-content: space-between; align-items: center; padding: 12px 15px; background: #f8fafc; margin-bottom: 8px; border-radius: 6px; border-left: 3px solid var(--fcc-azure, #019CFF); }
.subgroup-name { font-weight: 500; color: #1e293b; }
.subgroup-count { background: var(--fcc-downriver, #012B58); color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 600; }
.reg-section { background: var(--fcc-hawkes, #CCEBFF); border: 1px solid #b3d9f5; }
.reg-section, .reg-section .section-title { color: var(--fcc-downriver, #012B58); }
.btn-reg-excel { background: var(--fcc-crusta, #FF7941); color: #fff; border: none; border-radius: 8px; padding: 10px 16px; font-weight: 600; cursor: pointer; }
.grade-gender-filter { border: 2px solid #e2e8f0; background: #fff; color: #334155; border-radius: 999px; padding: 6px 14px; font-size: 13px; font-weight: 600; margin-right: 8px; }
.grade-gender-filter.active { background: var(--fcc-downriver, #012B58); border-color: var(--fcc-downriver, #012B58); color: #fff; }
a.stat-card, a.chart-count, a.subgroup-count { text-decoration: none; color: inherit; }
a.stat-card { display: block; }
.list-actions { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin: 0 0 12px; flex-wrap: wrap; }
.list-actions p { margin: 0; color: #64748b; font-size: 13px; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]::after { content: " ↑"; }
.col-sort[data-dir="desc"]::after { content: " ↓"; }
.btn-tag-add { background: #fff; color: var(--fcc-downriver, #012B58); border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; }
.people-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.people-table th, .people-table td { text-align: left; padding: 8px; border-bottom: 1px solid #e2e8f0; }
.people-table th { color: #475569; font-size: 12px; }
.people-table .num { text-align: right; }
.tag-modal-overlay { display: none; position: fixed; left: 0; top: 0; right: 0; bottom: 0; background: rgba(1,43,88,.45); z-index: 50; align-items: center; justify-content: center; }
.tag-modal-overlay.visible { display: flex; }
.tag-modal { background: #fff; border-radius: 12px; max-width: 420px; width: calc(100% - 32px); overflow: hidden; }
.tag-modal-header { background: var(--fcc-downriver, #012B58); color: #fff; padding: 14px 16px; font-weight: 700; }
.tag-modal-body { padding: 16px; }
.tag-modal-body input { width: 100%; box-sizing: border-box; margin-top: 8px; padding: 8px; border: 1px solid #e2e8f0; border-radius: 8px; }
.tag-modal-footer { display: flex; justify-content: flex-end; gap: 8px; padding: 0 16px 16px; }
.tag-modal-note { font-size: 12px; color: #64748b; margin: 8px 0 0; }
@media (max-width: 720px) {
  .dashboard-container { padding: 10px; }
  .search-row { flex-direction: column; }
  .btn-search { width: 100%; }
  .dashboard-header-body { flex-direction: column; align-items: flex-start; padding: 16px; }
  .dashboard-container .dashboard-header h1 { font-size: 24px; }
  .dash-tab-refresh { margin-left: 0; }
  .stats-grid { grid-template-columns: 1fr; }
  .stats-grid > :only-child { max-width: none; }
  .chart-bar { flex-direction: column; align-items: stretch; }
  .chart-label { width: auto; }
  .chart-bar-container { margin: 6px 0; }
  .chart-count { width: auto; text-align: left; }
  .list-actions { flex-direction: column; align-items: stretch; }
  .btn-tag-add { width: 100%; }
  .people-table { font-size: 12px; }
}
</style>
<p class="preview-note">User tool preview. Placeholder content.
<a href="/PyScriptForm/MetricsDashboardPreview">Metrics dashboard</a> &middot;
<a href="/PyScriptForm/AdminToolPreview">Admin tool</a></p>
<p class="preview-label">Before a subject is open</p>
<div class="dashboard-container">
  <div class="selector-card">
    <h2>Heading 2</h2>
    <div class="search-wrap">
      <div class="search-row">
        <input type="text" value="Search text" />
        <button type="button" class="btn-search">Search</button>
      </div>
      <div class="search-results">
        <div class="search-result-item active">
          <div class="search-result-name">Result title</div>
          <div class="search-result-meta">Result meta</div>
        </div>
        <div class="search-result-item">
          <div class="search-result-name">Result title</div>
          <div class="search-result-meta">Result meta</div>
        </div>
      </div>
      <div class="search-hint">Hint. Lorem ipsum dolor sit amet, consectetur adipiscing elit.</div>
    </div>
  </div>
</div>
<p class="preview-label">After a subject is open</p>
<div class="dashboard-container">
  <div class="dashboard-header">
    <div class="dashboard-header-graphic"><span class="logo-slot">Logo</span></div>
    <div class="dashboard-header-body">
      <div class="dashboard-header-badge">Badge</div>
      <div>
        <h1>Header 1</h1>
        <p>Subtitle. Lorem ipsum dolor sit amet.</p>
      </div>
    </div>
  </div>
  <div class="dash-tabs">
    <button type="button" class="dash-tab active">Tab</button>
    <button type="button" class="dash-tab">Tab</button>
    <button type="button" class="dash-tab">Tab</button>
    <button type="button" class="dash-tab-refresh">Refresh</button>
  </div>
  <div class="stats-grid">
    <a class="stat-card stat-card-clickable active" href="#drill-list">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
      <div class="stat-drill-hint">Hint</div>
    </a>
    <a class="stat-card stat-card-clickable" href="#drill-list">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
    </a>
    <a class="stat-card stat-card-clickable" href="#drill-list">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
    </a>
  </div>
  <div class="section">
    <h2 class="section-title">Heading 2</h2>
    <div class="chart-bar">
      <div class="chart-label">Label</div>
      <div class="chart-bar-container"><div class="chart-bar-fill" style="width:70%">70%</div></div>
      <a class="chart-count" href="#drill-list">00</a>
    </div>
    <div class="chart-bar">
      <div class="chart-label">Label</div>
      <div class="chart-bar-container"><div class="chart-bar-fill" style="width:45%">45%</div></div>
      <a class="chart-count" href="#drill-list">00</a>
    </div>
    <div class="subgroup-item">
      <span class="subgroup-name">Row</span>
      <a class="subgroup-count" href="#drill-list">00</a>
    </div>
    <button type="button" class="grade-gender-filter active">Chip</button>
    <button type="button" class="grade-gender-filter">Chip</button>
    <button type="button" class="grade-gender-filter">Chip</button>
  </div>
  <div class="section reg-section">
    <h2 class="section-title">Heading 2</h2>
    <p>Lorem ipsum dolor sit amet, consectetur adipiscing elit.</p>
    <button type="button" class="btn-reg-excel">Button</button>
  </div>
  <div class="section" id="drill-list">
    <h2 class="section-title">Heading 2</h2>
    <div class="list-actions">
      <p><strong>3</strong> people · click a header to sort</p>
      <button type="button" class="btn-tag-add" data-people-ids="101,102,103" data-tag-suggest="Tag name">Add to Tag</button>
    </div>
    <table class="people-table">
      <thead><tr>
        <th class="col-sort" data-sort="text">Column</th>
        <th class="col-sort" data-sort="text">Column</th>
        <th class="col-sort num" data-sort="num">Number</th>
      </tr></thead>
      <tbody>
        <tr><td>Row C</td><td>Gamma</td><td class="num">30</td></tr>
        <tr><td>Row A</td><td>Alpha</td><td class="num">10</td></tr>
        <tr><td>Row B</td><td>Beta</td><td class="num">20</td></tr>
      </tbody>
    </table>
  </div>
</div>
<div class="tag-modal-overlay" id="tag-modal-overlay">
  <div class="tag-modal">
    <div class="tag-modal-header">Add to Tag</div>
    <div class="tag-modal-body">
      <p id="tag-modal-count"></p>
      <input type="text" id="tag-name-input" value="Tag name" />
      <p class="tag-modal-note">Preview only. Nothing is saved.</p>
    </div>
    <div class="tag-modal-footer">
      <button type="button" class="grade-gender-filter" id="btn-tag-cancel">Cancel</button>
      <button type="button" class="btn-search" id="btn-tag-confirm">Add to Tag</button>
    </div>
  </div>
</div>
'''

model.Script = r'''
function fccClosest(el, cls) {
  while (el && el !== document) {
    if (el.className && (' ' + el.className + ' ').indexOf(' ' + cls + ' ') >= 0) return el;
    el = el.parentNode;
  }
  return null;
}
function fccSort(th) {
  var table = th;
  while (table && table.tagName !== 'TABLE') table = table.parentNode;
  if (!table || !table.tBodies || !table.tBodies[0]) return;
  var idx = th.cellIndex;
  var kind = th.getAttribute('data-sort') || 'text';
  var dir = th.getAttribute('data-dir') === 'asc' ? 'desc' : 'asc';
  var heads = table.tHead ? table.tHead.rows[0].cells : [];
  var i;
  for (i = 0; i < heads.length; i++) heads[i].removeAttribute('data-dir');
  th.setAttribute('data-dir', dir);
  var rows = Array.prototype.slice.call(table.tBodies[0].rows);
  rows.sort(function (a, b) {
    var ta = (a.cells[idx] ? a.cells[idx].textContent : '').replace(/^\s+|\s+$/g, '');
    var tb = (b.cells[idx] ? b.cells[idx].textContent : '').replace(/^\s+|\s+$/g, '');
    if (kind === 'num') {
      var na = parseFloat(ta) || 0, nb = parseFloat(tb) || 0;
      return dir === 'asc' ? na - nb : nb - na;
    }
    ta = ta.toLowerCase();
    tb = tb.toLowerCase();
    if (ta < tb) return dir === 'asc' ? -1 : 1;
    if (ta > tb) return dir === 'asc' ? 1 : -1;
    return 0;
  });
  var body = table.tBodies[0];
  for (i = 0; i < rows.length; i++) body.appendChild(rows[i]);
}
function fccOpenTag(btn) {
  var ids = String(btn.getAttribute('data-people-ids') || '').split(',');
  var n = 0, i;
  for (i = 0; i < ids.length; i++) if (parseInt(ids[i], 10) > 0) n++;
  var c = document.getElementById('tag-modal-count');
  if (c) c.textContent = n + ' people will be added.';
  var input = document.getElementById('tag-name-input');
  if (input) input.value = btn.getAttribute('data-tag-suggest') || '';
  var o = document.getElementById('tag-modal-overlay');
  if (o && (' ' + o.className + ' ').indexOf(' visible ') < 0) o.className += ' visible';
}
function fccCloseTag() {
  var o = document.getElementById('tag-modal-overlay');
  if (!o) return;
  o.className = (' ' + o.className + ' ').replace(' visible ', ' ').replace(/^\s+|\s+$/g, '');
}
document.addEventListener('click', function (e) {
  var t = e.target;
  var sort = fccClosest(t, 'col-sort');
  if (sort) { e.preventDefault(); fccSort(sort); return; }
  var tag = fccClosest(t, 'btn-tag-add');
  if (tag) { e.preventDefault(); fccOpenTag(tag); return; }
  if (t && t.id === 'btn-tag-cancel') { e.preventDefault(); fccCloseTag(); return; }
  if (t && t.id === 'btn-tag-confirm') { e.preventDefault(); fccCloseTag(); return; }
  if (t && t.id === 'tag-modal-overlay') fccCloseTag();
});
'''
