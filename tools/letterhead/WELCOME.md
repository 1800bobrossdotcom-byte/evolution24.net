# Move-in welcome email, for Rent Manager

Made by `python3 tools/letterhead/welcome_letter.py` (files in `tools/letterhead/out/welcome/`).
Sender: **vicki@evolution24.net** (her name and contact are at the bottom of the letter).

## Files
| File | Use |
|---|---|
| `welcome-email-301-central-rent-manager-body.html` | The email's HTML, ready to paste into Rent Manager's email template. Inline styles only. |
| `welcome-email-301-central-rent-manager.html` | The same as a whole page, if the editor takes a full document. |
| `welcome-email-301-central.html` | To read and test: the fill-ins are shaded instead of tokens. |
| `301 Central Avenue - Welcome Letter.docx` | The Google Doc version, for letters by hand. |

## The three places Rent Manager fills in
Replace each token with Rent Manager's own merge field (use its insert-field list to find the exact name):

| Token | Where it sits | Rent Manager field |
|---|---|---|
| `{{TENANT_NAME}}` | "Hi ___," | the tenant's name |
| `{{UNIT}}` | "Unit ___" in the address card | the unit number |
| `{{UNIT}}` | "Unit ___" in the RG&E service address | the unit number |

## To check the first time
1. Send it to yourself first, and open it in Gmail and on a phone.
2. The pictures load from evolution24.net, so the website must be live.
3. Attach the two renters-insurance documents (the letter says they're attached).
4. Make sure Rent Manager sends as vicki@evolution24.net (the user and the company email settings).
5. If Rent Manager's editor strips styles on paste, tell us what it dropped and we'll adjust.

## Every building (B)
`BUILDINGS` in `welcome_letter.py` has one entry per building: its address, what the rent includes,
what the tenant pays, its electric company and a photo. Add a building there and run the script: its
email is made the same way. What we need per building: the address and ZIP, the utilities split, the
electric company's name, phone and website, and a photo.
