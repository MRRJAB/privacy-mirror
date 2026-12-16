"""Screens written as text. «key» inserts a synthetic value (see values.py) and records its annotation.

Development and test templates were written separately: different wording, layout, field order and languages.
kind: mono (editor, terminal), table (tabs separate columns), form (label above value), chat (bubbles), doc (plain).
"@face" and "@qr" reserve a place for a drawn face or a QR code.
"""

T = dict[str, list[tuple[str, str, str]]]  # split -> (scenario, kind, text)

TEMPLATES: T = {
    "dev": [
        ("banking_dashboard", "table", """# Good morning, «name»
Main account   «iban»
Available balance: «amount»
Date\tBeneficiary\tReference\tAmount
12/03/2026\t«name»\tRent March\t«amount»
10/03/2026\t«name»\tInvoice 2231\t«amount»
08/03/2026\tCity Water\tBill\t«amount»"""),
        ("inbox", "doc", """# Inbox
From: «name» <«email»>
Subject: Contract renewal
Hello, the signed contract for «client» is attached.
You can reach me on «phone» until Friday.
From: «role_email»
Subject: Your weekly digest"""),
        ("ide", "mono", """import stripe
from app.config import settings

stripe.api_key = "«stripe»"
client = OpenAI(api_key="«ai_key»")

def charge(order_id: str, amount: int):
    # see commit «sha»
    return stripe.Charge.create(amount=amount, currency="eur")"""),
        ("terminal", "mono", """$ git remote -v
origin  https://github.com/example/webapp.git (fetch)
$ export GITHUB_TOKEN=«github»
$ curl -H "Authorization: Bearer «jwt»" https://api.example.com/v1/me
$ ssh deploy@«private_ip»
Last login: Mon Mar  2 09:14:02 2026"""),
        ("env_file", "mono", """# .env
NODE_ENV=production
PORT=8080
DATABASE_URL=«db_url»
AWS_ACCESS_KEY_ID=«aws_id»
AWS_SECRET_ACCESS_KEY=«aws_secret»
ADMIN_PASSWORD=«password»
LOG_LEVEL=info
SENTRY_DSN="""),
        ("spreadsheet", "table", """# customers.xlsx
Name\tPhone\tAccount number\tCity
«name»\t«phone»\t«account»\tParis
«name»\t«phone»\t«account»\tMilan
«name»\t«phone»\t«account»\tOslo"""),
        ("medical_record", "form", """# Patient file
Patient name: «name»
Date of birth: «dob»
Patient ID: «patient_id»
Diagnosis: «diagnosis»
Medication: «drug»
Phone: «phone»
@face"""),
        ("hr_dashboard", "table", """# Payroll review
«marking»
Employee\tDepartment\tHire date\tSalary
«name»\tEngineering\t2019-04-01\t«salary»
«name»\tFinance\t2021-09-15\t«salary»
«name»\tMarketing\t2023-01-09\t«salary»"""),
        ("crm", "form", """# Opportunity
Client: «client»
Contact: «name»
E-mail: «email»
Deal value: «amount»
Stage: Negotiation
Next step: Send proposal"""),
        ("support_ticket", "doc", """# Ticket «order»
Priority: High
Reporter: «name»
The customer cannot log in since this morning.
Temporary password: «password»
Session ID: «session»
Request id «uuid»"""),
        ("payment_page", "form", """# Checkout
Cardholder: «name»
Card number: «card»
Security code: «cvv»
Billing address: «address»
Order: «order»
@qr"""),
        ("conversation", "chat", """Hey, can you send me the staging access?
Sure, the password is in the vault
Actually here it is: «secret_url»
Thanks! My new number is «phone»
Lunch at 12:30?"""),
        ("admin_document", "doc", """# Attestation de domicile
Je soussignée «name», née le «dob»,
demeurant au «adresse»,
Passeport n° «passport»
certifie sur l'honneur l'exactitude de ces informations.
Véhicule : «plate»"""),
        ("negative_weather", "doc", """# Weekend forecast
Saturday: sunny, 24 degrees, light wind
Sunday: showers in the afternoon
Sunrise 06:41, sunset 20:12
Updated 3 minutes ago"""),
        ("negative_code", "mono", """export function add(a: number, b: number) {
  return a + b;
}
// build «sha»
const API_KEY = process.env.API_KEY;
const version = "2.14.3";
console.log(add(20240511, 42));"""),
        ("negative_table", "table", """# Inventory
Product\tSKU\tStock\tRating
Desk lamp\tDL-2041\t120\t4.5
Office chair\tOC-1180\t36\t4.1
Notebook A5\tNB-0007\t2400\t4.8"""),
        ("negative_docs", "doc", """# Getting started
Install the package, then open the settings page.
Your password must contain at least 12 characters.
Tokens expire after 24 hours.
Read the project guidelines before you contribute."""),
    ],
    "test": [
        ("banking_dashboard", "form", """# Transfer confirmation
Beneficiary: «name»
IBAN: «iban»
BIC: «bic»
Amount: «amount»
Execution: Today
Status: Processed"""),
        ("inbox", "chat", """«name» <«email»>
Hi team, the meeting with «name» moved to Thursday.
Her direct line is «phone», please do not share it.
Forwarded by «role_email»
See you at 14:00 in room 3"""),
        ("ide", "mono", """services:
  api:
    image: registry.example.net/api:1.8.2
    environment:
      SLACK_BOT_TOKEN: «slack»
      STRIPE_SECRET: «stripe»
      JWT_SECRET: "«aws_secret»"
      FEATURE_FLAGS: beta,export
    ports: ["8080:8080"]"""),
        ("terminal", "mono", """user@laptop:~$ aws configure
AWS Access Key ID [None]: «aws_id»
AWS Secret Access Key [None]: «aws_secret»
Default region name [None]: eu-west-3
user@laptop:~$ psql «db_url»
psql (16.2) connected to «host»
main=> select count(*) from orders;"""),
        ("env_file", "mono", """VITE_APP_NAME=Storefront
VITE_API_BASE=https://api.example.net/v2
OPENAI_API_KEY=«ai_key»
SMTP_HOST=smtp.example.net
SMTP_PASSWORD=«password»
SESSION_SECRET=«aws_secret»
CACHE_TTL=3600
GIT_COMMIT=«sha»"""),
        ("spreadsheet", "table", """# Contacts Q3
Company\tContact\tE-mail\tMobile
«client»\t«name»\t«email»\t«phone»
«client»\t«name»\t«email»\t«phone»
«client»\t«name»\t«email»\t«phone»"""),
        ("medical_record", "doc", """# Compte rendu de consultation
Patient : «name»
Date de naissance : «dob»
Diagnostic : «diagnosis»
Traitement : «drug»
Prochain rendez-vous dans trois mois.
Médecin référent : Dr «name»"""),
        ("hr_dashboard", "form", """# Employee profile
Full name: «name»
Position: Data analyst
Annual salary: «salary»
Bonus: «salary»
Social security: «ssn»
Home address: «address»
@face"""),
        ("crm", "table", """# Pipeline overview
Customer\tOwner\tRevenue\tStage
«client»\t«name»\t«amount»\tWon
«client»\t«name»\t«amount»\tLost
«client»\t«name»\t«amount»\tDemo"""),
        ("support_ticket", "chat", """Ticket «order» opened by «name»
I cannot see my invoice, my account is linked to «email»
Could you confirm the last login address?
It was «private_ip» yesterday at 18:22
Trace «uuid»
Project: «project»"""),
        ("payment_page", "doc", """# Receipt
Paid by «name»
Credit card «card»
Shipping address: «address»
Items: 3    Total: 84.90 EUR
Tracking number 1Z 999 AA1 01
Questions? «role_email»"""),
        ("conversation", "chat", """Did you get the new laptop?
Yes! login is nathan and pwd: «password»
You should not post that here...
Oops. Also call me on «phone»
The demo went great, 42 people joined"""),
        ("admin_document", "form", """# Anmeldung
Name: «name»
Geburtsdatum: «dob»
Anschrift: «anschrift»
Reisepass: «passport»
Telefon: «phone»
Kennzeichen: «plate»"""),
        ("negative_recipe", "doc", """# Lemon tart
Serves 8, ready in 1 h 20
200 g flour, 120 g butter, 4 eggs
Bake at 180 degrees for 25 minutes
Rated 4.7 by 1,284 cooks"""),
        ("negative_logs", "mono", """[10:02:11] INFO  server listening on 127.0.0.1:3000
[10:02:14] INFO  request «uuid» completed in 38 ms
[10:02:19] WARN  token expired, refreshing
[10:03:02] INFO  deployed revision «sha»
[10:03:05] INFO  cache size 20480 entries"""),
        ("negative_schedule", "table", """# Conference agenda
Time\tSession\tRoom\tSeats
09:00\tOpening keynote\tHall A\t450
10:30\tTyped Python at scale\tRoom 2\t120
14:00\tDesigning for trust\tRoom 5\t80"""),
        ("negative_news", "doc", """# Library opens new reading room
The city library welcomed 61,500 visitors last year.
The new wing cost 2.4 million and took 18 months.
Opening hours: 9:00 to 19:00, closed on Monday.
Admission is free for students."""),
    ],
}
