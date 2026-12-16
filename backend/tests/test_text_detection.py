from __future__ import annotations

import itertools

import pytest

from app.detectors.contextual import rules
from app.detectors.document import document_from_text
from app.detectors.pii import ner
from app.detectors.pii import patterns as pii
from app.detectors.pii.validators import iban_ok, luhn_ok, nir_ok
from app.detectors.secrets import patterns as secrets
from app.engines.detection.fusion import merge_spans
from app.engines.detection.text_engine import Pipeline, detect_text
from app.models.schemas import Category as C
from app.models.schemas import Policy, Severity
from app.policies.builtin import BUILTIN_POLICIES
from tests.conftest import Fake

RULES_ONLY = Pipeline(ner=False, context=True)


def found(text, policy=BUILTIN_POLICIES["default"], pipeline=RULES_ONLY):
    doc = document_from_text(text)
    judged, _ = detect_text(doc, policy, pipeline, [])
    return [(j.span.category, text[j.span.start : j.span.end], j.severity) for j in judged]


def categories(text, **kw):
    return {c for c, _, _ in found(text, **kw)}


def test_validators():
    assert luhn_ok(Fake.CARD) and not luhn_ok("4242 4242 4242 4241") and not luhn_ok("0000 0000 0000 0000")
    assert iban_ok(Fake.IBAN) and iban_ok(Fake.IBAN_DE) and not iban_ok(Fake.IBAN[:-1] + "0") and not iban_ok("FR76 12")
    assert nir_ok("1 85 05 78 006 084 91") == (97 - 1850578006084 % 97 == 91)


@pytest.mark.parametrize(("text", "category", "value"), [
    (f"token {Fake.GITHUB}", C.ACCESS_TOKEN, Fake.GITHUB),
    (f"id={Fake.AWS_ID}", C.API_KEY, Fake.AWS_ID),
    (f"AWS_SECRET_ACCESS_KEY={Fake.AWS_SECRET}", C.API_KEY, Fake.AWS_SECRET),
    (f'stripe.api_key = "{Fake.STRIPE}"', C.API_KEY, Fake.STRIPE),
    (f"OPENAI_API_KEY={Fake.OPENAI}", C.API_KEY, Fake.OPENAI),
    (f"session {Fake.JWT}", C.JWT, Fake.JWT),
    (f"slack: {Fake.SLACK}", C.ACCESS_TOKEN, Fake.SLACK),
    (f"DATABASE_URL={Fake.DB}", C.CONNECTION_STRING, Fake.DB),
    (f"Password: {Fake.PASSWORD}", C.PASSWORD, Fake.PASSWORD),
    (f"mot de passe : {Fake.PASSWORD}", C.PASSWORD, Fake.PASSWORD),
    (f"API T0KEN={Fake.OPENAI[8:]}", C.ACCESS_TOKEN, Fake.OPENAI[8:]),  # OCR read O as 0
    ("host 10.20.30.40 up", C.INTERNAL_HOST, "10.20.30.40"),
    ("http://jenkins.corp:8080/job", C.INTERNAL_HOST, "http://jenkins.corp:8080/job"),
    (f"IBAN {Fake.IBAN} EUR", C.IBAN, Fake.IBAN),
    (f"card {Fake.CARD}", C.CREDIT_CARD, Fake.CARD),
    ("write to lea.b@example.org today", C.EMAIL, "lea.b@example.org"),
    ("call +33 6 12 34 56 78 now", C.PHONE, "+33 6 12 34 56 78"),
    ("call (415) 555-0132 now", C.PHONE, "(415) 555-0132"),
    ("DOB: 04/11/1987", C.DATE_OF_BIRTH, "04/11/1987"),
    ("née le 3 mars 1990 à Tours", C.DATE_OF_BIRTH, "3 mars 1990"),
    ("SSN 219-09-9999", C.ID_NUMBER, "219-09-9999"),
    ("BIC: AGRIFRPP882", C.BIC, "AGRIFRPP882"),
    ("12 rue des Lilas, 75011 Paris", C.ADDRESS, "12 rue des Lilas, 75011 Paris"),
    ("plate AB-123-CD", C.LICENSE_PLATE, "AB-123-CD"),
    ("Annual salary: 72,000 EUR", C.SALARY, "72,000 EUR"),
    ("Diagnosis: Type 2 diabetes", C.MEDICAL, "Type 2 diabetes"),
    ("STRICTLY CONFIDENTIAL draft", C.CONFIDENTIAL_MARKING, "STRICTLY CONFIDENTIAL"),
])
def test_detects(text, category, value):
    assert (category, value) in [(c, v) for c, v, _ in found(text)]


@pytest.mark.parametrize("text", [
    "Order total: 3 items, 42 reviews",
    "version 2.14.3 build 20240511",
    "commit 9fceb02d0ae598e95dc970b74767f19372d61af8",
    "API_KEY=${API_KEY}",
    'password = os.environ["DB_PASSWORD"]',
    "token: expires every hour after login",
    "Password must contain 8 characters",
    "Meeting at 10:30 in room 204",
    "uuid 123e4567-e89b-12d3-a456-426614174000",
    "The project was a success and the balance is good.",
    "listen on 127.0.0.1:8080",
    "public DNS 8.8.8.8",
    "card 1234 5678 9012 3456",  # fails Luhn and the bare word is not a card label
])
def test_ignores(text):
    assert found(text) == []


def test_empty_assignment_does_not_capture_the_next_line():
    assert categories("AWS_SECRET_KEY=\nGITHUB_TOKEN=\nDEBUG=true") == set()


def test_two_secrets_on_neighbouring_lines_stay_separate():
    hits = found(f"AWS_SECRET_KEY={Fake.AWS_SECRET}\nGITHUB_TOKEN={Fake.GITHUB}")
    assert [v for _, v, _ in hits] == [Fake.AWS_SECRET, Fake.GITHUB]


def test_private_key_block_complete_and_cropped():
    begin, end = "-----BEGIN RSA " + "PRIVATE KEY-----", "-----END RSA " + "PRIVATE KEY-----"
    body = "MIIEpAIBAAKCAQEA1c7w9\nQz8Lm20xVbNc73RtYwEaS"
    for text in (f"{begin}\n{body}\n{end}\nafter", f"{begin}\n{body}\nsome other words"):
        [(category, value, severity)] = found(text)
        assert category is C.PRIVATE_KEY and severity is Severity.CRITICAL
        assert "EaS" in value and "other" not in value and "after" not in value


def test_wrapped_token_is_followed():
    text = f"{Fake.GITHUB}\nQz8Lm20xVbNc73\nnext line here"
    assert found(text)[0][1].endswith("Qz8Lm20xVbNc73")


def test_columns_in_plain_text_and_tabs():
    table = "Name           Department   Salary\nIria Vantongeren   Finance      61,500 EUR\nOtso Kallio    Sales        58,200 EUR"
    hits = found(table)
    assert [v for c, v, _ in hits if c is C.SALARY] == ["61,500 EUR", "58,200 EUR"]
    assert "Otso Kallio" in [v for _, v, _ in hits]
    assert C.SALARY in categories("Name\tSalary\nA\t61,500 EUR")


def test_number_is_not_a_salary_without_context():
    assert C.SALARY not in categories("Visitors: 61,500\nDownloads 72,000")


def test_context_changes_severity():
    by_value = {v: s for _, v, s in found("Contact support@example.com")}
    assert by_value["support@example.com"] is Severity.LOW
    hr = "Employee file - payroll\nSalary: 52,000 EUR\nlea.b@example.org"
    assert {v: s for _, v, s in found(hr)}["lea.b@example.org"] is Severity.HIGH


def test_credentials_are_never_downgraded_by_context():
    for name in BUILTIN_POLICIES:
        hits = found(f"Password: {Fake.PASSWORD}", policy=BUILTIN_POLICIES[name])
        assert hits[0][2] is Severity.CRITICAL


def test_value_is_propagated_without_its_label():
    hits = found("Client: Norvik Maritime\nInvoice for Norvik Maritime is due")
    assert [v for _, v, _ in hits].count("Norvik Maritime") == 2


def test_custom_policy():
    p = Policy(id="mine", name="Mine", keywords=["Bluebird"], internal_domains=["acme.example"],
               disabled_categories=[C.EMAIL], severities={C.CUSTOM_KEYWORD: Severity.CRITICAL})
    hits = found("bluebird ships at https://wiki.acme.example/x and a.b@example.org", policy=p)
    assert {(c, s) for c, _, s in hits} == {(C.CUSTOM_KEYWORD, Severity.CRITICAL), (C.INTERNAL_HOST, Severity.LOW)}


def test_merge_never_uncovers_characters():
    doc = document_from_text(f"DATABASE_URL={Fake.DB} password={Fake.PASSWORD} {Fake.IBAN}")
    spans = pii.detect(doc) + secrets.detect(doc) + rules.detect(doc)
    before = {i for s in spans for i in range(s.start, s.end)}
    merged = merge_spans(spans)
    assert {i for s in merged for i in range(s.start, s.end)} == before
    assert all(a.end <= b.start for a, b in itertools.pairwise(merged))


def test_document_domain_needs_two_cues():
    assert rules.classify(document_from_text("one patient reader")).domain == "general"
    assert rules.classify(document_from_text("Patient file, diagnosis, blood type")).domain == "healthcare"


def test_pathological_input_is_fast():
    import time

    for text in ("a" * 50_000, "1 " * 25_000, "A1 " * 15_000, "key=" * 10_000, "a.b@" * 10_000, " " * 50_000):
        t0 = time.perf_counter()
        found(text)
        assert time.perf_counter() - t0 < 5, text[:8]


def test_value_cut_at_the_edge_of_the_window():
    """The line is full and the rest is short: "...@db.exampl" goes on below. A shorter line above, or an assignment, does not."""
    url = "postgres" + "://app:" + "Pike52eaRJ" + "@db.exampl"
    doc = document_from_text(f"DATABASE_URL={url}\ne.net:3306/shop\nnpm run deploy")
    assert any(doc.text[s.start : s.end].endswith("/shop") for s in secrets.detect(doc))
    doc = document_from_text(f"DATABASE_URL={url}\nPORT=8080")
    assert not any("PORT" in doc.text[s.start : s.end] for s in secrets.detect(doc))


@pytest.mark.parametrize("text", ["From: Joaquin Nakagawa <j.n@example.net>", "Kind regards,\nJoaquin Nakagawa", "Mit freundlichen Grüßen\nJoaquin Nakagawa"])
def test_name_in_a_message(text):
    doc = document_from_text(text)
    assert "Joaquin Nakagawa" in [doc.text[s.start : s.end] for s in ner.detect(doc) if s.source == "name_rules"]
