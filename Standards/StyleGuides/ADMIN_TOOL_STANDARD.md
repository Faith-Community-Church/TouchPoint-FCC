# Admin Tool Standard

This is the look for a script that declares `# Category: Admin Tool`. How the page runs, including the confirm-before-write rule, is [RUNTIME_STANDARD](../RUNTIME_STANDARD.md). This file assumes that declaration and does not choose another look.

The reference is `PythonTools/AdminTools/RejoinPastMembers.py`. Paste `Standards/StyleGuides/previews/AdminToolPreview.py` into Special Content → Python Scripts as `AdminToolPreview`, then open `/PyScriptForm/AdminToolPreview`.

The page finds people or involvements and can change those records. Copy the stylesheet below and replace the `rj-` prefix with a short name for that page (`ra-`, `iro-`).

`#Roles=Admin` unless the header names a narrower role and says why.

## Palette

| Name | Hex | Use |
|---|---|---|
| Black Pearl | `#001429` | Body text and field text |
| Downriver | `#012B58` | Header, primary button, column labels |
| Hawkes | `#CCEBFF` | Header subtitle, leader pill |
| Light Gray | `#F5F5F5` | Page background and archived pill fill |
| Forest | `#005C3B` | The write button, and a success note |
| Deep Copper | `#801D13` | Failure note text |
| Vermillion | `#E52300` | Deceased pill text |
| Crusta | `#FF7941` | Archived pill text |
| Azure | `#019CFF` | Links in the meta line and the table |

The page background is Light Gray. Cards use a `#E4E2D6` border. Inputs use a `#CFCABB` border. A success note sits on `#E7F5EE`. A failure note and the deceased pill sit on `#FDECEA`. Table rows are separated by `#EEEEEE`. Secondary text is `#666677` (`#667` in the stylesheet).

## Shell

Root is `rj-root`: max-width 1400px, padding 16px 20px 40px, system font (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`), Black Pearl text, `#F5F5F5` background. Every element inside uses `border-box`.

Order on the page:

1. `rj-head`. Downriver fill, white text, 10px corners, padding 18px 20px. The title is 22px. The subtitle is Hawkes, 14px, and states what the tool will change and what it will leave alone.
2. One `rj-card` for the filters. White, `#E4E2D6` border, 10px corners, padding 16px 18px.
3. `rj-row` lays the fields in a wrapping row, aligned to the bottom, 12px gap. Each `rj-field` is a label stacked on its input, 13px. The input is Black Pearl, `#CFCABB` border, 6px corners, padding 7px 9px.
4. `rj-btn rj-btn-primary` on that row runs the search or preview. Downriver, white text, fully rounded, padding 8px 16px.
5. `rj-note bad` when the search fails. Deep Copper text on `#FDECEA`, 8px corners, 14px.
6. `rj-note ok` after a write. Forest text on `#E7F5EE`. Name who changed. Under it, `rj-results` lists each person, with the detail in `rj-muted`.
7. A second `rj-card` for the results. `rj-meta` names the involvement or person and links it in Azure. Then the count sentence.
8. `rj-table-wrap` around `table.rj`. Headers are Downriver, 12px, slight letter-spacing, and each one is `col-sort` so a click sorts that column. The checkbox column is not a sort header. Cells are 14px with an `#EEEEEE` bottom border. Links are Azure with no underline. An empty value is `rj-muted`. `list-actions` above the table has the count line and `btn-tag-add` when the rows are people. That button is a white pill with Downriver text and a `#E4E2D6` border. The Forest button under the table stays the write. A count that is built from these rows links to `#drill-list`. See Numbers and lists in the application style guide.
9. `rj-btn rj-btn-go` under the table runs the write. Forest, white text, same pill shape. It asks before it runs, and it refuses to run when nothing is checked.

On a phone (720px and under), padding is 10px on the sides and 32px at the bottom. The filter row stacks, and each field and its input is full width. The primary button and the write button are full width. `list-actions` stacks, and Add to Tag is full width. The table stays in `rj-table-wrap` and scrolls sideways at 12px type.

## Status pills

`rj-pill` is 11px, fully rounded, padding 1px 7px, placed after the name.

| Class | Fill | Text | Meaning |
|---|---|---|---|
| `rj-pill dead` | `#FDECEA` | Vermillion | Deceased. Listed, left unchecked. |
| `rj-pill arch` | Light Gray | Crusta | Archived. Listed, left unchecked. |
| `rj-pill lead` | Hawkes | Downriver | Leader, or another status the user should notice. |

## What stays in the script

The filters, the columns, and the sentence in the header. The stylesheet is the block above with the page prefix. A write that emails or changes rows uses the Forest button and confirms the count before it runs.
