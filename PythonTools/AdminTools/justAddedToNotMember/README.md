# Just Added to Not Member

On Monday and Thursday mornings, this changes every person whose church member status is **Just Added** to **Not Member**.

TouchPoint runs Morning Batch every morning around 4:30 AM Central. The script is called every morning and only writes on the days in `RUN_ON_WEEKDAYS`. Those mornings are about 4:30 AM, so a person added later that day waits until the next run day.

Deceased and archived people are included. The only field it writes is church member status. Join date, decision, baptism, and involvement membership stay as they are.

## Write risk

A manual **Run Script** only prints the list. It does not change records.

Morning Batch writes on the days in `RUN_ON_WEEKDAYS`. The default is Monday and Thursday (`1` and `4`).

`FORCE_RUN = True` writes immediately the next time you run the script by hand. Set it back to `False` after that test. Morning Batch ignores `FORCE_RUN`, so leaving it on does not turn this into a daily update.

## Config

At the top of `justAddedToNotMember.py`:

| Setting | Meaning |
| --- | --- |
| `RUN_ON_WEEKDAYS` | Days to write, `0` Sunday through `6` Saturday. Default `[1, 4]` (Monday and Thursday). A single number still works. |
| `FORCE_RUN` | `True` only for a one-time manual update. Leave `False`. |
| `STATUS_TO_CHOICES` | Uses **Not Member** when that lookup exists. Uses **Not Members** only if Not Member is not in the database. |

The Just Added and Not Member ids are read from `lookup.MemberStatus`. They are not hardcoded.

## Install

1. In TouchPoint, go to **Admin > Advanced > Special Content > Python Scripts**.
2. Create a script named exactly `justAddedToNotMember` and paste `justAddedToNotMember.py`.
3. Open the Python script named `MorningBatch`. Create it if it is not there yet.
4. Add this line at the end of that script, not indented under another `if`. Putting it last keeps a failure here from skipping other morning jobs:

```
model.CallScript("justAddedToNotMember")
```

5. Save both scripts.

Morning Batch runs on its own once that file exists. The batch user is the `MorningBatchUsername` setting. In most databases that user is `admin`.

## Test

1. Open `justAddedToNotMember` and click **Run Script**, or visit `/Batch/RunScript/justAddedToNotMember` while logged in as an Admin.
2. Read the printed count and names. This pass does not change anyone.
3. To apply the change before the next scheduled morning, set `FORCE_RUN = True`, run the script once, then set `FORCE_RUN = False` and save.

On the scheduled morning the batch log prints how many people changed. Confirm with Search Builder, Church Member Status = Just Added. A recount inside the same script run can still list the old status after a successful save, so the script does not fail on that recount. It raises when the status update itself returns an error, and when Just Added or Not Member is missing from the lookup.

Other mornings print the waiting count and do not list every name.
