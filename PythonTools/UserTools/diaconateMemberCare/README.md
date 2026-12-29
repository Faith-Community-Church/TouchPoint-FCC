# Diaconate Member Care

Staff page for deacon member care on one involvement. The roster lists current members with phone, Known, MC Member, MC, and Assigned Deacon. A contact card shows basic demographics. Notes use the keyword Deacon Note and are limited to the Diaconate role. Status Update changes subgroup membership and Assigned Deacon. MC Check lists roster members who are not in a Missional Community. New Member Import finds church Members who are not in the involvement and can import them.

This is a User Tool. The involvement is fixed at 1987. Opening the page shows the shell, then the roster loads.

## Access

The script role is Admin, Staff, Elders, or Diaconate. Any one of those roles may open the page. The same set is checked in code on GET and POST, because `/PyScriptForm` ignores the `#Roles=` header.

Access alone is not enough. The Involvement Dashboard uses Access, but this page shows addresses, phone numbers, emails, birthdays, and deacon notes, and it can change membership. Elders and Diaconate are included so deacon care can use the tool.

## Notes and role limits

Add a Note defaults to the keyword Deacon Note and Limit to Role **Diaconate**. The role is resolved by name from `dbo.Roles`. If that role does not exist, the save is refused and no note is created. The script does not fall back to an unrestricted note.

TouchPoint shows a role-limited note only to:

- a user who has that role
- the note owner or assignee
- a user with ViewPrivateTouchpoints

Admin, Staff, and Elders do not see a Diaconate-limited note unless they also have Diaconate, ViewPrivateTouchpoints, or they own or are assigned the note. The note icon and the note list on this page follow that same rule. A viewer who can open the page but cannot see those notes will not get a note icon for them.

Access concern: a Staff or Elders user without the Diaconate role can open this page, including contact cards and status changes, but will not see Diaconate-limited notes. Adding Diaconate to the page roles lets deacons open the page. It does not give Staff or Elders the Diaconate role, so those users still cannot read the limited notes. Give the Diaconate role to anyone who should read Deacon Note records.

## Write risk

The roster, contact card, note list, MC Check, and New Member Import list only read data.

These actions write, and only after the confirm step, and only on a POST:

- **Save note** creates a TouchPoint note about that person. The default keyword is Deacon Note. The note is limited to the Diaconate role.
- **Save** or **Update selected** on Status Update can add or remove the Known subgroup, set In MC or Not in MC (those two stay mutually exclusive), and set or clear the Assigned Deacon extra value. The confirmation states how many people will be updated. One status request updates at most `STATUS_BATCH` people. A larger selection is sent in groups of that size after the one confirmation.
- **Import** adds selected people to involvement 1987 with `model.JoinOrg`. Only living people whose member status is Member and who are not already current members are accepted. The confirmation states how many people will be imported. One import request joins at most `IMPORT_BATCH` people. A larger selection is sent in groups of that size after the one confirmation.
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
- `NOTE_LIMIT_ROLE` — Diaconate
- `MC_ORG_TYPE` — Missional Community
- `MEMBER_STATUS_MEMBER` — Member
- `IMPORT_CAP` — 2000, the most people New Member Import lists
- `IMPORT_BATCH` — 100, the most people one import request will join
- `STATUS_BATCH` — 100, the most people one status request will update

Phone uses the cell number when it is present, otherwise the family home phone. Known shows Yes when the person is in the Known subgroup, and is blank otherwise. MC Member shows In MC or Not in MC. Assigned Deacon is the extra value of that name.

MC lists the active Missional Community involvements the person is currently enrolled in. Current enrollment means not pending and no inactive date. Active means involvement status 30. The involvement name opens `/Org/{id}` in a new tab. Hovering the name shows that involvement's leaders. Leaders are current members whose member type has attendance type 10, or whose member type description contains Leader. Leaders are loaded in one query for the involvements on the roster. An involvement the viewer cannot open, because of Limit to Role or OrgLeadersOnly, is left off the MC column and does not count as a Missional Community enrollment for MC Check.

MC Check lists roster members with no such current enrollment.

Deceased and archived people are left off every list. Current membership on involvement 1987 means the person is on the involvement, not pending, and has no inactive date.

## Using the page

1. Open `/PyScriptForm/diaconateMemberCare`.
2. On Roster, click a column header to sort. Use the filter under a heading to narrow that column. The person icon opens the contact card. The plus icon adds a note. The note icon appears when Deacon Note records the viewer may see exist, and opens those notes.
3. On Status Update, use the header checkbox to select or clear the rows currently shown. The checkbox shows a partial state when only some shown rows are selected. Change one person and click Save, or select several people and use Update selected. The confirmation states how many people will be updated. A selection larger than 100 is updated in groups of 100 after that confirmation.
4. On MC Check, review roster members who are not in a Missional Community.
5. On New Member Import, use the header checkbox to select or clear the rows currently shown. The checkbox shows a partial state when only some shown rows are selected. Import one person, or import the selected rows. The confirmation states how many people will be imported. The list shows up to 2000 people. A selection larger than 100 is imported in groups of 100 after that confirmation.

Name links open the TouchPoint person record in a new tab. The involvement name opens `/Org/1987`.

## Install

1. Special Content → Python Scripts → paste the script. Name it `diaconateMemberCare`.
2. Confirm the subgroups Known, In MC, and Not in MC exist on involvement 1987, or let the first status save create a missing subgroup (`AddSubGroup` creates a subgroup that is not already there).
3. Confirm the extra value Assigned Deacon, the keyword Deacon Note, and the role Diaconate exist. Notes are not saved if the Diaconate role is missing.
4. Confirm Missional Community involvements use the Involvement Type description Missional Community.
5. Open `/PyScriptForm/diaconateMemberCare`.

The repo copy lives in `PythonTools/UserTools/diaconateMemberCare/`.
