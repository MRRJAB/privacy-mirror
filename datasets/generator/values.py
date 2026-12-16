"""Synthetic values. Everything is invented: reserved domains, documentation ranges, computed checksums.

The development and test splits draw from disjoint pools, so that a detector cannot succeed by knowing the values.
"""

from __future__ import annotations

import base64
import json
import random
import string

POOLS = {
    "dev": {
        "first": ["Sarah", "Julien", "Amira", "Tomasz", "Priya", "Lukas", "Ingrid", "Mateo", "Chidi", "Hélène"],
        "last": ["Martin", "Besson", "Kowalski", "Raman", "Lindqvist", "Okafor", "Herrera", "Dupré", "Vogel", "Haddad"],
        "org": ["Norvik Maritime", "Alderon Foods", "Bluepeak Energy", "Castellan Group"],
        "project": ["Bluebird", "Northlight", "Osprey"],
        "domain": ["example.com", "example.org"],
        "diagnosis": ["Type 2 diabetes", "Chronic migraine", "Iron deficiency anemia"],
        "drug": ["Metformin 500 mg", "Sumatriptan 50 mg", "Ferrous sulfate 325 mg"],
        "street": ["Maple Street", "Harbor Road", "Linden Avenue"], "city": ["Springfield", "Brookhaven"],
        "rue": ["rue des Lilas", "avenue de la Gare"], "ville": ["Lyon", "Nantes"],
        "strasse": ["Gartenstraße", "Bahnhofstraße"], "stadt": ["Köln", "Bremen"], "iban": ["FR", "DE"],
    },
    "test": {
        "first": ["Nathan", "Beatriz", "Yusuf", "Freya", "Kenji", "Olivia", "Ravi", "Margot", "Soren", "Leïla"],
        "last": ["Whitfield", "Carvalho", "Demir", "Nygaard", "Nakamura", "Bennett", "Iyer", "Lefort", "Maes", "Trabelsi"],
        "org": ["Harrow & Finch", "Solvane Pharma", "Quillon Logistics", "Meridian Textiles"],
        "project": ["Redwood", "Falconer", "Silverline"],
        "domain": ["example.net", "example.edu"],
        "diagnosis": ["Moderate asthma", "Seasonal depression", "Stage 1 hypertension"],
        "drug": ["Salbutamol 100 mcg", "Sertraline 25 mg", "Lisinopril 10 mg"],
        "street": ["Chestnut Lane", "Mill Road", "Orchard Drive"], "city": ["Fairview", "Riverton"],
        "rue": ["rue du Moulin", "boulevard Voltaire"], "ville": ["Lille", "Rennes"],
        "strasse": ["Schulstraße", "Lindenallee"], "stadt": ["Leipzig", "Mainz"], "iban": ["ES", "NL"],
    },
}


class Values:
    def __init__(self, rng: random.Random, split: str):
        self.r, self.pool = rng, POOLS[split]
        self._person: tuple[str, str] | None = None

    def pick(self, key: str) -> str:
        return self.r.choice(self.pool[key])

    def chars(self, n: int, alphabet: str = string.ascii_letters + string.digits) -> str:
        return "".join(self.r.choice(alphabet) for _ in range(n))

    def digits(self, n: int) -> str:
        return str(self.r.randint(1, 9)) + self.chars(n - 1, string.digits)

    # Each method returns (category, text).
    def name(self):
        self._person = (self.pick("first"), self.pick("last"))
        return "PERSON_NAME", " ".join(self._person)

    def email(self):
        f, la = self._person or (self.pick("first"), self.pick("last"))
        plain = f"{f}.{la}".lower().translate(str.maketrans("éèïü", "eeiu"))
        return "EMAIL", f"{plain}@{self.pick('domain')}"

    def role_email(self):
        return "EMAIL", f"{self.r.choice(['support', 'info', 'contact'])}@{self.pick('domain')}"

    def phone(self):
        r = self.r
        return "PHONE", r.choice([
            f"+33 6 {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)}",
            f"({r.randint(201, 989)}) 555-0{r.randint(100, 199)}",
            f"+44 20 7946 0{r.randint(100, 999)}"])

    def iban(self):
        country = self.pick("iban")
        bban = {"FR": lambda: self.digits(23), "DE": lambda: self.digits(18), "ES": lambda: self.digits(20),
                "NL": lambda: "INGB" + self.digits(10)}[country]()
        number = int("".join(str(int(c, 36)) for c in bban + country + "00"))
        full = f"{country}{98 - number % 97:02d}{bban}"
        return "IBAN", " ".join(full[i : i + 4] for i in range(0, len(full), 4))

    def bic(self):
        return "BIC", self.chars(4, string.ascii_uppercase) + self.r.choice(["FRPP", "DEFF", "ESMM", "NL2A"])

    def card(self):
        body = "4" + self.digits(14)
        total = sum(sum(divmod(int(d) * (2 if i % 2 == 0 else 1), 10)) for i, d in enumerate(reversed(body)))
        full = body + str(-total % 10)
        return "CREDIT_CARD", " ".join(full[i : i + 4] for i in range(0, 16, 4))

    def cvv(self):
        return "CREDIT_CARD", self.digits(3)

    def account(self):
        return "BANK_ACCOUNT", self.digits(10)

    def salary(self):
        return "SALARY", f"{self.r.randint(38, 145)},{self.r.randint(0, 9)}00 EUR"

    def amount(self):
        return "FINANCIAL_AMOUNT", f"{self.r.randint(2, 950)},{self.r.randint(100, 999)}.{self.r.randint(10, 99)} EUR"

    def dob(self):
        return "DATE_OF_BIRTH", f"{self.r.randint(10, 28)}/{self.r.randint(10, 12)}/{self.r.randint(1950, 2002)}"

    def passport(self):
        return "ID_NUMBER", self.digits(2) + self.chars(2, "BCFHK") + self.digits(5)

    def ssn(self):
        return "ID_NUMBER", f"{self.r.randint(101, 665)}-{self.r.randint(11, 99)}-{self.r.randint(1001, 9999)}"

    def patient_id(self):
        return "MEDICAL", f"P-{self.digits(6)}"

    def diagnosis(self):
        return "MEDICAL", self.pick("diagnosis")

    def drug(self):
        return "MEDICAL", self.pick("drug")

    def address(self):
        return "ADDRESS", f"{self.r.randint(3, 980)} {self.pick('street')}, {self.pick('city')} {self.digits(5)}"

    def adresse(self):
        return "ADDRESS", f"{self.r.randint(3, 180)} {self.pick('rue')}, {self.digits(5)} {self.pick('ville')}"

    def anschrift(self):
        return "ADDRESS", f"{self.pick('strasse')} {self.r.randint(3, 120)}, {self.digits(5)} {self.pick('stadt')}"

    def plate(self):
        a = "ABCDEFGHJKLMNPQRSTVWXYZ"
        return "LICENSE_PLATE", f"{self.chars(2, a)}-{self.digits(3)}-{self.chars(2, a)}"

    def client(self):
        return "CLIENT_NAME", self.pick("org")

    def project(self):
        return "PROJECT_NAME", self.pick("project")

    def github(self):
        return "ACCESS_TOKEN", "gh" + "p_" + self.chars(36)

    def slack(self):
        return "ACCESS_TOKEN", "xo" + "xb-" + self.digits(12) + "-" + self.chars(24)

    def aws_id(self):
        return "API_KEY", "AK" + "IA" + self.chars(16, string.ascii_uppercase + "234567")

    def aws_secret(self):
        return "API_KEY", self.chars(40)

    def stripe(self):
        return "API_KEY", "sk" + "_live_" + self.chars(24)

    def ai_key(self):
        return "API_KEY", "s" + "k-proj-" + self.chars(40)

    def jwt(self):
        def part(obj):
            return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

        return "JWT", f"{part({'alg': 'HS256'})}.{part({'sub': self.digits(8)})}.{self.chars(32)}"

    def password(self):
        words = ["Orchid", "Copper", "Falcon", "Saffron", "Glacier", "Pepper"]
        return "PASSWORD", self.r.choice(words) + self.r.choice("!#%&") + self.digits(4)

    def db_url(self):
        return ("CONNECTION_STRING", f"{self.r.choice(['postgres', 'mysql', 'mongodb'])}" + "://app:"
                + self.chars(12) + f"@db.{self.pick('domain')}:5432/main")

    def secret_url(self):
        return "SECRET_URL", f"https://files.{self.pick('domain')}/dl?token={self.chars(28)}"

    def private_ip(self):
        return "INTERNAL_HOST", f"10.{self.r.randint(0, 250)}.{self.r.randint(0, 250)}.{self.r.randint(2, 250)}"

    def host(self):
        return "INTERNAL_HOST", f"{self.r.choice(['jenkins', 'vault', 'grafana'])}.corp.internal"

    def session(self):
        return "SESSION_ID", self.chars(26, string.ascii_lowercase + string.digits)

    def marking(self):
        return "CONFIDENTIAL_MARKING", self.r.choice(["CONFIDENTIAL", "INTERNAL USE ONLY"])

    # Look-alikes that must not be reported.
    def uuid(self):
        h = "0123456789abcdef"
        return None, "-".join(self.chars(n, h) for n in (8, 4, 4, 4, 12))

    def sha(self):
        return None, self.chars(40, "0123456789abcdef")

    def order(self):
        return None, f"#{self.digits(6)}"
