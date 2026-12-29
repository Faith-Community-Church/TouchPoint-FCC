# Diacate Member Care

Staff page for deacon member care on one involvement. The roster lists current members with phone, Known, MC Member, and Assigned Deacon. A contact card shows basic demographics. Notes use the keyword Deacon Note. Status changes subgroup membership and Assigned Deacon. New Members finds church Members who are not in the involvement and can import them.

This is a User Tool. The involvement is fixed at 1987. Opening the page shows the shell, then the roster loads.

## Access

The script role is Admin, Staff, or Elders. Any one of those roles may open the page. The same set is checked in code on GET and POST, because `/PyScriptForm` ignores the `#Roles=` header.

Access alone is not enough. The Involvement Dashboard uses Access, but this page shows addresses, phone numbers, emails, birthdays, and deacon notes, and it can change membership. Elders are included so deacon care can use the tool.

## Write risk

The roster, contact card, note list, and New Members list only read data.

These actions write, and only after the confirm step, and only on a POST:

- **Save note** creates a TouchPoint note about that person. The default keyword is Deacon Note. The note is limited to the Staff role, matching Volunteer Onboarding.
- **Save** or **Update selected** on Status can add or remove the Known subgroup, set In MC or Not in MC (those two stay mutually exclusive), and set or clear the Assigned Deacon extra value.
- **Import** adds selected people to involvement 1987 with `model.JoinOrg`. Only living people whose member status is Member and who are not already current members are accepted.
- **Add to Tag** adds the people still visible on the current list to a tag.

A GET never writes. Targets are checked against the expected set before a write: roster members for notes and status, and Member-status people outside the involvement for import.

## Config

These names live at the top of the script:

- `ORG_ID` — 1987
- `SUBGROUP_KNOWN` — Known
- `SUBGROUP_IN_MC` — In MC
- `SUBGROUP_NOT_IN_MC` — Not in MC
- `EV_ASSIGNED_DEACON` — Assigned Deacon
- `NOTE_KEYWORD` — Deacon Note
- `MEMBER_STATUS_MEMBER` — Member

Phone uses the cell number when it is present, otherwise the family home phone. Known shows Yes when the person is in the Known subgroup, and is blank otherwise. MC Member shows In MC or Not in MC. Assigned Deacon is the extra value of that name.

Deceased and archived people are left off every list. Current membership means the person is on the involvement, not pending, and has no inactive date.

## Using the page

1. Open `/PyScriptForm/diacateMemberCare`.
2. On Roster, click a column header to sort. Use the filter under a heading to narrow that column. The person icon opens the contact card. The plus icon adds a note. The note icon appears when Deacon Note records exist and opens those notes.
3. On Status, change one person and click Save, or select several people and use Update selected.
4. On New Members, import one person or the selected rows.

Name links open the TouchPoint person record in a new tab. The involvement name opens `/Org/1987`.

## Install

1. Special Content → Python Scripts → paste the script. Name it `diacateMemberCare`.
2. Confirm the subgroups Known, In MC, and Not in MC exist on involvement 1987, or let the first status save create a missing subgroup (`AddSubGroup` creates a subgroup that is not already there).
3. Confirm the extra value Assigned Deacon and the keyword Deacon Note exist.
4. Open `/PyScriptForm/diacateMemberCare`.

The repo copy lives in `PythonTools/UserTools/diacateMemberCare/`.
