#Roles=Admin
# Category: User Tool
# Runtime: Standards/RUNTIME_STANDARD.md
# Script: PrayerFeedManager.py
# Purpose: User tool for one person to write a prayer note and to approve
#   prayer requests that arrive from the mobile app.
#   With Make Task Owner set, the app saves those requests as tasks. The
#   prayer text is on the task. This page lists tasks and notes tagged
#   Mobile App, Mobile Prayer App, or Mobile Prayer Request (PR5000).
#   Approve adds Include in Prayer Feed (PR5002) and marks the prayer post
#   approved. The app reads that post. TouchPoints does this on its own save;
#   this page writes the post because a Python save does not.
# Author: Jake Pierson
# Date: 2026-12-18
#
# Install: Special Content -> Python Scripts -> name PrayerFeedManager
# Run: /PyScriptForm/PrayerFeedManager
# Repo: PythonTools/UserTools/PrayerFeedManager/PrayerFeedManager.py
#
# The first line and ROLES are the same set. /PyScriptForm ignores the
# header, so the script also calls model.UserIsInRole before any query.
# Set MANAGER_PEOPLE_ID to their PeopleId to lock the page to them.
#
# New prayers written here are notes. Inbound app prayers are usually tasks.
#
# IronPython 2.7 (TouchPoint):
#   print without parentheses; except Exception, ex
#   GET paints the shell only. Lists, search, and writes are POST
#   tiles. A POST prints JSON and does not replace the page.
#   Reads use q.QuerySql and model.DynamicData. Do not assign to q.
#   model.ExecuteSql is debug-only. Writes use CMSDataContext.
#   Do not import System.Data. That import fails here with
#   "No module named Data".

# Same names as the #Roles= line. Any one of them may open the page.
ROLES = ('Admin',)

# 0 leaves the page open to anyone with a role in ROLES.
# Set this to the manager's PeopleId to lock the page to that person.
MANAGER_PEOPLE_ID = 0

MOBILE_CODE = 'PR5000'
FEED_CODE = 'PR5002'
ANON_CODE = 'PR5003'
NOTE_LIMIT = 2000
SEARCH_MIN = 2
SEARCH_CAP = 12
WAITING_CAP = 80
FEED_SHOW = 80

# Descriptions the approval list watches, plus the app keyword PR5000.
MOBILE_LABELS = ('mobile app', 'mobile prayer app', 'mobile prayer request')

# UserPost.PostType for a prayer, and the statuses the app feed reads.
POST_PRAYER = 3
STATUS_UNKNOWN = 0
STATUS_APPROVED = 1
STATUS_ARCHIVED = 3
# TaskNote.StatusId for a finished task. Notes use a different status.
TASK_COMPLETE = 1

SCRIPT_PATH = '/PyScriptForm/PrayerFeedManager'
SCRIPT_NAME = 'PrayerFeedManager'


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


def _s(val, default=''):
    if _is_null(val):
        return default
    try:
        s = unicode(val).strip()
    except:
        try:
            s = str(val).strip()
        except:
            return default
    if s == '' or s == 'None' or s == 'null':
        return default
    return s


def _i(val, default=0):
    s = _s(val)
    if not s:
        return default
    try:
        return int(s)
    except:
        try:
            return int(float(s))
        except:
            return default


def _html(val):
    s = _s(val)
    return (s.replace('&', '&amp;')
             .replace('<', '&lt;')
             .replace('>', '&gt;')
             .replace('"', '&quot;')
             .replace("'", '&#39;'))


def _form_val(name, default=''):
    # Form posts and the redirect query land in model.Dictionary.
    # Do not read a bare Data name. IronPython treats that as an import.
    try:
        if model.DataHas(name):
            return _s(model.Dictionary(name), default)
    except:
        pass
    try:
        from System.Web import HttpContext
        req = HttpContext.Current.Request
        if req.Form is not None and req.Form[name] is not None:
            return _s(req.Form[name], default)
        if req.QueryString is not None and req.QueryString[name] is not None:
            return _s(req.QueryString[name], default)
    except:
        pass
    try:
        data = model.Data
        if data is not None:
            v = data.GetValue(name)
            if not _is_null(v):
                return _s(v, default)
    except:
        pass
    return default


def _is_post():
    try:
        return _s(model.HttpMethod).lower() == 'post'
    except:
        return False


def _row(row, name, default=None):
    try:
        v = getattr(row, name)
    except:
        return default
    if _is_null(v):
        return default
    return v


def _user_pid():
    try:
        return _i(model.UserPeopleId, 0)
    except:
        return 0


def _role_ok():
    # SEC-01: /PyScriptForm does not read #Roles=. Check the same names.
    for name in ROLES:
        try:
            if model.UserIsInRole(name):
                return True
        except:
            return False
    return False


def _allowed(people_id):
    if people_id <= 0:
        return False
    if MANAGER_PEOPLE_ID > 0 and people_id != MANAGER_PEOPLE_ID:
        return False
    return True


def _query(sql, pairs=None):
    # q is TouchPoint's query object. Do not assign to it.
    if not pairs:
        rows = q.QuerySql(sql)
    else:
        p = model.DynamicData()
        for name, val in pairs:
            p.AddValue(name, val)
        rows = q.QuerySql(sql, p)
    if rows is None:
        return []
    return list(rows)


def _bind_script_path():
    global SCRIPT_PATH, SCRIPT_NAME
    name = ''
    try:
        name = _s(model.ScriptName)
    except:
        name = ''
    if not name:
        name = 'PrayerFeedManager'
    SCRIPT_NAME = name
    try:
        import urllib
        safe = urllib.quote(name.encode('utf-8'))
    except:
        safe = name
    SCRIPT_PATH = '/PyScriptForm/' + safe


def _church_now():
    try:
        dt = model.DateTime
    except:
        return None
    if _is_null(dt):
        return None
    return dt


def _when(val):
    if _is_null(val):
        return ''
    try:
        return val.ToString('MMM d, yyyy h:mm tt')
    except:
        return _s(val)


def _setting_true(name):
    try:
        return _s(model.Setting(name, '')).lower() == 'true'
    except:
        return False


def _setting_int(name):
    try:
        return _i(model.Setting(name, ''), 0)
    except:
        return 0


def _like_term(raw):
    s = _s(raw)
    s = s.replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')
    return '%' + s + '%'


def _norm(val):
    return _s(val).lower()


def _keywords():
    rows = _query("""
SELECT k.Code, k.KeywordId, k.Description
FROM dbo.Keyword k
WHERE k.Code IN ('PR5000', 'PR5002', 'PR5003')
   OR LOWER(LTRIM(RTRIM(k.Description))) IN (
        'mobile app', 'mobile prayer app', 'mobile prayer request'
   )
""")
    by_code = {}
    mobile_ids = []
    seen = {}
    label_by_id = {}
    feed_id = 0
    anon_id = 0
    for row in rows:
        code = _s(_row(row, 'Code'))
        kid = _i(_row(row, 'KeywordId'), 0)
        desc = _s(_row(row, 'Description'))
        if kid <= 0:
            continue
        if code and code not in by_code:
            by_code[code] = kid
        if code == FEED_CODE:
            feed_id = kid
        elif code == ANON_CODE:
            anon_id = kid
        if code == MOBILE_CODE or _norm(desc) in MOBILE_LABELS:
            if kid not in seen:
                seen[kid] = 1
                mobile_ids.append(kid)
                label_by_id[kid] = desc or 'Mobile Prayer Request'
    if feed_id <= 0 and FEED_CODE in by_code:
        feed_id = by_code[FEED_CODE]
    if anon_id <= 0 and ANON_CODE in by_code:
        anon_id = by_code[ANON_CODE]
    labels = []
    seen_desc = {}
    ranked = []
    for kid in mobile_ids:
        desc = label_by_id.get(kid, '')
        key = _norm(desc)
        if not key or key in seen_desc:
            continue
        seen_desc[key] = 1
        rank = 9
        if key == 'mobile prayer request':
            rank = 0
        elif key == 'mobile app':
            rank = 1
        elif key == 'mobile prayer app':
            rank = 2
        ranked.append((rank, desc))
    ranked.sort()
    for rank, desc in ranked:
        labels.append(desc)
    missing = []
    if not mobile_ids:
        missing.append('Mobile App, Mobile Prayer App, or Mobile Prayer Request')
    elif MOBILE_CODE not in by_code:
        missing.append('Mobile Prayer Request (PR5000)')
    if feed_id <= 0:
        missing.append('Include in Prayer Feed (PR5002)')
    return {
        'by_code': by_code,
        'mobile_ids': mobile_ids,
        'feed_id': feed_id,
        'anon_id': anon_id,
        'labels': labels,
        'missing': missing,
    }


def _prayer_role_id():
    # Same limit the app uses when it saves a prayer request.
    try:
        name = _s(model.Setting('LimitToRoleForPrayerRequests', ''))
    except:
        name = ''
    if not name:
        return None
    rows = _query("""
SELECT TOP 1 r.RoleId
FROM dbo.Roles r
WHERE r.RoleName = @RoleName
""", [('RoleName', name)])
    if not rows:
        return None
    rid = _i(_row(rows[0], 'RoleId'), 0)
    if rid <= 0:
        return None
    return rid


def _person_meta(row):
    parts = []
    age = _row(row, 'Age', None)
    if not _is_null(age) and _s(age) != '':
        parts.append('Age ' + _s(age))
    email = _s(_row(row, 'EmailAddress'))
    if email:
        parts.append(email)
    return u' | '.join(parts)


def _person(people_id):
    people_id = _i(people_id, 0)
    if people_id <= 0:
        return None
    rows = _query("""
SELECT
    p.PeopleId,
    COALESCE(
        NULLIF(LTRIM(RTRIM(p.Name2)), ''),
        NULLIF(LTRIM(RTRIM(p.Name)), ''),
        ''
    ) AS PersonName,
    p.Age,
    p.EmailAddress,
    CASE
        WHEN p.DeceasedDate IS NOT NULL OR ISNULL(p.ArchivedFlag, 0) = 1 THEN 1
        ELSE 0
    END AS IsBlocked
FROM dbo.People p
WHERE p.PeopleId = @PeopleId
""", [('PeopleId', people_id)])
    if not rows:
        return None
    row = rows[0]
    if _i(_row(row, 'IsBlocked'), 0) == 1:
        return None
    pid = _i(_row(row, 'PeopleId'), 0)
    if pid <= 0:
        return None
    return {
        'id': pid,
        'name': _s(_row(row, 'PersonName')) or ('Person ' + str(pid)),
        'meta': _person_meta(row),
    }


def _search_people(find):
    term = _s(find)
    people_id = 0
    if term.isdigit():
        people_id = _i(term, 0)
    if people_id <= 0 and len(term) < SEARCH_MIN:
        return []
    return _query("""
SELECT TOP """ + str(int(SEARCH_CAP)) + """
    p.PeopleId,
    COALESCE(
        NULLIF(LTRIM(RTRIM(p.Name2)), ''),
        NULLIF(LTRIM(RTRIM(p.Name)), ''),
        ''
    ) AS PersonName,
    p.Age,
    p.EmailAddress
FROM dbo.People p
WHERE p.DeceasedDate IS NULL
  AND ISNULL(p.ArchivedFlag, 0) = 0
  AND (
        p.Name2 LIKE @Find
        OR p.Name LIKE @Find
        OR p.FirstName LIKE @Find
        OR p.LastName LIKE @Find
        OR p.NickName LIKE @Find
        OR p.EmailAddress LIKE @Find
        OR (@PeopleId > 0 AND p.PeopleId = @PeopleId)
      )
ORDER BY PersonName, p.PeopleId
""", [('Find', _like_term(term)), ('PeopleId', people_id)])


def _id_params(prefix, ids):
    # Ids come from the keyword table, not from the form.
    names = []
    pairs = []
    n = 0
    seen = {}
    for kid in ids:
        kid = _i(kid, 0)
        if kid <= 0 or kid in seen:
            continue
        seen[kid] = 1
        name = prefix + str(n)
        n += 1
        names.append('@' + name)
        pairs.append((name, kid))
    return names, pairs


def _feed_start(duration_days):
    # The app hides prayers whose post is older than MobilePrayerFeedDuration.
    days = _i(duration_days, 0)
    if days <= 0:
        return None
    now = _church_now()
    if now is None:
        return None
    try:
        return now.AddDays(-1 * days)
    except:
        return None


def _queue(mobile_ids, anon_id, approval_required, posted, duration_days):
    names, pairs = _id_params('Mobile', mobile_ids)
    if not names:
        return []
    cap = FEED_SHOW if posted else WAITING_CAP
    pairs.append(('AnonKeywordId', int(anon_id or 0)))
    pairs.append(('ApprovalRequired', 1 if approval_required else 0))
    feed_start = _feed_start(duration_days) if posted else None
    duration_sql = ''
    if posted and feed_start is not None:
        pairs.append(('FeedStart', feed_start))
        duration_sql = """
  AND latest.CreatedDate >= @FeedStart
"""
    # Latest prayer post decides whether the app is showing this request.
    if posted:
        status_sql = """
  AND (
        latest.PostStatus = """ + str(int(STATUS_APPROVED)) + """
        OR (
            @ApprovalRequired = 0
            AND latest.PostStatus = """ + str(int(STATUS_UNKNOWN)) + """
        )
      )
"""
    else:
        status_sql = """
  AND (
        latest.PostStatus IS NULL
        OR (
            latest.PostStatus <> """ + str(int(STATUS_APPROVED)) + """
            AND NOT (
                @ApprovalRequired = 0
                AND latest.PostStatus = """ + str(int(STATUS_UNKNOWN)) + """
            )
        )
      )
"""
    return _query("""
SELECT TOP """ + str(int(cap)) + """
    tn.TaskNoteId,
    tn.CreatedDate,
    LEFT(tn.Notes, 180) AS Notes,
    LEFT(tn.Instructions, 180) AS Instructions,
    tn.AboutPersonId,
    ISNULL(tn.IsNote, 0) AS IsNote,
    COALESCE(
        NULLIF(LTRIM(RTRIM(p.Name2)), ''),
        NULLIF(LTRIM(RTRIM(p.Name)), ''),
        ''
    ) AS PersonName,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dbo.TaskNoteKeyword tnk
        WHERE tnk.TaskNoteId = tn.TaskNoteId
          AND tnk.KeywordId = @AnonKeywordId
          AND @AnonKeywordId > 0
    ) THEN 1 ELSE 0 END AS IsAnonymous,
    latest.PostStatus
FROM dbo.TaskNote tn
LEFT JOIN dbo.People p ON p.PeopleId = tn.AboutPersonId
OUTER APPLY (
    SELECT TOP 1 up.PostStatus, up.CreatedDate
    FROM dbo.UserPost up
    WHERE up.TaskNoteId = tn.TaskNoteId
      AND up.PostType = 3
      AND up.DeletedDate IS NULL
    ORDER BY up.Id DESC
) latest
WHERE ISNULL(tn.IsArchived, 0) = 0
  AND NOT (
        ISNULL(tn.IsNote, 0) = 0
        AND (tn.StatusId = """ + str(int(TASK_COMPLETE)) + """ OR tn.CompletedDate IS NOT NULL)
      )
  AND EXISTS (
        SELECT 1
        FROM dbo.TaskNoteKeyword mob
        WHERE mob.TaskNoteId = tn.TaskNoteId
          AND mob.KeywordId IN (""" + ', '.join(names) + """)
      )
""" + status_sql + duration_sql + """
ORDER BY tn.CreatedDate DESC, tn.TaskNoteId DESC
""", pairs)


def _load_item(task_note_id, mobile_ids, anon_id):
    names, pairs = _id_params('Mobile', mobile_ids)
    if not names:
        return None
    pairs.append(('TaskNoteId', int(task_note_id)))
    pairs.append(('AnonKeywordId', int(anon_id or 0)))
    rows = _query("""
SELECT
    tn.TaskNoteId,
    tn.Notes,
    tn.Instructions,
    tn.CreatedBy,
    tn.OwnerId,
    tn.AboutPersonId,
    tn.CreatedDate,
    tn.CompletedDate,
    tn.StatusId,
    ISNULL(tn.IsNote, 0) AS IsNote,
    ISNULL(tn.IsArchived, 0) AS IsArchived,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dbo.TaskNoteKeyword tnk
        WHERE tnk.TaskNoteId = tn.TaskNoteId
          AND tnk.KeywordId IN (""" + ', '.join(names) + """)
    ) THEN 1 ELSE 0 END AS HasMobile,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dbo.TaskNoteKeyword tnk
        WHERE tnk.TaskNoteId = tn.TaskNoteId
          AND tnk.KeywordId = @AnonKeywordId
          AND @AnonKeywordId > 0
    ) THEN 1 ELSE 0 END AS IsAnonymous
FROM dbo.TaskNote tn
WHERE tn.TaskNoteId = @TaskNoteId
""", pairs)
    if not rows:
        return None
    return rows[0]


def _feed_text(val):
    s = _s(val)
    if len(s) > NOTE_LIMIT:
        s = s[:NOTE_LIMIT]
    return s


def _preview(val):
    s = ' '.join(_s(val).split())
    if len(s) <= 140:
        return s
    return s[:140].rstrip() + '...'


def _body(row):
    # App tasks store the prayer on Instructions. Notes store it on Notes.
    is_note = _row(row, 'IsNote', None)
    if _is_null(is_note) or _i(is_note, 0) == 1:
        return _s(_row(row, 'Notes'))
    text = _s(_row(row, 'Instructions'))
    if text:
        return text
    return _s(_row(row, 'Notes'))


def _in_feed(row, approval_required):
    raw = _row(row, 'PostStatus', None)
    if _is_null(raw) or _s(raw) == '':
        return False
    status = _i(raw, -1)
    if status == STATUS_APPROVED:
        return True
    if (not approval_required) and status == STATUS_UNKNOWN:
        return True
    return False


def _writable_db():
    # model.ExecuteSql only runs when TouchPoint is in debug.
    from System import Array, Object, Type
    from System.Reflection import BindingFlags
    t = Type.GetType('CmsData.CMSDataContext, CmsData')
    if t is None:
        try:
            import clr
            clr.AddReference('CmsData')
        except:
            pass
        t = Type.GetType('CmsData.CMSDataContext, CmsData')
    if t is None:
        raise Exception('Could not load CMSDataContext.')
    host = _s(model.DatabaseName)
    if not host:
        raise Exception('Could not read the church database name.')
    flags = BindingFlags.Public | BindingFlags.Static
    chosen = None
    for method in t.GetMethods(flags):
        if method.Name != 'Create':
            continue
        ps = method.GetParameters()
        if len(ps) == 2 and _s(ps[1].ParameterType.FullName) == 'System.Boolean':
            chosen = method
            break
    if chosen is None:
        raise Exception('Could not find CMSDataContext.Create.')
    # False means the writable connection, not the read-only login.
    args = Array[Object]([host, False])
    db = chosen.Invoke(None, args)
    if db is None:
        raise Exception('Could not open a writable database connection.')
    return db


def _cmd(db, sql, args):
    packed = tuple(args)
    n = db.ExecuteCommand(sql, *packed)
    if n is None:
        return 0
    return int(n)


def _connection_is_open(conn):
    # ConnectionState.Open is 1. Compare without importing System.Data.
    try:
        if str(conn.State) == 'Open':
            return True
    except:
        pass
    try:
        return int(conn.State) == 1
    except:
        return False


def _begin():
    db = _writable_db()
    conn = db.Connection
    if not _connection_is_open(conn):
        conn.Open()
    tran = conn.BeginTransaction()
    db.Transaction = tran
    return db, tran


def _publish_row(note, user_id, feed_id):
    _publish(
        _i(_row(note, 'TaskNoteId'), 0),
        _i(_row(note, 'AboutPersonId'), 0),
        _body(note),
        _row(note, 'CreatedDate'),
        user_id,
        feed_id,
        _i(_row(note, 'IsAnonymous'), 0) == 1)


def _publish(task_id, about_id, text, created, user_id, feed_id, anonymous=False):
    # The app reads UserPost, not the keyword alone. Status 1 is Approved.
    text = _feed_text(text)
    task_id = _i(task_id, 0)
    about_id = _i(about_id, 0)
    anon_bit = 1 if anonymous else 0
    if not text:
        raise Exception('That prayer request has no text to put in the feed.')
    if about_id <= 0 or task_id <= 0:
        raise Exception('That prayer request is not tied to a person.')
    now = _church_now()
    if _is_null(created):
        created = now
    if _is_null(created) or now is None:
        raise Exception('Could not read the church date.')
    db, tran = _begin()
    try:
        _cmd(db, """
INSERT INTO dbo.TaskNoteKeyword (TaskNoteId, KeywordId)
SELECT {0}, {1}
WHERE NOT EXISTS (
    SELECT 1
    FROM dbo.TaskNoteKeyword
    WHERE TaskNoteId = {2}
      AND KeywordId = {3}
)
""", (task_id, feed_id, task_id, feed_id))
        updated = _cmd(db, """
UPDATE dbo.UserPost
SET Text = {1},
    IsPublic = 1,
    IsAnonymous = {6},
    PostStatus = {2},
    PostStatusDate = {3},
    PostStatusBy = {4},
    DeletedDate = NULL
WHERE TaskNoteId = {0}
  AND PostType = {5}
""", (task_id, text, STATUS_APPROVED, now, user_id, POST_PRAYER, anon_bit))
        if updated <= 0:
            _cmd(db, """
INSERT INTO dbo.UserPost (
    PeopleId, Text, IsAnonymous, IsPublic, CreatedDate,
    PostType, TaskNoteId, PostStatus, PostStatusDate, PostStatusBy
) VALUES (
    {0}, {1}, {8}, 1, {2},
    {3}, {4}, {5}, {6}, {7}
)
""", (about_id, text, created, POST_PRAYER, task_id, STATUS_APPROVED, now, user_id, anon_bit))
        tran.Commit()
    except:
        try:
            tran.Rollback()
        except:
            pass
        raise


def _unpublish(task_id, user_id, feed_id):
    # Archived (3) leaves the feed whether or not approval is required.
    # Unknown (0) still shows when approval is turned off.
    now = _church_now()
    if now is None:
        raise Exception('Could not read the church date.')
    db, tran = _begin()
    try:
        _cmd(db, """
DELETE FROM dbo.TaskNoteKeyword
WHERE TaskNoteId = {0}
  AND KeywordId = {1}
""", (int(task_id), int(feed_id)))
        _cmd(db, """
UPDATE dbo.UserPost
SET IsPublic = 0,
    PostStatus = {1},
    PostStatusDate = {2},
    PostStatusBy = {3}
WHERE TaskNoteId = {0}
  AND PostType = {4}
  AND DeletedDate IS NULL
""", (int(task_id), STATUS_ARCHIVED, now, int(user_id), POST_PRAYER))
        tran.Commit()
    except:
        try:
            tran.Rollback()
        except:
            pass
        raise


def _task_done(row):
    if row is None or _i(_row(row, 'IsNote'), 0) == 1:
        return False
    if _i(_row(row, 'StatusId'), 0) == TASK_COMPLETE:
        return True
    completed = _row(row, 'CompletedDate', None)
    return not _is_null(completed) and _s(completed) != ''


def _guard_item(task_note_id, mobile_ids, anon_id):
    # The page is already limited to the approver. Any mobile-tagged
    # task or note can be approved, including ones the app assigned
    # to the task owner.
    item = _load_item(task_note_id, mobile_ids, anon_id)
    if item is None or _i(_row(item, 'HasMobile'), 0) != 1:
        return None, 'That prayer request is not available.'
    if _i(_row(item, 'IsArchived'), 0) == 1:
        return None, 'That prayer request is archived.'
    if _task_done(item):
        return None, 'That task is completed.'
    return item, ''


def _find_duplicate(owner_id, about_id, note, now):
    rows = _query("""
SELECT TOP 1
    tn.TaskNoteId,
    tn.Notes,
    tn.Instructions,
    ISNULL(tn.IsNote, 1) AS IsNote,
    0 AS IsAnonymous,
    tn.CreatedBy,
    tn.OwnerId,
    tn.AboutPersonId,
    tn.CreatedDate
FROM dbo.TaskNote tn
WHERE (tn.CreatedBy = @OwnerId OR tn.OwnerId = @OwnerId)
  AND tn.AboutPersonId = @AboutId
  AND tn.Notes = @Notes
  AND tn.CreatedDate >= DATEADD(minute, -2, @Now)
ORDER BY tn.TaskNoteId DESC
""", [
        ('OwnerId', owner_id),
        ('AboutId', about_id),
        ('Notes', note),
        ('Now', now),
    ])
    if not rows:
        return None
    return rows[0]


def _create_note(owner_id, about_id, note, keyword_ids, in_feed):
    role_id = _prayer_role_id()
    kids = [str(keyword_ids[MOBILE_CODE])]
    if in_feed:
        kids.append(str(keyword_ids[FEED_CODE]))
    try:
        due = model.DateTime
    except:
        due = None
    tnid = model.CreateTaskNote(
        int(owner_id),
        int(about_id),
        None,
        role_id,
        True,
        None,
        note,
        due,
        kids,
        False)
    return _i(tnid, 0)


def _save(user_id, person, note, in_feed, keywords):
    by_code = keywords['by_code']
    if person is None:
        return '', 'Choose the person this note is about.', False
    text = _s(note)
    if not text:
        return '', 'Write the note before saving.', False
    if len(text) > NOTE_LIMIT:
        return '', 'Keep the note to 2,000 characters or fewer.', False
    if MOBILE_CODE not in by_code:
        return '', 'The Mobile Prayer Request keyword is missing, so the note was not saved.', False
    if in_feed and FEED_CODE not in by_code:
        return '', 'The Include in Prayer Feed keyword is missing, so the note was not saved.', False
    now = _church_now()
    name = person['name']
    existing = None
    if now is not None:
        existing = _find_duplicate(user_id, person['id'], text, now)
    if existing is not None:
        if in_feed:
            _publish_row(existing, user_id, by_code[FEED_CODE])
            return 'That note was already saved, and it is in the prayer feed.', '', True
        return 'That note was already saved a moment ago.', '', True
    tnid = _create_note(user_id, person['id'], text, by_code, in_feed)
    if tnid <= 0:
        return '', 'The note could not be saved.', False
    if not in_feed:
        return 'Saved a note for ' + name + '. It is not in the prayer feed.', '', True
    # Prefer the saved row so the feed date matches the note. Fall back to
    # the values just written if the read has not caught up yet.
    saved = _load_item(tnid, keywords['mobile_ids'], keywords['anon_id'])
    try:
        if saved is None:
            _publish(tnid, person['id'], text, now, user_id, by_code[FEED_CODE])
        else:
            _publish_row(saved, user_id, by_code[FEED_CODE])
    except:
        return (
            'Saved a note for ' + name + '. It is not in the prayer feed yet. Approve it from Waiting on Approval.',
            '',
            True)
    return 'Saved a note for ' + name + ' and included it in the prayer feed.', '', True


# User Tool shell. Colors that FccBrandStyle names use those variables.
# Ink, slate, meta, line, and wash are the User Tool standard neutrals.

_BRAND_FALLBACK = (
    '--fcc-black-pearl:#001429;'
    '--fcc-downriver:#012B58;'
    '--fcc-azure:#019CFF;'
    '--fcc-hawkes:#CCEBFF;'
    '--fcc-linen:#F5F4E8;'
    '--fcc-light-gray:#F5F5F5;'
    '--fcc-forest:#005C3B;'
    '--fcc-deep-copper:#801D13;'
    '--fcc-vermillion:#E52300;'
    '--fcc-crusta:#FF7941;'
    '--fcc-white:#ffffff;'
    '--fcc-ink:var(--fcc-black-pearl);'
    '--fcc-header:var(--fcc-downriver, #012B58);'
    '--fcc-link:var(--fcc-azure, #019CFF);'
    '--fcc-fill:var(--fcc-light-gray);'
    '--fcc-chip:var(--fcc-hawkes, #CCEBFF);'
    '--fcc-ok:var(--fcc-forest);'
    '--fcc-alert:var(--fcc-vermillion);'
    '--fcc-warm:var(--fcc-crusta, #FF7941);'
)


def _brand_decls(css):
    decls = []
    i = 0
    n = len(css)
    while i < n:
        j = css.find('--fcc-', i)
        if j < 0:
            break
        k = css.find(';', j)
        if k < 0:
            break
        piece = css[j:k + 1]
        name, _, value = piece.partition(':')
        name = name.strip()
        if (not value) or ('<' in piece) or ('{' in piece) or ('}' in piece) or ('\n' in piece) or ('\r' in piece) or (' ' in name) or ('(' in name):
            i = j + 6
            continue
        decls.append(piece.strip())
        i = k + 1
    return decls


def _brand_css():
    # Read FccBrandStyle. Do not copy a second palette into this script.
    css = ''
    try:
        css = model.TextContent('FccBrandStyle') or ''
    except:
        css = ''
    try:
        css = unicode(css).strip()
    except:
        css = str(css).strip()
    extracted = ''.join(_brand_decls(css))
    note = ''
    if not extracted:
        note = '<p class="pf-brand-note">FccBrandStyle was not read from Special Content. This page is using the built-in palette.</p>'
    tokens = ':root,.dashboard-container{' + _BRAND_FALLBACK + extracted + '}'
    raw = ''
    if css and '<' not in css:
        raw = css
    return note + '<style type="text/css">' + tokens + raw + '</style>'


def _tool_css():
    return """
<style>
.dashboard-container { max-width: 1400px; margin: 0 auto; padding: 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #1e293b; }
.pf-brand-note { font-size: 13px; background: #fff8e8; color: #1e293b; padding: 8px 16px; border-bottom: 1px solid #e2e8f0; margin: 0 0 12px; }
.selector-card, .section, .stat-card { background: #fff; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
.selector-card { padding: 25px; margin-bottom: 20px; }
.selector-card h2 { margin: 0 0 20px 0; color: #1e293b; font-size: 24px; }
.search-wrap { position: relative; }
.search-row { display: flex; gap: 10px; align-items: stretch; }
.search-row input[type="text"], .pf-note-box { flex: 1; min-width: 0; margin: 0; width: 100%; padding: 12px 14px; font-size: 16px; border: 2px solid #e2e8f0; border-radius: 8px; box-sizing: border-box; font-family: inherit; color: #1e293b; }
.search-row input[type="text"]:focus, .pf-note-box:focus { outline: none; border-color: var(--fcc-azure, #019CFF); }
.btn-search { flex-shrink: 0; background: var(--fcc-downriver, #012B58); color: #fff; border: none; border-radius: 8px; padding: 12px 22px; font-size: 16px; font-weight: 600; cursor: pointer; }
.search-results { background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); margin-top: 8px; }
.search-result-item { padding: 12px 14px; }
button.search-result-item { display: block; width: 100%; text-align: left; background: #fff; border: 0; border-bottom: 1px solid #f1f5f9; padding: 12px 14px; cursor: pointer; font: inherit; }
button.search-result-item:last-child { border-bottom: none; }
button.search-result-item:hover, .search-result-item.active { background: #f8fafc; }
.search-result-name { font-weight: 600; color: #1e293b; }
.search-result-meta { font-size: 12px; color: #64748b; margin-top: 2px; }
.search-hint { font-size: 13px; color: #64748b; margin: 8px 0 0; }
.pf-clear { margin-top: 8px; background: transparent; border: 0; padding: 0; color: var(--fcc-deep-copper, #801D13); font-weight: 600; cursor: pointer; }
.dashboard-container .dashboard-header { background: linear-gradient(135deg, var(--fcc-downriver, #012B58) 0%, var(--fcc-downriver, #012B58) 25%, var(--fcc-azure, #019CFF) 100%); color: #fff; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(1, 43, 88, 0.35); overflow: hidden; }
.dashboard-header-body { padding: 24px 30px 30px; display: flex; align-items: center; gap: 18px; }
.dashboard-header-badge { flex-shrink: 0; width: 64px; height: 64px; border-radius: 12px; background: rgba(255,255,255,.15); border: 2px solid rgba(255,255,255,.35); color: #fff; font-size: 12px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.dashboard-container .dashboard-header h1 { margin: 0 0 10px 0; font-size: 32px; color: #fff !important; }
.dashboard-container .dashboard-header p { margin: 0; opacity: 0.9; color: #fff; }
.dash-tabs { display: flex; gap: 8px; margin-bottom: 20px; flex-wrap: wrap; }
.dashboard-container .dash-tab, .dashboard-container .dash-tab-refresh { border: 2px solid #e2e8f0; background: #fff; color: #475569; padding: 10px 18px; border-radius: 8px; font-weight: 600; cursor: pointer; font: inherit; }
.dashboard-container .dash-tab.active { border-color: var(--fcc-downriver, #012B58); background: var(--fcc-downriver, #012B58); color: var(--fcc-linen, #F5F4E8); }
.dash-tab-refresh { margin-left: auto; }
.dash-tab-refresh:hover { border-color: var(--fcc-azure, #019CFF); color: var(--fcc-downriver, #012B58); }
.tab-panel { display: none; }
.tab-panel.active { display: block; }
.stats-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; margin-bottom: 20px; }
.stat-card { padding: 25px; text-align: center; }
a.stat-card { display: block; text-decoration: none; color: inherit; }
.stat-card-clickable { cursor: pointer; border: 2px solid transparent; }
.stat-card-clickable:hover { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(0,0,0,0.12); border-color: var(--fcc-azure, #019CFF); }
.stat-card-clickable.active { border-color: var(--fcc-downriver, #012B58); background: #eef6ff; }
.stat-value { font-size: 36px; font-weight: bold; color: var(--fcc-downriver, #012B58); margin: 10px 0; }
.stat-label { color: #64748b; font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; }
.stat-drill-hint { font-size: 11px; color: #64748b; margin-top: 4px; }
.section { padding: 25px; margin-bottom: 20px; }
.section-title { font-size: 20px; font-weight: 600; margin: 0 0 20px 0; color: #1e293b; }
.pf-banner { margin: 0 0 16px; padding: 12px 14px; border-radius: 8px; background: #fff; }
.pf-banner.ok { color: var(--fcc-forest, #005C3B); border: 1px solid var(--fcc-hawkes, #CCEBFF); }
.pf-banner.bad { color: var(--fcc-deep-copper, #801D13); border: 1px solid var(--fcc-vermillion, #E52300); }
.pf-field { display: block; margin: 0 0 10px; font-weight: 600; color: #1e293b; }
.pf-note-box { display: block; min-height: 140px; resize: vertical; }
.pf-count { margin: 4px 0 0; text-align: right; font-size: 13px; color: #64748b; }
.pf-check { display: flex; align-items: center; gap: 12px; margin: 12px 0; font-weight: 700; }
.pf-check input { width: 22px; height: 22px; margin: 0; }
.list-actions { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin: 0 0 12px; flex-wrap: wrap; }
.list-actions p { margin: 0; color: #64748b; font-size: 13px; }
.table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
.people-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.people-table th, .people-table td { text-align: left; padding: 8px; border-bottom: 1px solid #eeeeee; vertical-align: top; }
.people-table th { color: var(--fcc-downriver, #012B58); font-size: 12px; letter-spacing: 0.04em; }
.col-sort { cursor: pointer; }
.col-sort[data-dir="asc"]::after { content: " \\2191"; }
.col-sort[data-dir="desc"]::after { content: " \\2193"; }
.people-table a { color: var(--fcc-azure, #019CFF); font-weight: 600; text-decoration: none; }
.btn-tag-add { background: #fff; color: var(--fcc-downriver, #012B58); border: 1px solid #e4e2d6; border-radius: 8px; padding: 8px 14px; font-weight: 700; cursor: pointer; }
.pf-row-btn { padding: 8px 12px; font-size: 14px; }
.pf-remove { background: #fff; color: var(--fcc-deep-copper, #801D13); border: 1px solid var(--fcc-deep-copper, #801D13); border-radius: 8px; padding: 8px 12px; font-size: 14px; font-weight: 600; cursor: pointer; }
.pf-anon { display: inline-block; margin-top: 4px; padding: 2px 8px; border-radius: 999px; background: #f5f4e8; color: #1e293b; font-size: 12px; font-weight: 700; }
.tag-modal-overlay { display: none; position: fixed; left: 0; top: 0; right: 0; bottom: 0; background: rgba(1,43,88,.45); z-index: 50; align-items: center; justify-content: center; }
.tag-modal-overlay.visible { display: flex; }
.tag-modal { background: #fff; border-radius: 12px; max-width: 420px; width: calc(100% - 32px); overflow: hidden; }
.tag-modal-header { background: var(--fcc-downriver, #012B58); color: #fff; padding: 14px 16px; font-weight: 700; }
.tag-modal-body { padding: 16px; }
.tag-modal-body input[type="text"] { width: 100%; box-sizing: border-box; margin-top: 8px; padding: 8px; border: 1px solid #e2e8f0; border-radius: 8px; }
.tag-modal-footer { display: flex; justify-content: flex-end; gap: 8px; padding: 0 16px 16px; }
.tag-modal-note { font-size: 12px; color: #64748b; margin: 8px 0 0; }
.pf-cancel { background: #fff; border: 1px solid #cbd5e1; color: #334155; border-radius: 8px; padding: 8px 14px; font-weight: 600; cursor: pointer; }
@media (max-width: 720px) {
  .dashboard-container { padding: 10px; }
  .search-row { flex-direction: column; }
  .btn-search { width: 100%; }
  .dashboard-header-body { flex-direction: column; align-items: flex-start; padding: 16px; }
  .dashboard-container .dashboard-header h1 { font-size: 24px; }
  .dash-tab-refresh { margin-left: 0; }
  .stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .stat-card { padding: 14px 8px; }
  .stat-value { font-size: 28px; margin: 6px 0; }
  .stat-label { font-size: 11px; letter-spacing: 0.3px; }
  .list-actions { flex-direction: column; align-items: stretch; }
  .btn-tag-add { width: 100%; }
  .people-table { font-size: 12px; }
}
</style>
"""


def _json_text(val):
    if val is None:
        return u''
    try:
        if isinstance(val, unicode):
            return val
    except:
        return val
    if isinstance(val, str):
        try:
            return val.decode('utf-8')
        except:
            return val.decode('latin-1', 'replace')
    return val


def _json_escape(val):
    # IronPython's json.dumps rejects some unicode from person names.
    # Build an ASCII JSON string instead.
    text = _json_text(val)
    try:
        if not isinstance(text, unicode):
            text = unicode(text)
    except:
        text = u''
    out = []
    for ch in text:
        code = ord(ch)
        if ch == u'\\':
            out.append(u'\\\\')
        elif ch == u'"':
            out.append(u'\\"')
        elif ch == u'\n':
            out.append(u'\\n')
        elif ch == u'\r':
            out.append(u'\\r')
        elif ch == u'\t':
            out.append(u'\\t')
        elif code < 32 or code > 126:
            out.append(u'\\u%04x' % code)
        else:
            out.append(ch)
    return u'"' + u''.join(out) + u'"'


def _json_body(obj):
    if isinstance(obj, dict):
        parts = []
        for key in obj:
            parts.append(_json_escape(key) + u':' + _json_body(obj[key]))
        return u'{' + u','.join(parts) + u'}'
    if isinstance(obj, (list, tuple)):
        return u'[' + u','.join([_json_body(item) for item in obj]) + u']'
    if obj is None:
        return u'null'
    if obj is True:
        return u'true'
    if obj is False:
        return u'false'
    if isinstance(obj, float) or isinstance(obj, int):
        return unicode(obj)
    return _json_escape(obj)


def _json_out(obj):
    try:
        print _json_body(obj).encode('ascii')
    except:
        print '{"error":"Could not build a response."}'


def _parse_people_ids(raw):
    ids = []
    seen = {}
    for part in _s(raw).split(','):
        pid = _i(part, 0)
        if pid > 0 and pid not in seen:
            seen[pid] = 1
            ids.append(pid)
    return ids


def _add_people_to_tag(people_ids_raw, tag_name, clear_first):
    owner_id = _user_pid()
    if owner_id <= 0:
        return {'error': 'You must be signed in to add people to a tag.'}
    tag_name = _s(tag_name).replace('!', '_').strip()
    if not tag_name:
        return {'error': 'Tag name is required.'}
    if len(tag_name) > 50:
        return {'error': 'Tag name is too long (max 50 characters).'}
    people_ids = _parse_people_ids(people_ids_raw)
    if not people_ids:
        return {'error': 'No people to add to the tag.'}
    clear = _s(clear_first).lower() in ('1', 'true', 'yes', 'clear')
    query = "peopleids='" + ','.join([str(pid) for pid in people_ids]) + "'"
    model.AddTag(query, tag_name, int(owner_id), clear)
    try:
        import urllib
        tag_q = urllib.quote(tag_name.encode('utf-8'))
    except:
        tag_q = tag_name.replace(' ', '%20')
    return {
        'ok': True,
        'tag_name': tag_name,
        'count': len(people_ids),
        'tag_url': '/Tags?tag=' + tag_q,
    }


def _sort_stamp(val):
    try:
        return val.ToString('yyyyMMddHHmmss')
    except:
        return _s(val)


def _people_ids_csv(rows):
    ids = []
    seen = {}
    for row in rows:
        pid = _i(_row(row, 'AboutPersonId'), 0)
        if pid > 0 and pid not in seen:
            seen[pid] = 1
            ids.append(str(pid))
    return ','.join(ids)


def _search_html(rows):
    if not rows:
        return '<p class="search-hint">No one matched that search.</p>'
    parts = ['<div class="search-results">']
    for row in rows:
        pid = _i(_row(row, 'PeopleId'), 0)
        name = _s(_row(row, 'PersonName')) or ('Person ' + str(pid))
        meta = _person_meta(row)
        parts.append(
            '<button type="button" class="search-result-item" data-id="' + str(pid)
            + '" data-name="' + _html(name) + '" data-meta="' + _html(meta) + '">'
            + '<div class="search-result-name">' + _html(name) + '</div>'
        )
        if meta:
            parts.append('<div class="search-result-meta">' + _html(meta) + '</div>')
        parts.append('</button>')
    parts.append('</div>')
    if len(rows) >= SEARCH_CAP:
        parts.append('<p class="search-hint">Showing the first ' + str(SEARCH_CAP) + '. Add more of the name if you do not see them.</p>')
    return ''.join(parts)


def _list_html(rows, empty, can_include, approval_required, cap, suggest):
    total = len(rows)
    shown = rows
    extra = ''
    if cap and total >= cap:
        shown = rows[:cap]
        extra = ' Showing the ' + str(cap) + ' most recent.'
    count_line = str(total) + ' request'
    if total != 1:
        count_line += 's'
    count_line += '. Click a header to sort.' + extra
    parts = ['<div class="list-actions"><p>' + _html(count_line) + '</p>']
    csv = _people_ids_csv(shown)
    if csv:
        parts.append(
            '<button type="button" class="btn-tag-add" data-people-ids="' + _html(csv)
            + '" data-tag-suggest="' + _html(suggest) + '">Add to Tag</button>'
        )
    parts.append('</div>')
    if not shown:
        parts.append('<p class="search-hint">' + _html(empty) + '</p>')
        return ''.join(parts)
    parts.append('<div class="table-scroll"><table class="people-table"><thead><tr>')
    parts.append('<th class="col-sort" data-sort="text">Person</th>')
    parts.append('<th class="col-sort" data-sort="text">Kind</th>')
    parts.append('<th class="col-sort" data-sort="text">When</th>')
    parts.append('<th class="col-sort" data-sort="text">Prayer</th>')
    parts.append('<th class="col-sort" data-sort="text">Status</th>')
    parts.append('<th></th></tr></thead><tbody>')
    for row in shown:
        tid = _i(_row(row, 'TaskNoteId'), 0)
        about = _i(_row(row, 'AboutPersonId'), 0)
        name = _s(_row(row, 'PersonName')) or 'Unknown person'
        kind = 'Note' if _i(_row(row, 'IsNote'), 0) == 1 else 'Task'
        when = _when(_row(row, 'CreatedDate'))
        stamp = _sort_stamp(_row(row, 'CreatedDate'))
        preview = _preview(_body(row))
        in_feed = _in_feed(row, approval_required)
        status = 'Active Prayer Requests' if in_feed else 'Waiting on Approval'
        if about > 0:
            person = '<a href="/Person2/' + str(about) + '" target="_blank" rel="noopener">' + _html(name) + '</a>'
        else:
            person = _html(name)
        anon = ''
        if _i(_row(row, 'IsAnonymous'), 0) == 1:
            anon = '<div class="pf-anon">Anonymous in the app</div>'
        if in_feed and can_include:
            action = '<button type="button" class="pf-remove" data-remove="' + str(tid) + '">Take out of the feed</button>'
        elif can_include:
            action = '<button type="button" class="btn-search pf-row-btn" data-include="' + str(tid) + '">Approve for the feed</button>'
        else:
            action = ''
        parts.append(
            '<tr><td data-value="' + _html(name) + '">' + person + '</td>'
            + '<td data-value="' + _html(kind) + '">' + _html(kind) + '</td>'
            + '<td data-value="' + _html(stamp) + '">' + _html(when) + '</td>'
            + '<td data-value="' + _html(preview) + '">' + _html(preview) + '</td>'
            + '<td data-value="' + _html(status) + '">' + _html(status) + anon + '</td>'
            + '<td>' + action + '</td></tr>'
        )
    parts.append('</tbody></table></div>')
    return ''.join(parts)


def _tile_queue():
    try:
        keywords = _keywords()
        approval = _setting_true('MobilePrayerFeedRequireApproval')
        duration = _setting_int('MobilePrayerFeedDuration')
        can_include = keywords['feed_id'] > 0 and len(keywords['mobile_ids']) > 0
        waiting = _queue(keywords['mobile_ids'], keywords['anon_id'], approval, False, duration)
        posted = _queue(keywords['mobile_ids'], keywords['anon_id'], approval, True, duration)
        watched = ', '.join(keywords['labels']) if keywords['labels'] else 'Mobile App, Mobile Prayer App, or Mobile Prayer Request'
        missing = ''
        if keywords['missing']:
            missing = 'Missing keyword'
            if len(keywords['missing']) != 1:
                missing += 's'
            missing += ': ' + ', '.join(keywords['missing']) + '. Add '
            missing += 'it' if len(keywords['missing']) == 1 else 'them'
            missing += ' under Admin, Lookup Codes, Keywords before using the feed.'
        _json_out({
            'waiting_html': _list_html(waiting, 'Nothing is waiting. Tasks and notes tagged ' + watched + ' show up here.', can_include, approval, WAITING_CAP, 'Waiting on Approval'),
            'feed_html': _list_html(posted, 'No active prayer requests yet.', can_include, approval, FEED_SHOW, 'Active Prayer Requests'),
            'waiting': len(waiting),
            'feed': len(posted),
            'missing': missing,
        })
    except:
        _json_out({'error': 'The lists could not be loaded.'})


def _tile_search():
    try:
        find = _form_val('find')[:80]
        term = _s(find)
        if (not term.isdigit() or _i(term, 0) <= 0) and len(term) < SEARCH_MIN:
            _json_out({'html': '<p class="search-hint">Type at least two letters, or a people id.</p>', 'count': 0})
            return
        rows = _search_people(find)
        _json_out({'html': _search_html(rows), 'count': len(rows)})
    except:
        _json_out({'error': 'The search could not be run.'})


def _action_save():
    try:
        keywords = _keywords()
        person = _person(_i(_form_val('peopleid'), 0))
        note = _form_val('note')
        if len(note) > NOTE_LIMIT:
            note = note[:NOTE_LIMIT]
        notice, error, clear_form = _save(
            _user_pid(), person, note, _form_val('infeed') == '1', keywords)
        if error:
            _json_out({'error': error})
        else:
            _json_out({'ok': True, 'notice': notice, 'clear': True if clear_form else False})
    except:
        _json_out({'error': 'The note could not be saved.'})


def _action_include():
    try:
        keywords = _keywords()
        if keywords['feed_id'] <= 0 or not keywords['mobile_ids']:
            _json_out({'error': 'The feed keyword is missing, so the prayer request was not approved.'})
            return
        task_id = _i(_form_val('includeid'), 0)
        owned, guard = _guard_item(task_id, keywords['mobile_ids'], keywords['anon_id'])
        if guard:
            _json_out({'error': guard})
            return
        _publish_row(owned, _user_pid(), keywords['feed_id'])
        _json_out({'ok': True, 'notice': 'Approved for the prayer feed.'})
    except:
        _json_out({'error': 'That prayer request could not be approved.'})


def _action_remove():
    try:
        keywords = _keywords()
        if keywords['feed_id'] <= 0 or not keywords['mobile_ids']:
            _json_out({'error': 'The feed keyword is missing, so the prayer request was left as it is.'})
            return
        task_id = _i(_form_val('removeid'), 0)
        owned, guard = _guard_item(task_id, keywords['mobile_ids'], keywords['anon_id'])
        if guard:
            _json_out({'error': guard})
            return
        _unpublish(task_id, _user_pid(), keywords['feed_id'])
        _json_out({'ok': True, 'notice': 'Taken out of the prayer feed. The task or note is still on the person record.'})
    except:
        _json_out({'error': 'That prayer request could not be removed from the feed.'})


def _action_tag():
    try:
        _json_out(_add_people_to_tag(
            _form_val('people_ids'),
            _form_val('tag_name'),
            _form_val('clear_first')))
    except:
        _json_out({'error': 'Those people could not be added to the tag.'})


TILES = {
    'queue': _tile_queue,
    'search': _tile_search,
}
ACTIONS = {
    'save': _action_save,
    'include': _action_include,
    'remove': _action_remove,
    'add_to_tag': _action_tag,
}


def _feed_help():
    text = 'Checked notes are posted to the app under that person\'s name. Unchecked notes stay on the person record until you include them.'
    days = _setting_int('MobilePrayerFeedDuration')
    if days > 0:
        text += ' Included notes stay in the feed for ' + str(days) + ' days. After that they leave the app and this Active list.'
    if _setting_true('MobileCampusLimitPrayerRequests'):
        text += ' People only see prayers for their campus.'
    return text


def _shell():
    parts = []
    parts.append('<div class="dashboard-container">')
    parts.append('<div class="dashboard-header"><div class="dashboard-header-body">')
    parts.append('<div class="dashboard-header-badge">Pray</div><div>')
    parts.append('<h1>Prayer feed</h1>')
    parts.append('<p>Approve prayer requests from the app, or write a new one.</p>')
    parts.append('</div></div></div>')
    parts.append('<div id="pf-notice"></div><div id="pf-missing"></div>')
    parts.append('<div class="stats-grid">')
    parts.append('<a class="stat-card stat-card-clickable" id="stat-waiting" href="#drill-list" data-tab="waiting">')
    parts.append('<div class="stat-value" id="n-waiting">...</div>')
    parts.append('<div class="stat-label">Waiting on Approval</div>')
    parts.append('<div class="stat-drill-hint">Show these requests</div></a>')
    parts.append('<a class="stat-card stat-card-clickable" id="stat-feed" href="#drill-active" data-tab="active">')
    parts.append('<div class="stat-value" id="n-feed">...</div>')
    parts.append('<div class="stat-label">Active Prayer Requests</div>')
    parts.append('<div class="stat-drill-hint">Show these requests</div></a>')
    parts.append('</div>')
    parts.append('<div class="dash-tabs">')
    parts.append('<button type="button" class="dash-tab active" data-tab="waiting">Waiting on Approval</button>')
    parts.append('<button type="button" class="dash-tab" data-tab="active">Active Prayer Requests</button>')
    parts.append('<button type="button" class="dash-tab" data-tab="write">Write a note</button>')
    parts.append('<button type="button" class="dash-tab dash-tab-refresh" id="pf-refresh">Refresh</button>')
    parts.append('</div>')
    parts.append('<div class="tab-panel active" id="drill-list" data-panel="waiting">')
    parts.append('<section class="section" id="drill-waiting"><h2 class="section-title">Waiting on Approval</h2><div id="list-waiting">Loading...</div></section>')
    parts.append('</div>')
    parts.append('<div class="tab-panel" id="drill-active" data-panel="active">')
    parts.append('<section class="section"><h2 class="section-title">Active Prayer Requests</h2><div id="list-feed">Loading...</div></section>')
    parts.append('</div>')
    parts.append('<div class="tab-panel" id="panel-write" data-panel="write">')
    parts.append('<div class="selector-card"><h2><i class="fa fa-search" aria-hidden="true"></i> Who is this about?</h2><div class="search-wrap">')
    parts.append('<div class="search-row">')
    parts.append('<input type="text" id="pf-find" maxlength="80" autocomplete="off" enterkeyhint="search" />')
    parts.append('<button type="button" class="btn-search" id="pf-search">Search</button>')
    parts.append('</div><p class="search-hint">Type at least 2 letters, or a people id, then search.</p>')
    parts.append('<div id="pf-chosen"></div><div id="pf-results"></div></div></div>')
    parts.append('<section class="section"><h2 class="section-title">Note</h2>')
    parts.append('<label class="pf-field">What should people pray about?')
    parts.append('<textarea id="pf-note" class="pf-note-box" maxlength="2000"></textarea></label>')
    parts.append('<p class="pf-count" id="pf-count">0 / 2000</p>')
    parts.append('<label class="pf-check"><input type="checkbox" id="pf-infeed" checked="checked" />')
    parts.append('<span>Include in the prayer feed</span></label>')
    parts.append('<p class="search-hint">' + _html(_feed_help()) + '</p>')
    parts.append('<button type="button" class="btn-search" id="pf-save">Save note</button>')
    parts.append('</section></div>')
    parts.append('<div class="tag-modal-overlay" id="pf-tag-modal"><div class="tag-modal">')
    parts.append('<div class="tag-modal-header">Add to tag</div><div class="tag-modal-body">')
    parts.append('<p id="pf-tag-count"></p>')
    parts.append('<label>Tag name<input type="text" id="pf-tag-name" maxlength="50" /></label>')
    parts.append('<label class="pf-check"><input type="checkbox" id="pf-tag-clear" /><span>Clear the tag first</span></label>')
    parts.append('<label class="pf-check"><input type="checkbox" id="pf-tag-open" /><span>Open the tag when finished</span></label>')
    parts.append('<p class="tag-modal-note" id="pf-tag-error"></p></div>')
    parts.append('<div class="tag-modal-footer">')
    parts.append('<button type="button" class="pf-cancel" id="pf-tag-cancel">Cancel</button>')
    parts.append('<button type="button" class="btn-search" id="pf-tag-confirm">Add</button>')
    parts.append('</div></div></div></div>')
    return ''.join(parts)


def _client_script():
    # The post names this script. The address bar is the fallback when the
    # page is opened under PrayerFeedManager.
    name = _s(SCRIPT_NAME) or 'PrayerFeedManager'
    script = r"""<script>
$(function () {
  var peopleId = 0;
  var tagIds = '';
  var pathParts = (window.location.pathname || '').split('/');
  var scriptName = pathParts[pathParts.length - 1] || '__PYSCRIPT__';
  function banner(kind, text) {
    var box = $('#pf-notice');
    if (!text) { box.empty(); return; }
    box.html('<div class="pf-banner ' + kind + '"></div>');
    box.find('.pf-banner').text(text);
  }
  function readBody(raw) {
    if (raw && typeof raw === 'object') return raw;
    return JSON.parse((raw || '').replace(/^\s+/, ''));
  }
  function post(data, done) {
    data.pyscript = scriptName;
    $.post(window.location.pathname, data).done(function (raw) {
      var body;
      try { body = readBody(raw); }
      catch (e) { banner('bad', 'That request could not be read.'); return; }
      if (body.error) { banner('bad', body.error); }
      else if (body.notice) { banner('ok', body.notice); }
      if (done) done(body);
    }).fail(function () { banner('bad', 'That request could not be completed.'); });
  }
  function loadQueue() {
    $('#list-waiting, #list-feed').text('Loading...');
    post({ tile: 'queue' }, function (body) {
      if (body.error) {
        $('#n-waiting, #n-feed').text('Unavailable');
        $('#list-waiting, #list-feed').text('Unavailable');
        return;
      }
      $('#n-waiting').text(body.waiting);
      $('#n-feed').text(body.feed);
      $('#list-waiting').html(body.waiting_html || '');
      $('#list-feed').html(body.feed_html || '');
      if (body.missing) {
        $('#pf-missing').html('<div class="pf-banner bad"></div>');
        $('#pf-missing .pf-banner').text(body.missing);
      } else {
        $('#pf-missing').empty();
      }
    });
  }
  function showTab(name) {
    $('.dash-tab').removeClass('active');
    $('.dash-tab[data-tab="' + name + '"]').addClass('active');
    $('.tab-panel').removeClass('active');
    $('.tab-panel[data-panel="' + name + '"]').addClass('active');
  }
  function choose(id, name, meta) {
    peopleId = id;
    var html = '<div class="search-results"><div class="search-result-item active">'
      + '<div class="search-result-name"></div>'
      + '<div class="search-result-meta"></div>'
      + '<button type="button" class="pf-clear" id="pf-clear">Choose someone else</button></div></div>';
    $('#pf-chosen').html(html);
    $('#pf-chosen .search-result-name').text(name);
    if (meta) { $('#pf-chosen .search-result-meta').text(meta); }
    else { $('#pf-chosen .search-result-meta').remove(); }
    $('#pf-results').empty();
  }
  $('#pf-refresh').on('click', function () { banner('', ''); loadQueue(); });
  $('.dash-tab[data-tab]').on('click', function () { showTab($(this).attr('data-tab')); });
  $('.stat-card').on('click', function () {
    $('.stat-card').removeClass('active');
    $(this).addClass('active');
    showTab($(this).attr('data-tab') || 'waiting');
  });
  $('#pf-search').on('click', function () {
    post({ tile: 'search', find: $('#pf-find').val() }, function (body) {
      if (!body.error) { $('#pf-results').html(body.html || ''); }
    });
  });
  $('#pf-find').on('keydown', function (e) {
    if (e.which === 13) { e.preventDefault(); $('#pf-search').click(); }
  });
  $('#pf-results').on('click', '.search-result-item', function () {
    choose(parseInt($(this).attr('data-id'), 10) || 0, $(this).attr('data-name') || '', $(this).attr('data-meta') || '');
  });
  $('#pf-chosen').on('click', '#pf-clear', function () {
    peopleId = 0;
    $('#pf-chosen').empty();
  });
  $('#pf-note').on('input keyup', function () {
    $('#pf-count').text(($('#pf-note').val() || '').length + ' / 2000');
  });
  $('#pf-save').on('click', function () {
    if (!window.confirm('Save this note?')) return;
    var includeNow = $('#pf-infeed').is(':checked');
    post({
      action: 'save',
      peopleid: String(peopleId),
      note: $('#pf-note').val() || '',
      infeed: includeNow ? '1' : '0'
    }, function (body) {
      if (body.ok) {
        $('#pf-note').val('');
        $('#pf-count').text('0 / 2000');
        peopleId = 0;
        $('#pf-chosen').empty();
        showTab(includeNow ? 'active' : 'waiting');
        loadQueue();
      }
    });
  });
  $(document).on('click', '[data-include]', function () {
    if (!window.confirm('Approve this prayer request for the feed?')) return;
    post({ action: 'include', includeid: $(this).attr('data-include') }, function (body) {
      if (body.ok) { showTab('active'); loadQueue(); }
    });
  });
  $(document).on('click', '[data-remove]', function () {
    if (!window.confirm('Take this prayer request out of the prayer feed?')) return;
    post({ action: 'remove', removeid: $(this).attr('data-remove') }, function (body) {
      if (body.ok) { showTab('waiting'); loadQueue(); }
    });
  });
  $(document).on('click', 'th.col-sort', function () {
    var th = this;
    var table = $(th).closest('table');
    var idx = $(th).index();
    var dir = th.getAttribute('data-dir') === 'asc' ? 'desc' : 'asc';
    table.find('th.col-sort').removeAttr('data-dir');
    th.setAttribute('data-dir', dir);
    var rows = table.find('tbody tr').get();
    rows.sort(function (a, b) {
      var av = $(a).children().eq(idx).attr('data-value') || '';
      var bv = $(b).children().eq(idx).attr('data-value') || '';
      av = av.toLowerCase();
      bv = bv.toLowerCase();
      if (av < bv) return dir === 'asc' ? -1 : 1;
      if (av > bv) return dir === 'asc' ? 1 : -1;
      return 0;
    });
    $.each(rows, function (_, row) { table.children('tbody').append(row); });
  });
  $(document).on('click', '.btn-tag-add', function (e) {
    e.preventDefault();
    tagIds = $(this).attr('data-people-ids') || '';
    var n = tagIds ? tagIds.split(',').length : 0;
    $('#pf-tag-count').text(n + (n === 1 ? ' person will be added.' : ' people will be added.'));
    $('#pf-tag-name').val($(this).attr('data-tag-suggest') || 'Prayer feed');
    $('#pf-tag-error').text('');
    $('#pf-tag-clear, #pf-tag-open').prop('checked', false);
    $('#pf-tag-modal').addClass('visible');
  });
  $('#pf-tag-cancel').on('click', function () { $('#pf-tag-modal').removeClass('visible'); });
  $('#pf-tag-confirm').on('click', function () {
    post({
      action: 'add_to_tag',
      people_ids: tagIds,
      tag_name: $('#pf-tag-name').val() || '',
      clear_first: $('#pf-tag-clear').is(':checked') ? '1' : '0'
    }, function (body) {
      if (body.ok) {
        $('#pf-tag-modal').removeClass('visible');
        if ($('#pf-tag-open').is(':checked') && body.tag_url) {
          window.open(body.tag_url, '_blank', 'noopener');
        }
      } else if (body.error) {
        $('#pf-tag-error').text(body.error);
      }
    });
  });
  loadQueue();
});
</script>"""
    return script.replace('__PYSCRIPT__', name)


def _denied():
    return _brand_css() + _tool_css() + '<div class="dashboard-container"><div class="dashboard-header"><div class="dashboard-header-body"><div><h1>Prayer feed</h1><p>You do not have access to this page.</p></div></div></div></div>'


model.Header = 'Prayer feed'
model.Title = 'Prayer feed'

try:
    _bind_script_path()
    if not _role_ok():
        if _is_post():
            _json_out({'error': 'Not authorized'})
        else:
            model.Form = _denied()
    else:
        user_id = _user_pid()
        if not _allowed(user_id):
            if _is_post():
                _json_out({'error': 'This page is limited to the prayer-feed manager.'})
            else:
                model.Form = _denied()
        elif _is_post():
            tile = _form_val('tile')
            action = _form_val('action')
            if tile in TILES:
                TILES[tile]()
            elif action in ACTIONS:
                ACTIONS[action]()
            else:
                _json_out({'error': 'Unknown request.'})
        else:
            model.Form = _brand_css() + _tool_css() + _shell()
            model.Script = _client_script()
except Exception, ex:
    if _is_post():
        print '{"error":"That request could not be completed."}'
    else:
        model.Header = 'Prayer feed'
        model.Form = '<div class="dashboard-container"><p>This page could not be opened.</p></div>'
