# Move-in welcome email, for Rent Manager

Made by `python3 tools/letterhead/welcome_letter.py` (files in `tools/letterhead/out/welcome/`).
Sender: **vicki@evolution24.net** (her name and contact are at the bottom of the letter).

## Into Rent Manager (the template)
Rent Manager's Letter Templates **Import** takes only Word (.doc, .docx), RTF, plain text and its own
.rmt/.rmtx files, not HTML, and it reads anything in square brackets as one of its scripts. So the
template is its own file, made by `python3 tools/letterhead/welcome_rm.py`:
**`Welcome Email - 301 Central Avenue - Rent Manager.docx`**: one column, no tables, pictures embedded,
Georgia and Arial, and Rent Manager's own fields already in place:

| Field | Where | Script |
|---|---|---|
| The tenant's first name | "Hi ___," | `[Tenant.FirstName]` |
| The unit | the address and the RG&E service address | `[Tenant.Unit.Name]` |

1. Letters > Letter Templates > **Import**, choose the .docx, and pick the **Tenant** template type.
2. Open it, and in the template's settings tick **Email** (Set Template Format) so it can be used for emails.
3. Check the two fields in **Script Builder** against a real tenant: if your unit names read differently,
   swap `[Tenant.Unit.Name]` for the one in **Insertable Fields**.
4. Attach the two renters-insurance documents when you send it (the letter says they're attached).
5. Send one to yourself first and open it in Gmail and on a phone.

## Files
| File | Use |
|---|---|
| `Welcome Email - 301 Central Avenue - Rent Manager.docx` | **The Rent Manager template** (above). |
| `welcome-email-301-central-rent-manager-body.html` | The email as HTML with `{{TOKENS}}`, for an email tool that takes HTML (Rent Manager's import does not). |
| `welcome-email-301-central-rent-manager.html` | The same as a whole page. |
| `welcome-email-301-central.html` | To read and test: the fill-ins are shaded instead of tokens. |
| `301 Central Avenue - Welcome Letter.docx` | The Google Doc version, for letters by hand. |


## Every building (B)
`BUILDINGS` in `welcome_letter.py` has one entry per building: its address, what the rent includes,
what the tenant pays, its electric company and a photo. Add a building there and run the script: its
email is made the same way. What we need per building: the address and ZIP, the utilities split, the
electric company's name, phone and website, and a photo.
