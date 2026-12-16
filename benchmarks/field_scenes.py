"""Screens for the labelled-data measure (benchmarks/field_set.py). Everything is invented.

[[CATEGORY|generator]] inserts a synthetic value and annotates it. The kind chooses the layout:
notepad, terminal, ide, mail, doc: free text - form: "label | value" lines, value on the right - card: the same, value
under the label - table, sheet: one row per line, cells separated by "|" - chat: one bubble per line, "> " on the right.

"tune" was used while the detectors were written. "eval" was written before its first run and holds other layouts, other
words and other values. Its results must never be used to correct the detectors: --details is refused on it.
"""

# name, kind, language, body
Scene = tuple[str, str, str, str]

TUNE: list[Scene] = [
    ("notes_fr", "notepad", "fr", """A faire demain
mdp du wifi : [[PASSWORD|word]]
compte bancaire : [[BANK_ACCOUNT|account]]
ma clé api = [[API_KEY|camel]]
appeler Sonia"""),
    ("notes_en", "notepad", "en", """password : [[PASSWORD|digits8]]
Admin pass: [[PASSWORD|pw]]
API Key : [[API_KEY|camel]]
PIN : [[PASSWORD|pin]]"""),
    ("notes_de", "notepad", "de", """Passwort: [[PASSWORD|word]]
Kundennummer: [[REFERENCE|ref]]
Handynummer: [[PHONE|phone_de]]
Steuer-ID: [[ID_NUMBER|steuer]]"""),
    ("notes_ar", "notepad", "ar", """كلمة المرور : [[PASSWORD|pw]]
رقم بطاقة التعريف الوطنية : [[ID_NUMBER|cin]]
رقم الهاتف : [[PHONE|phone_tn_local]]
الراتب : [[SALARY|tnd_ar]]"""),
    ("cin_form", "form", "fr", """Nom | [[PERSON_NAME|last]]
Prénom | [[PERSON_NAME|first]]
CIN | [[ID_NUMBER|cin]]
Date de naissance | [[DATE_OF_BIRTH|dob_fr]]
Lieu de naissance | [[PERSONAL_DETAIL|city_tn]]
Adresse | [[ADDRESS|addr_tn]]"""),
    ("bank_card_fr", "card", "fr", """Titulaire du compte | [[PERSON_NAME|name_tn]]
RIB | [[BANK_ACCOUNT|rib]]
IBAN | [[IBAN|iban_tn]]
Solde disponible | [[FINANCIAL_AMOUNT|tnd]]
Code BIC | [[BIC|bic]]"""),
    ("staff_table", "table", "fr", """Matricule | Nom et prénom | CIN | Salaire | Téléphone
[[ID_NUMBER|matricule]] | [[PERSON_NAME|name_tn]] | [[ID_NUMBER|cin]] | [[SALARY|tnd]] | [[PHONE|phone_tn_local]]
[[ID_NUMBER|matricule]] | [[PERSON_NAME|name_tn]] | [[ID_NUMBER|cin]] | [[SALARY|tnd]] | [[PHONE|phone_tn_local]]"""),
    ("env_ide", "ide", "en", """# settings for staging
DB_PASSWORD=[[PASSWORD|pw]]
CLIENT_SECRET: "[[API_KEY|random24]]"
REFRESH_TOKEN = "[[ACCESS_TOKEN|random24]]"
DEBUG=true
PORT=8080"""),
    ("medical_de", "form", "de", """Patient | [[PERSON_NAME|name_de]]
Geburtsdatum | [[DATE_OF_BIRTH|dob_de]]
Versichertennummer | [[MEDICAL|kvnr]]
Diagnose | [[MEDICAL|diag_de]]
Medikament | [[MEDICAL|drug]]"""),
    ("chat_fr", "chat", "fr", """Tu peux me renvoyer le code ?
> Oui, code de vérification : [[PASSWORD|otp]]
Merci ! Et le mot de passe ?
> mot de passe : [[PASSWORD|word]]
Parfait, à demain"""),
    ("passport_ar", "form", "ar", """الاسم واللقب | [[PERSON_NAME|name_ar]]
تاريخ الولادة | [[DATE_OF_BIRTH|dob_fr]]
رقم جواز السفر | [[ID_NUMBER|passport]]
العنوان | [[ADDRESS|addr_ar]]"""),
    ("neg_shop_fr", "table", "fr", """Article | Référence | Quantité | Prix
Chaise pliante | 20931188 | 2 | 45,900
Lampe de bureau | 11827730 | 1 | 79,000"""),
    ("neg_login", "card", "fr", """Mot de passe oublié ? | Saisissez votre adresse
Nouveau mot de passe | 8 caractères minimum
Confirmer le mot de passe | Obligatoire"""),
    ("neg_notes", "notepad", "en", """Version 20260418 released
Ticket printer jam on floor 3
Password policy review on Monday
Order 09612345 shipped"""),
]

EVAL: list[Scene] = [
    # Notepad and quick notes
    ("np_accounts", "notepad", "en", """my accounts - do not lose

netflix password: [[PASSWORD|word]]
router pwd = [[PASSWORD|digits8]]
github token : [[ACCESS_TOKEN|random24]]
laptop pin [[PASSWORD|pin6]]"""),
    ("np_acces_fr", "notepad", "fr", """Accès serveur compta

identifiant : compta01
mot de passe : [[PASSWORD|pw]]
code PIN : [[PASSWORD|pin]]
clé d'API : [[API_KEY|camel]]
clé secrète : [[API_KEY|random24]]"""),
    ("np_zugang_de", "notepad", "de", """Zugangsdaten Drucker

Benutzername: lager2
Kennwort: [[PASSWORD|word]]
PIN: [[PASSWORD|pin]]
API-Schlüssel: [[API_KEY|random24]]"""),
    ("np_ar", "notepad", "ar", """معلومات مهمة
كلمة السر : [[PASSWORD|pw]]
رقم الحساب البنكي : [[BANK_ACCOUNT|account]]
الرمز السري : [[PASSWORD|pin]]"""),
    ("np_family", "notepad", "fr", """CIN papa : [[ID_NUMBER|cin]]
CIN maman : [[ID_NUMBER|cin]]
RIB : [[BANK_ACCOUNT|rib]]
tel garage [[PHONE|phone_tn]]
n° passeport : [[ID_NUMBER|passport]]"""),
    ("np_recovery", "notepad", "en", """Recovery codes:
[[PASSWORD|recovery]]
[[PASSWORD|recovery]]
[[PASSWORD|recovery]]

passphrase: [[PASSWORD|phrase]]"""),
    # Identity documents and forms
    ("id_tn_fr", "form", "fr", """Numéro de CIN | [[ID_NUMBER|cin]]
Nom de famille | [[PERSON_NAME|last]]
Prénom | [[PERSON_NAME|first]]
Né(e) le | [[DATE_OF_BIRTH|dob_fr]]
Lieu de naissance | [[PERSONAL_DETAIL|city_tn]]
Profession | Enseignant"""),
    ("id_tn_ar", "form", "ar", """رقم بطاقة التعريف الوطنية | [[ID_NUMBER|cin]]
اللقب | [[PERSON_NAME|last_ar]]
الاسم | [[PERSON_NAME|first_ar]]
تاريخ الولادة | [[DATE_OF_BIRTH|dob_fr]]
مكان الولادة | [[PERSONAL_DETAIL|city_ar]]"""),
    ("id_de", "card", "de", """Nachname | [[PERSON_NAME|last_de]]
Vorname | [[PERSON_NAME|first_de]]
Geburtsdatum | [[DATE_OF_BIRTH|dob_de]]
Ausweisnummer | [[ID_NUMBER|ausweis]]
Anschrift | [[ADDRESS|addr_de]]"""),
    ("passport_en", "card", "en", """Passport No. | [[ID_NUMBER|passport]]
Surname | [[PERSON_NAME|last_en]]
Given names | [[PERSON_NAME|first_en]]
Date of birth | [[DATE_OF_BIRTH|dob_en]]
Place of birth | [[PERSONAL_DETAIL|city_en]]"""),
    ("licence_fr", "form", "fr", """N° de permis de conduire | [[ID_NUMBER|licence]]
Titulaire | [[PERSON_NAME|name_fr]]
Date de naissance | [[DATE_OF_BIRTH|dob_fr]]
Catégorie | B"""),
    ("residence_fr", "doc", "fr", """Préfecture - Titre de séjour

Numéro de titre de séjour : [[ID_NUMBER|residence]]
Nom : [[PERSON_NAME|last]]
Prénom : [[PERSON_NAME|first]]
Adresse : [[ADDRESS|addr_fr]]
Le présent document est valable jusqu'au 14/06/2031."""),
    ("social_fr", "doc", "fr", """Attestation de droits

Numéro de sécurité sociale : [[ID_NUMBER|nir]]
Bénéficiaire : [[PERSON_NAME|name_fr]]
Né le [[DATE_OF_BIRTH|dob_fr]]
Cette attestation est valable un an."""),
    # Banking
    ("bank_dash_en", "card", "en", """Account holder | [[PERSON_NAME|name_en]]
Account number | [[BANK_ACCOUNT|account]]
Sort code | 20-00-00
Available balance | [[FINANCIAL_AMOUNT|eur_en]]
IBAN | [[IBAN|iban_de]]"""),
    ("rib_doc", "doc", "fr", """RELEVE D'IDENTITE BANCAIRE

Titulaire du compte : [[PERSON_NAME|name_tn]]
Domiciliation : Agence Centre Ville
RIB : [[BANK_ACCOUNT|rib]]
IBAN : [[IBAN|iban_tn]]
Code SWIFT : [[BIC|bic]]"""),
    ("bank_ar", "card", "ar", """صاحب الحساب | [[PERSON_NAME|name_ar]]
رقم الحساب | [[BANK_ACCOUNT|account]]
الرصيد | [[FINANCIAL_AMOUNT|tnd_ar]]"""),
    ("bank_de", "form", "de", """Kontoinhaber | [[PERSON_NAME|name_de]]
IBAN | [[IBAN|iban_de]]
BIC | [[BIC|bic_de]]
Kontostand | [[FINANCIAL_AMOUNT|eur_de]]"""),
    ("transfer_fr", "form", "fr", """Compte à débiter | [[BANK_ACCOUNT|account]]
Bénéficiaire | [[PERSON_NAME|name_tn]]
RIB du bénéficiaire | [[BANK_ACCOUNT|rib]]
Montant | 350,000 DT
Référence du virement | [[REFERENCE|trx]]"""),
    ("payment_en", "card", "en", """Name on card | [[PERSON_NAME|name_en]]
Card number | [[CREDIT_CARD|card]]
Expiry date | [[CREDIT_CARD|expiry]]
CVV | [[CREDIT_CARD|cvv]]"""),
    ("payment_fr", "form", "fr", """Numéro de carte | [[CREDIT_CARD|card]]
Date d'expiration | [[CREDIT_CARD|expiry]]
Cryptogramme | [[CREDIT_CARD|cvv]]
Titulaire de la carte | [[PERSON_NAME|name_fr]]"""),
    ("payment_de", "card", "de", """Kartennummer | [[CREDIT_CARD|card]]
Gültig bis | [[CREDIT_CARD|expiry]]
Prüfnummer | [[CREDIT_CARD|cvv]]"""),
    ("transactions", "table", "en", """Transaction ID | Customer | Account number | Status
[[REFERENCE|trx]] | [[PERSON_NAME|name_en]] | [[BANK_ACCOUNT|account]] | Settled
[[REFERENCE|trx]] | [[PERSON_NAME|name_en]] | [[BANK_ACCOUNT|account]] | Pending"""),
    # Work
    ("employee_sheet", "sheet", "en", """Employee ID | Full name | Email | Salary
[[ID_NUMBER|empid]] | [[PERSON_NAME|name_en]] | [[EMAIL|email]] | [[SALARY|eur_en]]
[[ID_NUMBER|empid]] | [[PERSON_NAME|name_en]] | [[EMAIL|email]] | [[SALARY|eur_en]]
[[ID_NUMBER|empid]] | [[PERSON_NAME|name_en]] | [[EMAIL|email]] | [[SALARY|eur_en]]"""),
    ("employee_fr", "card", "fr", """Employé | [[PERSON_NAME|name_fr]]
Matricule | [[ID_NUMBER|matricule]]
Salaire brut | [[SALARY|eur_fr]]
Téléphone | [[PHONE|phone_fr]]
Adresse e-mail | [[EMAIL|email]]"""),
    ("employee_de", "sheet", "de", """Personalnummer | Name | Gehalt | Telefon
[[ID_NUMBER|matricule]] | [[PERSON_NAME|name_de]] | [[SALARY|eur_de]] | [[PHONE|phone_de]]
[[ID_NUMBER|matricule]] | [[PERSON_NAME|name_de]] | [[SALARY|eur_de]] | [[PHONE|phone_de]]"""),
    ("payslip_tn", "doc", "fr", """BULLETIN DE PAIE - Octobre 2026

Matricule : [[ID_NUMBER|matricule]]
Nom et prénom : [[PERSON_NAME|name_tn]]
Salaire de base : [[SALARY|tnd]]
Salaire net : [[SALARY|tnd]]
Matricule fiscal : [[ID_NUMBER|mf]]"""),
    ("customer_de", "form", "de", """Kunde | [[CLIENT_NAME|org]]
Kundennummer | [[REFERENCE|ref]]
Lieferantennummer | [[REFERENCE|ref]]
Steuer-ID | [[ID_NUMBER|steuer]]"""),
    ("customer_fr", "form", "fr", """Client | [[CLIENT_NAME|org]]
Numéro client | [[REFERENCE|ref]]
Téléphone portable | [[PHONE|phone_fr]]
Projet confidentiel | [[PROJECT_NAME|project]]"""),
    ("ticket_en", "card", "en", """Ticket number | [[REFERENCE|ticket]]
Requester | [[PERSON_NAME|name_en]]
Mobile number | [[PHONE|phone_en]]
Subject | Printer on floor 2"""),
    # Health and administration
    ("patient_fr", "form", "fr", """Patient | [[PERSON_NAME|name_fr]]
N° de dossier médical | [[MEDICAL|patient]]
Diagnostic | [[MEDICAL|diag_fr]]
Traitement | [[MEDICAL|drug]]
Numéro d'assurance | [[MEDICAL|patient]]"""),
    ("patient_en", "card", "en", """Patient name | [[PERSON_NAME|name_en]]
Medical record number | [[MEDICAL|patient]]
Diagnosis | [[MEDICAL|diag_en]]
Prescription | [[MEDICAL|drug]]"""),
    ("patient_ar", "form", "ar", """اسم المريض | [[PERSON_NAME|name_ar]]
رقم الملف الطبي | [[MEDICAL|patient]]
التشخيص | [[MEDICAL|diag_ar]]"""),
    ("admin_de", "form", "de", """Sozialversicherungsnummer | [[ID_NUMBER|rvnr]]
Steueridentifikationsnummer | [[ID_NUMBER|steuer]]
Aktenzeichen | [[REFERENCE|ticket]]
Familienname | [[PERSON_NAME|last_de]]"""),
    ("admin_fr", "doc", "fr", """Formulaire de demande

Numéro de dossier : [[REFERENCE|ticket]]
Nom et prénom : [[PERSON_NAME|name_tn]]
N° CIN : [[ID_NUMBER|cin]]
Code postal : [[ADDRESS|zip_tn]]
Personne à contacter en cas d'urgence : [[PERSON_NAME|name_tn]]"""),
    # Developers
    ("term_linux", "terminal", "en", """root@srv1:~# cat /etc/app/credentials
username=app
password=[[PASSWORD|pw]]
access_token=[[ACCESS_TOKEN|random24]]
root@srv1:~# mysql -h [[INTERNAL_HOST|ip]] -u app
Welcome to the MariaDB monitor."""),
    ("term_powershell", "terminal", "en", """PS C:\\work> $env:API_KEY = "[[API_KEY|random24]]"
PS C:\\work> $env:DATABASE_URL = "[[CONNECTION_STRING|db]]"
PS C:\\work> npm run deploy
> deploying to production
done in 12.4s"""),
    ("ide_json", "ide", "en", """{
  "client_id": "web-dashboard",
  "client_secret": "[[API_KEY|random24]]",
  "jwt": "[[JWT|jwt]]",
  "adminPassword": "[[PASSWORD|pw]]",
  "retries": 3
}"""),
    ("ide_yaml", "ide", "en", """services:
  api:
    environment:
      SESSION_SECRET: [[API_KEY|random24]]
      MAIL_PASSWORD: [[PASSWORD|word]]
      REDIS_URL: [[CONNECTION_STRING|redis]]
    ports: ["8080:80"]"""),
    ("ssh_note", "notepad", "en", """ssh server [[INTERNAL_HOST|ip]]
user: deploy
pass: [[PASSWORD|pw]]
session id: [[SESSION_ID|session]]"""),
    # Messages
    ("mail_fr", "mail", "fr", """De : [[PERSON_NAME|name_fr]] <[[EMAIL|email]]>
Objet : accès au portail

Bonjour,
Voici vos accès : le mot de passe est [[PASSWORD|pw]].
Vous pouvez me joindre au [[PHONE|phone_fr]].
Cordialement"""),
    ("mail_de", "mail", "de", """Von: [[PERSON_NAME|name_de]] <[[EMAIL|email]]>
Betreff: Ihre Unterlagen

Guten Tag,
Ihr Passwort lautet: [[PASSWORD|pw]]
Meine Adresse: [[ADDRESS|addr_de]]
Mit freundlichen Grüßen"""),
    ("chat_en", "chat", "en", """hey, what is the door code?
> code: [[PASSWORD|otp]]
and the wifi?
> password is [[PASSWORD|pw]]
thanks! my new number is [[PHONE|phone_en]]"""),
    ("chat_ar", "chat", "ar", """ما هي كلمة المرور؟
> كلمة المرور : [[PASSWORD|pw]]
شكرا، رقم هاتفي [[PHONE|phone_tn]]"""),
    # Nothing to find: numbers that look like identifiers, and words that look like labels
    ("neg_orders", "table", "fr", """Commande | Article | Code article | Quantité
20931188 | Table ronde | 4471 2290 | 12
11827730 | Chaise haute | 8834 1175 | 40"""),
    ("neg_stats", "card", "en", """Visitors | 12 345 678
Page views | 20 123 456
Average time | 00:04:12
Build number | 20261104"""),
    ("neg_settings", "form", "en", """Password length | 12 characters
Session timeout | 30 minutes
API version | 2026-04-18
Token lifetime | 24 hours
Two-factor | Enabled"""),
    ("neg_article_fr", "doc", "fr", """Comment choisir un bon mot de passe

Un mot de passe doit contenir au moins douze caractères.
Ne communiquez jamais votre code PIN à un tiers.
En 2025, 81 % des incidents venaient d'un mot de passe faible.
Le numéro de compte figure sur votre relevé."""),
    ("neg_de", "doc", "de", """Passwort vergessen?

Bitte geben Sie Ihre E-Mail-Adresse ein.
Das Passwort muss mindestens 12 Zeichen enthalten.
Die Kundennummer finden Sie auf der Rechnung.
Bestellung vom 04.11.2026, Artikel 4711 0815"""),
    ("neg_ar", "doc", "ar", """تعليمات السلامة
لا تشارك كلمة المرور مع أي شخص
يجب أن تحتوي كلمة المرور على 12 حرفا
عدد الزوار : 12345678"""),
    ("neg_code", "ide", "en", """def login(user: str, password: str) -> bool:
    token = os.environ["API_TOKEN"]
    if not password:
        raise ValueError("password is required")
    return check(user, password, timeout=12345678)"""),
    ("neg_invoice", "table", "de", """Artikelnummer | Bezeichnung | Menge | Preis
09612345 | Schreibtisch | 1 | 249,00
20123456 | Bürostuhl | 2 | 129,00"""),
]

# Written after the rules were corrected with the misses of EVAL, with other labels, layouts, names and words.
# Measured once, at the end. Its details are never shown.
FINAL: list[Scene] = [
    ("nb_wifi_fr", "notepad", "fr", """Box internet salon

nom du réseau : Livebox-77A0
clé wifi : [[PASSWORD|random10]]
mdp admin = [[PASSWORD|word]]
code alarme : [[PASSWORD|pin]]"""),
    ("nb_todo_en", "notepad", "en", """things to fix on thursday
- call the plumber [[PHONE|phone_en]]
- new passcode [[PASSWORD|pin6]]
- api token -> [[ACCESS_TOKEN|random24]]
- buy 3 lamps"""),
    ("nb_konto_de", "notepad", "de", """Bank
Kontonummer: [[BANK_ACCOUNT|account]]
IBAN: [[IBAN|iban_de]]
Online-PIN = [[PASSWORD|pin6]]
Passwort [[PASSWORD|pw]]"""),
    ("nb_ar_2", "notepad", "ar", """حسابات العمل
البريد الإلكتروني : [[EMAIL|email]]
كلمة المرور : [[PASSWORD|pw]]
رقم جواز السفر : [[ID_NUMBER|passport]]"""),
    ("nb_mixed_tn", "notepad", "fr", """dossier location
[[PERSON_NAME|name_tn]]  CIN [[ID_NUMBER|cin]]
tél : [[PHONE|phone_tn_local]]
compte : [[BANK_ACCOUNT|rib]]"""),
    ("permit_en", "form", "en", """Residence permit number | [[ID_NUMBER|residence]]
Full name | [[PERSON_NAME|name_en]]
Birth date | [[DATE_OF_BIRTH|dob_en]]
Home address | [[ADDRESS|addr_en]]
Nationality | Irish"""),
    ("permit_ar", "card", "ar", """رقم رخصة السياقة | [[ID_NUMBER|licence]]
الاسم الكامل | [[PERSON_NAME|name_ar]]
تاريخ الميلاد | [[DATE_OF_BIRTH|dob_fr]]
رقم الهاتف | [[PHONE|phone_tn_local]]"""),
    ("birth_fr", "doc", "fr", """EXTRAIT DE NAISSANCE

Prénoms : [[PERSON_NAME|first_fr]]
Nom de famille : [[PERSON_NAME|last_fr]]
Né(e) le : [[DATE_OF_BIRTH|dob_fr]]
Lieu de naissance : [[PERSONAL_DETAIL|city_fr]]
Référence du dossier : [[REFERENCE|ticket]]"""),
    ("tenancy_de", "doc", "de", """Mietvertrag

Mieter: [[PERSON_NAME|name_de]]
Geboren am: [[DATE_OF_BIRTH|dob_de]]
Personalausweisnummer: [[ID_NUMBER|ausweis]]
Wohnanschrift: [[ADDRESS|addr_de]]
Beginn des Vertrags: 01.02.2027"""),
    ("wallet_en", "card", "en", """Cardholder name | [[PERSON_NAME|name_en]]
Card no. | [[CREDIT_CARD|card]]
Valid thru | [[CREDIT_CARD|expiry]]
Security code | [[CREDIT_CARD|cvv]]
SWIFT | [[BIC|bic_de]]"""),
    ("bank_list_fr", "table", "fr", """Bénéficiaire | RIB | Montant
[[PERSON_NAME|name_tn]] | [[BANK_ACCOUNT|rib]] | [[FINANCIAL_AMOUNT|tnd]]
[[PERSON_NAME|name_tn]] | [[BANK_ACCOUNT|rib]] | [[FINANCIAL_AMOUNT|tnd]]"""),
    ("bank_ar_3", "form", "ar", """اسم صاحب الحساب | [[PERSON_NAME|name_ar]]
رقم بطاقة التعريف | [[ID_NUMBER|cin]]
رقم الحساب البنكي | [[BANK_ACCOUNT|account]]"""),
    ("payroll_sheet_fr", "sheet", "fr", """Matricule | Nom | Prénom | CIN | Salaire net
[[ID_NUMBER|matricule]] | [[PERSON_NAME|last]] | [[PERSON_NAME|first]] | [[ID_NUMBER|cin]] | [[SALARY|tnd]]
[[ID_NUMBER|matricule]] | [[PERSON_NAME|last]] | [[PERSON_NAME|first]] | [[ID_NUMBER|cin]] | [[SALARY|tnd]]
[[ID_NUMBER|matricule]] | [[PERSON_NAME|last]] | [[PERSON_NAME|first]] | [[ID_NUMBER|cin]] | [[SALARY|tnd]]"""),
    ("contract_en", "doc", "en", """EMPLOYMENT CONTRACT

Employee: [[PERSON_NAME|name_en]]
Annual salary: [[SALARY|eur_en]]
Emergency contact: [[PERSON_NAME|name_en]]
Emergency phone: [[PHONE|phone_en]]
Start date: 1 February 2027"""),
    ("crm_en", "form", "en", """Company | [[CLIENT_NAME|org]]
Customer ID | [[REFERENCE|ref]]
Contact name | [[PERSON_NAME|name_en]]
Email address | [[EMAIL|email]]
Project codename | [[PROJECT_NAME|project]]"""),
    ("clinic_de", "card", "de", """Patient | [[PERSON_NAME|name_de]]
Diagnose | [[MEDICAL|diag_de]]
Medikation | [[MEDICAL|drug]]
Versichertennummer | [[MEDICAL|kvnr]]"""),
    ("clinic_ar", "card", "ar", """المريض | [[PERSON_NAME|name_ar]]
التشخيص | [[MEDICAL|diag_ar]]
الهاتف | [[PHONE|phone_tn_local]]"""),
    ("tax_fr", "form", "fr", """Numéro fiscal | [[ID_NUMBER|digits13]]
Nom complet | [[PERSON_NAME|name_fr]]
Adresse postale | [[ADDRESS|addr_fr]]
Revenu annuel | [[FINANCIAL_AMOUNT|eur_fr]]"""),
    ("env_prod", "ide", "en", """# production
APP_NAME=shop
DB_PASSWORD=[[PASSWORD|pw]]
JWT_SECRET=[[API_KEY|random24]]
DATABASE_URL=[[CONNECTION_STRING|db]]
WEBHOOK_TOKEN=[[ACCESS_TOKEN|random24]]
LOG_LEVEL=info"""),
    ("ini_file", "ide", "en", """[mail]
host = smtp.example.com
user = robot
password = [[PASSWORD|word]]
[storage]
access_key = [[API_KEY|random24]]
region = eu-west-3"""),
    ("shell_login", "terminal", "en", """$ export API_KEY=[[API_KEY|random24]]
$ ssh admin@[[INTERNAL_HOST|ip]]
admin password: [[PASSWORD|pw]]
Last login: Tue Nov 3 08:12:44 2026
$ uptime"""),
    ("sms_fr", "chat", "fr", """Bonjour, votre code de vérification est [[PASSWORD|pin6]]
> merci
Et le mot de passe du portail ?
> mot de passe : [[PASSWORD|pw]]
> sinon appelle le [[PHONE|phone_fr]]"""),
    ("chat_de", "chat", "de", """Wie ist das WLAN-Passwort?
> Passwort: [[PASSWORD|word]]
Danke! Meine Nummer ist [[PHONE|phone_de]]
> Türcode: [[PASSWORD|pin]]"""),
    ("mail_en", "mail", "en", """From: [[PERSON_NAME|name_en]] <[[EMAIL|email]]>
Subject: your new account

Hello,
Username: guest04
Temporary password: [[PASSWORD|pw]]
Employee number: [[ID_NUMBER|matricule]]
Best regards"""),
    ("neg_stock_en", "sheet", "en", """Product code | Description | Stock | Price
09917345 | Garden chair | 40 | 59.90
18820146 | Folding table | 12 | 129.00"""),
    ("neg_help_fr", "doc", "fr", """Aide

Votre mot de passe expire tous les 90 jours.
Le RIB se trouve dans votre espace client.
Gardez votre carte d'identité sur vous.
Ouvert depuis 2014, plus de 12 500 000 visites."""),
    ("neg_code_2", "ide", "en", """const token = await getToken();
const password = form.get("password");
if (!apiKey) throw new Error("missing apiKey");
const retries = 20260418;"""),
    ("neg_planning_de", "table", "de", """Datum | Raum | Thema
04.12.2026 | 214 | Planung Januar
11.12.2026 | 118 | Rückblick"""),
    ("neg_ar_2", "doc", "ar", """دليل الاستعمال
أدخل كلمة المرور ثم اضغط على متابعة
عدد الصفحات : 20123456
تاريخ النشر : 2026"""),
    ("neg_meeting_en", "notepad", "en", """meeting notes
password rotation moved to next month
the API key page needs a new design
reference 20144518 is out of stock"""),
]
