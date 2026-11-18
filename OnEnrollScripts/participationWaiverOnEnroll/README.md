# Participation waiver on enroll

Temporary workaround while the in-form Dropbox Sign question cannot attach a waiver to a brand-new profile. Registration finishes first. This script then asks TouchPoint to email the waiver through Dropbox Sign.

Age **17 and under** uses the minor template. The parent or guardian name and email come from registration questions. Age **18 and older** uses the adult template. The adult signer is the registrant: profile name, then profile email, alternate email, and the email captured on the enrollment. Parent/Guardian questions are not read for an adult.

An adult-only registration can leave `MINOR_TEMPLATE_ID` at `0`. That copy sends the adult template to the registrant and does not need Parent/Guardian Name or Parent/Guardian Email on the form.

The request is stored on that person’s new profile (`PeopleId`), which is what the in-form question cannot do before the profile exists.

## Write risk

This script does not update tables itself. It calls TouchPoint’s signature API, which creates a signature request and sends the Dropbox Sign email. When a waiver cannot be sent, it also emails the notify person.

## Before you install a copy

1. Remove the Dropbox Sign question from that involvement’s registration form. Leaving it on the form still blocks new people.
2. For a minor template, keep questions for the parent or guardian name and email. An adult template uses the registrant’s own name and email instead.
3. Collect a birth year when one copy uses both templates. The script reads `People.Age`. If that is empty, set `AGE_LABEL` to a question that stores a number. An adult-only copy (`MINOR_TEMPLATE_ID` = `0`) sends to the registrant even when age is blank.
4. Confirm Dropbox Sign is already on: **Use Dropbox Sign** and **Dropbox Sign Send Requests** must both be true, and the webhook must already be configured.
5. Look up template ids:

```sql
SELECT TemplateId, Title, SignerRoles
FROM dbo.SignatureTemplates
WHERE IsDeleted = 0
ORDER BY Title
```

Each template must have exactly one signer role. Dropbox rejects a request that leaves a role empty. The minor template should be the parent/guardian role only. `ADULT_ROLE_NAME` and `MINOR_ROLE_NAME` are optional checks: leave them blank, or set them to that single role’s `name`.

## Config

Edit the constants at the top of `participationWaiverOnEnroll.py` for **one involvement**. Duplicate the Python Script in TouchPoint for each event. Do not share one copy across events that use different templates.

| Constant | What to set |
|---|---|
| `ORG_ID` | Involvement id this copy belongs to |
| `ADULT_TEMPLATE_ID` | Template for an adult signer. The registrant’s name and email. `0` when this copy is minors only |
| `MINOR_TEMPLATE_ID` | Template for age 17 and under. `0` when this copy has no parent questions |
| `ADULT_MIN_AGE` | Default `18` |
| `ADULT_ROLE_NAME` / `MINOR_ROLE_NAME` | Optional. Blank accepts the template’s only role |
| `PARENT_NAME_LABELS` / `PARENT_EMAIL_LABELS` | Question labels, comma-separated, first match wins |
| `PARENT_FIRST_LABELS` / `PARENT_LAST_LABELS` | Optional split name |
| `ADULT_EMAIL_LABELS` | Optional. Used only when the registrant has no profile email and no enrollment email |
| `AGE_LABEL` | Optional numeric age question |
| `NOTIFY_PEOPLE_ID` | PeopleId who receives the failure email. Currently `834` |
| `QUEUED_BY` | PeopleId with an email address. `0` uses the notify person |
| `EMAIL_FROM_ADDRESS` | From address. Blank uses the Online Notify email |

## Install

1. Special Content → Python Scripts → paste the script.
2. Note the script **Name**.
3. Involvement → Settings → Registration → **OnEnroll Script Name** = that Name.

The old “click Request Signatures and return to finish” instruction HTML does not match this flow. Do not put that snippet on the form while this script is in use.

## What staff will see

Unsigned requests show on the involvement people list, matched to the enrollee. When the signer finishes, Dropbox Sign’s webhook updates that same request. The registration answer summary only shows a waiver when the form still has a signature question, which this workaround removes.
