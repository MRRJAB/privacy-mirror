"""Severity table and built-in policies. Policies express priorities; they are not a compliance certification."""

from __future__ import annotations

from app.models.schemas import Category as C
from app.models.schemas import Policy
from app.models.schemas import Severity as S

BASE_SEVERITY: dict[C, S] = {
    C.PRIVATE_KEY: S.CRITICAL, C.PASSWORD: S.CRITICAL, C.API_KEY: S.CRITICAL, C.ACCESS_TOKEN: S.CRITICAL,
    C.JWT: S.CRITICAL, C.CONNECTION_STRING: S.CRITICAL, C.SECRET_URL: S.CRITICAL, C.SESSION_ID: S.HIGH,
    C.CREDIT_CARD: S.CRITICAL, C.IBAN: S.HIGH, C.BANK_ACCOUNT: S.HIGH, C.BIC: S.LOW,
    C.SALARY: S.HIGH, C.FINANCIAL_AMOUNT: S.MEDIUM,
    C.ID_NUMBER: S.HIGH, C.DATE_OF_BIRTH: S.MEDIUM, C.ADDRESS: S.MEDIUM, C.PHONE: S.MEDIUM, C.EMAIL: S.MEDIUM,
    C.PERSON_NAME: S.MEDIUM, C.MEDICAL: S.HIGH, C.CLIENT_NAME: S.MEDIUM, C.PROJECT_NAME: S.MEDIUM, C.PERSONAL_DETAIL: S.MEDIUM, C.REFERENCE: S.MEDIUM,
    C.CONFIDENTIAL_MARKING: S.LOW, C.INTERNAL_HOST: S.LOW,
    C.FACE: S.MEDIUM, C.LICENSE_PLATE: S.MEDIUM, C.QR_CODE: S.MEDIUM, C.BARCODE: S.LOW,
    C.CUSTOM_KEYWORD: S.HIGH, C.MANUAL: S.HIGH,
}

BUILTIN_POLICIES: dict[str, Policy] = {
    p.id: p
    for p in [
        Policy(id="default", name="Balanced", builtin=True,
               description="Every detector with neutral priorities. A good starting point."),
        Policy(id="developer", name="Developer", builtin=True,
               description="API keys, tokens, environment variables, internal hosts and login identifiers first.",
               severities={C.INTERNAL_HOST: S.HIGH, C.SESSION_ID: S.CRITICAL, C.EMAIL: S.LOW, C.PERSON_NAME: S.LOW}),
        Policy(id="banking", name="Banking", builtin=True,
               description="IBANs, accounts, transactions and customer information first.",
               severities={C.IBAN: S.CRITICAL, C.BANK_ACCOUNT: S.CRITICAL, C.BIC: S.MEDIUM, C.CLIENT_NAME: S.HIGH,
                           C.FINANCIAL_AMOUNT: S.HIGH, C.PERSON_NAME: S.HIGH}),
        Policy(id="healthcare", name="Healthcare", builtin=True,
               description="Patient identifiers, diagnoses and health documents first.",
               severities={C.MEDICAL: S.CRITICAL, C.PERSON_NAME: S.HIGH, C.DATE_OF_BIRTH: S.HIGH,
                           C.ID_NUMBER: S.CRITICAL}),
        Policy(id="hr", name="Human resources", builtin=True,
               description="Names, salaries, identifiers and personal details first.",
               severities={C.SALARY: S.CRITICAL, C.PERSON_NAME: S.HIGH, C.ID_NUMBER: S.CRITICAL, C.ADDRESS: S.HIGH,
                           C.DATE_OF_BIRTH: S.HIGH, C.PHONE: S.HIGH, C.EMAIL: S.HIGH}),
        Policy(id="social", name="Social media", builtin=True,
               description="Faces, phone numbers, addresses, locations and licence plates first.",
               severities={C.FACE: S.HIGH, C.PHONE: S.HIGH, C.ADDRESS: S.HIGH, C.LICENSE_PLATE: S.HIGH,
                           C.EMAIL: S.HIGH, C.QR_CODE: S.HIGH}),
    ]
}
