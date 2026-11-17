-- VolunteersNotOnVbsRegistration_ByInvolvement.sql
-- Purpose: People who were members of an Active Volunteers involvement in the
--          configured date window, excluding anyone who was a member of the
--          configured involvement or of a division under that same program.
--          One row per remaining Active involvement, with a distinct PeopleId total.
--          A person on two teams is counted on both rows and once in the unique total.
-- Author: Jake Pierson / Cursor AI
-- Date: 2026-10-27
--
-- Mirrors TouchPoint search "Was Member As Of":
--   Was Member As Of(Prog=Volunteers, StartDate, EndDate) = True
--   Was Member As Of(Org=exclude involvement, StartDate, EndDate) = False
--   Was Member As Of(Prog=Volunteers, Div=exclude division, StartDate, EndDate) = False
--
-- Membership overlap uses EnrollmentTransaction the same way the search does:
--   Join/Change (TransactionTypeId <= 3), not voided, not Prospect, not Pending.
--   Transaction started on or before the day after EndDate.
--   Transaction was still in effect on StartDate (NextTranChangeDate, or now if open).
-- Program and organization links are the current Program / Division / Involvement setup.

-- =============================================================================
-- CONFIG — edit this block, then run the script
-- Dates are inclusive. Use either 2026-07-01 or 7/1/2026.
-- Leave an Id NULL to look the record up by name.
-- Leave an exclude name blank and its Id NULL to turn that exclusion off.
-- A person who matches either exclusion is left out of every row.
-- =============================================================================
DECLARE @StartDate DATETIME = '2026-07-01';
DECLARE @EndDate DATETIME = '2026-09-30';

-- Include: Was Member As Of this program
DECLARE @ProgramId INT = NULL;
DECLARE @ProgramName NVARCHAR(50) = N'Volunteers';

-- Exclude: Was Member As Of this involvement
DECLARE @ExcludeOrgId INT = NULL;
DECLARE @ExcludeOrgName NVARCHAR(100) = N'VBS Volunteer Registration 2026';

-- Exclude: a division under the program above (Volunteers).
-- Set the Id or the name. Leave the name blank and the Id NULL to turn this off.
DECLARE @ExcludeDivisionId INT = 113;
DECLARE @ExcludeDivisionName NVARCHAR(50) = N'';
-- =============================================================================

-- Search builder adds one day to EndDate, then keeps transactions on or before that instant.
DECLARE @RangeEnd DATETIME = DATEADD(DAY, 1, @EndDate);
DECLARE @Now DATETIME = GETDATE();
DECLARE @ProspectMemberTypeId INT = 311;
DECLARE @ActiveOrganizationStatusId INT = 30; -- lookup.OrganizationStatus: Active

IF @StartDate IS NULL OR @EndDate IS NULL OR @StartDate > @EndDate
BEGIN
    RAISERROR('Set @StartDate and @EndDate in the CONFIG block. Start must be on or before End.', 16, 1);
    RETURN;
END

DECLARE @ProgramMatches INT;
DECLARE @ExcludeOrgMatches INT;
DECLARE @ExcludeDivisionMatches INT;

IF @ProgramId IS NULL
BEGIN
    SELECT @ProgramMatches = COUNT(*)
    FROM dbo.Program
    WHERE Name = @ProgramName;

    IF @ProgramMatches <> 1
    BEGIN
        RAISERROR('Expected exactly one Program named "%s". Found %d. Set @ProgramId.', 16, 1, @ProgramName, @ProgramMatches);
        RETURN;
    END

    SELECT @ProgramId = Id
    FROM dbo.Program
    WHERE Name = @ProgramName;
END

IF @ExcludeOrgId IS NULL AND NULLIF(LTRIM(RTRIM(@ExcludeOrgName)), N'') IS NOT NULL
BEGIN
    SELECT @ExcludeOrgMatches = COUNT(*)
    FROM dbo.Organizations
    WHERE OrganizationName = @ExcludeOrgName;

    IF @ExcludeOrgMatches <> 1
    BEGIN
        RAISERROR('Expected exactly one involvement named "%s". Found %d. Set @ExcludeOrgId.', 16, 1, @ExcludeOrgName, @ExcludeOrgMatches);
        RETURN;
    END

    SELECT @ExcludeOrgId = OrganizationId
    FROM dbo.Organizations
    WHERE OrganizationName = @ExcludeOrgName;
END

IF @ExcludeDivisionId IS NULL AND NULLIF(LTRIM(RTRIM(@ExcludeDivisionName)), N'') IS NOT NULL
BEGIN
    -- Name is matched only under the include program.
    SELECT @ExcludeDivisionMatches = COUNT(*)
    FROM dbo.Division d
    INNER JOIN dbo.ProgDiv pd ON pd.DivId = d.Id
    WHERE pd.ProgId = @ProgramId
        AND d.Name = @ExcludeDivisionName;

    IF @ExcludeDivisionMatches <> 1
    BEGIN
        RAISERROR('Expected exactly one Division named "%s" under "%s". Found %d. Set @ExcludeDivisionId.', 16, 1, @ExcludeDivisionName, @ProgramName, @ExcludeDivisionMatches);
        RETURN;
    END

    SELECT @ExcludeDivisionId = d.Id
    FROM dbo.Division d
    INNER JOIN dbo.ProgDiv pd ON pd.DivId = d.Id
    WHERE pd.ProgId = @ProgramId
        AND d.Name = @ExcludeDivisionName;
END

IF @ExcludeDivisionId IS NOT NULL
    AND NOT EXISTS (
        SELECT 1
        FROM dbo.ProgDiv pd
        WHERE pd.ProgId = @ProgramId
            AND pd.DivId = @ExcludeDivisionId
    )
BEGIN
    RAISERROR('Division Id %d is not under the "%s" program.', 16, 1, @ExcludeDivisionId, @ProgramName);
    RETURN;
END

;WITH MemberAsOf AS (
    -- One row per person per involvement that overlapped the date window.
    SELECT DISTINCT
        et.PeopleId,
        et.OrganizationId
    FROM dbo.EnrollmentTransaction et
    WHERE et.TransactionStatus = 0
        AND et.TransactionTypeId <= 3
        AND et.MemberTypeId <> @ProspectMemberTypeId
        AND ISNULL(et.Pending, 0) = 0
        AND et.TransactionDate <= @RangeEnd
        AND ISNULL(et.NextTranChangeDate, @Now) >= @StartDate
),
VolunteerMembers AS (
    SELECT
        m.PeopleId,
        m.OrganizationId
    FROM MemberAsOf m
    INNER JOIN dbo.Organizations o ON o.OrganizationId = m.OrganizationId
    WHERE o.OrganizationStatusId = @ActiveOrganizationStatusId
        AND EXISTS (
            SELECT 1
            FROM dbo.DivOrg do
            INNER JOIN dbo.ProgDiv pd ON pd.DivId = do.DivId
            WHERE do.OrgId = m.OrganizationId
                AND pd.ProgId = @ProgramId
        )
),
ExcludedPeople AS (
    SELECT DISTINCT m.PeopleId
    FROM MemberAsOf m
    WHERE (
            @ExcludeOrgId IS NOT NULL
            AND m.OrganizationId = @ExcludeOrgId
        )
        OR (
            @ExcludeDivisionId IS NOT NULL
            AND EXISTS (
                SELECT 1
                FROM dbo.DivOrg do
                INNER JOIN dbo.ProgDiv pd ON pd.DivId = do.DivId
                WHERE do.OrgId = m.OrganizationId
                    AND do.DivId = @ExcludeDivisionId
                    AND pd.ProgId = @ProgramId
            )
        )
),
Qualified AS (
    SELECT
        v.PeopleId,
        v.OrganizationId
    FROM VolunteerMembers v
    WHERE NOT EXISTS (
        SELECT 1
        FROM ExcludedPeople x
        WHERE x.PeopleId = v.PeopleId
    )
),
ByInvolvement AS (
    SELECT
        o.OrganizationId,
        o.OrganizationName,
        COUNT(DISTINCT q.PeopleId) AS People
    FROM Qualified q
    INNER JOIN dbo.Organizations o ON o.OrganizationId = q.OrganizationId
    GROUP BY o.OrganizationId, o.OrganizationName
)
SELECT
    [Org Id],
    Involvement,
    People
FROM (
    SELECT
        OrganizationId AS [Org Id],
        OrganizationName AS Involvement,
        People,
        0 AS SortGroup
    FROM ByInvolvement

    UNION ALL

    SELECT
        NULL AS [Org Id],
        N'Unique People IDs' AS Involvement,
        COUNT(DISTINCT PeopleId) AS People,
        1 AS SortGroup
    FROM Qualified
) report
ORDER BY
    SortGroup,
    People DESC,
    Involvement;
