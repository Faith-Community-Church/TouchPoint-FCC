# Kids Ministry Central

TouchPoint **PyScriptForm** for Faith Kids. Same command-center shape as Student Ministry: weekly attendance, ministry-year events, demographics, and ministry outcomes. Faith Littles, the grades, and Refuge 6 replace small groups.

| | |
|---|---|
| **App title** | Kids Ministry Central |
| **Script** | [`KidsMinistryCentral.py`](KidsMinistryCentral.py) |
| **Author** | Jake Pierson |
| **Runtime** | IronPython 2.7 inside TouchPoint |
| **Write risk** | Config JSON, Add to Tag, and ministry notes (decisions, stories, wins). Attendance and baptisms are read-only. Grade membership is not edited here. |

---

## Run

Special Content → **Python Scripts** → paste the script as `KidsMinistryCentral`.

```text
/PyScriptForm/KidsMinistryCentral
```

**Config:** Special Content → **Text** → `KidsMinistryCentralConfig`  
Open the dashboard as Admin → **Config** and save once to seed the file. An empty Org# hides that class instead of crashing.

---

## How this differs from Student Ministry

| Piece | Kids Ministry |
|---|---|
| **Classes** | Faith Littles, Kindergarten through 3rd grade, **Crew 45: 4th Grade**, **Crew 45: 5th Grade**, and **Refuge 6** (its own program, not a class). Each one is an involvement. Faith Littles is the first group on the Grades page and under the Home **Grades** toggle. It is not a promotion step into kindergarten. |
| **Two Org#s** | **Org#** is the roster. **Previous Org#** stays 0 until the new registration-form involvements exist. Then put the new involvement in Org# and move today’s number to previous Org#. For about three years, attendance on a date uses the roster Org# when that org met, otherwise the previous Org#. Clear previous Org# after that, once comparisons no longer need the old pool. |
| **Attendance** | Year-over-year shifts the dates. Home opens on either **Faith Kids** or **Faith Littles**; selecting one clears the other. The first load uses this week, this month, and last month only, so it does not hold the TouchPoint session on a multi-year read. **Load history** brings back comparisons, fiscal-quarter averages, and registration history. Opening a tile list loads only that list. The both-services row is four equal tiles: Present Week, This Month, Last Month, and FY unique vs Sunday. 9:00 AM and 11:00 AM are short rows, labeled on the left, with three equal tiles across the row. Faith Kids is Kindergarten through Refuge 6. |
| **New registrations** | Under the fiscal-quarter averages. Faith Littles is the first time a child joins Faith Littles. Kindergarten through Refuge 6 share one history: a child who was ever enrolled in any of those grades is not counted again when they register for a later grade. Moving from the previous Org# to the roster Org# does not count. One person counts once per quarter. A quarter that has not started shows —. |
| **Week** | Defaults to Sunday (`week_start_dow` 6). Change it on Config if Kids meets another day. |
| **Sunday in-person** | Same as Student Ministry: Org# **35** (head count, two Sunday meetings). |
| **Events** | Next Generation program **1112**. Event **division is not 46**. Set the Kids event division on Config. Until that Id is set, the event list stays empty. |
| **Leaders** | Two leader involvements: **Faith Littles**, and **Faith Kids** (Kindergarten through Crew 45 and Refuge 6). SubGroups **Greeters**, **Supervisors**, **Teachers**, and **Shepherds**. A person can be in more than one. Serves shows the class they are enrolled on, otherwise the leader pool. |
| **Volunteer management** | A second view on the Volunteers tab, shaped like Awana. Application, background check, trainings, and handbook stay unmapped until those Kids sources are confirmed. |
| **Keywords** | Each note is the ministry keyword **and** one outcome keyword. A decision note is not also required to be a story. Default ministry keyword: `Ministry: Kids` (confirm the real keyword name on Config). |
| **Baptisms** | `People.BaptismDate` in the current July–June ministry year, and the child is **currently enrolled** on a class roster (the Org#, or the previous Org# when the Org# is still 0). |
| **Census** | Kindergarten into 1st through Crew 45: 5th Grade into Refuge 6. Last May uses the younger class previous Org# when that is set. |
| **Comparisons** | Kids on a class roster who are also in the **Student Ministry** division, and kids who are also in the **Awana** division. |
| **Volunteers** | Onboarding URL and prospect list Org# **85** match Student Ministry. Serving-outside uses Volunteer Program **1120**. |

Ministry year is July 1 – June 30.

---

## Roles

| Role | Access |
|------|--------|
| **(Staff or Elders) and Next Gen** | All work tabs |
| **View Only** (role name in Config) | Same tabs, no Tag / notes |
| **Admin** | Config tab |

---

## First-time setup

1. Paste the Python script.
2. Open the dashboard as Admin → Config.
3. Enter the Faith Littles, Kindergarten through 5th, and Refuge 6 Org#s, plus the Faith Littles leaders Org# and the Faith Kids leaders Org#. Leave each previous Org# at 0 until the new registration form exists. Create Greeters, Supervisors, Teachers, and Shepherds on both leader involvements.
4. Confirm the ministry keyword name. Set the Kids event division Id, the Student Ministry division Id, and the Awana division Id.
5. Save. Turn on **Faith Littles**, **Faith Kids**, **Grades**, **FQ averages**, and **Comparisons** on Home to check attendance and new registrations.
