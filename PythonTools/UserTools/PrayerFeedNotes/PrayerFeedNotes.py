#Roles=Admin
# Script: PrayerFeedNotes.py
# Purpose: Mobile page for one person to write a prayer note and to approve
#   prayer requests that arrive from the mobile app.
#   With Make Task Owner set, the app saves those requests as tasks. The
#   prayer text is on the task. This page lists tasks and notes tagged
#   Mobile App, Mobile Prayer App, or Mobile Prayer Request (PR5000).
#   Approve adds Include in Prayer Feed (PR5002) and marks the prayer post
#   approved. The app reads that post. TouchPoints does this on its own save;
#   this page writes the post because a Python save does not.
# Author: Jake Pierson
# Date: 2026-11-19
#
# Install: Special Content -> Python Scripts -> name PrayerFeedNotes
# Run: /PyScriptForm/PrayerFeedNotes
#
# The first line limits the page to Admin. Change that role if the one
# manager should not be an Admin, and give the role only to that person.
# Set MANAGER_PEOPLE_ID to their PeopleId to lock the page to them.
#
# New prayers written here are notes. Inbound app prayers are usually tasks.
#
# IronPython 2.7 (TouchPoint):
#   print without parentheses; except Exception, ex
#   model.Form on GET. A POST prints only REDIRECT= so the next GET
#   comes back inside the TouchPoint menu. Do not print the page on POST.
#   Reads use q.QuerySql and model.DynamicData. Do not assign to q.
#   model.ExecuteSql is debug-only. Writes use CMSDataContext.
#   Do not import System.Data. That import fails here with
#   "No module named Data".

# 0 leaves the page open to anyone with the role on the first line.
# Set this to the manager's PeopleId to lock the page to that person.
MANAGER_PEOPLE_ID = 0

MOBILE_CODE = 'PR5000'
FEED_CODE = 'PR5002'
ANON_CODE = 'PR5003'
NOTE_LIMIT = 2000
SEARCH_MIN = 2
SEARCH_CAP = 12
QUEUE_CAP = 80
FEED_SHOW = 25

# Descriptions the approval list watches, plus the app keyword PR5000.
MOBILE_LABELS = ('mobile app', 'mobile prayer app', 'mobile prayer request')

# UserPost.PostType for a prayer, and the statuses the app feed reads.
POST_PRAYER = 3
STATUS_UNKNOWN = 0
STATUS_APPROVED = 1
STATUS_ARCHIVED = 3
# TaskNote.StatusId for a finished task. Notes use a different status.
TASK_COMPLETE = 1

BRAND = {
    'black-pearl': '#001429',
    'downriver': '#012B58',
    'azure': '#019CFF',
    'hawkes': '#CCEBFF',
    'linen': '#F5F4E8',
    'forest': '#005C3B',
    'deep-copper': '#801D13',
    'vermillion': '#E52300',
    'crusta': '#FF7941',
}

SCRIPT_PATH = '/PyScriptForm/PrayerFeedNotes'
# Session holds the note draft and the one-time banner across the redirect.
SESSION_PREFIX = 'pfnotes.'
SCRIPT_NAME = 'PrayerFeedNotes'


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


def _ex_msg(ex):
    try:
        msg = _s(ex.Message)
        if msg:
            return msg
    except:
        pass
    return _s(ex)


def _user_pid():
    try:
        return _i(model.UserPeopleId, 0)
    except:
        return 0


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
        name = 'PrayerFeedNotes'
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
    return ' · '.join(parts)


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
    if len(term) < SEARCH_MIN:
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
      )
ORDER BY PersonName, p.PeopleId
""", [('Find', _like_term(term))])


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


def _queue(mobile_ids, feed_id, anon_id):
    names, pairs = _id_params('Mobile', mobile_ids)
    if not names:
        return []
    pairs.append(('FeedKeywordId', int(feed_id or 0)))
    pairs.append(('AnonKeywordId', int(anon_id or 0)))
    return _query("""
SELECT TOP """ + str(int(QUEUE_CAP)) + """
    tn.TaskNoteId,
    tn.CreatedDate,
    tn.Notes,
    tn.Instructions,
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
    (
        SELECT TOP 1 up.PostStatus
        FROM dbo.UserPost up
        WHERE up.TaskNoteId = tn.TaskNoteId
          AND up.PostType = 3
          AND up.DeletedDate IS NULL
        ORDER BY up.Id DESC
    ) AS PostStatus
FROM dbo.TaskNote tn
LEFT JOIN dbo.People p ON p.PeopleId = tn.AboutPersonId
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


def _split_queue(rows, approval_required):
    waiting = []
    posted = []
    for row in rows:
        if _in_feed(row, approval_required):
            posted.append(row)
        else:
            waiting.append(row)
    return waiting, posted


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
    except Exception, ex:
        return (
            'Saved a note for ' + name + ', but it is not in the feed yet. Use Approve for the feed below.',
            _ex_msg(ex),
            True)
    return 'Saved a note for ' + name + ' and included it in the prayer feed.', '', True


def _styles():
    b = BRAND
    # Desktop is the default. Container queries follow the TouchPoint content
    # well, not the browser window, so a side menu does not crush the columns.
    return """
<style>
.pf-root, .pf-root * { box-sizing: border-box; }
.pf-root {
  container-type: inline-size;
  container-name: prayerfeed;
  width: 100%;
  max-width: 76rem;
  margin: 0 auto;
  padding: 20px 20px 28px;
  color: """ + b['black-pearl'] + """;
  background: """ + b['linen'] + """;
  border-radius: 16px;
  font-size: 16px;
  line-height: 1.45;
}
.pf-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px 24px;
  margin: 0 0 16px;
}
.pf-root h1 {
  margin: 0 0 4px;
  font-size: 1.85rem;
  line-height: 1.15;
  color: """ + b['downriver'] + """;
}
.pf-lead { margin: 0; max-width: 40rem; }
.pf-stats {
  display: flex;
  gap: 10px;
  margin: 0;
  flex: 0 0 auto;
}
.pf-stats span {
  display: block;
  min-width: 7.5rem;
  padding: 8px 12px;
  background: #fff;
  border-radius: 10px;
  color: """ + b['black-pearl'] + """;
  line-height: 1.2;
}
.pf-stats b {
  display: block;
  color: """ + b['downriver'] + """;
  font-size: 1.35rem;
}
.pf-layout {
  display: grid;
  grid-template-columns: minmax(17rem, 22rem) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.pf-compose, .pf-queues { min-width: 0; }
.pf-queues {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  align-items: start;
}
.pf-card {
  background: #fff;
  border: 1px solid """ + b['hawkes'] + """;
  border-radius: 12px;
  padding: 16px;
  margin: 0 0 16px;
}
.pf-compose .pf-card:last-child { margin-bottom: 0; }
.pf-queues .pf-card { margin: 0; }
.pf-card h2 {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin: 0 0 12px;
  font-size: 1.05rem;
  color: """ + b['downriver'] + """;
}
.pf-num {
  padding: 2px 8px;
  border-radius: 999px;
  background: """ + b['hawkes'] + """;
  color: """ + b['downriver'] + """;
  font-size: 0.85rem;
}
.pf-field { display: block; margin: 0 0 10px; font-weight: 600; }
.pf-root input[type="text"], .pf-root textarea {
  display: block;
  width: 100%;
  margin-top: 6px;
  padding: 10px 12px;
  font: inherit;
  color: """ + b['black-pearl'] + """;
  background: #fff;
  border: 1px solid """ + b['downriver'] + """;
  border-radius: 10px;
}
.pf-root textarea { min-height: 160px; resize: vertical; }
.pf-btn {
  display: inline-block;
  width: auto;
  min-height: 40px;
  margin: 0;
  padding: 8px 14px;
  font: inherit;
  font-weight: 700;
  line-height: 1.2;
  text-align: center;
  text-decoration: none;
  color: #fff;
  background: """ + b['downriver'] + """;
  border: 1px solid transparent;
  border-radius: 10px;
  cursor: pointer;
  white-space: nowrap;
}
.pf-compose .pf-btn:not(.pf-quiet) { display: block; width: 100%; }
.pf-btn.pf-azure { background: """ + b['azure'] + """; color: """ + b['black-pearl'] + """; }
.pf-btn.pf-danger {
  color: """ + b['deep-copper'] + """;
  background: #fff;
  border-color: """ + b['deep-copper'] + """;
}
.pf-btn.pf-quiet {
  min-height: 0;
  padding: 8px 0 0;
  color: """ + b['deep-copper'] + """;
  background: transparent;
  font-weight: 600;
}
.pf-person {
  display: block;
  width: 100%;
  margin: 0 0 8px;
  padding: 10px 12px;
  text-align: left;
  font: inherit;
  color: """ + b['black-pearl'] + """;
  background: """ + b['linen'] + """;
  border: 1px solid """ + b['hawkes'] + """;
  border-radius: 10px;
  cursor: pointer;
}
.pf-person.is-on {
  color: #fff;
  background: """ + b['downriver'] + """;
  border-color: """ + b['downriver'] + """;
}
.pf-person-name { display: block; font-weight: 700; }
.pf-person-meta, .pf-meta { display: block; margin-top: 2px; font-size: 0.9rem; font-weight: 400; }
.pf-meta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin-top: 2px; }
.pf-meta-row .pf-meta { display: inline; margin: 0; }
.pf-matches { margin-top: 12px; }
.pf-chip {
  margin: 12px 0 0;
  padding: 12px;
  background: """ + b['hawkes'] + """;
  border-radius: 10px;
}
.pf-chip strong { display: block; }
.pf-check {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 12px 0;
  padding: 12px;
  background: """ + b['linen'] + """;
  border-radius: 10px;
  font-weight: 700;
}
.pf-check input { width: 22px; height: 22px; margin: 0; flex: 0 0 auto; }
.pf-help { margin: 0 0 12px; font-size: 0.95rem; }
.pf-note {
  margin: 0 0 12px;
  padding: 12px 14px;
  border-radius: 10px;
}
.pf-note.ok { background: #fff; color: """ + b['forest'] + """; border: 1px solid """ + b['hawkes'] + """; }
.pf-note.bad { background: #fff; color: """ + b['deep-copper'] + """; border: 1px solid """ + b['vermillion'] + """; }
.pf-empty { margin: 0; }
.pf-item {
  padding: 14px 0;
  border-top: 1px solid """ + b['hawkes'] + """;
  overflow-wrap: anywhere;
}
.pf-item:first-of-type { border-top: 0; padding-top: 0; }
.pf-item p { margin: 8px 0 0; }
.pf-item-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  margin-top: 10px;
}
.pf-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  background: """ + b['hawkes'] + """;
  color: """ + b['downriver'] + """;
  font-size: 0.8rem;
  font-weight: 700;
}
.pf-badge.off { background: """ + b['linen'] + """; color: """ + b['black-pearl'] + """; }
.pf-badge.pf-status { display: none; }
.pf-link { color: """ + b['azure'] + """; font-weight: 700; text-decoration: none; }
.pf-link:hover { text-decoration: underline; }
.pf-count { margin: 4px 0 0; text-align: right; font-size: 0.85rem; }
@container prayerfeed (max-width: 980px) {
  .pf-layout { grid-template-columns: 1fr; }
  .pf-compose {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }
  .pf-compose .pf-card { margin: 0; }
}
@container prayerfeed (max-width: 680px) {
  .pf-root { padding: 12px 10px 24px; border-radius: 12px; }
  .pf-root h1 { font-size: 1.45rem; }
  .pf-head { display: block; }
  .pf-stats { margin-top: 12px; }
  .pf-stats span { flex: 1 1 0; min-width: 0; }
  .pf-compose, .pf-queues { display: block; }
  .pf-queues { order: 1; }
  .pf-compose { order: 2; }
  .pf-compose .pf-card, .pf-queues .pf-card { margin: 0 0 12px; }
  .pf-root textarea { min-height: 120px; }
  .pf-item-actions { flex-direction: column; align-items: stretch; }
  .pf-item-actions .pf-badge { align-self: flex-start; }
  .pf-root .pf-btn { display: block; width: 100%; min-height: 48px; white-space: normal; }
  .pf-btn.pf-quiet { min-height: 44px; }
  .pf-person { min-height: 48px; }
  .pf-badge.pf-status { display: inline-block; }
  .pf-link { display: inline-block; padding: 4px 0; }
}
@supports not (container-type: inline-size) {
  @media (max-width: 720px) {
    .pf-root { padding: 12px 10px 24px; }
    .pf-head, .pf-compose, .pf-queues, .pf-layout { display: block; }
    .pf-stats { margin-top: 12px; }
    .pf-compose { display: block; }
    .pf-compose .pf-card, .pf-queues .pf-card { margin: 0 0 12px; }
    .pf-item-actions { display: block; }
    .pf-root .pf-btn { display: block; width: 100%; min-height: 48px; white-space: normal; }
    .pf-badge.pf-status { display: inline-block; }
  }
}
</style>
"""


def _script():
    return """
<script>
function pfEnter(e) {
  var key = e.keyCode || e.which;
  if (key === 13) {
    if (e.preventDefault) e.preventDefault();
    var btn = document.getElementById('pf-search');
    if (btn) btn.click();
    return false;
  }
  return true;
}
function pfCount() {
  var box = document.getElementById('pf-note');
  var out = document.getElementById('pf-count');
  if (!box || !out) return;
  out.innerHTML = box.value.length + ' / 2000';
}
function pfBoot() {
  pfCount();
  var n = document.getElementById('pf-notice');
  if (n && n.scrollIntoView) n.scrollIntoView();
}
</script>
"""


def _feed_help():
    text = 'Checked notes are posted to the app under that person\'s name. Unchecked notes stay on the person record until you include them.'
    days = _setting_int('MobilePrayerFeedDuration')
    if days > 0:
        text += ' Included notes stay in the feed for ' + str(days) + ' days.'
    if _setting_true('MobileCampusLimitPrayerRequests'):
        text += ' People only see prayers for their campus.'
    return text


def _person_button(row, selected_id):
    pid = _i(_row(row, 'PeopleId'), 0)
    name = _s(_row(row, 'PersonName')) or ('Person ' + str(pid))
    meta = _person_meta(row)
    cls = 'pf-person'
    if pid == selected_id:
        cls += ' is-on'
    html = '<button type="submit" class="' + cls + '" name="pickid" value="' + str(pid) + '">'
    html += '<span class="pf-person-name">' + _html(name) + '</span>'
    if meta:
        html += '<span class="pf-person-meta">' + _html(meta) + '</span>'
    html += '</button>'
    return html


def _item_html(row, can_include, approval_required):
    tid = _i(_row(row, 'TaskNoteId'), 0)
    name = _s(_row(row, 'PersonName')) or 'Unknown person'
    about = _i(_row(row, 'AboutPersonId'), 0)
    kind = 'Note' if _i(_row(row, 'IsNote'), 0) == 1 else 'Task'
    html = '<article class="pf-item">'
    html += '<strong>' + _html(name) + '</strong>'
    html += '<div class="pf-meta-row"><span class="pf-meta">' + _html(kind) + ' · ' + _html(_when(_row(row, 'CreatedDate'))) + '</span>'
    if _i(_row(row, 'IsAnonymous'), 0) == 1:
        html += '<span class="pf-badge off">Anonymous in the app</span>'
    html += '</div>'
    preview = _preview(_body(row))
    if preview:
        html += '<p>' + _html(preview) + '</p>'
    html += '<div class="pf-item-actions">'
    if _in_feed(row, approval_required):
        html += '<span class="pf-badge pf-status">In the feed</span>'
        if can_include:
            html += '<button type="submit" class="pf-btn pf-danger" name="removeid" value="' + str(tid) + '" '
            html += 'onclick="return confirm(\'Take this prayer request out of the prayer feed?\');">Take out of the feed</button>'
    else:
        html += '<span class="pf-badge off pf-status">Waiting</span>'
        if can_include:
            html += '<button type="submit" class="pf-btn pf-azure" name="includeid" value="' + str(tid) + '">Approve for the feed</button>'
    if about > 0:
        html += '<a class="pf-link" href="/Person2/' + str(about) + '">Open person</a>'
    html += '</div></article>'
    return html


def _queue_section(title, rows, empty, can_include, approval_required, cap):
    html = '<section class="pf-card"><h2><span>' + _html(title) + '</span>'
    html += '<span class="pf-num">' + str(len(rows)) + '</span></h2>'
    if not rows:
        html += '<p class="pf-meta pf-empty">' + _html(empty) + '</p></section>'
        return html
    shown = rows
    if cap and len(rows) > cap:
        shown = rows[:cap]
    for row in shown:
        html += _item_html(row, can_include, approval_required)
    if cap and len(rows) > cap:
        html += '<p class="pf-meta">Showing the ' + str(cap) + ' most recent.</p>'
    html += '</section>'
    return html


def _queue_html(waiting, posted, labels, can_include, approval_required):
    watched = ', '.join(labels) if labels else 'Mobile App, Mobile Prayer App, or Mobile Prayer Request'
    empty = 'Nothing is waiting. Tasks and notes tagged ' + watched + ' show up here.'
    html = _queue_section('Waiting for approval', waiting, empty, can_include, approval_required, 0)
    html += _queue_section(
        'In the feed', posted,
        'Nothing from those keywords is in the feed yet.',
        can_include, approval_required, FEED_SHOW)
    return html


def _page(notice, error, missing, person, matches, find, note, in_feed, waiting, posted, labels, can_include, searched, approval_required):
    checked = ' checked' if in_feed else ''
    selected_id = 0
    if person is not None:
        selected_id = person['id']
    html = _styles()
    html += '<div class="pf-root">'
    html += '<div class="pf-head"><div>'
    html += '<h1>Prayer feed</h1>'
    html += '<p class="pf-lead">Approve prayer requests from the app, or write a new one.</p>'
    html += '</div><p class="pf-stats">'
    html += '<span><b>' + str(len(waiting)) + '</b> waiting</span>'
    html += '<span><b>' + str(len(posted)) + '</b> in the feed</span>'
    html += '</p></div>'
    if error or notice:
        html += '<div id="pf-notice">'
        if error:
            html += '<div class="pf-note bad">' + _html(error) + '</div>'
        if notice:
            html += '<div class="pf-note ok">' + _html(notice) + '</div>'
        html += '</div>'
    if missing:
        html += '<div class="pf-note bad">Missing keyword'
        if len(missing) != 1:
            html += 's'
        html += ': ' + _html(', '.join(missing)) + '. Add '
        if len(missing) == 1:
            html += 'it'
        else:
            html += 'them'
        html += ' under Admin, Lookup Codes, Keywords before using the feed.</div>'
    html += '<form method="post" action="' + _html(SCRIPT_PATH) + '">'
    html += '<input type="hidden" name="pyscript" value="' + _html(SCRIPT_NAME) + '" />'
    html += '<input type="hidden" name="peopleid" value="' + str(selected_id) + '" />'
    html += '<div class="pf-layout"><div class="pf-compose">'
    html += '<section class="pf-card"><h2>Who is this about?</h2>'
    html += '<label class="pf-field">Search by name'
    html += '<input type="text" name="find" value="' + _html(find) + '" maxlength="80" '
    html += 'autocomplete="off" enterkeyhint="search" onkeydown="return pfEnter(event)" />'
    html += '</label>'
    html += '<button type="submit" class="pf-btn" id="pf-search" name="action" value="search">Search</button>'
    if person is not None:
        html += '<div class="pf-chip"><strong>' + _html(person['name']) + '</strong>'
        if person['meta']:
            html += '<span class="pf-meta">' + _html(person['meta']) + '</span>'
        html += '<button type="submit" class="pf-btn pf-quiet" name="action" value="clear">Choose someone else</button></div>'
    if searched and len(_s(find)) < SEARCH_MIN:
        html += '<p class="pf-meta">Type at least two letters.</p>'
    elif searched and not matches:
        html += '<p class="pf-meta">No one matched that search.</p>'
    elif matches:
        html += '<div class="pf-matches">'
        for row in matches:
            html += _person_button(row, selected_id)
        if len(matches) >= SEARCH_CAP:
            html += '<p class="pf-meta">Showing the first ' + str(SEARCH_CAP) + '. Add more of the name if you do not see them.</p>'
        html += '</div>'
    html += '</section>'
    html += '<section class="pf-card"><h2>Note</h2>'
    html += '<label class="pf-field">What should people pray about?'
    html += '<textarea id="pf-note" name="note" maxlength="2000" oninput="pfCount()" onkeyup="pfCount()">'
    html += _html(note)
    html += '</textarea></label>'
    html += '<p class="pf-count" id="pf-count">0 / 2000</p>'
    html += '<label class="pf-check"><input type="checkbox" name="infeed" value="1"' + checked + ' />'
    html += '<span>Include in the prayer feed</span></label>'
    html += '<p class="pf-help">' + _html(_feed_help()) + '</p>'
    html += '<button type="submit" class="pf-btn" name="action" value="save">Save note</button>'
    html += '</section></div><div class="pf-queues">'
    html += _queue_html(waiting, posted, labels, can_include, approval_required)
    html += '</div></div></form>'
    html += _script()
    html += '<script>pfBoot();</script>'
    html += '</div>'
    return html


def _locked_page(people_id):
    html = _styles()
    html += '<div class="pf-root"><h1>Prayer feed</h1>'
    if people_id <= 0:
        html += '<div class="pf-note bad">Your login is not linked to a people record.</div>'
    else:
        html += '<div class="pf-note bad">This page is limited to the prayer-feed manager.</div>'
    html += '</div>'
    return html


def _session():
    try:
        from System.Web import HttpContext
        ctx = HttpContext.Current
        if ctx is None:
            return None
        return ctx.Session
    except:
        return None


def _sess(session, key, default=''):
    try:
        v = session[SESSION_PREFIX + key]
    except:
        return default
    return _s(v, default)


def _remember(notice, error, find, note, peopleid, infeed, searched):
    # The note can be 2000 characters. A query string that long is rejected.
    session = _session()
    if session is None:
        return False
    try:
        session[SESSION_PREFIX + 'notice'] = _s(notice)[:400]
        session[SESSION_PREFIX + 'error'] = _s(error)[:400]
        session[SESSION_PREFIX + 'find'] = _s(find)[:80]
        session[SESSION_PREFIX + 'note'] = _s(note)[:NOTE_LIMIT]
        session[SESSION_PREFIX + 'peopleid'] = str(_i(peopleid, 0))
        session[SESSION_PREFIX + 'infeed'] = '1' if infeed else '0'
        session[SESSION_PREFIX + 'searched'] = '1' if searched else '0'
        session[SESSION_PREFIX + 'pending'] = '1'
    except:
        return False
    return True


def _recall():
    session = _session()
    if session is None:
        return None
    flag = _sess(session, 'pending')
    if flag != '1' and flag != 'draft':
        return None
    data = {
        'notice': _sess(session, 'notice')[:400],
        'error': _sess(session, 'error')[:400],
        'find': _sess(session, 'find')[:80],
        'note': _sess(session, 'note')[:NOTE_LIMIT],
        'peopleid': _i(_sess(session, 'peopleid'), 0),
        'infeed': _sess(session, 'infeed') != '0',
        'searched': _sess(session, 'searched') == '1',
    }
    # The banner shows once. The draft stays for a refresh.
    if flag == '1':
        try:
            session[SESSION_PREFIX + 'notice'] = ''
            session[SESSION_PREFIX + 'error'] = ''
            session[SESSION_PREFIX + 'pending'] = 'draft'
        except:
            pass
    else:
        data['notice'] = ''
        data['error'] = ''
    return data


def _url_enc(val):
    text = _s(val)
    try:
        return _s(model.UrlEncode(text))
    except:
        pass
    import urllib
    try:
        return urllib.quote(text.encode('utf-8'))
    except:
        return urllib.quote(text)


def _redirect(notice='', error='', find='', note='', peopleid=0, infeed=True, searched=False):
    # REDIRECT= must be the only output. Anything before it stays on the page
    # and TouchPoint will not return to the site layout.
    if _remember(notice, error, find, note, peopleid, infeed, searched):
        print 'REDIRECT=' + SCRIPT_PATH
        return
    parts = []
    if notice:
        parts.append('notice=' + _url_enc(_s(notice)[:400]))
    if error:
        parts.append('error=' + _url_enc(_s(error)[:400]))
    if find:
        parts.append('find=' + _url_enc(_s(find)[:80]))
    if _i(peopleid, 0) > 0:
        parts.append('peopleid=' + str(_i(peopleid, 0)))
    parts.append('infeed=' + ('1' if infeed else '0'))
    if searched:
        parts.append('searched=1')
    # Keep the address short enough for the server to accept.
    if note and len(_s(note)) <= 500:
        parts.append('note=' + _url_enc(note))
    url = SCRIPT_PATH
    if parts:
        url += '?' + '&'.join(parts)
    print 'REDIRECT=' + url


def _show(html):
    if _is_post():
        print 'REDIRECT=' + SCRIPT_PATH
    else:
        model.Form = html


model.Header = 'Prayer feed'
model.Title = 'Prayer feed'

try:
    _bind_script_path()
    user_id = _user_pid()
    if not _allowed(user_id):
        _show(_locked_page(user_id))
    else:
        keywords = _keywords()
        missing = keywords['missing']
        can_include = keywords['feed_id'] > 0 and len(keywords['mobile_ids']) > 0
        approval_required = _setting_true('MobilePrayerFeedRequireApproval')

        if _is_post():
            # Run the action, then leave. Printing the page here would replace
            # the TouchPoint menu with the script output alone.
            action = _form_val('action')
            pick_id = _i(_form_val('pickid'), 0)
            include_id = _i(_form_val('includeid'), 0)
            remove_id = _i(_form_val('removeid'), 0)
            if include_id > 0:
                action = 'include'
            elif remove_id > 0:
                action = 'remove'
            elif pick_id > 0 and action != 'save':
                action = 'pick'

            find = _form_val('find')[:80]
            note = _form_val('note')
            if len(note) > NOTE_LIMIT:
                note = note[:NOTE_LIMIT]
            in_feed = _form_val('infeed') == '1'
            selected_id = _i(_form_val('peopleid'), 0)
            notice = ''
            error = ''
            clear_form = False

            if action == 'clear':
                selected_id = 0
            elif action == 'pick':
                chosen = _person(pick_id)
                if chosen is None:
                    error = 'That person is not available.'
                else:
                    selected_id = chosen['id']
            elif action == 'save':
                try:
                    notice, error, clear_form = _save(
                        user_id, _person(selected_id), note, in_feed, keywords)
                except Exception, ex:
                    error = _ex_msg(ex)
            elif action == 'include':
                if not can_include:
                    error = 'The feed keyword is missing, so the prayer request was not approved.'
                else:
                    owned, guard = _guard_item(include_id, keywords['mobile_ids'], keywords['anon_id'])
                    if guard:
                        error = guard
                    else:
                        try:
                            _publish_row(owned, user_id, keywords['feed_id'])
                            notice = 'Approved for the prayer feed.'
                        except Exception, ex:
                            error = _ex_msg(ex)
            elif action == 'remove':
                if not can_include:
                    error = 'The feed keyword is missing, so the prayer request was left as it is.'
                else:
                    owned, guard = _guard_item(remove_id, keywords['mobile_ids'], keywords['anon_id'])
                    if guard:
                        error = guard
                    else:
                        try:
                            _unpublish(remove_id, user_id, keywords['feed_id'])
                            notice = 'Taken out of the prayer feed. The task or note is still on the person record.'
                        except Exception, ex:
                            error = _ex_msg(ex)

            if clear_form:
                selected_id = 0
                note = ''
                find = ''
                in_feed = True
            searched = action == 'search' and not clear_form
            # A name left in the box still lists matches when nobody is chosen.
            if (not searched and not clear_form and selected_id <= 0
                    and find and len(_s(find)) >= SEARCH_MIN):
                searched = True
            _redirect(notice, error, find, note, selected_id, in_feed, searched)
        else:
            remembered = _recall()
            if remembered is not None:
                notice = remembered['notice']
                error = remembered['error']
                find = remembered['find']
                note = remembered['note']
                selected_id = remembered['peopleid']
                in_feed = remembered['infeed']
                searched = remembered['searched']
            else:
                notice = _form_val('notice')[:400]
                error = _form_val('error')[:400]
                find = _form_val('find')[:80]
                note = _form_val('note')
                if len(note) > NOTE_LIMIT:
                    note = note[:NOTE_LIMIT]
                selected_id = _i(_form_val('peopleid'), 0)
                in_feed = True
                if _form_val('infeed') != '':
                    in_feed = _form_val('infeed') == '1'
                searched = _form_val('searched') == '1'

            person = _person(selected_id) if selected_id > 0 else None
            matches = []
            if searched and find and len(_s(find)) >= SEARCH_MIN:
                matches = _search_people(find)
            else:
                searched = False
            rows = _queue(keywords['mobile_ids'], keywords['feed_id'], keywords['anon_id'])
            waiting, posted = _split_queue(rows, approval_required)
            model.Form = _page(
                notice, error, missing, person, matches, find, note, in_feed,
                waiting, posted, keywords['labels'], can_include, searched, approval_required)
except Exception, ex:
    try:
        _bind_script_path()
    except:
        pass
    msg = _ex_msg(ex)
    fail = _styles()
    fail += '<div class="pf-root"><h1>Prayer feed</h1>'
    fail += '<div class="pf-note bad">' + _html(msg) + '</div></div>'
    if _is_post():
        try:
            _redirect('', msg, '', '', 0, True, False)
        except:
            model.Form = fail
    else:
        model.Form = fail
