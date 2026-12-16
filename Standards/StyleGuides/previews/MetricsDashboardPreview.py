#Roles=Admin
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
.dash-nav { text-align: center; margin: 0 0 14px; background: #FFFFFF; border: 1px solid #EEF0F2; border-radius: 10px; padding: 8px 10px; box-shadow: 0 1px 4px rgba(20,40,60,.06); }
.dash-nav-segment { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 4px 6px; margin: 0 0 4px; }
.sm-root .dash-tab { display: inline-block; border: 1px solid #EEF0F2; background: #FFFFFF; color: #14283C !important; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 12px; text-decoration: none !important; margin: 1px 2px; }
.sm-root .dash-tab.active { border-color: #14283C; background: #14283C; color: #FFFFFF !important; }
.home-band { padding: 16px 16px 10px; border-radius: 12px; margin: 0 0 14px; }
.home-band-a { background: #FFFFFF; }
.home-band-b { background: #EEF0F2; }
.home-row-title { margin: 0 0 8px; color: #14283C; font-size: 16px; }
.home-row-title-artisan { color: #DD5B58; font-weight: 700; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 10px; margin: 0 0 16px; }
.sm-root .stat-card { background: #FFFFFF; border: 1px solid #E2E5E8; border-radius: 10px; padding: 12px 14px; box-shadow: 0 1px 4px rgba(20,40,60,.04); text-decoration: none !important; color: inherit !important; display: block; }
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
@media (max-width: 720px) {
  .sm-root { padding: 10px; }
  .stats-grid { grid-template-columns: 1fr; }
  .stat-card.stat-hero .stat-value { font-size: 40px; }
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
      <a class="btn-refresh" href="/PyScriptForm/MetricsDashboardPreview">Refresh</a>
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
  <div class="home-band home-band-a">
    <h2 class="home-row-title">Heading 2</h2>
    <div class="stats-grid">
      <a class="stat-card stat-hero" href="#detail"><div class="stat-value">00</div><div class="stat-label">Hero stat</div></a>
      <a class="stat-card" href="#detail"><div class="stat-value">00</div><div class="stat-label">Stat</div><div class="stat-label delta-up">+0</div></a>
      <a class="stat-card" href="#detail"><div class="stat-value">00</div><div class="stat-label">Stat</div><div class="stat-label delta-down">&minus;0</div></a>
      <a class="stat-card" href="#detail"><div class="stat-value census-pct-up">+0%</div><div class="stat-label">Stat up</div></a>
    </div>
  </div>
  <div class="home-band home-band-b">
    <h2 class="home-row-title home-row-title-artisan">Heading 2</h2>
    <div class="stats-grid">
      <div class="stat-card"><div class="stat-value census-pct-down">&minus;0%</div><div class="stat-label">Stat down</div></div>
      <div class="stat-card"><div class="stat-value">00</div><div class="stat-label">Stat</div></div>
    </div>
  </div>
  <div class="info-banner">Info banner. Lorem ipsum dolor sit amet, consectetur adipiscing elit.</div>
  <div class="info-banner danger">Danger banner. Lorem ipsum dolor sit amet.</div>
  <div class="vbs-card">
    <h3>Heading 3</h3>
    <div class="table-scroll">
      <table class="people-table">
        <thead><tr><th>Column</th><th>Column</th><th class="num">Number</th></tr></thead>
        <tbody>
          <tr><td><a href="#row">Link</a></td><td>Text</td><td class="num">00</td></tr>
          <tr><td><a href="#row">Link</a></td><td>Text</td><td class="num">00</td></tr>
          <tr><td><a href="#row">Link</a></td><td>Text</td><td class="num">00</td></tr>
        </tbody>
      </table>
    </div>
    <p class="empty-state">Empty state. Lorem ipsum dolor sit amet.</p>
    <button type="button" class="btn-primary">Primary</button>
    <button type="button" class="btn-secondary">Secondary</button>
  </div>
</div>
'''
