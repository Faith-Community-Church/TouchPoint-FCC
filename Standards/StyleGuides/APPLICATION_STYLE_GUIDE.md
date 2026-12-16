# TouchPoint Application Style Guide

Every PyScriptForm page is one of three kinds. Pick the kind before writing layout, and put the script in that category's folder under `PythonTools/`.

| Category | Folder | Look |
|---|---|---|
| Metric Dashboard | `PythonTools/MetricsDashboards/` | [Metrics Dashboard Standard](METRICS_DASHBOARD_STANDARD.md) |
| User Tool | `PythonTools/UserTools/` | [User Tool Standard](USER_TOOL_STANDARD.md) |
| Admin Tool | `PythonTools/AdminTools/` | [Admin Tool Standard](ADMIN_TOOL_STANDARD.md) |

`SQLqueries/`, `Widgets/`, `HTMLsnippets/`, and `OnEnrollScripts/` stay at the repo root. They are not these three page kinds.

The look of the page is the standard for its folder. Build a metrics dashboard like Student Ministry Central, a user tool like the Involvement Dashboard, and an admin tool like Rejoin Past Members.

Paste each file in `Standards/StyleGuides/previews/` into Special Content → Python Scripts, using the script name in the file. Open it with `/PyScriptForm/` plus that name. The page renders in TouchPoint’s own layout. A new page copies that layout into its own script when you build it. There is no separate template shell.

Header on every page script:

```python
# Category: Metric Dashboard
```

Use `User Tool` or `Admin Tool` on that line.

## Numbers and lists

Three rules apply to every Metric Dashboard, User Tool, and Admin Tool. The behavior is the one in Student Ministry Central (`PythonTools/MetricsDashboards/StudentMinistryCentral/StudentMinistryCentral.py`). The category standard still decides the colors and the shell.

### Drill down

An aggregate number is a count, average, or percent built from rows. That number is a link. The click opens those rows on the same page, at an element with `id="drill-list"`. The list heading names the number that was clicked.

Student Ministry Central makes the stat card the link. The `href` carries `drill=` and ends at `#sm-drill-list`. A user tool does the same on a stat card, a chart count, and a subgroup count. An admin tool does it when a count sits on top of a result set.

A label that is not built from rows is not a link.

### Sortable columns

Every column header in a list sorts that column when clicked. The header is `th.col-sort` with `data-sort="text"` or `data-sort="num"`. The first click sorts ascending and sets `data-dir="asc"`. The next click on that same header sorts descending. A checkbox column is not a sort header.

The line above the table gives the row count, then the words "click a header to sort".

### Add to Tag

Every list of people has an Add to Tag button in `list-actions`, aligned to the right. The button class is `btn-tag-add`. It carries `data-people-ids` (the people ids on that list, comma-separated) and `data-tag-suggest` (a starting tag name).

The button opens the tag dialog: how many people will be added, an existing tag or a new name, append or clear-first, and whether to open the tag when finished. Confirm posts `action=add_to_tag`.

Leave the button off when the viewer cannot change tags, or when the list has no people ids. A list that is not people (meetings, involvements) still sorts, and it does not show Add to Tag.

Emails and on-enroll HTML are not these three pages. When one of those needs an FCC color, copy the hex from `Standards/StyleGuides/FccBrandStyle.txt`.
