# Metrics Dashboard Standard

Every page in `PythonTools/MetricsDashboards/` uses the Student Ministry Central layout. The reference is `PythonTools/MetricsDashboards/StudentMinistryCentral/StudentMinistryCentral.py`. Paste `Standards/StyleGuides/previews/MetricsDashboardPreview.py` into Special Content → Python Scripts as `MetricsDashboardPreview`, then open `/PyScriptForm/MetricsDashboardPreview`.

The page is a staff view of the numbers. It reads. The Config view is the write, and it writes that script's Special Content text record.

Who may open it goes on the `#Roles=` line. Config checks Admin in the script. The first line stays the broadest role that may see the numbers.

## Palette

Student Ministry Central names this set Navy, White, Gray, Dark Gray, and Artisan. Azure, Forest, and Vermillion stay the FCC colors.

| Name | Hex | Use |
|---|---|---|
| Navy | `#14283C` | Header, active tab, body text, primary button, stat numbers |
| White | `#FFFFFF` | Page, cards, inactive tabs |
| Gray | `#EEF0F2` | Alternate bands, table headers, quiet buttons |
| Dark Gray | `#565E66` | Month titles and italic notes |
| Artisan | `#DD5B58` | Hover ring on a stat, unique counts, a number that went down, danger banner |
| Azure | `#019CFF` | Prospect tile outline |
| Forest | `#005C3B` | A census percent that went up |
| Vermillion | `#E52300` | A census percent that went down |
| Line | `#E2E5E8` | Card and field borders |

Put the hex in the page stylesheet. A metrics page does not invent a second navy.

## Shell

Root is `sm-root`: max-width 1400px, 20px padding, white background, Navy text, system font (`-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif`).

Order on the page:

1. `dashboard-header`, centered, max-width 960px. Navy fill, 12px corners, shadow `0 4px 15px rgba(20,40,60,.25)`.
2. Optional `sm-header-hero` image, max-height 110px, centered.
3. `h1` at 18px, weight 600, white.
4. `hdr-actions`: a `role-pill` (translucent white, 11px) and a white `btn-refresh` with a Font Awesome refresh icon.
5. `dash-nav`: white bar, 1px Gray border, 10px corners, centered. A `dash-nav-caret` collapses `dash-nav-body`.
6. Tabs in two rows when the page has a Home/Config row and a section row. Class `dash-tab`. Inactive tabs are white with a Gray border, 12px, weight 600. The active tab is Navy with white text.
7. The view: bands, stat cards, then a card or a people table.

On a phone (720px and under), padding is 10px. The header is full width, with padding 14px 12px and a 15px title. The logo caps at 72px tall. Tabs are full width and centered. Stat grids are one column. A hero card uses 20px 12px padding and a 40px number. Section rows collapse behind their caret. The filter bar and `list-actions` stack, and inputs are full width. The people table is 12px inside `table-scroll`, which scrolls sideways on touch.

## Numbers

A stat card that is built from rows is a link to `#drill-list`, the same way Student Ministry Central links a card with `drill=`. See Numbers and lists in the application style guide.

`stats-grid` is `repeat(auto-fit, minmax(160px, 1fr))` with a 10px gap. A compact row uses 120px. The cards share the row. They are not a fixed width. One card in that row stops at 50% of the row (`max-width: 50%` on the only child). A row that names its columns, such as the four attendance columns, keeps those columns.

`stat-card` is white, 1px `#E2E5E8`, 10px corners, padding 12px 14px, a light shadow. The value is 28px Navy, weight 700. The label is 12px Navy, weight 600. Hover draws an Artisan border and a 3px Artisan ring.

A hero card (`.stat-card.stat-hero`) centers the number at 52px.

A home band groups a row. `home-band-a` is white, `home-band-b` is Gray, `home-band-navy` is Navy with white titles and white cards sitting on it. An Artisan row title uses `home-row-title-artisan`.

Change on a stat: `delta-up` is Navy, `delta-down` is Artisan, `delta-flat` is Navy at 70% opacity. A census percent uses `census-pct-up` (Forest), `census-pct-down` (Vermillion), and `census-pct-flat`.

## Cards, tables, actions

`vbs-card` is the content card: white, `#E2E5E8` border, 12px corners, 16px padding. The heading is 18px Navy.

`people-table` is 13px. Header cells are Gray with Navy 12px labels. Each header is `col-sort` and sorts on click. Body rows are separated by a Gray bottom border. Numbers use `.num` and sit on the right. Links in the table are Navy, weight 600, underline on hover. Wrap a wide table in `table-scroll`.

Above the table, `list-actions` holds the count line and `btn-tag-add` when the rows are people.

`empty-state` is centered Navy at 65% opacity.

Buttons inside the root: `btn-primary` and `btn-tag-confirm` are Navy with white text, 8px corners, 13px, weight 700. `btn-secondary` is white with a `#E2E5E8` border. `btn-tag-add` and `btn-note-add` are Gray with Navy text. `btn-col-toggle` matches the secondary button until `.is-on`, then it fills Navy. An allergy toggle that is on fills Artisan.

`info-banner` is Gray with a `#E2E5E8` border and 8px corners. `info-banner.danger` is white with an Artisan border and Artisan text.

Fields in `filter-bar` and config use 8px corners, a `#E2E5E8` border, and 13px type.

A modal (`tag-modal`) is a 12px card, max-width 420px, with a Navy header and white title. The overlay is `rgba(20,40,60,.45)`.

## What stays in the script

Which bands, which stats, and which columns. Those use the classes above. A one-off grid uses a short page prefix (`sm-` on Student Ministry) so it does not rename `stat-card` or `dash-tab`.
