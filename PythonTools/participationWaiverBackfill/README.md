# Send waivers to people already enrolled

One-time companion to the participation-waiver OnEnroll script. It lists current members of one involvement and can send the Dropbox Sign request that OnEnroll would have sent when they registered.

Opening the page only previews. Dropbox Sign emails go out when an admin clicks **Send**.

## Write risk

Preview reads data. **Send** calls TouchPoint's signature API, which creates a signature request and emails the signer through Dropbox Sign. People who already have an open or completed request for that template are skipped.

## Config

Open the page and enter an involvement number. Leave the template ids blank to use the Dropbox Sign question saved on that involvement. Type a TouchPoint template id when that question has been removed. The adult id can stay blank when everyone on the roster is under 18.

`PARENT_NAME_LABELS` and `PARENT_EMAIL_LABELS` at the top of the script should match the registration question labels. The default is `Parent/Guardian Name` and `Parent/Guardian Email`.

`Use Dropbox Sign` and `Dropbox Sign Send Requests` must both be true.

## Install

1. Special Content → Python Scripts → paste the script. Name it `participationWaiverBackfill`.
2. Open `/PyScriptForm/participationWaiverBackfill`.
3. Enter the involvement number and click **Load**.
4. Read the preview. **Send** emails only the rows marked ready.

Someone enrolled with no registration, no birth year, or no Parent/Guardian email is listed and skipped. Fix the registration or profile, reload the preview, then send.

A second run does not email a person who already has a request for that template.
