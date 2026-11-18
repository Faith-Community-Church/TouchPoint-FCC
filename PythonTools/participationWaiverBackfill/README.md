# Send waivers to people already enrolled

One-time companion to the participation-waiver OnEnroll script. It lists current members of one involvement and can send the Dropbox Sign request that OnEnroll would have sent when they registered.

Opening the page only previews. Dropbox Sign emails go out when an admin clicks **Send**.

## Write risk

Preview reads data. **Send** calls TouchPoint's signature API, which creates a signature request and emails the signer through Dropbox Sign. People who already have an open or completed request for that template are skipped.

## Config

Open the page and enter an involvement number. Leave the template ids blank to use the Dropbox Sign question saved on that involvement. Type a TouchPoint template id when that question has been removed. The adult id can stay blank when everyone on the roster is under 18.

The document id box at the top accepts a Dropbox template id and returns the TouchPoint template id (`SignatureTemplates.TemplateId`). That read does not send email. **All templates** opens the Special Content SQL script `DropboxTemplates` in a new tab (`/RunScript/DropboxTemplates`).

**Download** on a signed row opens that waiver. **Download signed waivers** opens every signed waiver still visible after the Show filter. Both use the same Dropbox file link as the registration form. The browser may ask before it allows more than one download.

`PARENT_NAME_LABELS` and `PARENT_EMAIL_LABELS` at the top of the script should match the registration question labels. The default is `Parent/Guardian Name` and `Parent/Guardian Email`.

`Use Dropbox Sign` and `Dropbox Sign Send Requests` must both be true.

## Install

1. Special Content → Python Scripts → paste the script. Name it `participationWaiverBackfill`.
2. Open `/PyScriptForm/participationWaiverBackfill`.
3. Enter the involvement number and click **Load**.
4. Read the preview. **Send** emails only the rows marked ready.

An enrolled adult with no registration is sent from the name and email on the profile. Enter the adult template id first. A minor with no registration is listed with “Add registration form and involvement.” and is not emailed. Someone with no birth year, or no Parent/Guardian email on a minor registration, is listed and skipped. Fix the profile or registration, reload the preview, then send.

A second run does not email a person who already has a request for that template.
