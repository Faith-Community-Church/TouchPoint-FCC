# Send waivers to people already enrolled

One-time companion to the participation-waiver OnEnroll script. It lists current members of one involvement and can send the Dropbox Sign request that OnEnroll would have sent when they registered.

This is a User Tool. Opening the page shows the search. The roster loads after you choose an involvement. Dropbox Sign emails go out when a staff member confirms **Send**. The script role is Staff.

## Write risk

The search and the roster only read data. Confirming a template writes one line to Special Content text `WaiverInvolvementTemplates`. **Send** calls TouchPoint's signature API, which creates a signature request and emails the signer through Dropbox Sign. People who already have an open or completed request for that template are skipped. Both writes run only after the confirm step, and only on a POST.

## Config

Open the page and type an involvement name. Matches list as you type, with the involvement id on each row. Click a match to load it. That click clears both template ids, so the saved list or the Dropbox question fills them in. After an involvement is loaded, **Find Involvement** starts collapsed. Open the caret to search for a different one. A number of at least two digits also matches that involvement id. Leave the template ids blank to use the Dropbox Sign question saved on that involvement. Type a TouchPoint template id when that question has been removed. The adult id can stay blank when everyone on the roster is under 18.

A typed template that is already on the Dropbox question loads with the roster. A typed template that matches a waiver already sent for this involvement loads with a note. Any other typed template stays off the roster until you check **I confirm these templates belong to** that involvement. That confirmation is written to one Special Content text record, `WaiverInvolvementTemplates`. The script creates it the first time. Each later confirmation updates the line for that involvement in the same record. The next time that involvement is opened with the template boxes blank, those ids fill in and the roster loads without asking again. **Send** names the involvement and the template before it emails anyone.

**Look up a Template ID** starts collapsed. Type a waiver name to search synced templates. Click a match to show its TouchPoint template id. A Dropbox document id search does the same for one document. **All templates** opens the full `DropboxTemplates` list in a new tab, including documents that have no name. These reads do not send email.

**Find person** narrows the loaded list by name or people id. It also matches the signer name and email. **Show** still applies, and **Download signed waivers** opens only the signed rows still visible. Click a column header to sort. **Add to Tag** adds the people still visible.

**Download** on a signed row opens that waiver. **Download signed waivers** opens every signed waiver still visible after the search and the Show filter. Both use the same Dropbox file link as the registration form. The browser may ask before it allows more than one download.

`PARENT_NAME_LABELS` and `PARENT_EMAIL_LABELS` at the top of the script should match the registration question labels. The default is `Parent/Guardian Name` and `Parent/Guardian Email`.

`Use Dropbox Sign` and `Dropbox Sign Send Requests` must both be true.

## Install

1. Special Content → Python Scripts → paste the script. Name it `participationWaiverBackfill`.
2. Open `/PyScriptForm/participationWaiverBackfill`.
3. Type the involvement name, click the match, then read the preview.
4. Read the preview. **Send** emails only the rows marked ready.

An enrolled adult with no registration is sent from the name and email on the profile. Enter the adult template id first. A minor with no registration is listed with “Add registration form and involvement.” and is not emailed. Someone with no birth year, or no Parent/Guardian email on a minor registration, is listed and skipped. Fix the profile or registration, reload the preview, then send.

A second run does not email a person who already has a request for that template.

The repo copy lives in `PythonTools/UserTools/participationWaiverBackfill/`.
