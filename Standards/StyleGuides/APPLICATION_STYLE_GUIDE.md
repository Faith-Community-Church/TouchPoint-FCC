# TouchPoint Application Style Guide

Every PyScriptForm page is one of three kinds. Pick the kind before writing layout, and put the script in that category's folder under `PythonTools/`.

| Category | Folder | Look |
|---|---|---|
| Metric Dashboard | `PythonTools/MetricsDashboards/` | [Metrics Dashboard Standard](METRICS_DASHBOARD_STANDARD.md) |
| User Tool | `PythonTools/UserTools/` | [User Tool Standard](USER_TOOL_STANDARD.md) |
| Admin Tool | `PythonTools/AdminTools/` | [Admin Tool Standard](ADMIN_TOOL_STANDARD.md) |

`SQLqueries/`, `Widgets/`, `HTMLsnippets/`, and `OnEnrollScripts/` stay at the repo root. They are not these three page kinds.

The look of the page is the standard for its folder. Build a metrics dashboard like Student Ministry Central, a user tool like the Involvement Dashboard, and an admin tool like Rejoin Past Members.

Paste each file in `StyleGuide/previews/` into Special Content → Python Scripts, using the script name in the file. Open it with `/PyScriptForm/` plus that name. The page renders in TouchPoint’s own layout. A new page copies that layout into its own script when you build it. There is no separate template shell.

Header on every page script:

```python
# Category: Metric Dashboard
```

Use `User Tool` or `Admin Tool` on that line.

Emails and on-enroll HTML are not these three pages. When one of those needs an FCC color, copy the hex from `StyleGuide/FccBrandStyle.txt`.
