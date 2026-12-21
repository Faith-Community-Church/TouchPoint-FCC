# Prayer Feed Manager

User Tool for one person to approve mobile prayer requests and to write a new prayer note.

The page opens on **Waiting on Approval**. **Active Prayer Requests** is what the app is showing now. **Write a note** searches for a person, then saves a note on that record.

## Write risk

Search and the two lists only read data. These actions write, and each one asks before it runs:

- **Approve for the feed** adds the Include in Prayer Feed keyword and marks the prayer post approved, which is what the app reads.
- **Take out of the feed** removes that keyword and archives the prayer post. The task or note stays on the person record.
- **Save note** creates a note. If **Include in the prayer feed** is checked, it also posts that note to the app.
- **Add to Tag** adds the people on the visible list to a tag.

Writes happen only on POST, after the role check.

## What it lists

Inbound app prayers are usually tasks when **Make Task Owner** is set. The prayer text is on the task. Notes written on this page store the text on the note.

The lists include tasks and notes tagged **Mobile App**, **Mobile Prayer App**, or **Mobile Prayer Request** (`PR5000`). Completed tasks stay off the page. Notes cannot be completed, so they stay until they are archived.

A request is active when its latest prayer post is Approved. If **MobilePrayerFeedRequireApproval** is off, Unknown also counts as active. **MobilePrayerFeedDuration** drops older posts off the app, and off the Active list, after that many days.

Anonymous requests still show the real name here, with an **Anonymous in the app** badge. Approving does not clear that flag.

## Config

| Setting | What it does |
|---|---|
| `#Roles=Admin` and `ROLES` | Who can open the page. `/PyScriptForm` ignores the header, so the script checks the same role in code. |
| `MANAGER_PEOPLE_ID` | `0` leaves the page open to anyone with that role. Set it to the manager's PeopleId to lock the page to that person. |
| `LimitToRoleForPrayerRequests` | Copied onto new notes, same as the app. |
| `MobilePrayerFeedRequireApproval` | Whether Unknown posts wait for approval. |
| `MobilePrayerFeedDuration` | How many days a prayer stays in the app. |
| `MobileCampusLimitPrayerRequests` | Shown in the help text. People in the app only see prayers for their campus. |

The Mobile Prayer Request (`PR5000`) and Include in Prayer Feed (`PR5002`) keywords must exist under Admin, Lookup Codes, Keywords.

## Install

1. Special Content → Python Scripts → paste the script. Name it `PrayerFeedManager`.
2. Open `/PyScriptForm/PrayerFeedManager`.
3. Confirm Waiting on Approval loads, then approve one test request and check the app.

The repo copy lives in `PythonTools/UserTools/PrayerFeedManager/`.
