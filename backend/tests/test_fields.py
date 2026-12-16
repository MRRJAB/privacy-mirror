"""Values recognised from their label, in four languages. Every value is invented."""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.detectors import fields
from app.detectors.document import TextDocument, document_from_text
from app.detectors.pii import validators as check
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K

RIB = "08006480912386170943"


def rib() -> str:
    body = RIB[:18]
    return body + f"{97 - int(body + '00') % 97:02d}"


TITLES = {e.title: key for key, e in reversed(fields.ENTITIES.items())}


def found(text: str, countries: list[str] | None = None) -> list[tuple[str, str]]:
    doc = document_from_text(text)
    return [(TITLES[s.entity], doc.text[s.start : s.end]) for s in fields.detect(doc, countries)]


CASES = [
    # the reported failure: letters only, French and shortened labels, value without provider format
    ("password : 12345678", "password", "12345678"),
    ("mot de passe = ExamplePassword", "password", "ExamplePassword"),
    ("API Key : arbitraryExampleString", "api_key", "arbitraryExampleString"),
    ("mdp: azerty", "password", "azerty"),
    ("mdp du wifi   jasmin", "password", "jasmin"),
    ("N° de dossier médical   71261193", "patient_id", "71261193"),
    ("code: 874 564", "lone_code", "874 564"),
    ("CIN papa   05124134", "tn_cin", "05124134"),
    ("code: 596145", "lone_code", "596145"),
    ("door code 4417", "door_code", "4417"),
    ("Ausweisnummer: LL2PFNTY9", "national_id", "LL2PFNTY9"),
    ("n° passeport : zZ265343", "passport", "zZ265343"),
    ("رقم هاتفي 98 328 468", "phone", "98 328 468"),
    ("SECRET_KEY= Ab94i1Y 1YByH2cVBt89v r8Bd17qQ", "client_secret", "Ab94i1Y 1YByH2cVBt89v r8Bd17qQ"),
    ("DATABASE_URL=mongodb: //app : Z56Mo9k@db .example.com:5432/main", "connection_string", "mongodb: //app : Z56Mo9k@db .example.com:5432/main"),
    ("Passeport n°99FC25668", "passport", "99FC25668"),
    ("Session ID: 4noqvkbv9vx7xyl0yps:", "session", "4noqvkbv9vx7xyl0yps"),
    ("STRIPEAPIKEY = exampleBackupArbitrary", "api_key", "exampleBackupArbitrary"),
    ("mysqlrootpassword: Jasmin77", "password", "Jasmin77"),
    ("DBPASSWORD-Sommerregen73", "password", "Sommerregen73"),
    ("Lieu de naissance   sfax", "birth_place", "sfax"),
    ("Admin pass:   Jasmin! 676", "password", "Jasmin! 676"),
    ("API Key   / : arbitraryExampleString", "api_key", "arbitraryExampleString"),
    ("API Key / : arbitraryExampleString", "api_key", "arbitraryExampleString"),
    ("password . : jasmin", "password", "jasmin"),
    ("الراتب : 4800 ديتار", "salary", "4800 ديتار"),
    ("pwd tounes2023", "password", "tounes2023"),
    ("ma clé api : 9f8e7d6c5b4a", "api_key", "9f8e7d6c5b4a"),
    ("MOT_DE_PASSE=Jasmin-77", "password", "Jasmin-77"),
    ("Motdepasse :Jasmin-77", "password", "Jasmin-77"),
    ("Passw0rd: Jasmin-77", "password", "Jasmin-77"),
    ("Passwort: Jasmin-77", "password", "Jasmin-77"),
    ("Kennwort = jasmin", "password", "jasmin"),
    ("كلمة المرور : Jasmin77", "password", "Jasmin77"),
    ("كلمة المرور   Jasmin77", "password", "Jasmin77"),
    ("Password -> Jasmin77", "password", "Jasmin77"),
    ("Mot de passe wifi : bonjourlemonde", "password", "bonjourlemonde"),
    ('"dbPassword": "jasmin77"', "password", "jasmin77"),
    ("Password   •   Jasmin77", "password", "Jasmin77"),  # the colon read as a dot, in its own cell
    ("Code PIN : 4821", "pin", "4821"),
    ("Your verification code is 482 119", "otp", "482 119"),
    ("Passphrase: violet tram lemon quartz river", "passphrase", "violet tram lemon quartz river"),
    ("client_secret: 8fKq-22xYz-aa", "client_secret", "8fKq-22xYz-aa"),
    ("refresh_token=abc123def456ghi", "refresh_token", "abc123def456ghi"),
    ("Recovery codes\nk3f9-22ab\np0x8-77zz", "recovery_code", "p0x8-77zz"),
    # identity
    ("CIN : 09612345", "tn_cin", "09612345"),
    ("CIN\n09612345\n\nNom et prénom\nSalma Trabelsi", "tn_cin", "09612345"),
    ("CIN\n09612345\n\nNom et prénom\nSalma Trabelsi", "full_name", "Salma Trabelsi"),
    ("N° CIN 0961 2345", "tn_cin", "0961 2345"),
    ("رقم بطاقة التعريف الوطنية : ٠٩٦١٢٣٤٥", "tn_cin", "09612345"),
    ("الاسم واللقب : سلمى الطرابلسي", "full_name", "سلمى الطرابلسي"),
    ("Prénom : Salma   Nom : TRABELSI", "last_name", "TRABELSI"),
    ("Nom : Trabelsi Prénom : Salma CIN : 09612345", "first_name", "Salma"),
    ("Nachname: Müller", "last_name", "Müller"),
    ("Né le 12/04/1985 à Sfax", "birth_date", "12/04/1985"),
    ("Geburtsort: Köln", "birth_place", "Köln"),
    ("Lieu de naissance : Sfax", "birth_place", "Sfax"),
    ("Personalausweisnummer: L01X00T47", "national_id", "L01X00T47"),
    ("Passeport n° : 12AB34567", "passport", "12AB34567"),
    ("Permis de conduire : 17/123456", "driving_licence", "17/123456"),
    ("Titre de séjour : 9912345678", "residence_permit", "9912345678"),
    ("Matricule fiscal : 1234567A/M/000", "tax_id", "1234567A/M/000"),
    ("Steuer-ID: 36 574 261 809", "tax_id", "36 574 261 809"),
    # contact
    ("Handynummer: 0151 23456789", "phone", "0151 23456789"),
    ("Tél. : 20 123 456", "phone", "20 123 456"),
    ("رقم الهاتف : 20 123 456", "phone", "20 123 456"),
    ("Adresse : 14 rue Ibn Khaldoun, 2080 Ariana", "address", "14 rue Ibn Khaldoun, 2080 Ariana"),
    ("Code postal : 2080 Ariana", "postal_code", "2080 Ariana"),
    # money
    (f"RIB : {RIB[:2]} {RIB[2:5]} {RIB[5:18]} {RIB[18:]}", "tn_rib", f"{RIB[:2]} {RIB[2:5]} {RIB[5:18]} {RIB[18:]}"),
    ("Compte bancaire : 12345678", "bank_account", "12345678"),
    ("Bankverbindung: 1234567890", "bank_account", "1234567890"),
    ("رقم الحساب البنكي : 12345678901", "bank_account", "12345678901"),
    ("CVV: 123", "cvv", "123"),
    ("Date d'expiration : 09/28", "card_expiry", "09/28"),
    ("Salaire : 2500 TND", "salary", "2500 TND"),
    ("Salaire net mensuel : 1 850,500 DT", "salary", "1 850,500 DT"),
    ("Kontostand: 1.204,55 €", "amount", "1.204,55 €"),
    ("الراتب : 2500 دينار", "salary", "2500 دينار"),
    ("N° de transaction : TRX-20931-B", "transaction", "TRX-20931-B"),
    # work, health, administration
    ("Client : Example Person", "client", "Example Person"),
    ("Kundennummer: 4711-0815", "customer_id", "4711-0815"),
    ("Matricule : 20417", "employee_id", "20417"),
    ("Code fournisseur : F-00412", "supplier_id", "F-00412"),
    ("Diagnostic : asthme sévère", "diagnosis", "asthme sévère"),
    ("Befund: Verdacht auf Bronchitis", "diagnosis", "Verdacht auf Bronchitis"),
    ("N° dossier médical : 448210", "patient_id", "448210"),
    ("Versichertennummer: A123456780", "insurance_id", "A123456780"),
    ("التشخيص : داء السكري", "diagnosis", "داء السكري"),
    ("Numéro de dossier : 2026/11843", "ticket", "2026/11843"),
]


@pytest.mark.parametrize(("text", "entity", "value"), CASES)
def test_label_and_value(text, entity, value):
    assert (entity, value) in found(text)


QUIET = [
    "Password manager   Bitwarden7", "error code: 50012", "code erreur : 50012", "Code   Article\n50012   Vis", "DATABASE_URL\nGITHUB_TOKEN\nIBAN", "client = OpenAI(api)", "DATABASE_URL=postgres://localhost:5432/shop", "API KEY   =   =   process.env.API_KEY;\nconsole   log42(abcDef9)", "API key: expires in 2026 on Monday", "resetpassword required", "--token $TOKEN --password", "PASSWORD-PROTECTED", "password-reset2024", "Lieu de naissance   obligatoire", "mdp oublié   cliquez", "Tests pass:   14 of 20",
    "Password must be: at least 8 characters", "Forgot password?\nSign in", "Mot de passe oublié ?", "Password\nShow", "Passwort vergessen",
    "API key: required", "Token: expired", "secret: ${SECRET}", "Password   Description\nstatus     text", "Session   Closed",
    "Your new password", "Commande n° 09612345", "Total : 12345678", "Référence 12345678", "Facture : 2026-11843",
    "The card was lost in 2024", "Name: config.json", "PIN the message", "Contact us", "Client side rendering", "Address: 0x7ffd21",
    "Account settings", "Compte créé", "Mobile first design 2024", "Salary survey", "Version 12345678", "Nom du fichier : rapport final",
    "Datum: 12.04.2026", "Permis de construire", "In the passport office", "RIB", "CIN",
]


@pytest.mark.parametrize("text", QUIET)
def test_ordinary_text_is_left_alone(text):
    assert found(text) == []


TABLES = [
    "Nom            CIN        Téléphone\nAmina Jlassi   09612345   20 123 456\nOmar Zribi     07451236   98 765 432",
    "CIN            Passeport\n09612345       A123456\n\nSalaire        Matricule\n2 500 TND      20417",
    "Nom            Amina Jlassi\nMot de passe   Jasmin77\nCIN            09612345",
]


def test_table_and_form_grid():
    hits = found(TABLES[0])
    assert [v for e, v in hits if e == "phone"] == ["20 123 456", "98 765 432"]
    assert [v for e, v in hits if e == "tn_cin"] == ["09612345", "07451236"]
    assert {v for _, v in found(TABLES[1])} == {"09612345", "A123456", "2 500 TND", "20417"}
    assert found(TABLES[2]) == [("last_name", "Amina Jlassi"), ("password", "Jasmin77"), ("tn_cin", "09612345")]


def test_numbers_without_their_label_stay_quiet():
    assert found("09612345\n20123456\n12345678901234567890") == []


def test_check_digits_change_the_evidence():
    def span(text):
        return fields.detect(document_from_text(text))[0]

    good, bad = span(f"RIB : {rib()}"), span(f"RIB : {rib()[:-1]}{(int(rib()[-1]) + 1) % 10}")
    assert good.kind is K.CHECKSUM and good.confidence > 0.95 and good.category is C.BANK_ACCOUNT
    assert bad.kind is K.CONTEXT and bad.confidence <= 0.7 and "do not match" in bad.explanation
    assert span("CIN : 09612345").kind is K.PATTERN and span("CIN : 0961234").kind is K.CONTEXT
    assert "mot de passe" in span("Mot de passe : Jasmin77").explanation and "Jasmin77" not in span("Mot de passe : Jasmin77").explanation


def test_country_choice_switches_a_format_off():
    assert found("CIN : 09612345", ["FR"]) == [] and found("CIN : 09612345", ["TN", "FR"])


def test_official_formats():
    assert check.rib_ok("10006035183598478831")  # example of the IBAN registry
    assert not check.rib_ok("10006035183598478832") and check.rib_ok("123") is None
    assert check.rib_ok("20041010050500013M02606")
    assert check.french_tax_ok("3023217600053") and not check.french_tax_ok("3023217600054")
    assert check.german_tax_ok("36574261809") and not check.german_tax_ok("36574261890") and not check.german_tax_ok("36554266806")
    assert check.german_pension_ok("04 200843 F 651") and not check.german_pension_ok("04 200843 F 652")
    assert check.bic_ok("COBADEFFXXX") and not check.bic_ok("PASSWORD")
    assert check.IBAN_LENGTHS["TN"] == 24 and len(check.IBAN_LENGTHS) > 80


def test_registry_is_complete():
    for entity in fields.ENTITIES.values():
        assert entity.value in fields.SHAPES or entity.value in ("secret", "secret_strict", "key", "none"), entity.id
        assert entity.title and (entity.category is None) == (entity.id == "other")
    for language in ("en", "fr", "de", "ar"):
        assert sum(language in v["labels"] for v in fields._SPEC.values()) > 25, language


def test_long_and_hostile_text_stays_fast():
    import time

    for text in ("password " * 6000, "CIN : " * 8000, "a " * 25_000, "nom et prénom " * 4000, "رقم " * 10_000, "1 " * 25_000, "Adresse : " + "x" * 50_000):
        t0 = time.perf_counter()
        found(text)
        assert time.perf_counter() - t0 < 5, text[:12]


def test_colon_misread_after_an_arabic_label():
    """OCR gives the colon as a lone character, in the cell of the label or in its own."""
    for text in ("M651105   رقم جواز السفر 2", "M651105   2   رقم جواز السفر"):
        doc = document_from_text(text)
        doc = TextDocument(text, [replace(s, rtl="رقم" in text[s.start : s.end]) for s in doc.segments])
        assert [text[s.start : s.end] for s in fields.detect(doc)] == ["M651105"]


def test_own_labels():
    doc = document_from_text("Badge no. : Q-77\nLocker   12B")
    assert [doc.text[s.start : s.end] for s in fields.detect(doc, names=["badge no"])] == ["Q-77"]
