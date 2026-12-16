# TouchPoint Application Style Guide

Every PyScriptForm page is one of three kinds. Pick the kind before writing layout, and put the script in that category's folder under `PythonTools/`.

| Category | Folder | Root class |
|---|---|---|
| Metric Dashboard | `PythonTools/MetricsDashboards/` | `fcc fcc-dash` |
| User Tool | `PythonTools/UserTools/` | `fcc fcc-user` |
| Admin Tool | `PythonTools/AdminTools/` | `fcc fcc-admin` |

`Reports/`, `SQLqueries/`, `Widgets/`, `HTMLsnippets/`, and `OnEnrollScripts/` stay as they are. They are not these three page kinds.

Brand color lives in one Special Content text record, `FccBrandStyle`, not in the script.

Paste `StyleGuide/FccBrandStyle.txt` into **Special Content → Text** and name it `FccBrandStyle`. Do that once. Every later deploy injects that record. A color change is an edit to that record, then a refresh. It is not a redeploy of each script.

On-enroll scripts, SQL scripts, and email HTML do not load this record. Emails and standalone HTML still write the hex from `FccBrandStyle.txt` into that file, because they never inject the stylesheet.

## Load the brand

IronPython 2.7. Put the style tag out before the page root. Do not run the brand CSS through `.format()`. The braces are the stylesheet.

```python
BRAND_STYLE_NAME = 'FccBrandStyle'

def _brand_style():
    css = ''
    try:
        css = model.TextContent(BRAND_STYLE_NAME) or ''
    except:
        css = ''
    try:
        css = unicode(css).strip()
    except:
        css = str(css).strip()
    if not css:
        return '<p>Brand style FccBrandStyle is missing from Special Content.</p>'
    return '<style type="text/css">' + css + '</style>'
```

```python
html = _brand_style()
html += '<div class="fcc fcc-dash">'
html += '...'
html += '</div>'
model.Form = html
```

The root class is one of `fcc fcc-dash`, `fcc fcc-user`, or `fcc fcc-admin`.

`model.TextContent` returns an empty string when the record is missing. The page then says so, in TouchPoint's own type, instead of inventing a second palette.

Header on every page script:

```python
# Category: Metric Dashboard
# Brand: Special Content -> Text -> FccBrandStyle
```

Use `User Tool` or `Admin Tool` on that Category line.

## Shared rules

Colors in a script are `var(--fcc-downriver)` and the other names below. The hex for those names lives only in `FccBrandStyle`.

| Name | Variable | Use |
|---|---|---|
| Black Pearl | `--fcc-black-pearl` | Body text |
| Downriver | `--fcc-downriver` | Headers, primary buttons, field borders |
| Azure | `--fcc-azure` | Links, focus ring |
| Hawkes | `--fcc-hawkes` | Chips, table header fills, borders |
| Linen | `--fcc-linen` | Toolbars, tiles, page fill |
| Forest | `--fcc-forest` | Success, a number that went up |
| Deep Copper | `--fcc-deep-copper` | Alert text on a Linen banner |
| Vermillion | `--fcc-vermillion` | Destructive buttons, a number that went down |
| Crusta | `--fcc-crusta` | A note that is not an error |

Semantic aliases in the same file: `--fcc-ink`, `--fcc-header`, `--fcc-link`, `--fcc-fill`, `--fcc-chip`, `--fcc-ok`, `--fcc-alert`, `--fcc-warm`.

Leave TouchPoint's own product blue `#003f72` on TouchPoint chrome outside the `.fcc` root.

Page-specific arrangement stays in the script: which columns, which sections, which extra grid. That CSS uses the variables. It does not repeat a color map.

Shared classes already in `FccBrandStyle`:

| Class | What it is |
|---|---|
| `fcc-head` | Downriver band, white title, Hawkes subtitle |
| `fcc-title` | Centered title on a white page, Black Pearl |
| `fcc-tools` | Linen bar for filters, tabs, and the role pill |
| `fcc-tab` / `fcc-tab is-on` | Text tab, Downriver when selected |
| `fcc-btn-primary` | Downriver. The main action. |
| `fcc-btn-quiet` | White with a Downriver border. A second action. |
| `fcc-btn-go` | Forest. Save or send that is not destructive. |
| `fcc-btn-danger` | Vermillion. Deletes, removes, or rejects. |
| `fcc-pill` | Hawkes chip. Role, status, count. |
| `fcc-banner-ok` / `fcc-banner-bad` / `fcc-banner-note` | Result of the last action |
| `fcc-card` | One grouped block |
| `fcc-tiles` / `fcc-tile` | Metric tiles. The number is a `b`, the label is a `span`. |
| `fcc-up` / `fcc-down` / `fcc-flat` | Change vs the prior period |
| `fcc-need` | Deep Copper. A metric that still needs a setting. |
| `fcc-grid` | Report table. Downriver caption, Hawkes header row, right-aligned `.num`. |
| `fcc-list` | Record table. Hawkes row rules, Downriver column labels. |
| `fcc-field` | Label plus input, select, or textarea |
| `fcc-empty` | Nothing to show |
| `fcc-suggest` | Typeahead results under a search field |

Put `fcc-table-wrap` around either table so a wide grid scrolls instead of squeezing the page.

Buttons are 8px corners on every category. Status chips stay pills. User-tool buttons are at least 44px tall.

## Metric Dashboards

A staff page whose job is the numbers: attendance, giving, involvement, a ministry week. Folder: `PythonTools/MetricsDashboards/`. Root: `fcc fcc-dash`. Width 1200px, white page.

Who may open it goes on the `#Roles=` line (Access, Staff, Admin, or a named ministry role). A Config view inside the same script checks Admin in code. The first line stays the broadest role that may see the numbers.

The page reads. The Config save is the write, and it writes that script's Special Content text record, not people rows.

Two headers, pick one:

- One subject and a month or year picker (Executive Report): `fcc-title`, then `fcc-tools` with the picker, tabs, refresh, and `fcc-pill`.
- A ministry home with sections (Kids, Students): `fcc-head` with the name and logo, then tabs.

Then `fcc-tiles` for the headline numbers, then `fcc-grid` when the reader needs the rows under a number. A number that opens detail is a link inside `.num`. Up is `fcc-up`, down is `fcc-down`, unchanged is `fcc-flat`. A metric with no source yet uses `fcc-need` under the label.

Say what each row is counting in the script header (involvement, division, or program). A division total and a single class are different numbers. The page should make that obvious in the label.

## User Tools

A page about the signed-in person: their giving, their registration, their own note. Folder: `PythonTools/UserTools/`. Root: `fcc fcc-user`. Width 720px. Build the narrow screen first.

Omit `#Roles=` when a My Data login has an account and no roles. TouchPoint still requires a sign-in. Read `model.UserPeopleId` only. Do not take a people id from the query string.

The page may write that person's own fields. It does not search the directory, grant roles, or list someone else's records.

Open with who the page is for, then one primary `fcc-btn-primary` and, if needed, one `fcc-btn-quiet`. Put the figures in `fcc-card` or `fcc-tiles`. A missing record uses `fcc-empty` and says what is missing. A signed-out visitor gets a sign-in link and nothing else.

Inputs use 16px type so a phone does not zoom the field. Actions stack full width under 700px. That behavior is already in `FccBrandStyle`.

## Admin Tools

A staff page that finds people or involvements and changes those records: roles, security review, waivers, approval queues. Folder: `PythonTools/AdminTools/`. Root: `fcc fcc-admin`. Width 1100px, Linen page, white cards.

`#Roles=Admin` unless the header names a narrower role and says why. A mobile layout does not make it a user tool. If the page approves, grants, or edits someone other than the signed-in person, it is an admin tool. Use `fcc-user` width only when that admin work is done on a phone, and keep `fcc-btn-danger` plus a confirm step.

Start with `fcc-head`: what the tool does, in one sentence, Hawkes subtitle. Then search (`fcc-field` and `fcc-suggest`), then `fcc-list` or `fcc-tiles` for the counts. Primary action is `fcc-btn-primary` or `fcc-btn-go`. Remove, reject, and delete are `fcc-btn-danger` and ask before they run.

After a write, `fcc-banner-ok` or `fcc-banner-bad` says what changed. The banner names the person or involvement. It does not say only "Saved."

Link to the person record and to the other admin tool that owns a job this page refuses to do. Role changes stay on the role tool. This page does not grow a second way to do that job.

## What stays in the script

Arrangement that only this page needs. Example, still using the shared colors:

```python
def _css():
    return (
        '<style type="text/css">'
        '.er-split{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}'
        '.er-split .fcc-card{margin:0}'
        '</style>'
    )
```

Inject `_brand_style()` first, then `_css()`, then the root div. A class in the script is prefixed with that page's short name (`er-`, `mg-`, `ra-`) so it does not collide with `fcc-`.

When an older script is next edited, delete its `BRAND` map and the replacements that splice those hex values into CSS. Point the colors at `var(--fcc-...)` and inject `FccBrandStyle`. Until that edit, the old page keeps working with the palette it already carries.
