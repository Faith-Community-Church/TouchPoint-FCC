#Roles=Admin
# Category: Metrics Dashboard
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: MetricsDashboardPreview.py
# Purpose: Show the Metrics Dashboard Standard inside TouchPoint's page,
#   using the same PyScriptForm chrome as Student Ministry Central.
# Author: Jake Pierson
# Date: 2026-12-16
#
# Install: Special Content -> Python Scripts -> name MetricsDashboardPreview
# Run: /PyScriptForm/MetricsDashboardPreview
#
# Placeholder content. Nothing is saved.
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
    '--fcc-header:var(--fcc-downriver);'
    '--fcc-link:var(--fcc-azure);'
    '--fcc-fill:var(--fcc-light-gray);'
    '--fcc-chip:var(--fcc-hawkes);'
    '--fcc-ok:var(--fcc-forest, #005C3B);'
    '--fcc-alert:var(--fcc-vermillion, #E52300);'
    '--fcc-warm:var(--fcc-crusta);'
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

model.Header = 'Metrics Dashboard Preview'
model.Form = _brand_css('.sm-root') + r'''
<style>
.preview-note { font: 13px/1.4 -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif; background: #fff8e8; color: #14283C; padding: 8px 16px; border-bottom: 1px solid #e2e5e8; margin: 0 0 12px; }
.preview-note a { color: #14283C; }
.sm-root { display: block !important; visibility: visible !important; max-width: 1400px; margin: 0 auto; padding: 20px; font-family: -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif; background: #FFFFFF !important; color: #14283C !important; }
.sm-root .dashboard-header { background: #14283C; color: #FFFFFF !important; padding: 18px 24px 16px; border-radius: 12px; margin: 0 auto 12px auto; box-shadow: 0 4px 15px rgba(20,40,60,.25); text-align: center; max-width: 960px; }
.sm-header-hero { text-align: center; margin: 0 0 8px 0; }
.sm-logo { display: inline-block; color: #FFFFFF; font-weight: 700; letter-spacing: .14em; font-size: 22px; border: 1px solid rgba(255,255,255,.45); padding: 18px 28px; }
.sm-root .dashboard-header h1 { margin: 0 0 4px; font-size: 18px; font-weight: 600; color: #FFFFFF !important; }
.hdr-actions { display: flex; align-items: center; justify-content: center; gap: 10px; margin-top: 8px; flex-wrap: wrap; }
.role-pill { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; background: rgba(255,255,255,.2); border: 1px solid rgba(255,255,255,.35); color: #FFFFFF; }
.btn-refresh { display: inline-block; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 700; background: #FFFFFF; color: #14283C !important; text-decoration: none !important; border: 1px solid rgba(255,255,255,.55); }
.btn-refresh:hover { background: #EEF0F2; }
.dash-nav { text-align: center; margin: 0 0 14px; background: #FFFFFF; border: 1px solid #EEF0F2; border-radius: 10px; padding: 8px 10px; box-shadow: 0 1px 4px rgba(20,40,60,.06); }
.dash-nav-segment { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 4px 6px; margin: 0 0 4px; }
.sm-root .dash-tab { display: inline-block; border: 1px solid #EEF0F2; background: #FFFFFF; color: #14283C !important; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 12px; text-decoration: none !important; margin: 1px 2px; }
.sm-root .dash-tab.active { border-color: #14283C; background: #14283C; color: #FFFFFF !important; }
.cover-head h2 { margin: 0 0 4px; color: #14283C; font-size: 1.5em; font-weight: 400; }
.cover-head-center, .cover-head-center h2, .cover-head-center .meta-line { text-align: center; }
.meta-line { color: #14283C; opacity: .7; font-size: 13px; margin: 4px 0 10px; }
.demo-subnav { text-align: center; position: sticky; top: 0; z-index: 6; background: #FFFFFF; padding: 8px 10px 10px; margin: 0 0 14px; border: 1px solid #DD5B58; border-radius: 10px; }
.demo-subnav .dash-tab { margin: 3px; border-color: #DD5B58; }
.home-band { padding: 16px 16px 10px; border-radius: 12px; margin: 0 0 14px; }
.home-band-a { background: #FFFFFF; }
.home-band-b { background: #EEF0F2; }
.home-row-title { margin: 0 0 8px; color: #14283C; font-size: 16px; }
.home-row-title-artisan { color: #DD5B58; font-weight: 700; }
.home-att-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin: 0 0 8px; }
.home-att-head .home-row-title { margin: 0; }
.home-att-toggles { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.btn-col-toggle { background: #FFFFFF; color: #14283C; border: 1px solid #DD5B58; border-radius: 6px; padding: 6px 12px; font-size: 13px; font-weight: 600; cursor: pointer; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin: 0 0 16px; }
.home-row-att { grid-template-columns: 1fr 1fr 1fr 1fr; align-items: stretch; }
.home-row-att .home-month-head { min-height: 3.4em; }
.home-month-col { display: flex; flex-direction: column; min-width: 0; height: 100%; }
.home-month-head { margin: 0 0 6px; }
.home-month-title { margin: 0; color: #565E66; font-size: 18px; font-weight: 700; }
.home-month-note { display: block; margin-top: 2px; font-size: 11px; font-weight: 400; font-style: italic; color: #565E66; opacity: .65; }
.unique-count { color: #DD5B58; font-weight: 700; }
.stats-grid > :only-child { max-width: 50%; }
.sm-root .stat-card { background: #FFFFFF; border: 1px solid #E2E5E8; border-radius: 10px; padding: 12px 14px; box-shadow: 0 1px 4px rgba(20,40,60,.04); text-decoration: none !important; color: inherit !important; display: flex; flex-direction: column; justify-content: center; box-sizing: border-box; height: 100%; }
.sm-root .home-row-att .stat-card { flex: 1 1 auto; height: auto; min-height: 144px; }
.stat-card.stat-hero { padding: 28px 20px; text-align: center; }
.stat-card.stat-hero .stat-value { font-size: 52px; }
.stat-card.stat-hero .stat-label { font-size: 16px; margin-top: 8px; }
.sm-root .stat-card:hover { border-color: #DD5B58; box-shadow: 0 0 0 3px #DD5B58; }
.stat-value { font-size: 28px; font-weight: 700; color: #14283C; line-height: 1.1; }
.stat-label { font-size: 12px; font-weight: 600; color: #14283C; margin-top: 4px; }
.delta-up { color: #14283C; font-weight: 700; }
.delta-down { color: #DD5B58; font-weight: 700; }
.census-pct-up { color: var(--fcc-forest, #005C3B); font-weight: 700; }
.census-pct-down { color: var(--fcc-vermillion, #E52300); font-weight: 700; }
.vbs-card { background: #FFFFFF; border: 1px solid #E2E5E8; border-radius: 12px; padding: 16px; margin: 0 0 16px; box-shadow: 0 1px 4px rgba(20,40,60,.04); }
.vbs-card h3 { margin: 0 0 8px; color: #14283C; font-size: 18px; }
.table-scroll { overflow-x: auto; }
.people-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.people-table th, .people-table td { padding: 7px 8px; border-bottom: 1px solid #EEF0F2; text-align: left; }
.people-table th { background: #EEF0F2; color: #14283C; font-size: 12px; }
.people-table .num { text-align: right; }
.people-table a { color: #14283C; font-weight: 600; text-decoration: none; }
.info-banner { background: #EEF0F2; border: 1px solid #E2E5E8; color: #14283C; padding: 10px 12px; border-radius: 8px; margin: 0 0 12px; }
.info-banner.danger { background: #FFFFFF; border-color: #DD5B58; color: #DD5B58; }
.empty-state { padding: 16px; color: #14283C; opacity: .65; text-align: center; }
.sm-root .btn-primary { border: none; border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; font-size: 13px; background: #14283C; color: #FFFFFF !important; }
.sm-root .btn-secondary { border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; font-size: 13px; background: #FFFFFF; color: #14283C !important; border: 1px solid #E2E5E8; }
.list-actions { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin: 0 0 8px; flex-wrap: wrap; }
.list-actions p { margin: 0; font-size: 13px; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]::after { content: " ↑"; }
.col-sort[data-dir="desc"]::after { content: " ↓"; }
.sm-root .btn-tag-add { border: none; border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; font-size: 13px; background: #EEF0F2; color: #14283C; }
.tag-modal-overlay { display: none; position: fixed; left: 0; top: 0; right: 0; bottom: 0; background: rgba(20,40,60,.45); z-index: 50; align-items: center; justify-content: center; }
.tag-modal-overlay.visible { display: flex; }
.tag-modal { background: #fff; border-radius: 12px; max-width: 420px; width: calc(100% - 32px); overflow: hidden; }
.tag-modal-header { background: #14283C; color: #fff; padding: 14px 16px; font-weight: 700; }
.tag-modal-body { padding: 16px; }
.tag-modal-body input { width: 100%; box-sizing: border-box; margin-top: 8px; padding: 8px; border: 1px solid #E2E5E8; border-radius: 8px; }
.tag-modal-footer { display: flex; justify-content: flex-end; gap: 8px; padding: 0 16px 16px; }
.tag-modal-note { font-size: 12px; opacity: .7; margin: 8px 0 0; }
@media (max-width: 720px) {
  .sm-root { padding: 10px; }
  .sm-root .dashboard-header { padding: 14px 12px; max-width: 100%; }
  .sm-logo { font-size: 16px; padding: 10px 16px; }
  .sm-root .dashboard-header h1 { font-size: 15px; }
  .dash-nav, .dash-nav-segment { width: 100%; }
  .stats-grid, .home-row-att { grid-template-columns: 1fr; }
  .stats-grid > :only-child { max-width: none; }
  .sm-root .home-row-att .stat-card { min-height: 128px; }
  .stat-card.stat-hero { padding: 20px 12px; }
  .stat-card.stat-hero .stat-value { font-size: 40px; }
  .list-actions { flex-direction: column; align-items: stretch; }
  .people-table { font-size: 12px; }
  .table-scroll { -webkit-overflow-scrolling: touch; }
}
</style>
<p class="preview-note">Metrics dashboard preview. Placeholder content.
<a href="/PyScriptForm/AdminToolPreview">Admin tool</a> &middot;
<a href="/PyScriptForm/UserToolPreview">User tool</a></p>
<div class="sm-root">
  <div class="dashboard-header">
    <div class="sm-header-hero"><span class="sm-logo">Logo</span></div>
    <h1>Header 1</h1>
    <div class="hdr-actions">
      <span class="role-pill">Role</span>
      <a class="btn-refresh" href="/PyScriptForm/MetricsDashboardPreview" title="Reload this page"><i class="fa fa-refresh" aria-hidden="true"></i> Refresh</a>
    </div>
  </div>
  <nav class="dash-nav" aria-label="Preview tabs">
    <div class="dash-nav-segment">
      <a class="dash-tab active" href="#tab">Tab</a>
      <a class="dash-tab" href="#tab">Tab</a>
    </div>
    <div class="dash-nav-segment">
      <a class="dash-tab" href="#tab">Tab</a>
      <a class="dash-tab" href="#tab">Tab</a>
      <a class="dash-tab" href="#tab">Tab</a>
      <a class="dash-tab" href="#tab">Tab</a>
    </div>
  </nav>
  <div class="cover-head cover-head-center">
    <h2>Section title</h2>
    <p class="meta-line">Ministry year Month 1, Year – Month 30, Year</p>
  </div>
  <nav class="demo-subnav" aria-label="Preview sections">
    <a class="dash-tab" href="#band-a">Section</a>
    <a class="dash-tab" href="#band-b">Section</a>
    <a class="dash-tab" href="#band-c">Section</a>
    <a class="dash-tab" href="#band-d">Section</a>
  </nav>
  <div class="home-band home-band-b" id="band-a">
    <div class="home-att-head">
      <h3 class="home-row-title home-row-title-artisan">Wayfinder</h3>
      <div class="home-att-toggles">
        <button type="button" class="btn-col-toggle">Toggle</button>
        <button type="button" class="btn-col-toggle">Toggle</button>
      </div>
    </div>
    <div class="stats-grid home-row-att">
      <div class="home-month-col">
        <div class="home-month-head"><h4 class="home-month-title">Column</h4></div>
        <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Label</div></a>
      </div>
      <div class="home-month-col">
        <div class="home-month-head"><h4 class="home-month-title">Month</h4><div class="home-month-note">This period</div></div>
        <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Label</div><div class="stat-label"><span class="unique-count">00</span> unique</div></a>
      </div>
      <div class="home-month-col">
        <div class="home-month-head"><h4 class="home-month-title">Month</h4><div class="home-month-note">Last period</div></div>
        <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Label</div><div class="stat-label"><span class="unique-count">00</span> unique</div></a>
      </div>
      <div class="home-month-col">
        <div class="home-month-head"><h4 class="home-month-title">Column</h4></div>
        <a class="stat-card" href="#drill-list"><div class="stat-value">00%</div><div class="stat-label">Label</div></a>
      </div>
    </div>
  </div>
  <div class="home-band home-band-a" id="band-b">
    <h2 class="home-row-title">Heading 2</h2>
    <div class="stats-grid">
      <a class="stat-card stat-hero" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Hero stat</div></a>
      <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Stat</div><div class="stat-label delta-up">+0</div></a>
      <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Stat</div><div class="stat-label delta-down">&minus;0</div></a>
      <a class="stat-card" href="#drill-list"><div class="stat-value census-pct-up">+0%</div><div class="stat-label">Stat up</div></a>
    </div>
  </div>
  <div class="home-band home-band-b" id="band-c">
    <h2 class="home-row-title home-row-title-artisan">Wayfinder</h2>
    <div class="stats-grid">
      <a class="stat-card" href="#drill-list"><div class="stat-value census-pct-down">&minus;0%</div><div class="stat-label">Stat down</div></a>
      <a class="stat-card" href="#drill-list"><div class="stat-value">00</div><div class="stat-label">Stat</div></a>
    </div>
  </div>
  <div class="info-banner">Info banner. Lorem ipsum dolor sit amet, consectetur adipiscing elit.</div>
  <div class="info-banner danger">Danger banner. Lorem ipsum dolor sit amet.</div>
  <div class="vbs-card" id="drill-list">
    <h3>Heading 3</h3>
    <div class="list-actions">
      <p><strong>3</strong> people · click a header to sort</p>
      <button type="button" class="btn-tag-add" data-people-ids="101,102,103" data-tag-suggest="Tag name">Add to Tag</button>
    </div>
    <div class="table-scroll">
      <table class="people-table">
        <thead><tr>
          <th class="col-sort" data-sort="text">Column</th>
          <th class="col-sort" data-sort="text">Column</th>
          <th class="col-sort num" data-sort="num">Number</th>
        </tr></thead>
        <tbody>
          <tr><td><a href="#row">Row C</a></td><td>Gamma</td><td class="num">30</td></tr>
          <tr><td><a href="#row">Row A</a></td><td>Alpha</td><td class="num">10</td></tr>
          <tr><td><a href="#row">Row B</a></td><td>Beta</td><td class="num">20</td></tr>
        </tbody>
      </table>
    </div>
    <p class="empty-state">Empty state. Lorem ipsum dolor sit amet.</p>
    <button type="button" class="btn-primary">Primary</button>
    <button type="button" class="btn-secondary">Secondary</button>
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
      <button type="button" class="btn-secondary" id="btn-tag-cancel">Cancel</button>
      <button type="button" class="btn-primary" id="btn-tag-confirm">Add to Tag</button>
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
