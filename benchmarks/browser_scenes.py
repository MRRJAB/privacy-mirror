"""Realistic pages for the browser-rendered set. [[CATEGORY|generator]] inserts a synthetic value and annotates it.

Sets "a", "b" and "c" were used, in that order, to find defects during the final audit: each was measured, then its misses
were corrected. Set "d" was written after the last correction and measured once, without any change afterwards. It is the
only fair estimate of the four. Once its misses are corrected, write a new set.
Names, layouts and wording differ between the sets.
"""

CSS = """*{box-sizing:border-box}body{margin:0;font:14px 'Segoe UI',Arial,sans-serif;background:#fff;color:#1f2328}
table{border-collapse:collapse;width:100%}td,th{padding:9px 14px;border-bottom:1px solid #e3e6ea;text-align:left}th{color:#656d76;font-weight:600}
.mono{font:14px Consolas,monospace;white-space:pre-wrap;word-break:break-all}.dark{background:#1e1e1e;color:#d4d4d4}.bar{padding:12px 20px;border-bottom:1px solid #d8dee4;font-weight:600}
.pad{padding:22px 28px}.card{border:1px solid #d8dee4;border-radius:10px;padding:18px 22px;margin:14px 0}.muted{color:#6e7781;font-size:12px}.side{float:left;width:190px;height:100%;padding:16px;background:#f6f8fa}
.main{margin-left:190px;padding:16px 24px}.row{display:flex;gap:40px;margin:12px 0}.row>div{min-width:190px}.msg{margin:14px 0}.big{font-size:26px;font-weight:600}.right{text-align:right}
.bub{background:#e7f0ff;border-radius:14px;padding:9px 14px;margin:8px 0;max-width:62%;width:fit-content}.me{margin-left:auto;background:#d7f5dd}input{font:14px 'Segoe UI';padding:7px 10px;border:1px solid #bbb;border-radius:6px;width:330px}"""

# name, width, height, device scale, html
SCENES = {
    "a": [
        ("mail_client", 1280, 620, 1, """<div class=side><b>Mail</b><p>Inbox (12)<p>Starred<p>Sent<p>Drafts</div><div class=main><div class=big>Your new apartment contract</div>
<p><b>[[PERSON_NAME|name]]</b> <span class=muted>&lt;[[EMAIL|email]]&gt;</span><span class=muted style="float:right">Tue, 3 Nov, 09:12</span><div class=muted>to me</div>
<p>Hi [[PERSON_NAME|name]],<p>We confirm the move on 1 December. The address is [[ADDRESS|address]].<p>Please transfer the deposit to [[IBAN|iban]] and call me on [[PHONE|phone]] if anything is unclear.<p>Best regards</div>"""),
        ("vscode", 1280, 560, 1.25, """<div class="mono dark" style="height:100%;padding:16px">EXPLORER     config.ts ×
 1  import { createClient } from "@supabase/supabase-js";
 2
 3  const url = "https://example.com";
 4  const serviceKey = "[[JWT|jwt]]";
 5  export const db = createClient(url, serviceKey);
 6
 7  export const mailer = {
 8    host: "smtp.example.com",
 9    auth: { user: "robot", pass: "[[PASSWORD|password]]" },
10  };
11  const openai = new OpenAI({ apiKey: "[[API_KEY|openai]]" });</div>"""),
        ("ci_log", 1366, 520, 1, """<div class="mono dark" style="height:100%;padding:16px">Run ./deploy.sh
  shell: /usr/bin/bash -e {0}
  env:
    AWS_REGION: eu-west-3
    AWS_ACCESS_KEY_ID: [[API_KEY|aws_id]]
    AWS_SECRET_ACCESS_KEY: [[API_KEY|aws_secret]]
    SLACK_TOKEN: [[ACCESS_TOKEN|slack]]
Logging in to registry as deploy
docker login -u deploy -p [[PASSWORD|password]] registry.example.com
Login Succeeded
Pushed sha256:9b2c01fd8cc1  in 14.2s
Process completed with exit code 0.</div>"""),
        ("bank_mobile", 390, 780, 2, """<div class=pad><div class=muted>Good evening</div><div class=big>[[PERSON_NAME|name]]</div><div class=card><div class=muted>Current account</div><div>[[IBAN|iban]]</div><p class=big>[[FINANCIAL_AMOUNT|amount]]</div>
<b>Cards</b><div class=card>Visa debit<br>[[CREDIT_CARD|card]]<div class=muted>Expires 09/28</div></div><b>Recent</b><table><tr><td>Grocery store<td class=right>-42.10<tr><td>Coffee<td class=right>-3.80</table></div>"""),
        ("payroll_sheet", 1200, 420, 1, """<div class=bar>payroll_november.xlsx</div><table><tr><th>Employee<th>Employee ID<th>Job title<th>Base salary<th>Bonus
<tr><td>[[PERSON_NAME|name]]<td>[[ID_NUMBER|empid]]<td>Accountant<td>[[SALARY|salary]]<td>[[SALARY|salary]]<tr><td>[[PERSON_NAME|name]]<td>[[ID_NUMBER|empid]]<td>Nurse<td>[[SALARY|salary]]<td>[[SALARY|salary]]
<tr><td>[[PERSON_NAME|name]]<td>[[ID_NUMBER|empid]]<td>Technician<td>[[SALARY|salary]]<td>[[SALARY|salary]]</table>"""),
        ("patient_portal", 1100, 560, 1, """<div class=bar>Riverside Clinic, patient summary</div><div class=pad><div class=row><div><div class=muted>Patient</div>[[PERSON_NAME|name]]</div><div><div class=muted>Date of birth</div>[[DATE_OF_BIRTH|dob]]</div><div><div class=muted>MRN</div>[[MEDICAL|mrn]]</div></div>
<div class=card><div class=muted>Diagnosis</div>[[MEDICAL|diagnosis]]<p class=muted>Medication</p>[[MEDICAL|drug]]</div><div class=row><div><div class=muted>Phone</div>[[PHONE|phone]]</div><div><div class=muted>Address</div>[[ADDRESS|address]]</div></div></div>"""),
        ("team_chat", 900, 560, 1, """<div class=bar># ops-incidents</div><div class=pad><div class=msg><b>[[PERSON_NAME|name]]</b> <span class=muted>10:41</span><br>prod db is down again, who has the credentials?</div><div class=msg><b>[[PERSON_NAME|name]]</b> <span class=muted>10:42</span><br>use [[CONNECTION_STRING|db]]</div>
<div class=msg><b>[[PERSON_NAME|name]]</b> <span class=muted>10:44</span><br>worked, thanks! restarting the workers on [[INTERNAL_HOST|host]] now</div><div class=msg><b>deploy-bot</b> <span class=muted>10:45</span><br>Release 4.12.0 finished in 3 min</div></div>"""),
        ("french_letter", 900, 620, 1, """<div class=pad><p>[[PERSON_NAME|nom]]<br>[[ADDRESS|adresse]]<p class=right>Lille, le 4 novembre 2026<p>Objet : demande de rattachement<p>Madame, Monsieur,<p>Je suis né le [[DATE_OF_BIRTH|dob]] et mon numéro de sécurité sociale est le [[ID_NUMBER|nir]].
<p>Vous pouvez me joindre au [[PHONE|tel]] ou à l'adresse [[EMAIL|email]].<p>Salaire brut annuel : [[SALARY|salaire]]<p>Cordialement,<br>[[PERSON_NAME|nom]]</div>"""),
        ("devtools", 1280, 420, 1, """<div class=bar>Elements &nbsp; Console &nbsp; Network &nbsp; <u>Application</u></div><table class=mono style="font-size:12px"><tr><th>Name<th>Value<th>Domain<th>Path<tr><td>session_id<td>[[SESSION_ID|session]]<td>.example.com<td>/<tr><td>theme<td>dark<td>.example.com<td>/<tr><td>access_token<td>[[ACCESS_TOKEN|opaque]]<td>.example.com<td>/</table>"""),
        ("checkout", 760, 560, 1, """<div class=pad><div class=big>Payment</div><p class=muted>Name on card</p><input value="" placeholder=""><div style="margin-top:-28px;padding-left:12px">[[PERSON_NAME|name]]</div><p class=muted>Card number</p><div class=card>[[CREDIT_CARD|card]]</div><div class=row><div><div class=muted>Expiry</div>11 / 29</div><div><div class=muted>CVC</div>[[CREDIT_CARD|cvv]]</div></div>
<p class=muted>Billing address</p>[[ADDRESS|address]]<p>Total 89.00 EUR</div>"""),
        ("crm_table", 1400, 420, 1, """<div class=bar>Contacts</div><table><tr><th>Name<th>Company<th>Email<th>Phone<th>Owner<tr><td>[[PERSON_NAME|name]]<td>[[CLIENT_NAME|org]]<td>[[EMAIL|email]]<td>[[PHONE|phone]]<td>[[PERSON_NAME|name]]<tr><td>[[PERSON_NAME|name]]<td>[[CLIENT_NAME|org]]<td>[[EMAIL|email]]<td>[[PHONE|phone]]<td>[[PERSON_NAME|name]]</table>"""),
        ("neg_news", 1000, 560, 1, """<div class=pad><div class=big>City opens a new tram line</div><p class=muted>Published 4 November 2026, 3 min read<p>The second tram line opened on Monday with 14 stops. It carries 22,000 passengers a day and cost 310 million euros.<p>Tickets cost 2.10 and remain valid for 60 minutes. Trams run every 6 minutes between 05:30 and 00:45.</div>"""),
        ("neg_github", 1200, 520, 1, """<div class=bar>example / design-tokens</div><table><tr><th>File<th>Last commit<th>Date<tr><td>tokens/colors.json<td>fix: secret santa banner<td>2 days ago<tr><td>src/password-field.tsx<td>Add password strength meter (#482)<td>last week<tr><td>package.json<td>chore: bump version to 10.4.2<td>last month</table><div class="pad mono">npm install @example/design-tokens
9fceb02d0ae598e95dc970b74767f19372d61af8</div>"""),
        ("neg_shop", 1100, 480, 1, """<div class=bar>Order summary</div><table><tr><th>Article<th>Reference<th>Quantity<th>Price<tr><td>Running shoes<td>RS-40-2291<td>1<td>79.90<tr><td>Water bottle 750 ml<td>WB-750-118<td>2<td>12.50</table><div class=pad>Delivery between 12 and 14 November. Order number 2026-118-4402.</div>"""),
    ],
    "b": [
        ("webmail_dark", 1366, 600, 1, """<div style="background:#111418;color:#e6e9ee;height:100%" class=pad><div class=big>Re: passport renewal</div><p>From: <b>[[PERSON_NAME|name]]</b> ([[EMAIL|email]])<p>Good morning,<p>My passport number is [[ID_NUMBER|passport]] and I was born on [[DATE_OF_BIRTH|dob]].
<p>You may reach me at [[PHONE|phone]].<p>Kind regards,<br>[[PERSON_NAME|name]]</div>"""),
        ("terminal_session", 1200, 460, 1, """<div class=mono style="background:#300a24;color:#eee;height:100%;padding:14px">dev@laptop:~/shop$ cat .env.local
APP_ENV=local
REDIS_URL=[[CONNECTION_STRING|redis]]
MAIL_PASSWORD=[[PASSWORD|password]]
GITLAB_TOKEN=[[ACCESS_TOKEN|gitlab]]
dev@laptop:~/shop$ curl -s -H "Authorization: Bearer [[ACCESS_TOKEN|opaque]]" https://api.example.com/v2/orders
{"items":[],"total":0}
dev@laptop:~/shop$ git status
nothing to commit, working tree clean</div>"""),
        ("invoice", 900, 640, 1, """<div class=pad><div class=big>Invoice 2026-0183</div><p class=muted>Bill to</p>[[PERSON_NAME|name]]<br>[[ADDRESS|address]]<table style="margin-top:18px"><tr><th>Description<th>Hours<th class=right>Total<tr><td>Consulting<td>12<td class=right>960.00</table><p>Payment by bank transfer<br>IBAN: [[IBAN|iban]]<br>BIC: [[BIC|bic]]</div>"""),
        ("hr_profile", 1000, 560, 1.5, """<div class=pad><div class=big>[[PERSON_NAME|name]]</div><p class=muted>Warehouse, since 2021</p><div class=row><div><div class=muted>Annual salary</div>[[SALARY|salary]]</div><div><div class=muted>Social security number</div>[[ID_NUMBER|ssn]]</div></div><div class=row><div><div class=muted>Home address</div>[[ADDRESS|address]]</div><div><div class=muted>Mobile</div>[[PHONE|phone]]</div></div></div>"""),
        ("messaging_phone", 390, 720, 2, """<div class=bar>[[PERSON_NAME|name]]</div><div class=pad><div class=bub>Can you send me the wifi code again?</div><div class="bub me">Sure, password: [[PASSWORD|password]]</div><div class=bub>Great. My new mail is [[EMAIL|email]]</div><div class="bub me">See you at 7!</div></div>"""),
        ("cloud_console", 1440, 480, 1, """<div class=bar>Access keys</div><table><tr><th>Key name<th>Key ID<th>Secret<th>Status<tr><td>backup-job<td>[[API_KEY|aws_id]]<td>[[API_KEY|aws_secret]]<td>Active<tr><td>reporting<td>[[API_KEY|aws_id]]<td>[[API_KEY|aws_secret]]<td>Active</table><div class=pad>Servers: [[INTERNAL_HOST|ip]], [[INTERNAL_HOST|ip]]</div>"""),
        ("german_form", 900, 520, 1, """<div class=pad><div class=big>Stammdaten</div><div class=row><div><div class=muted>Name</div>[[PERSON_NAME|name_de]]</div><div><div class=muted>Geburtsdatum</div>[[DATE_OF_BIRTH|dob_de]]</div></div><div class=row><div><div class=muted>Anschrift</div>[[ADDRESS|anschrift]]</div><div><div class=muted>Telefon</div>[[PHONE|phone]]</div></div><p>Gehalt: [[SALARY|gehalt]]</div>"""),
        ("clinic_list", 1200, 420, 1, """<div class=bar>Consultations today</div><table><tr><th>Patient<th>Date of birth<th>Diagnosis<th>Treatment<tr><td>[[PERSON_NAME|name]]<td>[[DATE_OF_BIRTH|dob]]<td>[[MEDICAL|diagnosis]]<td>[[MEDICAL|drug]]<tr><td>[[PERSON_NAME|name]]<td>[[DATE_OF_BIRTH|dob]]<td>[[MEDICAL|diagnosis]]<td>[[MEDICAL|drug]]</table>"""),
        ("api_client", 1280, 460, 1.25, """<div class=bar>POST https://api.example.com/v1/charges</div><div class="pad mono">Headers
X-Api-Key: [[API_KEY|hexkey]]
Content-Type: application/json

Body
{
  "card": "[[CREDIT_CARD|card]]",
  "receipt_email": "[[EMAIL|email]]",
  "amount": 4200
}</div>"""),
        ("neg_wiki", 1000, 520, 1, """<div class=pad><div class=big>Lighthouse</div><p>A lighthouse is a tower designed to emit light. The oldest one still in use dates from the second century and stands 55 metres high.<p>Further reading: volume 12, pages 201 to 218.<p class=muted>Last edited 18 October 2026, 17:22</div>"""),
        ("neg_tutorial", 1100, 480, 1, """<div class="pad mono">$ python -m venv .venv
$ pip install fastapi==0.115.2
export API_KEY=&lt;your key&gt;
password = getpass("Password: ")
token = os.environ["SERVICE_TOKEN"]
# open http://localhost:8000/docs
Downloading fastapi-0.115.2-py3-none-any.whl (94 kB)</div>"""),
        ("neg_calendar", 1100, 480, 1, """<div class=bar>Week 46</div><table><tr><th>Monday<th>Tuesday<th>Wednesday<tr><td>09:00 Stand-up<td>10:00 Design review<td>14:30 Dentist<tr><td>11:00 Budget 2027<td>13:00 Lunch<td>16:00 Roadmap</table>"""),
    ],
    "c": [
        ("notes_app", 1100, 560, 1, """<div class=side><b>Notes</b><p>Ideas<p>Trip<p><u>Logins</u></div><div class=main><div class=big>Logins</div><p>Router admin / password [[PASSWORD|password]]<p>Streaming: [[EMAIL|email]], pw: [[PASSWORD|password]]<p>Card for the trip [[CREDIT_CARD|card]]<p>Plumber [[PERSON_NAME|name]] [[PHONE|phone]]</div>"""),
        ("k8s_yaml", 1200, 480, 1, """<div class="mono dark" style="height:100%;padding:16px">apiVersion: v1
kind: Secret
metadata:
  name: billing
  namespace: prod
stringData:
  DB_PASSWORD: [[PASSWORD|password]]
  STRIPE_KEY: [[API_KEY|stripe]]
  QUEUE_URL: [[CONNECTION_STRING|redis]]
  LOG_LEVEL: debug</div>"""),
        ("python_editor", 1280, 420, 1.5, """<div class=mono style="padding:16px">import requests

API_TOKEN = "[[ACCESS_TOKEN|github]]"
HEADERS = {"Authorization": f"token {API_TOKEN}"}

def open_issues(repo):
    r = requests.get(f"https://api.example.com/repos/{repo}", headers=HEADERS, timeout=10)
    return r.json()["open_issues"]</div>"""),
        ("transfer_form", 820, 560, 1, """<div class=pad><div class=big>New transfer</div><p class=muted>From</p>Savings, [[IBAN|iban]]<p class=muted>Beneficiary</p>[[PERSON_NAME|name]]<p class=muted>Account number</p>[[IBAN|iban]]<p class=muted>Amount</p>[[FINANCIAL_AMOUNT|amount]]<p class=muted>Reference</p>Rent December</div>"""),
        ("job_application", 1000, 620, 1, """<div class=pad><div class=big>[[PERSON_NAME|name]]</div><p>[[ADDRESS|address]]<br>[[PHONE|phone]], [[EMAIL|email]]<h3>Experience</h3><p>Logistics coordinator, 2019 to 2025. Managed a team of 12 and 3 warehouses.<h3>Education</h3><p>Bachelor of Science, 2018</div>"""),
        ("insurance_mail", 1100, 560, 1.25, """<div class=pad><p>Dear [[PERSON_NAME|name]],<p>Your claim has been approved. Please confirm these details:<p>Date of birth: [[DATE_OF_BIRTH|dob]]<br>Passport: [[ID_NUMBER|passport]]<br>Mobile: [[PHONE|phone]]<p>The refund goes to [[IBAN|iban]] within 5 working days.</div>"""),
        ("support_console", 1300, 440, 1, """<div class=bar>Tickets</div><table><tr><th>#<th>Customer<th>E-mail<th>Subject<th>Assignee<tr><td>4821<td>[[PERSON_NAME|name]]<td>[[EMAIL|email]]<td>Cannot reset my password<td>[[PERSON_NAME|name]]<tr><td>4822<td>[[PERSON_NAME|name]]<td>[[EMAIL|email]]<td>Invoice missing<td>[[PERSON_NAME|name]]</table>"""),
        ("lab_result", 900, 520, 1, """<div class=pad><div class=big>Laboratory report</div><p>Patient: [[PERSON_NAME|name]]<br>Born: [[DATE_OF_BIRTH|dob]]<p>Diagnosis: [[MEDICAL|diagnosis]]<p>Prescription: [[MEDICAL|drug]]<p class=muted>Printed at 16:40, page 1 of 2</div>"""),
        ("ssh_key_screen", 1000, 420, 1, """<div class="mono dark" style="height:100%;padding:16px">$ ssh admin@[[INTERNAL_HOST|ip]]
admin@gateway:~$ env | grep -i key
SENDGRID_API_KEY=[[API_KEY|hexkey]]
admin@gateway:~$ curl -u monitor:[[PASSWORD|password]] https://status.example.com
{"status": "green"}</div>"""),
        ("neg_release_notes", 1000, 520, 1, """<div class=pad><div class=big>What is new in 5.2</div><ul><li>Passwords are now checked against a list of weak ones<li>The token counter shows 128,000 instead of 32,000<li>Start-up is 18 % faster on laptops</ul><p class=muted>Released on 9 December 2026</div>"""),
        ("neg_sports", 900, 460, 1, """<div class=bar>Results</div><table><tr><th>Team<th>Played<th>Won<th>Points<tr><td>Harbour United<td>14<td>9<td>29<tr><td>Valley Rovers<td>14<td>8<td>26</table>"""),
        ("neg_css", 1100, 440, 1, """<div class="mono dark" style="height:100%;padding:16px">.card { padding: 16px 24px; border-radius: 12px; }
.card--active { background: #2f6feb; transition: opacity 120ms ease; }
@media (max-width: 640px) { .card { padding: 12px; } }
/* key colours live in tokens.css */</div>"""),
    ],
    "d": [
        ("pull_request", 1200, 560, 1, """<div class=bar>Fix login timeout, pull request 318</div><div class=pad><p class=muted>src/settings.py</p><div class=mono style="background:#f6f8fa;padding:12px">- TIMEOUT = 10
+ TIMEOUT = 30
+ SLACK_BOT_TOKEN = "[[ACCESS_TOKEN|slack]]"
+ SENTRY_ENV = "production"</div><p><b>[[PERSON_NAME|name]]</b> commented<br>Please remove the token before we merge.</div>"""),
        ("docker_compose", 1100, 500, 1.25, """<div class="mono dark" style="height:100%;padding:16px">services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: [[PASSWORD|password]]
  web:
    environment:
      DATABASE_URL: [[CONNECTION_STRING|db]]
      AWS_ACCESS_KEY_ID: [[API_KEY|aws_id]]</div>"""),
        ("phone_contacts", 480, 720, 2, """<div class=pad><div class=big>Contacts</div><div class=card><b>[[PERSON_NAME|name]]</b><br>[[PHONE|phone]]</div><div class=card><b>[[PERSON_NAME|name]]</b><br>[[PHONE|phone]]</div><div class=card><b>[[PERSON_NAME|name]]</b><br>[[EMAIL|email]]</div></div>"""),
        ("booking", 1000, 620, 1, """<div class=bar>Your trip to Lisbon</div><div class=pad><div class=row><div><span class=muted>Traveller</span><br>[[PERSON_NAME|name]]</div><div><span class=muted>Passport number</span><br>[[ID_NUMBER|passport]]</div></div><div class=row><div><span class=muted>Date of birth</span><br>[[DATE_OF_BIRTH|dob]]</div><div><span class=muted>Contact</span><br>[[EMAIL|email]]</div></div><p>Departure 09:40, gate 22. Two bags included.</div>"""),
        ("salary_review", 1200, 460, 1, """<div class=bar>Salary review 2026</div><table><tr><th>Employee<th>Team<th>Current salary<th>New salary<tr><td>[[PERSON_NAME|name]]<td>Design<td>[[SALARY|salary]]<td>[[SALARY|salary]]<tr><td>[[PERSON_NAME|name]]<td>Support<td>[[SALARY|salary]]<td>[[SALARY|salary]]</table>"""),
        ("bank_letter", 900, 640, 1, """<div class=pad><p>[[PERSON_NAME|name]]<br>[[ADDRESS|address]]<p>Dear customer,<p>Your new account is ready. Keep this letter in a safe place.<p>IBAN [[IBAN|iban]]<br>BIC [[BIC|bic]]<p>Your card [[CREDIT_CARD|card]] arrives in a separate envelope.<p>Your adviser, [[PERSON_NAME|name]]</div>"""),
        ("meeting_chat", 900, 620, 1, """<div class=pad><div class=msg><b>[[PERSON_NAME|name]]</b> <span class=muted>10:02</span><br>The staging login is admin, password is [[PASSWORD|password]]</div><div class=msg><b>[[PERSON_NAME|name]]</b> <span class=muted>10:03</span><br>Thanks! Can you also send the GitLab token?</div><div class=msg><b>Build bot</b> <span class=muted>10:05</span><br>Token created: [[ACCESS_TOKEN|gitlab]]</div></div>"""),
        ("french_hr", 1000, 520, 1, """<div class=pad><div class=big>Fiche salarié</div><p>Nom : [[PERSON_NAME|name]]<br>Téléphone : [[PHONE|tel]]<br>Numéro de sécurité sociale : [[ID_NUMBER|nir]]<br>Salaire annuel : [[SALARY|salaire]]<p class=muted>Service logistique, site de Lyon</div>"""),
        ("pharmacy", 900, 480, 1, """<div class=bar>Pharmacy order</div><div class=pad><p>Patient name: [[PERSON_NAME|name]]<p>Medication: [[MEDICAL|drug]]<p>Diagnosis: [[MEDICAL|diagnosis]]<p>Pick up before 18:00</div>"""),
        ("browser_tools", 1280, 420, 1, """<div class=mono style="padding:16px">Request Headers
accept: application/json
authorization: Bearer [[ACCESS_TOKEN|opaque]]
cookie: theme=dark; sessionid=[[SESSION_ID|session]]
host: api.example.com
user-agent: Mozilla/5.0</div>"""),
        ("neg_recipe", 900, 520, 1, """<div class=pad><div class=big>Lemon cake</div><p>Serves 8, ready in 55 minutes<ul><li>250 g flour<li>3 eggs<li>120 ml oil</ul><p>Bake at 180 degrees. The secret is a pinch of salt.</div>"""),
        ("neg_analytics", 1200, 460, 1, """<div class=bar>Traffic, last 30 days</div><table><tr><th>Page<th>Views<th>Average time<th>Change<tr><td>/pricing<td>48,210<td>1 min 12 s<td>+4.2 %<tr><td>/docs/tokens<td>12,904<td>3 min 40 s<td>-1.1 %</table>"""),
        ("neg_sql", 1100, 420, 1, """<div class="mono dark" style="height:100%;padding:16px">SELECT country, count(*) AS orders
FROM sales
WHERE created_at > '2026-01-01' AND status = 'paid'
GROUP BY country
ORDER BY orders DESC
LIMIT 20;
-- 20 rows in 0.031 s</div>"""),
        ("neg_settings", 900, 480, 1, """<div class=pad><div class=big>Security settings</div><p>Password: last changed 3 months ago<p>Two-step verification: on<p>Recovery e-mail: not set<p>Active sessions: 2</div>"""),
    ],
}
