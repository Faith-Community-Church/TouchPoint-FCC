# TouchPoint Runtime Standard

| | |
|---|---|
| **Owner** | IT – Faith Community Church of Hudson |
| **Applies to** | Every Metric Dashboard, User Tool, and Admin Tool, plus SQL reports and homepage widgets, in the `fcchudson` instance |
| **Look** | Exactly one declaration: `# Category: Admin Tool`, `# Category: User Tool`, or `# Category: Metrics Dashboard`. The matching guide is the only layout: [Admin Tool](StyleGuides/ADMIN_TOOL_STANDARD.md), [User Tool](StyleGuides/USER_TOOL_STANDARD.md), or [Metrics Dashboard](StyleGuides/METRICS_DASHBOARD_STANDARD.md). Those guides assume the line is already on the script. This file is how the page runs and who it is safe for. |
| **Status** | Draft – verified against the bvcms codebase |
| **Last reviewed** | 2026-12-17 |
| **Verified against bvcms codebase** | Sections 0–6 and Appendices A–B: 2026-12-16. SEC-01a and SEC-09 added the same day from the User Tool and Admin Tool standards. |

---

## 0. Opening requirement

Every tool follows this standard and declares **exactly one** look: Admin Tool, User Tool, or Metrics Dashboard.

| Look | Folder | Category line |
|---|---|---|
| Admin Tool | `PythonTools/AdminTools/` | `# Category: Admin Tool` |
| User Tool | `PythonTools/UserTools/` | `# Category: User Tool` |
| Metrics Dashboard | `PythonTools/MetricsDashboards/` | `# Category: Metric Dashboard` |

The folder and the category line name the same look. Layout, color, and shell come from that look's style guide. This file does not change with the look.

`#Roles=` stays the first line of the script (SEC-02). The category line is the next header line. A category line above `#Roles=` turns the role check off.

SQL reports and homepage widgets follow this standard. They are not one of the three looks, and they do not get a category line.

### Purpose and budgets

#### Why this exists
TouchPoint pages don't run as a separate app. A Metric Dashboard, a User Tool, and an Admin Tool all run *inside* the staff website's own web request. A slow page ties up a server thread, a SQL connection, and the person waiting on it. The same request is how a page leaks data. This standard keeps every screen fast and safe, and makes it easy to hand off.

One standard covers all three page kinds. The runtime does not change because the header is Navy or Downriver. Do not write a second performance file per folder.

#### Who this is for
- Anyone writing or changing a Metric Dashboard, User Tool, Admin Tool, SQL report, or homepage widget
- Anyone reviewing one before it goes live (see the checklist in Section 6)

#### What "fast" means here

Budgets are **FCC targets**. Ceilings are **product limits**. A ceiling is the point where the screen fails, not a goal.

| What | FCC budget | Product ceiling |
|---|---|---|
| Page first paint (GET) | **Under 1 second**: shell and placeholders only | — |
| Each data tile (POST) | **Under 3 seconds** | `q.QuerySql`: 300 s |
| Homepage widget, uncached | **1–2 seconds** | 300 s (same SQL timeout) |
| SQL report (`/RunScript`) and Excel export | **Under 5 seconds** for screen-sized results | 1,200 s |
| `model.SqlGrid` | Same as a tile | 300 s |
| `q.SqlFirstColumnRowKey` | Small summary maps only | 600 s, **100 rows max** |

**Rule of thumb:** If a query gets anywhere near a ceiling, redesign the query.

#### Out of scope
- Bulk exports and "download all." These go on their own action and are not held to screen budgets.
- Print reports that use the `pagebreak` pattern (see Appendix A).

---

## 1. Runtime model: how TouchPoint actually runs your code

### The script is the page

| Fact | What it means for you |
|---|---|
| Scripts are stored in the church database as **Special Content**, not deployed as app files | The staff site is the server. **Saving Special Content is the deploy**: the next request runs whatever was saved. There's no separate file deploy. By FCC policy, the `TouchPoint-FCC` repo is the source of truth. |
| Python runs as **IronPython 2.7** inside the ASP.NET request | No `pip`, no `async`, no background workers. Python 2 syntax only. |
| `model`, `Data`, and `q` are injected for you | No imports are needed to reach TouchPoint data. |
| Query-string and form values land on `Data` | Treat them as **untrusted user input**. Always parameterize them. |
| The script runs **as the logged-in user** | Access control is your job. See the next table. |

### Access control: it depends on the URL

| URL | Reads `#Roles=` / `--Roles=` header? | Staff Access-role gate? | What to do |
|---|---|---|---|
| `/RunScript/{name}` | Yes | **No** | Keep the `--Roles=` header line |
| `/PyScript/{name}` | Yes | **No** | Keep the `#Roles=` header line |
| `/PyScriptForm/{name}` | **No, never** (GET or POST) | **No** | **Check the role in code** with `model.UserIsInRole('RoleName')` on **both** GET and POST, **and** keep the header line |

> **Warning:** A `/PyScriptForm` page with only the `#Roles=` header is open to **every signed-in user**, including My Data logins with no staff role. Volunteer Onboarding is the reference example for doing both checks. The one exception is a User Tool that shows the signed-in person to a My Data login (SEC-01a).

### Where the time goes

This stack applies to a `/PyScript` or `/PyScriptForm` request. Widgets are covered in Section 2.

```
Request arrives
  └─► ASP.NET staff site (layout, session, user)        ← already paid
        └─► IronPython engine starts                     ← per request; CallScript starts another
              └─► your Python
                    ├─► q.QuerySql   → pooled connection, one round trip per call   ← main cost
                    ├─► q.QueryCount → compiles a saved search (can take seconds)
                    └─► string building (slow in IronPython 2.7)
              └─► HTML returned into the staff layout
```

**Takeaways**
1. Every `q.QuerySql` call is **one round trip** to the database. Connections are pooled, but 50 calls in a loop still means 50 queries. Write one statement per tile.
2. `model.CallScript(name)` is **not an import**.
   - It starts a **second IronPython engine** and runs the target script **from the top**.
   - Only `Data` is shared. Values the called script puts on `Data` are visible to the caller. Its `model.Form` is not.
   - The caller gets back the **printed string**.
3. The staff layout already provides Bootstrap, jQuery, the user, and the session. **Don't ship your own app shell.**

### Two SQL logins, one database

| Operation | Login | Behavior |
|---|---|---|
| `q.QuerySql`, `model.SqlGrid` (reads) | `ro-CMS_{host}`, or `ro-CMS_{host}-finance` if the user is in **Finance** | Same `CMS_{host}` database. A read after a normal save **does** see the committed row. |
| Writes (extra values, enrollment, content) | Normal data context | — |

**If the read login can't see a table, the call raises a permissions error.** It does not come back empty.

| Tables | Who can read them through `q.QuerySql` |
|---|---|
| Giving, `Contribution`, `ScheduledGift`, `ContributionFund` | **Finance role only.** Everyone else gets an error. |

- Staff dashboards that show church giving must **require the Finance role** (in code, per the access table above).
- A page that shows a non-Finance person **their own** giving **cannot** use `q.QuerySql`.

### Behaviors that change results, not just speed

| Behavior | Effect | Applies to |
|---|---|---|
| `@BlueToolbarTagId` is capped at **1,000 people** from the current search | Totals over a large search come out **silently low** | `q.QuerySql` only (`model.SqlGrid` has no cap) |
| `q.SqlFirstColumnRowKey` keeps **100 rows**. The first column must be a **unique string**. | A **duplicate key overwrites** the earlier row, and rows past 100 are dropped | `q.SqlFirstColumnRowKey` |
| **OrgLeadersOnly is not applied to raw SQL** | A leader-only user can see **every** row the SQL selects | `q.QuerySql` ignores it. People-query APIs such as `q.QueryCount` honor it. |

---

## 2. Choosing a render path

### Decision table

| If you need… | Use | URL | Why |
|---|---|---|---|
| A plain table people read or export | **SQL report** | `/RunScript/{name}` | No Python needed. Columns are auto-formatted (Appendix A). Excel export is built in, but it **runs the SQL again** (1,200 s ceiling). |
| A simple read-only page, one load, no interactivity | **Python page** | `/PyScript/{name}` | `print` output goes into the layout. Fine for fast pages only. |
| A **dashboard** with several tiles, filters, or anything slow | **Python dashboard** | `/PyScriptForm/{name}` | GET paints a shell from `model.Form` (`print` is ignored). Each tile loads with its own AJAX POST, which returns **only** the printed string. **This is the default for dashboards.** |
| A small at-a-glance number on the home page | **Homepage widget** | `/HomeWidgets/Embed/{id}?pid={peopleId}` | Each widget loads in parallel in its own request. Has its own cache settings. Managed under Admin → Advanced → Homepage Widgets. |

### Flow chart

```
Is it a home-page tile?
 ├─ yes → WIDGET (Section 3: WID rules)
 └─ no → Is it just one table?
          ├─ yes → SQL REPORT (/RunScript)
          └─ no → Does any part take > 1 s or need filters?
                   ├─ yes → PYTHON DASHBOARD (/PyScriptForm)   ← default
                   └─ no  → PYTHON PAGE (/PyScript)
```

### How each path behaves

| Behavior | `/RunScript` | `/PyScript` | `/PyScriptForm` | Widget |
|---|---|---|---|---|
| Staff layout wraps it | Yes | Yes | GET: yes · POST: **no** (raw `print` only) | No (fragment inserted by jQuery `.html()`) |
| `model.Styles` / `model.Script` applied | n/a | Yes | Yes (on GET) | **No.** Put CSS and markup in the fragment |
| Role check | `--Roles=` header | `#Roles=` header | **`model.UserIsInRole` in code** | Widget role list |
| Partial / progressive loading | No | No | **Yes**: one POST per tile | Yes, per widget |
| Built-in caching | No | No | No | **Yes** (see below) |
| Common trap | Excel export re-runs the query | `model.Form` anywhere in the source, **even in a comment**, redirects to `/PyScriptForm` and **drops the query string** (`p1`/`p2` lost) | Every tile in one POST; relying on the header for access | Empty role list; shared cache on per-user data |

> **Publish the `/PyScriptForm/{name}` URL** for dashboards, never the `/PyScript` one.

### How widgets load
```
Home page HTML returns  ──► paints empty boxes        (no widget has run yet)
   ├─► GET /HomeWidgets/Embed/1?pid=…  → own request, own engine, own SQL → fills box 1
   ├─► GET /HomeWidgets/Embed/2?pid=…  → …                                → fills box 2
   └─► …all fired at once
```
A slow widget delays **its own box** and holds a **server thread**. It does not delay the home page HTML.

### Widget roles
**Always select at least one role.** With an empty list, the home page draws the box for every Access user, but the embed returns `Error: Not authorized`, so the box shows an error.

### Widget caching: three different mechanisms

| Setting | How it works | Use for | Never use for |
|---|---|---|---|
| **All users** | One HTML blob stored on the widget row until it expires | Church-wide numbers, refreshed **hourly or slower** | Anything that depends on the **current user** or the **Blue Toolbar**, because everyone gets the same blob |
| **Each user** | HTTP cache on the embed URL (varies by `pid`). Python runs again on a cache miss. | Per-user lists (my tasks, my groups) | — |
| **Every page load** (`CacheHours` = 0) | No caching. Python runs on every home page visit. | Trivial, instant widgets only | Anything with a real query |

---

## 3. Rules by layer

### How to read this section
- Every rule has an **ID** (e.g. `SEC-01`) so reviews and the `code-qa` skill can cite it.
- **BLOCK** means it does not go live until fixed. **ADVISE** means fix it unless there's a written reason not to.

| Group | Covers |
|---|---|
| `SEC` | Access and data safety |
| `PAGE` | How a dashboard page is structured |
| `SQL` | Query design |
| `PY` | Python and HTML building |
| `WID` | Homepage widgets |
| `CFG` | Configuration |

---

### SEC: Access and data safety

| ID | Rule | Why | Level |
|---|---|---|---|
| SEC-01 | `/PyScriptForm` scripts check roles with `model.UserIsInRole` **before any query or write**, on **both GET and POST**. Check the **same role set as the header** (any one of them passes). Keep the `#Roles=` header as well. | `/PyScriptForm` ignores the header. Without the check, every signed-in user (My Data logins included) can open the page. If the code checks a different set than the header, the two entry points disagree. | BLOCK |
| SEC-01a | A User Tool whose subject is **the signed-in person**, and that a My Data login with no roles must open, **omits** `#Roles=` and does not call `model.UserIsInRole`. It reads `model.UserPeopleId` only. It never takes a people id from the query string or the form. | A header would block that login. A people id from the request would let them open someone else's record. This is the only exception to SEC-01. The layout is the [User Tool standard](StyleGuides/USER_TOOL_STANDARD.md). | BLOCK |
| SEC-02 | `/PyScript` and `/RunScript` scripts **start** with `#Roles=` / `--Roles=`: nothing above it, not even a blank line or a comment. Listed roles are **any-of**, not all-of. | It's the only gate on those URLs, and they skip the staff Access-role check. If anything comes before the header, the check is silently off and every signed-in user can run the script. | BLOCK |
| SEC-03 | Every value from `Data` (query string or form) is passed as a **parameter**: `p = model.DynamicData()`, then `q.QuerySql(sql, p)`. Never concatenate it into SQL. | Prevents SQL injection. Also lets SQL Server reuse the query plan. | BLOCK |
| SEC-04 | Anything that reads `Contribution`, `ScheduledGift`, `ContributionFund`, or other giving tables checks **`model.UserIsInRole('Finance')` by name** in code. A broader check that satisfies SEC-01 (e.g. Staff) is not enough. | Non-Finance users get a permissions error. Without a Finance gate the page breaks for them instead of being blocked cleanly. | BLOCK |
| SEC-05 | Don't build a "your own giving" page for non-Finance users on `q.QuerySql`. | It can't read those tables for them. This needs a different approach, outside this standard. | BLOCK |
| SEC-06 | If leader-only (OrgLeadersOnly) users can open the page, the SQL itself joins to the orgs `@UserPeopleId` leads, **or** the page uses people-query APIs (which already restrict to those orgs). "Leads" means the person holds a member type in that involvement whose **attendance type is Leader**. | Raw SQL ignores OrgLeadersOnly, and nothing injects a leader-org list. `@UserPeopleId` is only added when the SQL text contains that name. | BLOCK |
| SEC-07 | Escape person-entered text (names, notes, form answers) before putting it in **hand-built HTML** or in a Handlebars **triple-brace** `{{{ }}}`. There's no `model.HtmlEncode`, so use a local helper that replaces `& < > " '`. Double braces `{{ }}` are already encoded. | `model.Form` and widget HTML are inserted raw, so unescaped text runs as markup (stored XSS on a staff page). | BLOCK |
| SEC-08 | A widget showing per-user or Blue Toolbar data is **never** cached for "All users". See WID-02. | One cached copy is served to everyone, which leaks one person's view to all staff. | BLOCK |
| SEC-09 | A page that changes records does **not** write on GET. The write is its own POST, and SEC-01 runs before it. The button asks before it runs. | A GET that writes runs the change for anyone who can open the URL, including a shared link. The confirm step is specified in the [Admin Tool standard](StyleGuides/ADMIN_TOOL_STANDARD.md), next to the button that does the write. | BLOCK |

---

### PAGE: Page structure

| ID | Rule | Why | Level |
|---|---|---|---|
| PAGE-01 | Metric Dashboards, User Tools, and Admin Tools use `/PyScriptForm/{name}`. **Publish that URL**, never `/PyScript/{name}`. | `/PyScript` redirects and drops the query string. | ADVISE |
| PAGE-09 | The script declares **exactly one** look, on the line after `#Roles=` (or as the first line when SEC-01a omits the header): `# Category: Admin Tool`, `# Category: User Tool`, or `# Category: Metrics Dashboard`. One of those three strings. The style guide for that name is the only layout. | A second look, or a missing line, means the page is not one of the three tools. | BLOCK |
| PAGE-02 | **GET renders a shell only:** `model.Form` with placeholders, plus `model.Script`. No `q.QuerySql`, `q.QueryCount`, table scans, or writes on GET (SEC-09). | First paint under 1 s, no matter how slow the data is. A search, a preview, and a tile all wait for their own POST. | BLOCK |
| PAGE-03 | **Each expensive number is its own POST.** Do not load all tiles in one request. | One slow saved search can't blank the whole page. | BLOCK |
| PAGE-04 | POST picks its tile from an **allow-list** (`TILES = {'attendance': fn, …}`). Unknown names return an error. | Stops callers from running arbitrary branches. Keeps dispatch readable. | ADVISE |
| PAGE-05 | POST `print`s a **small JSON payload**: just the numbers or rows the tile shows. | Keeps responses fast and the client code simple. | ADVISE |
| PAGE-06 | Each tile handles its own failure (an error state in that tile, not an alert for the whole page). | A single failed tile shouldn't look like the dashboard is down. | ADVISE |
| PAGE-07 | Excel and "download all" are a **separate action**, never part of tile loading. | Exports are large and slow. Screens show only what fits. | ADVISE |
| PAGE-08 | Person and involvement links go to `/Person2/{id}` and `/Org/{id}` in a **new tab**. Don't rebuild a profile view. | The dashboard is a work surface on top of existing records. | ADVISE |

---

### SQL: Query design

| ID | Rule | Why | Level |
|---|---|---|---|
| SQL-01 | **One SQL statement per visible block.** No `q.QuerySql`, extra-value lookups, or `PeopleQuery` inside a loop. | Every call is a round trip. 50 people means 50 queries. | BLOCK |
| SQL-02 | Do the joins, aggregates, and column selection **in SQL**. Return exactly the columns the tile needs. No `SELECT *`. | Python in IronPython 2.7 is the slowest place to shape data. | ADVISE |
| SQL-03 | **Bound the scan.** The dashboard puts its own date window in its **own parameters** (e.g. `p.days = 90` → `@days`). Attendance, contributions, and email always have an explicit range. | Unbounded history scans are the most common cause of slow tiles. `q.QuerySql` injects no date parameters. On `/RunScript` only, `@StartDt` defaults to January 1 and `@EndDt` to today when those names appear. The 90-day `@MeetingDate1` / `@MeetingDate2` defaults apply only when the script contains both `@OrgIds` and `--class=StartEndReport`. | BLOCK |
| SQL-04 | Don't load people to count people. For a metric you define, write **one aggregate**. Use `q.QueryCount` only for an existing maintained saved search, and only in its own POST. For a per-flag breakdown, write **one `GROUP BY` query**, not `q.StatusCount` calls. | `q.QueryCount` compiles a saved search and can take seconds. `q.StatusCount('F12,F34')` counts people with **every** listed flag, so calling it per flag is slow and the wrong shape. | BLOCK |
| SQL-05 | Don't select large text (note bodies, extra-value text, email HTML) into a list view. | It inflates rows, memory, and HTML for no visible gain. | ADVISE |
| SQL-06 | If you use `@BlueToolbarTagId` with `q.QuerySql`, show **"may be truncated"** when the person count is exactly **1,000**. Don't route tiles through `model.SqlGrid` to avoid the cap. | 1,000 can be the whole search or a silent cut. `SqlGrid` has no cap, but it tags the entire search and returns a finished HTML table, which makes it a poor tile. | ADVISE |
| SQL-07 | `q.SqlFirstColumnRowKey` is used only when the result is guaranteed to be **100 rows or fewer** with a **unique string first column**. | Extra rows are dropped and duplicate keys overwrite each other, both silently. | BLOCK |
| SQL-08 | Name and type columns for how `SqlGrid` / `/RunScript` render them. For example, cast decimal **counts** to `int` so they don't show as money (Appendix A). | Prevents wrong-looking numbers. | ADVISE |
| SQL-09 | Don't use the `pagebreak` / `WHERE 1=1` print pattern on interactive screens. | The host runs the query once per page. That's for print only. | ADVISE |

---

### PY: Python and HTML building (IronPython 2.7)

| ID | Rule | Why | Level |
|---|---|---|---|
| PY-01 | Build repeated markup with a **list and `''.join(parts)`**, or with token replacement in a template. No `html += …` in a loop. | String concatenation in a loop is slow in IronPython 2.7. | ADVISE |
| PY-02 | **Never call `.format()` on a string that contains CSS or JavaScript braces.** Use `%` formatting, token replacement, or keep CSS/JS in a separate constant that isn't formatted. | `{` and `}` in CSS/JS break `.format()` and throw an error. | BLOCK |
| PY-03 | Python 2.7 syntax only: `print 'x'`, no f-strings, no `async`, no `pip` packages. | It's the runtime. Special Content is saved as text and not compiled, so Python 3 syntax **saves fine and fails when the request runs**. | BLOCK |
| PY-04 | `model.CallScript` is not used as an import. Shared helpers live in the calling script, or a narrow entry is called (see WID-05). | Each call starts a second engine and runs the whole target script. | ADVISE |

---

### WID: Homepage widgets

| ID | Rule | Why | Level |
|---|---|---|---|
| WID-01 | A widget finishes in **1–2 seconds uncached**. | All widgets fire at once, and each holds an engine, a thread, and a SQL connection. | BLOCK |
| WID-02 | Cache policy: church-wide numbers use **All users**, refreshed **hourly or slower**. Per-user data uses **Each user**. Use "Every page load" only for trivial widgets. | Matches how each cache mechanism actually works (Section 2). | BLOCK |
| WID-03 | **Select at least one role** on every widget. | An empty list draws the box, then shows `Error: Not authorized`. | BLOCK |
| WID-04 | Put CSS and markup **in the printed fragment**. Don't rely on `model.Form`, `model.Styles`, or `model.Script`. | Widgets ignore them. | BLOCK |
| WID-05 | A widget **never calls the full dashboard**. The dashboard offers a narrow entry that only fills totals on `Data` and returns. The widget then renders `Data.HTMLContent`. Recompute in the widget only if that handoff returns nothing. | Calling the full dashboard pays for a second engine plus every query in it. | BLOCK |
| WID-06 | Render with `model.RenderTemplate(Data.HTMLContent)`, the one-argument form, which uses `Data` as the Handlebars context. Put values on `Data` first. Use `{{Name}}` (encoded) by default; `{{{Name}}}` only for markup you built and escaped yourself (SEC-07). | Matches shipped widgets. Keeps markup editable by non-developers. The two-argument form needs a context object you build yourself. | ADVISE |
| WID-07 | Charts: Google Charts are already loaded on the home page. Register the redraw function **under the widget's id**: the home page calls `WidgetCharts[id]()`. Don't load another chart library. | A redraw registered under any other name is never called. Avoids duplicate script loads. | ADVISE |

---

### CFG: Configuration

| ID | Rule | Why | Level |
|---|---|---|---|
| CFG-01 | Settings (role names, fund IDs, thresholds) live in **one text or JSON Special Content item**, read **once per request**. No hard-coded IDs scattered through the script. | One place to change. Safer hand-off. | ADVISE |
| CFG-02 | Saved searches are referenced **by exact name** (`q.QueryCount('Name')`), not by `/Query/{guid}` URL. Keep the name in config (CFG-01), and rename the search and the config together. | Names survive edits; GUID links are fragile. `q.QueryCount` matches `Queries.Name` exactly. If it misses, the string is parsed as query-builder code and **can throw**. It does not return 0. | ADVISE |
| CFG-03 | A Config tab that saves a Special Content file shows that file **exactly as stored**, in a read-only box. Include the content name and the character count. Anyone who can open Config can see it. Do not pretty-print. | Admins need to confirm the save wrote the file they expect, including a body that does not parse. The look of the box is not a style-guide concern. | BLOCK |

---

### Reference pattern: minimal `/PyScriptForm` dashboard

> **Status:** schema, parameter binding, and `Data` behavior verified against the codebase (2026-12-16). **Not yet run in `fcchudson`.**
> Shows SEC-01, SEC-03, PAGE-02 to PAGE-06, SQL-01/03, and PY-02.

**Runtime facts this pattern relies on**

| Fact | Effect on the code |
|---|---|
| A missing `Data` attribute returns `""`. It doesn't throw. | `TILES.get(Data.tile)` misses, and the unknown-tile branch handles it. |
| A Python or SQL exception in the script comes back as **plain text with HTTP 200** | jQuery `.fail` never runs. Python `try/except` and browser `try { JSON.parse }` are both required (PAGE-06). |
| The POST returns `text/html`, not JSON | Use `$.post` **without** `dataType: 'json'` and parse the response yourself. |
| A `model.Script` value whose first non-whitespace is `<script` is emitted as-is. Anything else gets wrapped in a second `<script>` tag. jQuery is already loaded. | Start `SCRIPT` with `<script>`. |
| `Staff` is a **church-defined** role. `Access` is the product's staff role. | Use whichever roles your church actually assigns, and keep the code list identical to the header. |

```python
#Roles=Admin,Staff
# Dashboard: weeklyPulse  -> publish /PyScriptForm/weeklyPulse

ROLES = ['Admin', 'Staff']                        # SEC-01: same set as the header, any-of

def allowed():
    for r in ROLES:
        if model.UserIsInRole(r):
            return True
    return False

# ---------- tiles (each = one POST, one SQL statement) ----------
def tile_attendance():
    p = model.DynamicData()
    p.days = 90                                   # SQL-03: dashboard sets its own window
    sql = '''
        SELECT COUNT(DISTINCT a.PeopleId) AS People
        FROM Attend a
        WHERE a.AttendanceFlag = 1
          AND a.MeetingDate >= DATEADD(day, -@days, GETDATE())
    '''
    n = 0
    for r in q.QuerySql(sql, p):                  # SEC-03 parameterized, SQL-01 single statement
        n = int(r.People)                         # force Python int (.NET numeric types)
    print '{"people": %d}' % n                    # PY-02: % formatting, no .format()

TILES = {'attendance': tile_attendance}           # PAGE-04 allow-list

# ---------- shell (GET) ----------
SHELL = '''
<div class="row">
  <div class="col-sm-3"><div class="well" id="t-attendance">Loading...</div></div>
</div>
'''

SCRIPT = '''<script>
$(function () {
  function unavailable(el) { $(el).text('Unavailable'); }
  $.post(window.location.pathname, { tile: 'attendance' })   // no dataType: response is text/html
    .done(function (d) {
      var r;
      try { r = JSON.parse(d); } catch (e) { return unavailable('#t-attendance'); }  // PAGE-06
      if (r.error) { return unavailable('#t-attendance'); }
      $('#t-attendance').text(r.people + ' people (90 days)');
    })
    .fail(function () { unavailable('#t-attendance'); });   // network/HTTP errors only
});
</script>'''

# ---------- dispatch ----------
if not allowed():                                 # SEC-01: before any query, GET and POST
    if model.HttpMethod == 'post':
        print '{"error": "not authorized"}'
    else:
        model.Form = '<p>Not authorized.</p>'
elif model.HttpMethod == 'get':                   # PAGE-02: shell only
    model.Header = 'Weekly Pulse'
    model.Form = SHELL
    model.Script = SCRIPT
else:
    fn = TILES.get(Data.tile)                     # missing field -> "" -> no match
    if fn:
        try:
            fn()
        except Exception:
            print '{"error": "tile failed"}'      # generic: don't echo SQL/stack text to the page
    else:
        print '{"error": "unknown tile"}'
```

---

## 4. Measure and verify

### What to measure

| Measurement | Where to see it | Budget | Fail at |
|---|---|---|---|
| GET (first paint) | Browser DevTools → Network → the `/PyScriptForm/{name}` document request | < 1 s | > 2 s |
| Each tile POST | DevTools → Network → filter **Fetch/XHR** → each POST to the same URL | < 3 s | > 6 s |
| Widget, uncached | DevTools → Network on the home page → `/HomeWidgets/Embed/{id}` | 1–2 s | > 4 s |
| `/RunScript` report | DevTools → the document request | < 5 s | > 10 s |

**Rule:** Over budget means investigate. Over the "fail at" column (2× budget) means redesign before it goes live.

### How to measure

1. **Use realistic data.** Run against `fcchudson` with the **largest date range the screen allows**, not just the default.
2. **Take 3 runs** and record the **middle** value. The first run after a save can be slower.
3. **Time each tile separately.** The DevTools waterfall shows which POST is slow. Fix that one tile instead of the whole page.
4. **Widgets:** measure **uncached**, and measure the embed URL in its own tab rather than inside the home-page waterfall. Opening `/HomeWidgets/Embed/{id}` works for a signed-in user who has one of the widget's roles. The response is the HTML fragment, not a full page. `pid` is not an authorization check. The home page adds it so caches don't collide. Use a test copy set to *Every page load* and role **Admin only**, then put the real widget's cache back. An *All users* widget returns the stored blob and does not recompute. *Every page load* still does not send a no-cache header, so add a different `&n=1`, `&n=2`, `&n=3` on the three runs. `?preview=true` also forces the server to regenerate.
5. **Optional server-side timing (Admin only):** add elapsed milliseconds to the tile JSON when `Data.debug == '1'` **and** the user is Admin. `from System.Diagnostics import Stopwatch` works without the Python library path. `import time` also works (`time.time()` is a built-in). Use Stopwatch so the result is already milliseconds.

```python
from System.Diagnostics import Stopwatch
sw = Stopwatch.StartNew()
# ... run the tile query ...
sw.Stop()
ms = int(sw.ElapsedMilliseconds)
if Data.debug == '1' and model.UserIsInRole('Admin'):
    print '{"people": %d, "ms": %d}' % (n, ms)
else:
    print '{"people": %d}' % n
```

### Access tests (required, not optional)

Run each dashboard as each of these users before it goes live:

| Test user | Expected on GET | Expected on a direct POST (`tile=…`) | Rule |
|---|---|---|---|
| Has the dashboard's role | Shell renders, tiles fill | JSON with data | SEC-01 |
| Signed in, **no** dashboard role (staff or My Data) | "Not authorized" | `{"error": "not authorized"}` | SEC-01 |
| Has the role but **not Finance** (giving tiles only) | Giving tile hidden or "not authorized", no error text | `{"error": …}`, never a permissions stack trace | SEC-04 |
| **Leader-only** user (if the audience includes them) | Only rows for orgs they lead | Same | SEC-06 |
| Script whose header has a blank line or comment above it | Must **fail** review. Fix before testing. | — | SEC-02 |

**How to send a direct POST without the page:** in DevTools Console on the dashboard page, run
`$.post(location.pathname, {tile: 'attendance'}).done(console.log)`.

### Record the result

Put a short performance note in the script, **below** the header line (SEC-02):

```python
#Roles=Admin,Staff
# Perf 2026-12-16: GET 0.3s | attendance 1.1s | giving 2.4s  (90-day window, fcchudson)
```

Commit it with the script to `TouchPoint-FCC` so the next person has a baseline.

### When to measure again

| Trigger | Why |
|---|---|
| Any SQL change | A new join or a dropped filter can change the plan |
| The date window or default range changes | Scan size changes |
| **Once a year** (e.g. January) | Attendance and giving tables grow every week |
| After a TouchPoint platform update | Runtime behavior can change |
| A user reports "slow" | Measure before guessing |

---

## 5. Failure points and tradeoffs

### What goes wrong, and how it shows up

| Failure | What the user sees | Cause | Prevented by | Impact |
|---|---|---|---|---|
| Page open to everyone | Nothing. It looks fine. | Header only on `/PyScriptForm` | SEC-01 | **High:** people data exposed to My Data logins |
| Own-record page opens someone else | The wrong person's record | A people id taken from the query string or the form | SEC-01a | **High** |
| Write runs on open | Records change with no click | The write is in the GET | SEC-09 | **High** |
| Header check silently off | Nothing. It looks fine. | Blank line or comment above `#Roles=` | SEC-02 | **High:** same as above |
| One user's data shown to all staff | Wrong names or numbers on other people's home pages | Per-user widget cached as *All users* | SEC-08, WID-02 | **High:** data leak |
| Stored XSS | A broken layout, or a script running on a staff page | Unescaped name/note in hand-built HTML or `{{{ }}}` | SEC-07 | **High** |
| Leader sees every org | More rows than expected | Raw SQL ignores OrgLeadersOnly | SEC-06 | **High** |
| SQL injection | Errors or wrong data, or worse | `Data` value concatenated into SQL | SEC-03 | **High** |
| Giving tile errors for some staff | Permissions error text, or "Unavailable" | No Finance gate | SEC-04 | Medium |
| Tile stuck on "Loading…" | Spinner never ends | Exception returned as HTTP 200 text, not handled | PAGE-06, reference pattern | Medium |
| Whole dashboard blank | Nothing renders until the slowest query finishes or times out | Data loaded on GET, or all tiles in one POST | PAGE-02, PAGE-03 | Medium |
| Silent undercount | Totals look plausible but are low | Blue Toolbar 1,000 cap; `SqlFirstColumnRowKey` 100-row cap or duplicate keys | SQL-06, SQL-07 | Medium: wrong decisions from wrong numbers |
| Wrong-looking numbers | Counts shown as `$12.00` | Decimal column rendered as currency | SQL-08 | Low |
| Widget shows "Error: Not authorized" | Error inside the home page box | Empty widget role list | WID-03 | Low/medium |
| Home page feels slow | Boxes fill late | Uncached or slow widget; widget calling a full dashboard | WID-01, WID-05 | Medium: every staff member, every visit |
| Saved-search tile throws | "Unavailable" after someone renames a search | Exact-name lookup missed | CFG-02 | Low |
| Python 3 syntax deployed | Page errors on first use, not on save | Not compiled on save | PY-03 | Medium |

### Tradeoffs to decide on purpose

| Decision | Option A | Option B | When to choose which |
|---|---|---|---|
| **Tiles per POST** | One POST per tile: isolated failures, parallel loading | Group cheap tiles into one POST: fewer engine startups | Give each **expensive** tile its own POST. Grouping several **cheap** (< 0.3 s) tiles into one POST is fine. |
| **Widget cache length** | Short (hourly): fresher numbers | Long (daily or weekly): less load | Match how often the number actually changes. Attendance totals rarely need to be more current than daily. |
| **Live query vs. snapshot** | Live `q.QuerySql` on each load | JSON snapshot written by the daily Morning Batch | Use a snapshot when a tile can't get under budget after SQL fixes. The batch runs one Special Content script named `MorningBatch`, at most once a day, as the `MorningBatchUsername` user. It can `model.CallScript` a builder, and that builder can `model.WriteContentText` a JSON blob. The dashboard reads it with `model.TextContent`. There is no hourly schedule on this path. A Python error inside `MorningBatch` is still marked finished for that day, so a broken snapshot does not retry until tomorrow. |
| **`/RunScript` vs. a PyScriptForm page** | `/RunScript`: no Python, auto-formatted, Excel export | `/PyScriptForm`: progressive, interactive | Use a SQL report for "a table people read or export". Use a PyScriptForm page for anything with several numbers, a search, or a write. |
| **Generic vs. detailed tile errors** | Generic `"tile failed"`: no SQL or stack text on the page | Detailed: faster debugging | Generic by default. Show detail only to Admin with `Data.debug == '1'`. |

### Real-world cost of getting it wrong

| Mistake category | Cost |
|---|---|
| Security rules (SEC) | Member data exposed to people who shouldn't see it. That's a trust and possibly a legal issue for the church, and it's the hardest kind to undo. |
| Correctness (silent caps, wrong cache scope) | Staff make decisions from wrong numbers without knowing it. |
| Performance (PAGE, SQL, WID) | Slow pages, tied-up server threads, and staff who stop using the tool. That costs time, but it can be fixed. |

---

## 6. Pre-deploy checklist

Copy this into the PR description or commit notes. Every **BLOCK** item must be checked. **ADVISE** items need a check or a one-line reason.

### Look (BLOCK)
- [ ] **LOOK-01** One look only. The folder and `# Category:` name that look. `#Roles=` is still line 1. SQL reports and widgets have no category line.

### Access and safety (all BLOCK)
- [ ] **SEC-01** `/PyScriptForm`: role checked in code on GET **and** POST, same set as the header. Skip only for SEC-01a.
- [ ] **SEC-01a** Own-record User Tool: no `#Roles=`, `model.UserPeopleId` only, no people id from the request
- [ ] **SEC-09** Writes happen on their own POST, after the role check, never on GET
- [ ] **SEC-02** Header is the **first line**: nothing above it
- [ ] **SEC-03** Every `Data` value is a bound parameter. No string-built SQL.
- [ ] **SEC-04** Giving tables → `model.UserIsInRole('Finance')` by name
- [ ] **SEC-05** No "own giving" page for non-Finance users built on `q.QuerySql`
- [ ] **SEC-06** Leader-only audience → SQL restricts to led orgs (or uses people-query APIs)
- [ ] **SEC-07** Person-entered text escaped in hand-built HTML and in `{{{ }}}`
- [ ] **SEC-08** No per-user or Blue Toolbar data cached for *All users*

### Page structure
- [ ] **PAGE-01** (ADVISE) Published URL is `/PyScriptForm/{name}`
- [ ] **PAGE-09** (BLOCK) Exactly one `# Category:` value: `Admin Tool`, `User Tool`, or `Metrics Dashboard`
- [ ] **PAGE-02** (BLOCK) GET renders the shell only. No queries and no writes.
- [ ] **PAGE-03** (BLOCK) Each expensive tile is its own POST
- [ ] **PAGE-04** (ADVISE) Tile dispatch uses an allow-list
- [ ] **PAGE-05** (ADVISE) POST prints small JSON
- [ ] **PAGE-06** (ADVISE) Python `try/except` per tile **and** browser `try { JSON.parse }`
- [ ] **PAGE-07** (ADVISE) Exports are a separate action
- [ ] **PAGE-08** (ADVISE) Links go to `/Person2/{id}` and `/Org/{id}` in a new tab

### SQL
- [ ] **SQL-01** (BLOCK) One statement per block. No queries in loops.
- [ ] **SQL-02** (ADVISE) Shaped in SQL. No `SELECT *`.
- [ ] **SQL-03** (BLOCK) Date window set in the dashboard's own parameters
- [ ] **SQL-04** (BLOCK) No people-loading to count. `GROUP BY` for flag breakdowns.
- [ ] **SQL-05** (ADVISE) No large text columns in list views
- [ ] **SQL-06** (ADVISE) "May be truncated" shown at exactly 1,000 Blue Toolbar people
- [ ] **SQL-07** (BLOCK) `SqlFirstColumnRowKey` only for ≤ 100 rows with unique string keys
- [ ] **SQL-08** (ADVISE) Column names and types render correctly (Appendix A)
- [ ] **SQL-09** (ADVISE) No `pagebreak` pattern on interactive screens

### Python
- [ ] **PY-01** (ADVISE) Markup built with list + `''.join`
- [ ] **PY-02** (BLOCK) No `.format()` on strings with CSS/JS braces
- [ ] **PY-03** (BLOCK) Python 2.7 syntax only
- [ ] **PY-04** (ADVISE) `CallScript` not used as an import

### Widgets (if applicable)
- [ ] **WID-01** (BLOCK) Under 2 s uncached
- [ ] **WID-02** (BLOCK) Cache policy matches the data's scope
- [ ] **WID-03** (BLOCK) At least one role selected
- [ ] **WID-04** (BLOCK) CSS and markup inside the printed fragment
- [ ] **WID-05** (BLOCK) No call to the full dashboard
- [ ] **WID-06** (ADVISE) One-argument `RenderTemplate`, `{{ }}` by default
- [ ] **WID-07** (ADVISE) Chart redraw registered under the widget id

### Config
- [ ] **CFG-01** (ADVISE) Settings in one Special Content item
- [ ] **CFG-02** (ADVISE) Saved searches by exact name, kept in config
- [ ] **CFG-03** (BLOCK) Config tab shows the stored file, read-only, with its name and character count. Not pretty-printed.

### Measured (Section 4)
- [ ] GET, each POST, and the widget measured: 3 runs, median recorded in the script's perf comment
- [ ] Access test matrix passed for every applicable row
- [ ] Script committed to `TouchPoint-FCC` with a Conventional Commit prefix (`feat:`, `fix:`, `docs:`). Include `AB#` when an Azure DevOps work item exists.

---

## Appendix A: Runtime quick reference

Checked against `PythonModel.HtmlTable` (used by both `model.SqlGrid` and `/RunScript`) and `SqlScriptModel.AddParametersForSql` on 2026-12-16.

### How `model.SqlGrid` and `/RunScript` render columns

| Column name or type | Renders as | Watch out for |
|---|---|---|
| `PeopleId`, `SpouseId` | Link to `/Person2/{id}` (target `Person`) | — |
| `OrganizationId`, or any name ending in `OrgId` | Link to `/Org/{id}` (target `Organization`) | — |
| `money` type | Currency, right-aligned | — |
| `decimal` type | Currency, **unless** the name starts or ends with `pct` / `percent`, which renders as a percent with one decimal | A decimal **count** shows as money. Cast it to `int` (SQL-08). |
| `real`, `float` | One decimal place, or a percent under the same `pct` / `percent` name rule | Not currency. Still a poor type for a count. |
| `int` | Thousands separator, right-aligned | Plain text, no separator, when the name is `PeopleId`, `SpouseId`, `Year`, or ends in `Id`, `Id2`, or `Number` |
| `date`, `datetime` | Date only when the time is midnight. Date and time otherwise. | — |
| `linkfornext` | Hidden. Its value becomes the href of the **next cell** (target `link`). | Put it immediately before the column it should link. If it is last, the href attaches to the first cell of the **next row**. |
| The text `pagebreak` anywhere in the script | `/RunScript` switches to the print renderer. It rewrites `WHERE 1=1` to `WHERE pagebreak = {n}` and runs the query **once per page**. | A comment that mentions pagebreak is enough to switch paths. Never on interactive screens (SQL-09). |
| Cell text `Total`, `Grand Total`, or starting with `Total:` | Bold | Any other text that merely contains "Total" is not bolded |
| Column name starting with `att` and ending with `str` | Monospace, right-aligned | Attendance strings |

### Host-injected SQL parameters

Each one is added **only if its name appears in the SQL text**.

| Parameter | Value | Where it's injected | Caveat |
|---|---|---|---|
| `@UserPeopleId` | Logged-in person's PeopleId | `q.QuerySql` only | Not injected by `/RunScript`. Not a leader-org list (SEC-06). |
| `@userid` | User account id (`Users.UserId`), not a PeopleId | `/RunScript` only | Don't use it as a person id. |
| `@CurrentOrgId` | Involvement id in the session | `q.QuerySql` and `/RunScript` | **0** when no involvement is in the session. Not NULL and not an empty string. `OrganizationId = @CurrentOrgId` then matches nothing. |
| `@BlueToolbarTagId` | People from the last Blue Toolbar search | `q.QuerySql`: temporary tag, **1,000** people. `model.SqlGrid`: same search, **no cap**. `/RunScript`: the existing tag for the whole last query, **no cap**. | SQL-06 applies to `q.QuerySql` only. |
| `@qtagid` | Last query, stored as a tag | `/RunScript` only | `q.QuerySql` does not inject it. |
| `@StartDt` | January 1 of the current year | `/RunScript` only | Not limited to StartEndReport. Not injected by `q.QuerySql`. |
| `@EndDt` | Today | `/RunScript` only | Same as `@StartDt`. |
| `@MeetingDate1`, `@MeetingDate2` | Now minus 90 days, and now | `/RunScript` only, and only when the script contains **both** `@OrgIds` and `--class=StartEndReport` | Skipped when the script also contains `@BlueToolbarTagId`, because that branch is taken instead. Not injected by `q.QuerySql`. |

### Limits and timeouts

| Call | Timeout | Row limit | Notes |
|---|---|---|---|
| `q.QuerySql` | 300 s | — | `@BlueToolbarTagId` capped at 1,000 |
| `model.SqlGrid` | 300 s | — | No Blue Toolbar cap. Returns finished HTML. |
| `q.SqlFirstColumnRowKey` | 600 s | **100** | First column must be a unique string. Duplicate keys overwrite. |
| `/RunScript` and Excel | 1,200 s | — | Excel is a second request and runs the SQL again |
| `q.QueryList`, `q.BlueToolbarReport` | — | 1,000 default (`limit`, `offset`) | These return person records, not a SQL grid. Pass a higher `limit` only on purpose. |

---

## Appendix B: Glossary (for future staff and volunteers)

| Term | Plain meaning |
|---|---|
| **Special Content** | Where TouchPoint stores scripts, HTML, and text. Saving there makes it live immediately. |
| **GET / POST** | GET is the browser opening the page. POST is the page asking the server for more data after it opens. |
| **Shell** | The empty page layout with "Loading…" placeholders, shown first so the page appears instantly. |
| **Tile** | One box of numbers on a dashboard, filled by its own POST. |
| **Widget** | A small box on the TouchPoint home page, loaded separately from the page. |
| **Parameter / bound value** | A value passed to SQL separately from the query text, so it can't change what the query does. |
| **Round trip** | One request to the database and back. Each one costs time. |
| **Cache** | A saved copy of a result, reused so the work isn't repeated every time. |
| **XSS** | A security bug where text someone typed runs as code on another person's screen. |
| **IronPython 2.7** | The older version of Python that TouchPoint runs. Newer Python syntax won't work. |
| **BLOCK / ADVISE** | Review levels. BLOCK must be fixed before going live. ADVISE should be fixed or explained. |

---

### Revision history

| Date | Change |
|---|---|
| 2026-12-15 | Sections 0–2 drafted |
| 2026-12-16 | Sections 0–3 corrected and verified against the bvcms codebase. Sections 4–6 and Appendices A–B drafted, then verified the same day. Renamed to the runtime standard. Scope widened to User Tools and Admin Tools. SEC-01a and SEC-09 added. |
| 2026-12-17 | CFG-03: a Config tab shows the saved Special Content file exactly as stored. PAGE-09: every tool follows this standard and declares exactly one look. Style guides assume that line. |

### Sources
- TouchPoint Docs – Python Forms (`model.Form`, `model.Script`, `model.HttpMethod`): https://docs.touchpointsoftware.com/CustomProgramming/Python/Model/Forms.html
- TouchPoint Docs – Homepage Widgets (caching, keyword, roles): https://docs.touchpointsoftware.com/CustomProgramming/HomepageWidgets/HomepageWidgets.html
- TouchPoint Docs – My Tasks widget (per-user caching example): https://docs.touchpointsoftware.com/CustomProgramming/HomepageWidgets/MyTasks.html
- Internal runtime reference (2026-12-15) and bvcms codebase verification (2026-12-16): access control, SQL logins, timeouts, caps, CallScript, redirect, and cache mechanisms
