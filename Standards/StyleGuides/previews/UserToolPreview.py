#Roles=Admin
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

def _brand_css():
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    try:
        css = unicode(css).strip()
    except:
        css = str(css).strip()
    if not css:
        return '<p>Brand style FccBrandStyle is missing from Special Content.</p>'
    return '<style type="text/css">' + css + '</style>'

model.Header = 'User Tool Preview'
model.Form = _brand_css() + r'''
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
.search-row input[type="text"]:focus { outline: none; border-color: var(--fcc-azure); }
.btn-search { flex-shrink: 0; background: var(--fcc-downriver); color: #fff; border: none; border-radius: 8px; padding: 12px 22px; font-size: 16px; font-weight: 600; cursor: pointer; }
.search-results { position: relative; background: white; border: 1px solid #e2e8f0; border-radius: 8px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); margin-top: 4px; }
.search-result-item { padding: 12px 14px; border-bottom: 1px solid #f1f5f9; }
.search-result-item:last-child { border-bottom: none; }
.search-result-item.active { background: #f8fafc; }
.search-result-name { font-weight: 600; color: #1e293b; }
.search-result-meta { font-size: 12px; color: #64748b; margin-top: 2px; }
.search-hint { font-size: 13px; color: #64748b; margin-top: 8px; }
.dashboard-container .dashboard-header { background: linear-gradient(135deg, var(--fcc-downriver) 0%, var(--fcc-downriver) 25%, var(--fcc-azure) 100%); color: white; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(1, 43, 88, 0.35); overflow: hidden; }
.dashboard-header-graphic { background: #ffffff; text-align: center; padding: 16px 20px; }
.logo-slot { display: inline-block; color: var(--fcc-downriver); font-weight: 700; letter-spacing: .12em; border: 1px solid #e2e8f0; border-radius: 8px; padding: 18px 28px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }
.dashboard-header-body { padding: 24px 30px 30px; display: flex; align-items: center; gap: 18px; }
.dashboard-header-badge { flex-shrink: 0; width: 64px; height: 64px; border-radius: 12px; background: rgba(255,255,255,.15); border: 2px solid rgba(255,255,255,.35); color: #fff; font-size: 12px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.dashboard-container .dashboard-header h1 { margin: 0 0 10px 0; font-size: 32px; color: #fff !important; }
.dashboard-container .dashboard-header p { margin: 0; opacity: 0.9; color: #fff; }
.dash-tabs { display: flex; gap: 8px; margin-bottom: 20px; flex-wrap: wrap; }
.dashboard-container .dash-tab, .dashboard-container .dash-tab-refresh { border: 2px solid #e2e8f0; background: white; color: #475569; padding: 10px 18px; border-radius: 8px; font-weight: 600; cursor: pointer; font: inherit; }
.dashboard-container .dash-tab.active { border-color: var(--fcc-downriver); background: var(--fcc-downriver); color: var(--fcc-linen); }
.dash-tab-refresh { margin-left: auto; padding: 10px 14px; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
.stat-card { padding: 25px; text-align: center; }
.stat-card-clickable { cursor: pointer; border: 2px solid transparent; }
.stat-card-clickable.active { border-color: var(--fcc-downriver); background: #eef6ff; }
.stat-value { font-size: 36px; font-weight: bold; color: var(--fcc-downriver); margin: 10px 0; }
.stat-label { color: #64748b; font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; }
.stat-drill-hint { font-size: 11px; color: #64748b; margin-top: 4px; }
.section { padding: 25px; margin-bottom: 20px; }
.section-title { font-size: 20px; font-weight: 600; margin: 0 0 20px 0; color: #1e293b; }
.chart-bar { display: flex; align-items: center; margin-bottom: 15px; }
.chart-label { width: 160px; font-size: 14px; color: #475569; }
.chart-bar-container { flex: 1; background: #f1f5f9; height: 30px; border-radius: 6px; overflow: hidden; margin: 0 15px; }
.chart-bar-fill { height: 100%; background: var(--fcc-downriver); display: flex; align-items: center; justify-content: flex-end; padding-right: 10px; color: white; font-size: 12px; font-weight: 600; }
.chart-count { width: 60px; text-align: right; font-weight: 600; color: var(--fcc-downriver); }
.subgroup-item { display: flex; justify-content: space-between; align-items: center; padding: 12px 15px; background: #f8fafc; margin-bottom: 8px; border-radius: 6px; border-left: 3px solid var(--fcc-azure); }
.subgroup-name { font-weight: 500; color: #1e293b; }
.subgroup-count { background: var(--fcc-downriver); color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 600; }
.reg-section { background: var(--fcc-hawkes); border: 1px solid #b3d9f5; }
.reg-section, .reg-section .section-title { color: var(--fcc-downriver); }
.btn-reg-excel { background: var(--fcc-crusta); color: #fff; border: none; border-radius: 8px; padding: 10px 16px; font-weight: 600; cursor: pointer; }
.grade-gender-filter { border: 2px solid #e2e8f0; background: #fff; color: #334155; border-radius: 999px; padding: 6px 14px; font-size: 13px; font-weight: 600; margin-right: 8px; }
.grade-gender-filter.active { background: var(--fcc-downriver); border-color: var(--fcc-downriver); color: #fff; }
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
    <div class="stat-card stat-card-clickable active">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
      <div class="stat-drill-hint">Hint</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Stat</div>
      <div class="stat-value">00</div>
    </div>
  </div>
  <div class="section">
    <h2 class="section-title">Heading 2</h2>
    <div class="chart-bar">
      <div class="chart-label">Label</div>
      <div class="chart-bar-container"><div class="chart-bar-fill" style="width:70%">70%</div></div>
      <div class="chart-count">00</div>
    </div>
    <div class="chart-bar">
      <div class="chart-label">Label</div>
      <div class="chart-bar-container"><div class="chart-bar-fill" style="width:45%">45%</div></div>
      <div class="chart-count">00</div>
    </div>
    <div class="subgroup-item">
      <span class="subgroup-name">Row</span>
      <span class="subgroup-count">00</span>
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
</div>
'''
