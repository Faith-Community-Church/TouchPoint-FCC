# Communications Dashboard

Admin Tool for instance communication lists and a few Media housekeeping actions.

| | |
|---|---|
| **Look** | Admin Tool |
| **Runtime** | `Standards/RUNTIME_STANDARD.md` |
| **Role** | Admin, or Staff **and** Communications |
| **Run** | `/PyScriptForm/CommunicationsDashboard` |

## What it does

- **Home** keeps the centered date range on the combined **How did you hear about this event?** report. The date range sits below the navigation and applies only to that chart.
- **Email** and **SMS** are placeholders for later metrics.
- **Sites & Mobile** lists active involvements with **Show in Sites**, and a separate list of involvements with **Mobile Events** enabled (mobile 3.10). A sub-menu under the tab jumps to Sites, Mobile, or a later section. Each list is collapsible and starts open. Click an involvement title to open that involvement. Check rows and use **Unpublish selected** at the top of the list to clear that flag.
- **Tools** has **Launch Media and Resources**, which opens [Media & Resources](/Media/). **Sermon Guide Sort Order** lists resources on the Sermon Notes tab in the Sermon Outline and Conversation Guides group. **Sort newest start date first** rewrites `DisplayOrder` so the newest start date is at the top.

## Write risk

The sort button changes `Resource.DisplayOrder` (and `UpdateDate`) for that group only. It asks before it runs. It does not rename resources or change start dates.

**Unpublish selected** on Sites clears `ShowInSites`. On Mobile Events it clears `MobileEventsEnabled`. Neither action deletes the involvement or changes registration. Both ask before they run.

**Admin** has full access. Without Admin, a user must have both **Staff** and **Communications**. One of those two roles is not enough.

## Install

1. Special Content → Python Scripts → name `CommunicationsDashboard`
2. Paste `CommunicationsDashboard.py`
3. Open `/PyScriptForm/CommunicationsDashboard`
