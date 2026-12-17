# User Tool Standard

This is the look for a script that declares `# Category: User Tool`. How the page runs is [RUNTIME_STANDARD](../RUNTIME_STANDARD.md), including SEC-01a when the subject is the signed-in person. This file assumes that declaration and does not choose another look.

The reference is `PythonTools/UserTools/InvolvementDashboardOverview.py` (the Involvement Dashboard). Paste `Standards/StyleGuides/previews/UserToolPreview.py` into Special Content → Python Scripts as `UserToolPreview`, then open `/PyScriptForm/UserToolPreview`.

The page opens on a search, then shows one subject: an involvement, a person, or the signed-in person's own record. It is wide, card-based, and uses Downriver and Azure.

When the subject is the signed-in person, omit `#Roles=` if a My Data login with no roles must open it. Read `model.UserPeopleId` only. Do not take a people id from the query string. A page that searches other people's records still uses this layout when it lives in `UserTools/`.

## Palette

| Name | Hex | Use |
|---|---|---|
| Downriver | `#012B58` | Search button, header gradient start, stat numbers, active tab, bar fill, count pill |
| Azure | `#019CFF` | Header gradient end, focus ring, hover border, breadcrumb links |
| Linen | `#F5F4E8` | Text on an active tab |
| Hawkes | `#CCEBFF` | Registration (or other detail) section fill |
| Crusta | `#FF7941` | Export button |
| Ink | `#1E293B` | Card titles and result names |
| Slate | `#475569` | Inactive tab text, chart labels |
| Meta | `#64748B` | Stat labels, search meta, breadcrumbs |
| Line | `#E2E8F0` | Input and tab borders |
| Wash | `#F8FAFC` | List rows and the hover fill on a result |
| Track | `#F1F5F9` | Empty bar track |
| Active wash | `#EEF6FF` | The stat or bar that is selected |
| White | `#FFFFFF` | Cards |

Put the hex in the page stylesheet.

## Shell

Root is `dashboard-container`: max-width 1400px, margin auto, padding 20px, system font (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`).

Order on the page:

1. A `selector-card` until a subject is open. White, 12px corners, padding 25px, shadow `0 2px 8px rgba(0,0,0,0.1)`. The heading is 24px Ink. A search icon sits in the heading.
2. `search-row`: a text input and `btn-search`. The input is 16px, padding 12px 14px, 2px Line border, 8px corners. Focus turns the border Azure and clears the outline. The button is Downriver, white text, 8px corners, 16px, weight 600.
3. `search-results` drops under the field (absolute, white, Line border, radius 8px, shadow). Each `search-result-item` is 12px 14px, name in Ink weight 600, meta in Meta at 12px. Hover and the keyboard row use Wash. The hint under the box is Meta at 13px and says how many characters to type.
4. Once a subject is open, `dashboard-header`. It is hidden until then. Fill is `linear-gradient(135deg, #012B58 0%, #012B58 25%, #019CFF 100%)`, white text, 12px corners, shadow `0 4px 15px rgba(1, 43, 88, 0.35)`.
5. Optional `dashboard-header-graphic` on a white band (image max-height 160px), then `dashboard-header-body` in a row: a 64px badge and the text. The title is 32px. The subtitle is white at 90% opacity.
6. `dash-tabs`, hidden until a subject is open, then `display: flex` with an 8px gap. A tab has a 2px Line border, white fill, Slate text, padding 10px 18px, 8px corners, weight 600. The active tab is Downriver with Linen text. Refresh is `dash-tab-refresh`, same chrome, `margin-left: auto`. Hover on refresh uses an Azure border and Downriver text.
7. One `tab-panel` visible at a time (`.active`).

On a phone (720px and under), padding is 10px. The search row stacks, and the search button is full width. The header body stacks, and the title drops from 32px to 24px. Tabs wrap, and Refresh sits with them instead of on the far right. Stat grids are one column. A chart row stacks the label, the bar, and the count. `list-actions` stacks, and Add to Tag is full width. The people table is 12px inside a sideways scroll.

## Numbers and sections

`stats-grid` is `repeat(auto-fit, minmax(200px, 1fr))` with a 20px gap. The cards share the row. They are not a fixed width. One card in that row stops at 50% of the row.

`stat-card` is white, padding 25px, 12px corners, the same card shadow, text centered. The value is 36px bold Downriver. The label is Meta, 14px, uppercase, letter-spacing 0.5px.

A card, chart count, or subgroup count that is built from rows is a link to `#drill-list`. See Numbers and lists in the application style guide. The card uses `stat-card-clickable`. Hover lifts it 1px, deepens the shadow, and sets an Azure border. The active card uses a Downriver border and Active wash. The hint under the label is Meta at 11px.

`section` is the same white card as a stat, with a `section-title` at 20px weight 600 in Ink.

A chart row is a label (160px, Slate, 14px), a Track bar 30px tall with 6px corners, and a Downriver fill with white 12px text. The count sits in a 60px right column, Downriver, weight 600.

A subgroup row is Wash, 6px corners, a 3px Azure left border. The count is a Downriver pill, white text, 12px, fully rounded.

Question cards are white, 1px Line, 10px corners. Hover sets an Azure border and a soft Azure shadow. Links in a breadcrumb are Azure, weight 600.

Filter chips (`grade-gender-filter`) are pills: 2px Line border, white, `#334155` text. Hover uses an Azure border and Downriver text. The active chip fills Downriver with white text.

A people list under a number uses `list-actions`, sortable `col-sort` headers, and `btn-tag-add`. That button is white, with a Line border, Downriver text, and 8px corners.

The registration tab (or any tab that is a form-answer review) fills its sections with Hawkes. Text on that tab is Downriver. The export button is Crusta (`btn-reg-excel`), white text, 8px corners. Hover darkens to `#E56A35`.

## Waiting

A long load uses `loading-overlay` over the container. The card inside has a spinner, a status line, and `btn-cancel-loading`: white, 1px `#CBD5E1` border, `#334155` text, 8px corners.

## What stays in the script

The search target, the tabs, and the charts. Those use the classes above. A one-off block uses a short page prefix so it does not rename `stat-card`, `dash-tab`, or `section`.
