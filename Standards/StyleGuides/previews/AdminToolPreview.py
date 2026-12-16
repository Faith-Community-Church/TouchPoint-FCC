#Roles=Admin
# Script: AdminToolPreview.py
# Purpose: Show the Admin Tool Standard inside TouchPoint's page,
#   using the Rejoin Past Members shell.
# Author: Jake Pierson
# Date: 2026-12-16
#
# Install: Special Content -> Python Scripts -> name AdminToolPreview
# Run: /PyScriptForm/AdminToolPreview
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
    '--fcc-ink:var(--fcc-black-pearl, #001429);'
    '--fcc-header:var(--fcc-downriver, #012B58);'
    '--fcc-link:var(--fcc-azure, #019CFF);'
    '--fcc-fill:var(--fcc-light-gray, #F5F5F5);'
    '--fcc-chip:var(--fcc-hawkes, #CCEBFF);'
    '--fcc-ok:var(--fcc-forest, #005C3B);'
    '--fcc-alert:var(--fcc-vermillion, #E52300);'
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

model.Header = 'Admin Tool Preview'
model.Form = _brand_css('.rj-root') + r'''
<style>
.preview-note { font: 13px/1.4 -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif; background: #fff8e8; color: var(--fcc-black-pearl, #001429); padding: 8px 16px; border-bottom: 1px solid #e4e2d6; margin: 0 0 12px; }
.preview-note a { color: var(--fcc-black-pearl, #001429); }
.rj-root { max-width: 1100px; margin: 0 auto; padding: 16px 20px 40px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: var(--fcc-black-pearl, #001429); background: var(--fcc-light-gray, #F5F5F5); box-sizing: border-box; }
.rj-root * { box-sizing: border-box; }
.rj-head { background: var(--fcc-downriver, #012B58); color: #fff; border-radius: 10px; padding: 18px 20px; margin-bottom: 16px; }
.rj-head h1 { margin: 0 0 6px; font-size: 22px; font-weight: 650; color: #fff; }
.rj-head p { margin: 0; font-size: 14px; line-height: 1.45; color: var(--fcc-hawkes, #CCEBFF); }
.rj-card { background: #fff; border: 1px solid #e4e2d6; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
.rj-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; }
.rj-field { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.rj-field input { font: inherit; color: var(--fcc-black-pearl, #001429); border: 1px solid #cfcabb; border-radius: 6px; padding: 7px 9px; min-width: 11em; background: #fff; }
.rj-actions { display: flex; gap: 8px; align-items: center; }
.rj-btn { font: inherit; border: 0; border-radius: 999px; padding: 8px 16px; cursor: pointer; }
.rj-btn-primary { background: var(--fcc-downriver, #012B58); color: #fff; }
.rj-btn-go { background: var(--fcc-forest, #005C3B); color: #fff; }
.rj-note { border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 14px; }
.rj-note.ok { background: #e7f5ee; color: var(--fcc-forest, #005C3B); }
.rj-note.bad { background: #fdecea; color: var(--fcc-deep-copper, #801D13); }
.rj-meta { font-size: 14px; margin: 0 0 10px; }
.rj-meta a, table.rj a { color: var(--fcc-azure, #019CFF); text-decoration: none; }
.rj-table-wrap { overflow-x: auto; }
table.rj { width: 100%; border-collapse: collapse; font-size: 14px; background: #fff; }
table.rj th, table.rj td { text-align: left; padding: 8px 8px; border-bottom: 1px solid #eee; vertical-align: top; }
table.rj th { font-size: 12px; letter-spacing: .02em; color: var(--fcc-downriver, #012B58); }
.rj-pill { display: inline-block; border-radius: 999px; padding: 1px 7px; font-size: 11px; margin-left: 4px; }
.rj-pill.dead { background: #fdecea; color: var(--fcc-vermillion, #E52300); }
.rj-pill.arch { background: var(--fcc-light-gray, #F5F5F5); color: var(--fcc-crusta, #FF7941); }
.rj-pill.lead { background: var(--fcc-hawkes, #CCEBFF); color: var(--fcc-downriver, #012B58); }
.rj-muted { color: #667; }
.rj-results { margin: 0 0 12px; padding-left: 18px; }
.rj-results li { margin: 4px 0; }
</style>
<p class="preview-note">Admin tool preview. Placeholder content.
<a href="/PyScriptForm/MetricsDashboardPreview">Metrics dashboard</a> &middot;
<a href="/PyScriptForm/UserToolPreview">User tool</a></p>
<div class="rj-root">
  <div class="rj-head">
    <h1>Header 1</h1>
    <p>Subtitle. Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore.</p>
  </div>
  <div class="rj-card">
    <div class="rj-row">
      <label class="rj-field">Field<input type="text" value="Value" /></label>
      <label class="rj-field">Field<input type="date" value="2026-01-01" /></label>
      <label class="rj-field">Field<input type="date" value="2026-12-31" /></label>
      <div class="rj-actions"><button type="button" class="rj-btn rj-btn-primary">Primary</button></div>
    </div>
  </div>
  <div class="rj-note ok">Success note. Lorem ipsum dolor sit amet.</div>
  <ul class="rj-results"><li>Result <span class="rj-muted">(detail)</span></li></ul>
  <div class="rj-note bad">Failure note. Lorem ipsum dolor sit amet.</div>
  <ul class="rj-results"><li>Result <span class="rj-muted">(detail)</span></li></ul>
  <div class="rj-card">
    <p class="rj-meta"><a href="#link">Link</a> (#0000)</p>
    <p class="rj-meta">Count line. Lorem ipsum dolor sit amet, consectetur adipiscing elit.</p>
    <div class="rj-table-wrap">
      <table class="rj">
        <thead>
          <tr><th></th><th>Column</th><th>Column</th><th>Column</th><th>Column</th></tr>
        </thead>
        <tbody>
          <tr>
            <td><input type="checkbox" checked="checked" /></td>
            <td><a href="#row">Link</a> <span class="rj-pill lead">Pill</span></td>
            <td>Text</td>
            <td>Text</td>
            <td>Text</td>
          </tr>
          <tr>
            <td><input type="checkbox" /></td>
            <td>Text <span class="rj-pill arch">Pill</span></td>
            <td>Text</td>
            <td>Text</td>
            <td><span class="rj-muted">&mdash;</span></td>
          </tr>
          <tr>
            <td><input type="checkbox" /></td>
            <td>Text <span class="rj-pill dead">Pill</span></td>
            <td>Text</td>
            <td>Text</td>
            <td><span class="rj-muted">&mdash;</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="rj-actions" style="margin-top:12px">
      <button type="button" class="rj-btn rj-btn-go">Action</button>
    </div>
  </div>
</div>
'''
