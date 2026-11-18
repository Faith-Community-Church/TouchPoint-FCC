#Roles=Admin
# Script: justAddedToNotMember.py
# Purpose: Change every person whose church member status is Just Added to
#   Not Member. TouchPoint Morning Batch runs every morning; this script
#   writes only on the weekdays listed in RUN_ON_WEEKDAYS.
# Author: Jake Pierson
# Date: 2026-11-18
#
# Install: Special Content -> Python Scripts -> name justAddedToNotMember
# Add this line at the end of MorningBatch, not indented under another if:
#   model.CallScript("justAddedToNotMember")
#
# Run Script and /Batch/RunScript print the list and do not update anyone.
# Set FORCE_RUN = True for a one-time manual update, then set it back to False.
# Morning Batch ignores FORCE_RUN, so leaving it on does not make this daily.
#
# Deceased and archived Just Added records are included. The only field
# written is church member status.
#
# IronPython 2.7: print without parentheses; except Exception, ex. No f-strings.

# model.DayOfWeek is 0=Sunday, 1=Monday, ... 6=Saturday.
# Morning Batch runs about 4:30 AM Central, so Monday means early Monday morning.
# Use a list. RUN_ON_WEEKDAYS = 1, 4 is also read as Monday and Thursday.
RUN_ON_WEEKDAYS = [1, 4]

# Applies on a manual run only. Does not change the weekly Morning Batch.
FORCE_RUN = False

# TouchPoint's built-in label is "Not Member". "Not Members" is used when
# that is the description stored in lookup.MemberStatus.
STATUS_FROM_CHOICES = ["Just Added"]
STATUS_TO_CHOICES = ["Not Member", "Not Members"]

# Cap the names written to the batch log. The count above the list is exact.
MAX_LISTED = 200

WEEKDAY_NAMES = [
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]

STATUS_SQL = """
SELECT
    ms.Id,
    LTRIM(RTRIM(ms.Description)) AS Description
FROM lookup.MemberStatus ms
WHERE ms.Description IS NOT NULL
  AND LTRIM(RTRIM(ms.Description)) <> ''
ORDER BY ms.Id
"""

PEOPLE_SQL = """
SELECT
    p.PeopleId,
    COALESCE(
        NULLIF(LTRIM(RTRIM(p.Name2)), ''),
        NULLIF(LTRIM(RTRIM(p.Name)), ''),
        ''
    ) AS PersonName,
    CASE
        WHEN ISNULL(p.IsDeceased, 0) = 1 OR p.DeceasedDate IS NOT NULL THEN 1
        ELSE 0
    END AS IsDeceased,
    CASE
        WHEN ISNULL(p.ArchivedFlag, 0) = 1 THEN 1
        ELSE 0
    END AS IsArchived
FROM dbo.People p
WHERE p.MemberStatusId = CAST(@StatusId AS int)
ORDER BY PersonName, p.PeopleId
"""


def _is_null(val):
    if val is None:
        return True
    try:
        from System import DBNull
        if val is DBNull.Value:
            return True
    except:
        pass
    return False


def _s(val, default=""):
    if _is_null(val):
        return default
    try:
        text = unicode(val).strip()
    except:
        try:
            text = str(val).strip()
        except:
            return default
    if text == "" or text == "None" or text == "null":
        return default
    return text


def _i(val, default=0):
    text = _s(val)
    if text == "":
        return default
    try:
        return int(text)
    except:
        try:
            return int(float(text))
        except:
            return default


def _flag(val):
    if val is True:
        return True
    return _s(val).lower() in ("1", "true", "yes")


def _row(row, name, default=None):
    try:
        val = getattr(row, name)
    except:
        return default
    if _is_null(val):
        return default
    return val


def _ex_msg(ex):
    try:
        msg = _s(ex.Message)
        if msg:
            return msg
    except:
        pass
    return _s(ex)


def _emit(lines):
    for line in lines:
        print line


def _weekday_name(day):
    if day < 0 or day >= len(WEEKDAY_NAMES):
        return "day {0}".format(day)
    return WEEKDAY_NAMES[day]


def _run_days():
    # A bare number still works. A list or "1, 4" is more than one day.
    raw = RUN_ON_WEEKDAYS
    values = []
    try:
        values = [int(raw)]
    except:
        try:
            for value in raw:
                values.append(int(value))
        except:
            return []
    if not values:
        return []
    days = []
    seen = {}
    for day in values:
        if day < 0 or day > 6:
            return []
        if day in seen:
            continue
        seen[day] = 1
        days.append(day)
    return days


def _run_day_text(days):
    names = []
    for day in days:
        names.append(_weekday_name(day))
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return "{0} and {1}".format(names[0], names[1])
    return ", ".join(names[:-1]) + ", and " + names[-1]


def _from_batch():
    try:
        return bool(model.FromMorningBatch)
    except:
        return False


def _load_statuses():
    grouped = {}
    order = []
    for row in list(q.QuerySql(STATUS_SQL)):
        desc = _s(_row(row, "Description"))
        status_id = _i(_row(row, "Id"), 0)
        if desc == "" or status_id <= 0:
            continue
        key = desc.lower()
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append((status_id, desc))
    return grouped, order


def _resolve_status(grouped, choices):
    # First matching choice wins. Duplicate names are refused so we do not
    # guess which lookup row UpdateMemberStatus would write.
    for choice in choices:
        hits = grouped.get(choice.lower())
        if not hits:
            continue
        if len(hits) > 1:
            return None, 'More than one member status is named "{0}".'.format(hits[0][1])
        return hits[0], ""
    wanted = " or ".join(['"{0}"'.format(choice) for choice in choices])
    return None, "No member status named {0}.".format(wanted)


def _status_lines(grouped, order):
    lines = []
    for key in order:
        for status_id, desc in grouped[key]:
            lines.append("  {0}: {1}".format(status_id, desc))
    return lines


def _load_people(status_id):
    params = model.DynamicData()
    params.AddValue("StatusId", str(int(status_id)))
    people = []
    for row in list(q.QuerySql(PEOPLE_SQL, params)):
        people_id = _i(_row(row, "PeopleId"), 0)
        if people_id <= 0:
            continue
        name = _s(_row(row, "PersonName"), "")
        if name == "":
            name = "(no name)"
        people.append({
            "id": people_id,
            "name": name,
            "deceased": _flag(_row(row, "IsDeceased")),
            "archived": _flag(_row(row, "IsArchived")),
        })
    return people


def _person_line(person):
    tags = []
    if person["deceased"]:
        tags.append("deceased")
    if person["archived"]:
        tags.append("archived")
    line = "{0}  {1}".format(person["id"], person["name"])
    if tags:
        line += "  [" + ", ".join(tags) + "]"
    return line


def _append_people(lines, people):
    shown = people[:MAX_LISTED]
    for person in shown:
        lines.append(_person_line(person))
    extra = len(people) - len(shown)
    if extra > 0:
        lines.append("... and {0} more not listed".format(extra))


def _query_label(desc):
    # The text in brackets is the search-builder label. Keep it out of the
    # query when a lookup description could change the condition.
    if desc and "[" not in desc and "]" not in desc and "\n" not in desc and "\r" not in desc:
        return desc
    return "Just Added"


def _update_all(from_id, from_desc, status, problems):
    query = "MemberStatusId = {0}[{1}]".format(int(from_id), _query_label(from_desc))
    try:
        model.UpdateMemberStatus(query, status)
    except Exception, ex:
        problems.append("All-at-once update failed: {0}".format(_ex_msg(ex)))


def _update_each(people, status, problems):
    for person in people:
        try:
            # A PeopleId is a valid query argument for UpdateMemberStatus.
            model.UpdateMemberStatus(int(person["id"]), status)
        except Exception, ex:
            problems.append(
                "{0} ({1}): {2}".format(person["name"], person["id"], _ex_msg(ex))
            )


def _still_just_added(from_id, people):
    left = {}
    for person in _load_people(from_id):
        left[person["id"]] = 1
    remaining = []
    for person in people:
        if person["id"] in left:
            remaining.append(person)
    return remaining


def _convert(from_id, from_desc, to_id, to_desc, people):
    # Description first, because that is how UpdateMemberStatus is documented.
    # The status id is the fallback when the description does not match a row.
    problems = []
    notes = []
    _update_all(from_id, from_desc, to_desc, problems)
    left = _still_just_added(from_id, people)
    if left:
        notes.append(
            "Retrying {0} one person at a time.".format(
                _count_phrase(len(left), "person", "people")
            )
        )
        _update_each(left, to_desc, problems)
        left = _still_just_added(from_id, people)
    if left:
        notes.append("Retrying the rest with status id {0}.".format(int(to_id)))
        _update_each(left, int(to_id), problems)
        left = _still_just_added(from_id, people)
    changed = len(people) - len(left)
    for person in left:
        problems.append(
            "{0} ({1}) is still {2}.".format(person["name"], person["id"], from_desc)
        )
    return changed, left, notes, problems


def _count_phrase(count, singular, plural):
    if count == 1:
        return "1 {0}".format(singular)
    return "{0} {1}".format(count, plural)


def _main():
    lines = ["justAddedToNotMember"]
    run_days = _run_days()
    if not run_days:
        lines.append(
            "RUN_ON_WEEKDAYS must be one or more days from 0 through 6. No changes made."
        )
        _emit(lines)
        raise Exception("RUN_ON_WEEKDAYS must be one or more days from 0 through 6.")

    day = _i(model.DayOfWeek, -1)
    today = _weekday_name(day)
    run_day = _run_day_text(run_days)
    grouped, order = _load_statuses()
    from_status, from_error = _resolve_status(grouped, STATUS_FROM_CHOICES)
    to_status, to_error = _resolve_status(grouped, STATUS_TO_CHOICES)
    if from_status is None or to_status is None:
        lines.append("Could not match member statuses. No changes made.")
        if from_error:
            lines.append(from_error)
        if to_error:
            lines.append(to_error)
        lines.append("Statuses in this database:")
        lines.extend(_status_lines(grouped, order))
        _emit(lines)
        raise Exception("Could not match member statuses.")

    from_id, from_desc = from_status
    to_id, to_desc = to_status
    if from_id == to_id:
        lines.append(
            "{0} and {1} are the same status. No changes made.".format(from_desc, to_desc)
        )
        _emit(lines)
        raise Exception("{0} and {1} are the same status.".format(from_desc, to_desc))

    people = _load_people(from_id)
    from_batch = _from_batch()
    is_run_day = day in run_days
    # FORCE_RUN is only honored outside Morning Batch.
    write = (from_batch and is_run_day) or ((not from_batch) and FORCE_RUN)

    lines.append("Today is {0}. Updates run on {1}.".format(today, run_day))
    lines.append(
        "{0} with status {1}.".format(
            _count_phrase(len(people), "person", "people"),
            from_desc,
        )
    )
    lines.append("Target status: {0}.".format(to_desc))

    if not write:
        if from_batch:
            lines.append("Not the run day. No changes made.")
        else:
            lines.append("Preview only. A manual run does not change records.")
            if is_run_day:
                lines.append(
                    "Today is a run day. Morning Batch writes on its own that morning."
                )
            else:
                lines.append("Morning Batch will make this change on {0}.".format(run_day))
            lines.append(
                "Set FORCE_RUN = True to apply the list below now, then set it back to False."
            )
            _append_people(lines, people)
        _emit(lines)
        return

    if not people:
        if from_batch:
            lines.append("Morning Batch run day. Nothing to change.")
        else:
            lines.append("FORCE_RUN is on. Nothing to change.")
        _emit(lines)
        return

    if from_batch:
        lines.append("Morning Batch run day. Updating now.")
    else:
        lines.append("FORCE_RUN is on. Updating now.")

    changed, left, notes, problems = _convert(from_id, from_desc, to_id, to_desc, people)
    lines.append(
        "Changed {0} from {1} to {2}.".format(
            _count_phrase(changed, "person", "people"),
            from_desc,
            to_desc,
        )
    )
    lines.append(
        "{0} still {1}.".format(
            _count_phrase(len(left), "person is", "people are"),
            from_desc,
        )
    )
    _append_people(lines, people)
    for note in notes:
        lines.append(note)
    for problem in problems:
        lines.append("Problem: " + problem)
    _emit(lines)
    if left:
        raise Exception(
            "{0} still {1}.".format(
                _count_phrase(len(left), "person is", "people are"),
                from_desc,
            )
        )


try:
    _main()
except Exception, ex:
    print "justAddedToNotMember failed: {0}".format(_ex_msg(ex))
    raise
