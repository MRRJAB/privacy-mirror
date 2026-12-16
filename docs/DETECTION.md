# What is detected, and what is not

Version 0.2.0. Both editions read the same list, `backend/app/detectors/spec/entities.json`: entity types, labels in English, French, German
and Arabic, and the kind of value expected next to each label. Measured results: [BENCHMARK_REPORT.md](../benchmarks/BENCHMARK_REPORT.md).

## How a value is found

| Evidence | Shown as | Example |
|---|---|---|
| Format with check digits | *Check digits valid* | IBAN, payment card, Tunisian and French RIB |
| Fixed structure | *Known format* | Tokens of known services, e-mail addresses |
| A label next to the value, above it, or at the top of its column | *Deduced from a label* | `API Key : …`, a `CIN` column, a form |
| A label and the right number of digits | *Known format* | eight digits next to `CIN` |
| Models | *Found by a model* | Names, faces. Desktop only |
| Code reader | *Known format* | QR codes and barcodes. Desktop only |
| Your words, labels and formats | *Your rule* | `Project Bluebird`, `Badge no.`, `EMP-####` |

A number without a label is not reported as an identity or account number: eight digits alone are not a CIN, and twenty digits alone are
not a RIB unless the checksum is right.

## Implemented

| Group | Entities | Limits |
|---|---|---|
| Authentication | Password, passphrase, PIN, access code, one-time code, recovery code, API key, client secret, private key, access and refresh token, session identifier, JSON Web Token, connection string | Without a label, only keys and tokens with a known format |
| Identity | Full, first and last name, birth date, birth place, signature name, national identity number, passport, driving licence, residence permit, social security, tax number | A label is needed, except for French and US social security numbers and for names |
| Contact | E-mail, phone, postal address, postal code | A phone number without a label needs a country format |
| Financial | IBAN, BIC, bank account, Tunisian RIB, card number, security code, expiry date, salary, amount, transaction reference | Amounts need a label or a column |
| Professional | Employee, customer and supplier number, internal reference, client, project, internal host, confidentiality marking | A label is needed |
| Medical and administrative | Patient and insurance number, diagnosis, prescription, file number, vehicle registration | A label is needed. Medical words are not understood without one |
| Visual, desktop only | Faces, QR codes, barcodes | No plate detector, no handwritten signature |

## Country formats

| Country | What is checked | What is not |
|---|---|---|
| Tunisia | CIN: 8 digits and a label. RIB: 20 digits with its key. IBAN `TN59`. *Matricule fiscal*: structure. Phone: +216 or 8 digits with a label | The CIN has no public checksum |
| France | Social security number and RIB: key. IBAN. Tax number: 13 digits and its key. Phone | Identity card and passport: structure and label only |
| Germany | Tax ID and pension insurance number: check digit. IBAN. Phone | Identity card, passport, health insurance and driving licence: structure and label only |
| International | IBAN length by country and checksum, payment card checksum, BIC structure | Other national numbers: label only |

A value next to a clear label is still reported when its checksum is wrong, with less certainty: text recognition can misread a digit.

## Languages

| | Desktop | Web |
|---|---|---|
| English, French, German | Supported | Supported |
| Arabic | Supported, weaker | **Partial.** A warning is shown when Arabic is read |
| Other alphabets | Not supported. The unread areas are announced when they are seen | Not supported. Doubtful text is announced |

Arabic was tested on pictures drawn by Edge with standard fonts. Handwriting and decorative fonts were not tested.

## Partial or unsupported

- **Partial:** Arabic in the web edition, names outside the list of first names in the web edition, long values that continue on a second line, very small text.
- **Unsupported in both editions:** handwriting, photographs of documents, vehicle plates in photographs, diagrams, sensitive facts told in a sentence without a label.
- **Unsupported in the web edition:** faces, QR codes, barcodes, the name model, videos, AI prompts, saved policies.

## When nothing is found

Zero findings never means that the picture is safe. The application says which of these applies:
no text was read, part of the text was hard to read, part of the picture uses an alphabet that is not read, the analysis is incomplete,
or a detector was not available. The text that was read can be displayed on request. It is not stored and not sent.
