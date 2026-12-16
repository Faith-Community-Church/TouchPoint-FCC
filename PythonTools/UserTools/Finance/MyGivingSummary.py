# Script: MyGivingSummary.py
# Purpose: Show the logged-in person their Tithes and Offerings fund set,
#   In Loving Memory gifts (fund 3), and their Reach pledge (fund 4).
# Author: Jake Pierson
# Date: 2026-11-16
#
# Install: Special Content -> Python Scripts -> name MyGivingSummary
# Run: /PyScriptForm/MyGivingSummary
#
# No #Roles= line. A My Data login has an account and no roles, so a role
# list would block them. TouchPoint still requires a sign-in before the page
# runs. The page reads
# model.UserPeopleId only. It does not accept a people id from the query string.
# Giving reads use the application database login. q.QuerySql uses the
# read-only login, and a My Data user is not in Finance, so that login is
# denied SELECT on contribution tables.
# A blank statement option is treated as Joint, matching the giving page.
# Joint includes the spouse in the totals and in the fund 3 gift list.
#
# The current-year statement uses /Person2/ContributionStatement/0/{year}.
# People id 0 is the logged-in person. View All Statements opens
# /Person2/0/Statements.
# The electronic-statement toggle writes People.ElectronicStatement
# (Electronic Only) for the logged-in person on the writable connection,
# then redirects back to this page. When their statement option is Joint,
# TouchPoint also updates the spouse, same as the profile checkbox.
#
# The tithes total is every fund in the FundSets row named "Tithes and Offerings",
# including In Loving Memory. That fund is also listed on its own as a courtesy.
# Start Recurring Giving / Manage Recurring Giving opens recurring giving for fund 21.
# Give to REACH Campaign opens the Reach pledge form for fund 4.
# Give Toward Your Pledge opens https://my.fcchudson.com/Give/give-to-reach.
# A new pledge submission adds another pledge row. TouchPoint sums them.
# Replacing an existing pledge amount is a staff edit.
#
# IronPython notes (TouchPoint embeds IronPython 2.7):
#   - Use print without parentheses; except Exception, ex
#   - Put UI in model.Form on GET (PyScriptForm ignores Output)
#   - SQL params via model.DynamicData()
#   - Token replace for HTML (CSS braces break .format())

GIVING_FUND_ID = 21
GIVING_FUND_SET = 'Tithes and Offerings'
MEMORIAL_FUND_ID = 3
PLEDGE_FUND_ID = 4
GIVING_URL = 'https://fcchudson.tpsdb.com/Give/give-online-at-fcc?type=recurring&fund=21'
PLEDGE_URL = 'https://my.fcchudson.com/Give/give-to-reach?type=pledge&fund=4'
PLEDGE_GIVE_URL = 'https://my.fcchudson.com/Give/give-to-reach'
ALL_STATEMENTS_URL = '/Person2/0/Statements'
SCRIPT_PATH = '/PyScriptForm/MyGivingSummary'

# ContributionTypeId values excluded from "given" totals.
# 6 returned check, 7 reversed, 8 pledge, 99 non-contribution.
# Status 0 is Recorded. Statement option 2 is Joint; null is treated as Joint.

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

FREQ = {
    1: 'Weekly',
    2: 'Every two weeks',
    3: 'Twice a month',
    4: 'Monthly',
    5: 'Quarterly',
    6: 'Yearly',
}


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


def _i(val, default=None):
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


def _num(val):
    if _is_null(val):
        return 0.0
    try:
        return float(val)
    except:
        return 0.0


def _html(val):
    s = _s(val)
    s = s.replace('&', '&amp;')
    s = s.replace('<', '&lt;')
    s = s.replace('>', '&gt;')
    s = s.replace('"', '&quot;')
    return s


def _money(val):
    # Avoid the thousands-separator format spec. Some IronPython builds reject it
    # and PyScriptForm then shows an empty page.
    n = _num(val)
    negative = n < 0
    n = abs(n)
    whole = int(n)
    cents = int(round((n - whole) * 100.0))
    if cents >= 100:
        whole += 1
        cents = cents - 100
    digits = str(whole)
    groups = []
    while digits:
        groups.append(digits[-3:])
        digits = digits[:-3]
    groups.reverse()
    text = '$' + ','.join(groups) + '.%02d' % cents
    if negative:
        text = '-' + text
    return text


def _date(val):
    if _is_null(val):
        return ''
    try:
        return val.ToString('MMMM d, yyyy')
    except:
        pass
    try:
        from System import DateTime
        return DateTime.Parse(_s(val)).ToString('MMMM d, yyyy')
    except:
        return ''


def _dd():
    return model.DynamicData()


def _param_names(sql):
    names = []
    i = 0
    n = len(sql)
    while i < n:
        if sql[i] == '@' and (i + 1) < n and (sql[i + 1].isalpha() or sql[i + 1] == '_'):
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == '_'):
                j += 1
            name = sql[i + 1:j]
            if name not in names:
                names.append(name)
            i = j
        else:
            i += 1
    return names


def _app_connection_string():
    # Primary application login, not the read-only login q.QuerySql opens.
    import clr
    clr.AddReference('UtilityExtensions')
    from UtilityExtensions import Util
    host = _s(model.DatabaseName)
    if not host:
        raise Exception('Could not read the church database name.')
    cs = Util.GetConnectionString(host)
    if _is_null(cs) or not _s(cs):
        raise Exception('Could not open the church database.')
    return cs


def _rows(sql, p):
    # q.QuerySql opens the read-only login. My Data is not in the Finance
    # role, so that login cannot SELECT Contribution, ScheduledGift, or
    # ContributionFund. The application login can. Each statement is still
    # limited to the logged-in person.
    # System.Data is not loaded in the TouchPoint IronPython host until referenced.
    import clr
    clr.AddReference('System.Data')
    from System import DBNull
    from System.Data.SqlClient import SqlConnection, SqlCommand
    cn = None
    reader = None
    try:
        cn = SqlConnection(_app_connection_string())
        cn.Open()
        cmd = SqlCommand(sql, cn)
        cmd.CommandTimeout = 60
        if p is not None:
            for name in _param_names(sql):
                val = p.GetValue(name)
                if val is None or _is_null(val):
                    val = DBNull.Value
                cmd.Parameters.AddWithValue('@' + name, val)
        reader = cmd.ExecuteReader()
        rows = []
        while reader.Read():
            row = model.DynamicData()
            i = 0
            count = reader.FieldCount
            while i < count:
                val = reader.GetValue(i)
                if val is DBNull.Value or _is_null(val):
                    val = None
                row.AddValue(reader.GetName(i), val)
                i += 1
            rows.append(row)
        return rows
    finally:
        if reader is not None:
            reader.Close()
        if cn is not None:
            cn.Close()
            cn.Dispose()


def _is_post():
    try:
        return _s(model.HttpMethod).lower() == 'post'
    except:
        return False


def _posted(name):
    # The checkbox is absent when it is off. Read the posted form, not a people id.
    try:
        if model.DataHas(name):
            return _s(model.Dictionary(name))
    except:
        pass
    try:
        from System.Web import HttpContext
        form = HttpContext.Current.Request.Form
        if form is not None and form.AllKeys is not None:
            for key in form.AllKeys:
                if key == name:
                    return _s(form[name])
    except:
        pass
    return ''


def _flag(val):
    if _is_null(val):
        return False
    if val is True:
        return True
    if val is False:
        return False
    s = _s(val).lower()
    return s in ('1', 'true', 'yes')


def _user_people_id():
    try:
        people_id = int(model.UserPeopleId)
    except:
        return 0
    if people_id < 1:
        return 0
    return people_id


def _load_person(people_id):
    sql = """
    SELECT TOP 1
        p.PeopleId,
        p.PreferredName,
        p.FirstName,
        p.SpouseId,
        p.ContributionOptionsId,
        p.ElectronicStatement
    FROM dbo.People p
    WHERE p.PeopleId = @PeopleId
    """
    p = _dd()
    p.PeopleId = people_id
    rows = _rows(sql, p)
    if not rows:
        return None
    row = rows[0]
    options_id = _i(row.ContributionOptionsId, None)
    spouse_id = _i(row.SpouseId, 0) or 0
    # Giving page treats a blank statement option as Joint.
    joint = spouse_id > 0 and (options_id is None or options_id == 2)
    name = _s(row.PreferredName) or _s(row.FirstName)
    return {
        'people_id': people_id,
        'name': name,
        'spouse_id': spouse_id if joint else 0,
        'joint': joint,
        'statement_option': _statement_label(options_id),
        'electronic': _flag(row.ElectronicStatement),
    }


def _statement_label(options_id):
    # A blank option is Joint on the giving page and on this summary.
    if options_id is None:
        return 'Joint'
    sql = """
    SELECT TOP 1 Description
    FROM lookup.EnvelopeOption
    WHERE Id = @Id
    """
    p = _dd()
    p.Id = options_id
    label = ''
    try:
        rows = _rows(sql, p)
    except:
        rows = []
    if rows:
        label = _s(rows[0].Description)
    if label:
        return label
    if options_id == 1:
        return 'Individual'
    if options_id == 2:
        return 'Joint'
    return 'Individual'


def _in_list(ids):
    # Fund ids come from our own query. Only integers are written into SQL.
    clean = []
    for fund_id in ids:
        try:
            n = int(fund_id)
        except:
            continue
        if n > 0 and n not in clean:
            clean.append(n)
    if not clean:
        clean.append(GIVING_FUND_ID)
    parts = []
    for n in clean:
        parts.append(str(n))
    return ','.join(parts)


def _giving_fund_ids():
    # FundSets.Description is the name shown in TouchPoint. FundSetId is an
    # identity column, so the set is found by that name, then by its funds.
    sql = """
    SELECT DISTINCT fsf.FundId
    FROM dbo.FundSets fs
    JOIN dbo.FundSetFunds fsf ON fsf.FundSetId = fs.FundSetId
    WHERE fs.Description = @Name
    """
    p = _dd()
    p.Name = GIVING_FUND_SET
    ids = []
    for row in _rows(sql, p):
        fund_id = _i(row.FundId, 0)
        if fund_id:
            ids.append(fund_id)
    if not ids:
        ids.append(GIVING_FUND_ID)
    return ids


def _fund_names():
    sql = """
    SELECT f.FundId, f.FundName
    FROM dbo.ContributionFund f
    WHERE f.FundId IN (21, 4, 3)
    """
    names = {
        GIVING_FUND_ID: 'Tithes and Offerings',
        MEMORIAL_FUND_ID: 'In Loving Memory Offering',
        PLEDGE_FUND_ID: 'Reach',
    }
    for row in _rows(sql, _dd()):
        fund_id = _i(row.FundId, 0)
        fund_name = _s(row.FundName)
        if fund_id and fund_name:
            names[fund_id] = fund_name
    return names


def _giving_ytd(person, fund_ids):
    # Calendar-year gifts for the Tithes and Offerings fund set. Soft credit
    # follows the statement the same way UnitPledgeSummary attributes a gift.
    sql = """
    SELECT
        ISNULL(SUM(c.ContributionAmount - ISNULL(c.ChargedFee, 0)), 0) AS GivenYtd,
        MAX(c.ContributionDate) AS LastGift,
        YEAR(GETDATE()) AS GivingYear
    FROM dbo.Contribution c
    WHERE c.ContributionStatusId = 0
      AND c.ContributionTypeId NOT IN (6, 7, 8, 99)
      AND c.FundId IN (""" + _in_list(fund_ids) + """)
      AND YEAR(c.ContributionDate) = YEAR(GETDATE())
      AND c.ContributionDate <= GETDATE()
      AND (
            ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @PeopleId
            OR (@Joint = 1 AND @SpouseId > 0 AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @SpouseId)
          )
    """
    p = _dd()
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    rows = _rows(sql, p)
    if not rows:
        from System import DateTime
        return {'given': 0.0, 'last_gift': '', 'year': DateTime.Now.Year}
    row = rows[0]
    return {
        'given': _num(row.GivenYtd),
        'last_gift': _date(row.LastGift),
        'year': _i(row.GivingYear, 0) or 0,
    }


def _memorial_gifts(person):
    # Donor Note is Contribution.Notes. Listed as a courtesy; these gifts are
    # already included in the Tithes and Offerings fund-set total.
    sql = """
    SELECT
        c.ContributionId,
        c.ContributionDate,
        c.ContributionAmount - ISNULL(c.ChargedFee, 0) AS Amount,
        c.Notes,
        ISNULL(c.SoftCreditPeopleId, c.PeopleId) AS OwnerId
    FROM dbo.Contribution c
    WHERE c.ContributionStatusId = 0
      AND c.ContributionTypeId NOT IN (6, 7, 8, 99)
      AND c.FundId = @FundId
      AND c.ContributionDate <= GETDATE()
      AND (
            ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @PeopleId
            OR (@Joint = 1 AND @SpouseId > 0 AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @SpouseId)
          )
    ORDER BY c.ContributionDate DESC, c.ContributionId DESC
    """
    p = _dd()
    p.FundId = MEMORIAL_FUND_ID
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    gifts = []
    for row in _rows(sql, p):
        owner = _i(row.OwnerId, 0)
        gifts.append({
            'date': _date(row.ContributionDate),
            'amount': _num(row.Amount),
            'note': _s(row.Notes),
            'spouse': person['joint'] and owner and owner != person['people_id'],
        })
    return gifts


def _recurring_lines(person, fund_ids):
    sql = """
    SELECT
        sg.PeopleId,
        sga.Amount,
        sg.ScheduledGiftTypeId,
        sg.NextOccurrence
    FROM dbo.ScheduledGift sg
    JOIN dbo.ScheduledGiftAmount sga ON sga.ScheduledGiftId = sg.ScheduledGiftId
    WHERE sg.IsPledge = 0
      AND sg.IsEnabled = 1
      AND sga.FundId IN (""" + _in_list(fund_ids) + """)
      AND (sg.EndDate IS NULL OR sg.EndDate >= CAST(GETDATE() AS date))
      AND (
            sg.PeopleId = @PeopleId
            OR (@Joint = 1 AND @SpouseId > 0 AND sg.PeopleId = @SpouseId)
          )
    ORDER BY sga.Amount DESC
    """
    p = _dd()
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    lines = []
    for row in _rows(sql, p):
        freq = FREQ.get(_i(row.ScheduledGiftTypeId, 0), 'Recurring')
        text = _money(row.Amount) + ' ' + freq.lower()
        nxt = _date(row.NextOccurrence)
        if nxt:
            text += ', next ' + nxt
        owner = _i(row.PeopleId, 0)
        if person['joint'] and owner and owner != person['people_id']:
            text = 'Spouse: ' + text
        lines.append(_html(text))
    return lines


def _pledge(person):
    try:
        return _pledge_summary(person)
    except:
        return _pledge_from_gifts(person)


def _pledge_summary(person):
    # ignoreSettingsFilter = 1 so a fulfilled pledge still shows.
    # closedFunds = 1 so a closed Reach fund still shows for someone who pledged.
    sql = """
    SELECT
        s.FundName,
        s.Pledged,
        s.Given,
        s.CurrentYearTotal,
        s.PledgeDate
    FROM dbo.UnitPledgeSummary(
        @PeopleId, @SpouseId, @Joint, @ToDate, @FundIds, @ClosedFunds, @IgnoreFilter
    ) s
    """
    from System import DateTime
    p = _dd()
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    p.ToDate = DateTime.Now
    p.FundIds = str(PLEDGE_FUND_ID)
    p.ClosedFunds = 1
    p.IgnoreFilter = 1
    rows = _rows(sql, p)
    pledged = 0.0
    given = 0.0
    current_year = 0.0
    pledge_date = ''
    if rows:
        row = rows[0]
        pledged = _num(row.Pledged)
        given = _num(row.Given)
        current_year = _num(row.CurrentYearTotal)
        pledge_date = _date(row.PledgeDate)
    has_schedule = _has_pledge_schedule(person)
    return {
        'pledged': pledged,
        'given': given,
        'current_year': current_year,
        'pledge_date': pledge_date,
        'has_pledge': pledged > 0 or has_schedule,
    }


def _pledge_from_gifts(person):
    # Used when UnitPledgeSummary is unavailable. Does not include commitment funds.
    sql = """
    SELECT
        SUM(CASE WHEN c.ContributionTypeId = 8 AND c.ContributionStatusId <> 1
            THEN c.ContributionAmount ELSE 0 END) AS Pledged,
        SUM(CASE WHEN c.ContributionStatusId = 0 AND c.ContributionTypeId NOT IN (6, 7, 8, 99)
            THEN c.ContributionAmount - ISNULL(c.ChargedFee, 0) ELSE 0 END) AS Given,
        MIN(CASE WHEN c.ContributionTypeId = 8 AND c.ContributionStatusId <> 1
            THEN c.ContributionDate END) AS PledgeDate
    FROM dbo.Contribution c
    WHERE c.FundId = @FundId
      AND (
            ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @PeopleId
            OR (@Joint = 1 AND @SpouseId > 0 AND ISNULL(c.SoftCreditPeopleId, c.PeopleId) = @SpouseId)
          )
    """
    p = _dd()
    p.FundId = PLEDGE_FUND_ID
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    rows = _rows(sql, p)
    pledged = 0.0
    given = 0.0
    pledge_date = ''
    if rows:
        row = rows[0]
        pledged = _num(row.Pledged)
        given = _num(row.Given)
        pledge_date = _date(row.PledgeDate)
    has_schedule = _has_pledge_schedule(person)
    return {
        'pledged': pledged,
        'given': given,
        'current_year': 0.0,
        'pledge_date': pledge_date,
        'has_pledge': pledged > 0 or has_schedule,
    }


def _has_pledge_schedule(person):
    # A recurring pledge can exist before the first pledge contribution posts.
    sql = """
    SELECT COUNT(*) AS Cnt
    FROM dbo.ScheduledGift sg
    JOIN dbo.ScheduledGiftAmount sga ON sga.ScheduledGiftId = sg.ScheduledGiftId
    WHERE sg.IsPledge = 1
      AND sg.IsEnabled = 1
      AND sga.FundId = @FundId
      AND (sg.EndDate IS NULL OR sg.EndDate >= CAST(GETDATE() AS date))
      AND (
            sg.PeopleId = @PeopleId
            OR (@Joint = 1 AND @SpouseId > 0 AND sg.PeopleId = @SpouseId)
          )
    """
    p = _dd()
    p.FundId = PLEDGE_FUND_ID
    p.PeopleId = person['people_id']
    p.SpouseId = person['spouse_id']
    p.Joint = 1 if person['joint'] else 0
    rows = _rows(sql, p)
    if not rows:
        return False
    return _i(rows[0].Cnt, 0) > 0


def _pct(given, pledged):
    if pledged <= 0:
        return 0
    pct = int(round((float(given) / float(pledged)) * 100.0))
    if pct < 0:
        return 0
    if pct > 100:
        return 100
    return pct


def _replace(html, tokens):
    for key in tokens:
        html = html.replace('[[' + key + ']]', tokens[key])
    return html


def _page(inner):
    # Phone layout is the default. A min-width media query puts the cards
    # side by side on a wide screen. Do not use container-type here: inside
    # TouchPoint's .box it can collapse this block to zero height, which
    # looks like a blank page.
    css = """
    .mg {
        color: [[BLACK]];
        display: block;
        width: 100%;
        max-width: 920px;
        min-height: 1px;
        overflow: visible;
        -webkit-text-size-adjust: 100%;
    }
    .mg, .mg * { box-sizing: border-box; }
    .mg-hello { font-size: 22px; font-weight: 600; margin: 0 0 4px; color: [[DOWNRIVER]]; overflow-wrap: anywhere; }
    .mg-joint { margin: 0 0 16px; color: [[DOWNRIVER]]; font-size: 16px; line-height: 1.4; }
    .mg-card {
        width: 100%;
        max-width: 100%;
        background: #fff;
        border: 1px solid [[HAWKES]];
        border-top: 4px solid [[DOWNRIVER]];
        border-radius: 8px;
        padding: 16px;
        margin: 0 0 16px;
    }
    .mg-card:last-child { margin-bottom: 0; }
    .mg-card h2 { margin: 0 0 12px; font-size: 18px; line-height: 1.3; color: [[DOWNRIVER]]; overflow-wrap: anywhere; }
    .mg-label { margin: 0; font-size: 13px; letter-spacing: 0.04em; text-transform: uppercase; color: [[DOWNRIVER]]; }
    .mg-amount { margin: 4px 0 12px; font-size: 32px; font-weight: 700; color: [[BLACK]]; line-height: 1.15; overflow-wrap: anywhere; }
    .mg-meta { margin: 0 0 8px; color: [[BLACK]]; font-size: 16px; line-height: 1.4; overflow-wrap: anywhere; }
    .mg-empty { margin: 0 0 16px; color: [[BLACK]]; font-size: 16px; line-height: 1.4; }
    .mg-stats { margin: 0 0 14px; }
    .mg-stat {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        gap: 12px;
        background: [[LINEN]];
        border-radius: 6px;
        padding: 12px 14px;
        margin: 0 0 8px;
    }
    .mg-stat:last-child { margin-bottom: 0; }
    .mg-stat span { flex: 1 1 auto; min-width: 0; font-size: 13px; text-transform: uppercase; letter-spacing: 0.03em; color: [[DOWNRIVER]]; }
    .mg-stat strong { flex: 0 0 auto; font-size: 18px; color: [[BLACK]]; white-space: nowrap; }
    .mg-bar { height: 10px; background: [[HAWKES]]; border-radius: 99px; overflow: hidden; margin: 0 0 12px; }
    .mg-bar span { display: block; height: 100%; background: [[FOREST]]; }
    .mg-fulfilled { color: [[FOREST]]; font-weight: 600; }
    .mg-btn {
        display: block;
        width: 100%;
        margin-top: 16px;
        background: [[DOWNRIVER]];
        color: #fff !important;
        text-align: center;
        text-decoration: none;
        padding: 14px 16px;
        min-height: 48px;
        border-radius: 6px;
        font-weight: 600;
        font-size: 17px;
        line-height: 1.2;
        touch-action: manipulation;
    }
    .mg-btn:hover, .mg-btn:active { background: [[AZURE]]; color: #fff !important; }
    .mg-btn-make { background: [[AZURE]]; }
    .mg-btn-make:hover, .mg-btn-make:active { background: [[DOWNRIVER]]; }
    .mg-more {
        margin: 16px 0 0;
        padding: 12px 14px;
        background: [[HAWKES]];
        border-left: 4px solid [[AZURE]];
        border-radius: 8px;
        color: [[DOWNRIVER]];
        font-size: 16px;
        font-weight: 600;
        line-height: 1.4;
    }
    .mg-more a { color: [[DOWNRIVER]]; font-weight: 700; }
    .mg-setup {
        margin: 0 0 16px;
        padding: 12px 14px;
        background: [[LINEN]];
        border-radius: 8px;
        color: [[BLACK]];
        font-size: 16px;
        line-height: 1.4;
    }
    .mg-setup p { margin: 0; }
    .mg-setup p + p { margin-top: 8px; }
    .mg-setup a { color: [[AZURE]]; font-weight: 600; }
    .mg-top .mg-btn { margin-top: 0; margin-bottom: 8px; }
    .mg-top .mg-btn:last-child { margin-bottom: 0; }
    .mg-btn-ghost {
        background: #fff;
        color: [[DOWNRIVER]] !important;
        border: 2px solid [[DOWNRIVER]];
    }
    .mg-btn-ghost:hover, .mg-btn-ghost:active { background: [[DOWNRIVER]]; color: #fff !important; }
    .mg-opt { margin: 0 0 16px; }
    .mg-toggle { display: flex; align-items: flex-start; gap: 12px; cursor: pointer; margin: 0; }
    .mg-toggle input {
        position: absolute;
        opacity: 0;
        width: 1px;
        height: 1px;
    }
    .mg-slider {
        flex: 0 0 auto;
        width: 48px;
        height: 28px;
        margin-top: 2px;
        background: #c5cdd6;
        border-radius: 99px;
        position: relative;
    }
    .mg-slider:after {
        content: '';
        position: absolute;
        top: 3px;
        left: 3px;
        width: 22px;
        height: 22px;
        background: #fff;
        border-radius: 50%;
    }
    .mg-toggle input:checked + .mg-slider { background: [[DOWNRIVER]]; }
    .mg-toggle input:checked + .mg-slider:after { left: 23px; }
    .mg-toggle input:focus + .mg-slider { outline: 2px solid [[AZURE]]; outline-offset: 2px; }
    .mg-toggle-title { display: block; font-weight: 600; color: [[DOWNRIVER]]; font-size: 16px; line-height: 1.3; }
    .mg-toggle-sub { display: block; margin-top: 4px; font-size: 14px; line-height: 1.4; color: [[BLACK]]; }
    .mg-included { margin: 8px 0 2px; font-size: 14px; font-style: italic; font-weight: 400; line-height: 1.4; color: [[DOWNRIVER]]; }
    .mg-memorial { margin: 4px 0 12px; }
    .mg-gifts { list-style: none; margin: 8px 0 0; padding: 0; }
    .mg-gifts li {
        display: flex;
        flex-wrap: wrap;
        align-items: flex-start;
        justify-content: space-between;
        gap: 8px;
        padding: 10px 0;
        border-top: 1px solid [[HAWKES]];
    }
    .mg-gift-main { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px; flex: 1 1 180px; font-size: 15px; }
    .mg-gift-main > span { white-space: nowrap; }
    .mg-who { flex: 1 0 100%; font-size: 12px; letter-spacing: 0.03em; text-transform: uppercase; color: [[DOWNRIVER]]; }
    .mg-donor { flex: 0 0 auto; }
    .mg-donor summary {
        list-style: none;
        cursor: pointer;
        display: inline-block;
        background: [[HAWKES]];
        color: [[DOWNRIVER]];
        border-radius: 6px;
        padding: 8px 12px;
        min-height: 36px;
        font-size: 13px;
        font-weight: 600;
    }
    .mg-donor summary::-webkit-details-marker { display: none; }
    .mg-donor p {
        margin: 8px 0 0;
        padding: 10px 12px;
        background: [[LINEN]];
        border-radius: 6px;
        font-size: 14px;
        line-height: 1.4;
        white-space: pre-wrap;
    }
    @media (min-width: 700px) {
        .mg-grid { display: flex; align-items: stretch; }
        .mg-card { flex: 1 1 0; width: auto; margin: 0 0 0 16px; padding: 20px 20px 18px; }
        .mg-card:first-child { margin-left: 0; }
        .mg-amount { font-size: 36px; }
        .mg-top { display: flex; }
        .mg-top .mg-btn { flex: 1 1 0; margin: 0 0 0 12px; }
        .mg-top .mg-btn:first-child { margin-left: 0; }
        .mg-stats { display: flex; }
        .mg-stat { display: block; flex: 1 1 0; margin: 0 0 0 8px; }
        .mg-stat:first-child { margin-left: 0; }
        .mg-stat span { display: block; }
        .mg-stat strong { display: block; margin-top: 4px; white-space: normal; }
    }
    """
    css = _replace(css, {
        'BLACK': BRAND['black-pearl'],
        'DOWNRIVER': BRAND['downriver'],
        'AZURE': BRAND['azure'],
        'HAWKES': BRAND['hawkes'],
        'LINEN': BRAND['linen'],
        'FOREST': BRAND['forest'],
    })
    return '<style>' + css + '</style><div class="mg">' + inner + '</div>'


def _sign_in():
    url = '/Logon?ReturnUrl=' + SCRIPT_PATH.replace('/', '%2F')
    inner = (
        '<p class="mg-hello">My Giving</p>'
        '<p class="mg-meta">Sign in to see your tithes and your Reach pledge.</p>'
        '<a class="mg-btn" href="' + url + '">Sign in</a>'
    )
    model.Header = 'My Giving'
    model.Form = _page(inner)


def _note_html(note):
    text = _html(note)
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br>')
    return text


def _memorial_html(gifts, fund_name):
    if not gifts:
        return ''
    parts = [
        '<div class="mg-memorial">'
        '<p class="mg-included">Included in the above amount.</p>'
        '<p class="mg-label">' + _html(fund_name) + '</p><ul class="mg-gifts">'
    ]
    for gift in gifts:
        when = _html(gift['date'] or 'Gift')
        who = ''
        if gift['spouse']:
            who = '<span class="mg-who">Spouse</span>'
        note_btn = ''
        if gift['note']:
            note_btn = (
                '<details class="mg-donor">'
                '<summary>Donor note</summary>'
                '<p>' + _note_html(gift['note']) + '</p>'
                '</details>'
            )
        parts.append(
            '<li><span class="mg-gift-main">' + who + '<span>' + when + '</span>'
            '<strong>' + _html(_money(gift['amount'])) + '</strong></span>'
            + note_btn + '</li>'
        )
    parts.append('</ul></div>')
    return ''.join(parts)


def _pledge_body(pledge):
    if not pledge['has_pledge']:
        return '<p class="mg-empty">You do not have a Reach pledge yet.</p>'
    if pledge['pledged'] <= 0:
        return '<p class="mg-empty">A recurring Reach pledge is on file. Totals appear after the first pledge is recorded.</p>'
    remaining = pledge['pledged'] - pledge['given']
    if remaining < 0:
        remaining = 0.0
    width = str(_pct(pledge['given'], pledge['pledged']))
    fulfilled = ''
    if pledge['pledged'] > 0 and pledge['given'] >= pledge['pledged']:
        fulfilled = '<p class="mg-meta mg-fulfilled">Fulfilled</p>'
    date_line = ''
    if pledge['pledge_date']:
        date_line = '<p class="mg-meta">Pledged ' + _html(pledge['pledge_date']) + '</p>'
    year_line = '<p class="mg-meta">Given this year ' + _html(_money(pledge['current_year'])) + '</p>'
    return (
        '<div class="mg-stats">'
        '<div class="mg-stat"><span>Pledged</span><strong>' + _html(_money(pledge['pledged'])) + '</strong></div>'
        '<div class="mg-stat"><span>Given</span><strong>' + _html(_money(pledge['given'])) + '</strong></div>'
        '<div class="mg-stat"><span>Remaining</span><strong>' + _html(_money(remaining)) + '</strong></div>'
        '</div>'
        '<div class="mg-bar" title="' + width + '%"><span style="width:' + width + '%"></span></div>'
        + fulfilled
        + date_line
        + year_line
    )


def _render(person, names, giving, recurring, pledge, memorial):
    hello = 'My Giving'
    if person['name']:
        hello = 'Hi, ' + person['name']
    year = giving['year']
    if not year:
        from System import DateTime
        year = DateTime.Now.Year
    statement_url = '/Person2/ContributionStatement/0/%s-01-01/%s-12-31' % (year, year)
    checked = ''
    if person['electronic']:
        checked = ' checked="checked"'
    if giving['last_gift']:
        gift_meta = 'Last gift ' + giving['last_gift']
    else:
        gift_meta = 'No gifts recorded in ' + str(year)
    if recurring:
        recurring_html = '<p class="mg-meta">' + '<br>'.join(recurring) + '</p>'
        giving_label = 'Manage Recurring Giving'
    else:
        recurring_html = '<p class="mg-meta">No recurring gift on file.</p>'
        giving_label = 'Start Recurring Giving'
    if pledge['has_pledge']:
        pledge_label = 'Give Toward Your Pledge'
        pledge_class = 'mg-btn'
        pledge_url = PLEDGE_GIVE_URL
    else:
        pledge_label = 'Give to REACH Campaign'
        pledge_class = 'mg-btn mg-btn-make'
        pledge_url = PLEDGE_URL
    inner = _replace("""
        <p class="mg-hello">[[HELLO]]</p>
        <div class="mg-top">
            <a class="mg-btn" href="[[STATEMENT_URL]]">[[STATEMENT_LABEL]]</a>
            <a class="mg-btn mg-btn-ghost" href="[[ALL_STATEMENTS_URL]]">View All Statements</a>
        </div>
        <div class="mg-setup">
            <p>Your account is set up as <strong>[[STATEMENT_OPTION]]</strong> and will be reflected in the numbers below.</p>
            <p>If you would like to make a change, please contact <a href="mailto:ahines@fcchudson.com">Ashley Hines</a>.</p>
        </div>
        <form class="mg-opt" method="post" action="[[SCRIPT_PATH]]" autocomplete="off">
            <input type="hidden" name="pyscript" value="MyGivingSummary" />
            <input type="hidden" name="action" value="electronic" />
            <label class="mg-toggle">
                <input type="checkbox" name="electronic" value="1"[[CHECKED]] autocomplete="off" onchange="this.form.submit()" />
                <span class="mg-slider"></span>
                <span>
                    <span class="mg-toggle-title">Opt in to Electronic Statements</span>
                    <span class="mg-toggle-sub">If you opt into Electronic Statements, your Annual Giving Statement will only be available electronically.</span>
                </span>
            </label>
        </form>
        <div class="mg-grid">
            <section class="mg-card">
                <h2>[[GIVING_NAME]]</h2>
                <p class="mg-label">Given in [[YEAR]]</p>
                <p class="mg-amount">[[GIVING_AMOUNT]]</p>
                [[MEMORIAL]]
                <p class="mg-meta">[[GIFT_META]]</p>
                [[RECURRING]]
                <a class="mg-btn" href="[[GIVING_URL]]">[[GIVING_LABEL]]</a>
            </section>
            <section class="mg-card">
                <h2>[[PLEDGE_NAME]]</h2>
                [[PLEDGE_BODY]]
                <a class="[[PLEDGE_CLASS]]" href="[[PLEDGE_URL]]">[[PLEDGE_LABEL]]</a>
            </section>
        </div>
        <p class="mg-more">To see your giving to any additional funds, please view your <a href="[[STATEMENT_URL]]">giving statement</a>.</p>
    """, {
        'HELLO': _html(hello),
        'STATEMENT_URL': statement_url,
        'STATEMENT_LABEL': _html(str(year) + ' Statement'),
        'ALL_STATEMENTS_URL': ALL_STATEMENTS_URL,
        'STATEMENT_OPTION': _html(person['statement_option']),
        'SCRIPT_PATH': SCRIPT_PATH,
        'CHECKED': checked,
        'GIVING_NAME': _html(GIVING_FUND_SET),
        'YEAR': _html(year),
        'GIVING_AMOUNT': _html(_money(giving['given'])),
        'MEMORIAL': _memorial_html(memorial, names.get(MEMORIAL_FUND_ID, 'In Loving Memory Offering')),
        'GIFT_META': _html(gift_meta),
        'RECURRING': recurring_html,
        'GIVING_URL': GIVING_URL,
        'GIVING_LABEL': _html(giving_label),
        'PLEDGE_NAME': _html(names.get(PLEDGE_FUND_ID, 'Reach')),
        'PLEDGE_BODY': _pledge_body(pledge),
        'PLEDGE_CLASS': pledge_class,
        'PLEDGE_URL': pledge_url,
        'PLEDGE_LABEL': pledge_label,
    })
    model.Header = 'My Giving'
    model.Form = _page(inner)


def _ex_text(ex):
    # .NET exceptions expose Message. IronPython sometimes only sees message.
    # Use the message alone so a SQL error does not fill the page with a stack.
    text = ''
    for attr in ('Message', 'message'):
        try:
            text = _s(getattr(ex, attr))
        except:
            text = ''
        if text:
            return text
    text = _s(ex)
    if not text:
        text = 'The page could not be loaded.'
    return text


def _error_html(ex):
    return _page(
        '<p class="mg-hello">My Giving</p>'
        '<p class="mg-meta">This page could not be loaded.</p>'
        '<p class="mg-meta">MyGivingSummary is using the application login.</p>'
        '<pre class="mg-meta">' + _html(_ex_text(ex)) + '</pre>'
    )


def _show_error(ex):
    # A GET renders model.Form. A POST returns printed text only, so print
    # the same message or a failed save comes back as a blank page.
    html = _error_html(ex)
    model.Header = 'My Giving'
    model.Form = html
    if _is_post():
        print html


def _writable_db():
    # Create(host, False) is the application login. The read-only login used
    # by q.QuerySql cannot update People, and it cannot read giving tables
    # for a My Data user.
    import clr
    clr.AddReference('CmsData')
    from CmsData import CMSDataContext
    host = _s(model.DatabaseName)
    if not host:
        raise Exception('Could not read the church database name.')
    return CMSDataContext.Create(host, False)


def _save_electronic(people_id):
    # Electronic Only on the person record is People.ElectronicStatement.
    # Update the logged-in person directly. A My Data login cannot run the
    # people-search query that model.UpdateElectronicStatement uses.
    # When the statement option is Joint, TouchPoint updates the spouse too.
    opted_in = _posted('electronic') == '1'
    db = None
    try:
        db = _writable_db()
        person = db.LoadPersonById(int(people_id))
        if person is None:
            raise Exception('Could not load your record.')
        person.UpdateElectronicStatement(db, True if opted_in else False)
    finally:
        if db is not None:
            db.Dispose()
    # Cache-bust so the reload reads the saved value instead of the previous page.
    from System import DateTime
    print 'REDIRECT=' + SCRIPT_PATH + '?v=' + DateTime.Now.ToString('HHmmss')


model.Header = 'My Giving'
model.Form = '<p>My Giving did not finish loading.</p>'

try:
    people_id = _user_people_id()
    if not people_id:
        _sign_in()
    elif _is_post():
        if _posted('action') == 'electronic':
            _save_electronic(people_id)
        else:
            print 'REDIRECT=' + SCRIPT_PATH
    else:
        person = _load_person(people_id)
        if person is None:
            _sign_in()
        else:
            giving_fund_ids = _giving_fund_ids()
            _render(
                person,
                _fund_names(),
                _giving_ytd(person, giving_fund_ids),
                _recurring_lines(person, giving_fund_ids),
                _pledge(person),
                _memorial_gifts(person),
            )
except Exception, ex:
    _show_error(ex)
