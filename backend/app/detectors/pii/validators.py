from __future__ import annotations

import re
from collections import Counter

# ISO 13616: total length for each country of the IBAN registry.
IBAN_LENGTHS = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22, "BH": 22, "BI": 27, "BR": 29, "BY": 28,
    "CH": 21, "CR": 22, "CY": 28, "CZ": 24, "DE": 22, "DJ": 27, "DK": 18, "DO": 28, "EE": 20, "EG": 29, "ES": 24, "FI": 18,
    "FK": 18, "FO": 18, "FR": 27, "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27, "GT": 28, "HN": 28, "HR": 21, "HU": 28,
    "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27, "JO": 30, "KW": 30, "KZ": 20, "LB": 28, "LC": 32, "LI": 21, "LT": 20,
    "LU": 20, "LV": 21, "LY": 25, "MC": 27, "MD": 24, "ME": 22, "MK": 19, "MN": 20, "MR": 27, "MT": 31, "MU": 30, "NI": 28,
    "NL": 18, "NO": 15, "OM": 23, "PK": 24, "PL": 28, "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "RU": 33, "SA": 24,
    "SC": 31, "SD": 18, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "SO": 23, "ST": 25, "SV": 28, "TL": 23, "TN": 24, "TR": 26,
    "UA": 29, "VA": 22, "VG": 24, "XK": 20, "YE": 30,
}


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 12 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def iban_ok(value: str) -> bool:
    iban = re.sub(r"\s", "", value).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", iban):
        return False
    expected = IBAN_LENGTHS.get(iban[:2])
    if expected and len(iban) != expected:
        return False
    return int("".join(str(int(c, 36)) for c in iban[4:] + iban[:4])) % 97 == 1


def nir_ok(value: str) -> bool:
    """French social security number: 13 characters (2A or 2B for Corsica) and a two-digit key."""
    compact = re.sub(r"[^0-9AB]", "", value.upper())
    number = re.sub(r"^(\d{5})2([AB])", lambda m: m.group(1) + ("19" if m.group(2) == "A" else "18"), compact)
    return len(number) == 15 and number.isdigit() and 97 - int(number[:13]) % 97 == int(number[13:])


def rib_ok(value: str) -> bool | None:
    """Bank details: 20 digits in Tunisia, 23 characters in France. None for another length."""
    compact = re.sub(r"[^0-9A-Z]", "", value.upper())
    if len(compact) == 20 and compact.isdigit():
        return int(compact) % 97 == 0  # the key makes the whole number a multiple of 97, hence "TN59" for every IBAN
    if len(compact) == 23 and compact[:10].isdigit() and compact[21:].isdigit():
        letters = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "12345678912345678923456789")
        account = compact[10:21].translate(letters)
        return 97 - (89 * int(compact[:5]) + 15 * int(compact[5:10]) + 3 * int(account)) % 97 == int(compact[21:])
    return None


def french_tax_ok(digits: str) -> bool:
    return len(digits) == 13 and digits[0] in "0123" and int(digits[:10]) % 511 == int(digits[10:])


def german_tax_ok(digits: str) -> bool:
    """Steuer-ID: one digit is repeated two or three times among the first ten, then ISO 7064 mod 11,10."""
    if len(digits) != 11 or digits[0] == "0":
        return False
    repeated = [n for n in Counter(digits[:10]).values() if n > 1]
    if len(repeated) != 1 or repeated[0] > 3:
        return False
    product = 10
    for c in digits[:10]:
        total = (int(c) + product) % 10 or 10
        product = total * 2 % 11
    return (11 - product) % 10 == int(digits[10])


def german_pension_ok(value: str) -> bool:
    """Rentenversicherungsnummer, paragraph 2 of the VKVV: area, birth date, initial, serial number, check digit."""
    m = re.fullmatch(r"(\d{2})(\d{2})(\d{2})(\d{2})([A-Z])(\d{2})(\d)", re.sub(r"\W", "", value.upper()))
    if not m or not 1 <= int(m.group(3)) <= 12 or int(m.group(2)) == 0:
        return False
    digits = "".join(m.groups()[:4]) + f"{ord(m.group(5)) - 64:02d}" + m.group(6)
    total = sum(sum(divmod(int(d) * f, 10)) for d, f in zip(digits, (2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1), strict=True))
    return total % 10 == int(m.group(7))


# ISO 3166 codes, for the fifth and sixth characters of a BIC (ISO 9362).
COUNTRIES = frozenset((
    "AD AE AF AG AI AL AM AO AR AT AU AZ BA BB BD BE BF BG BH BI BJ BM BN BO BR BS BT BW BY BZ CA CD CF CG CH CI CL CM CN CO CR CU CV CY CZ DE DJ DK DM DO "
    "DZ EC EE EG ER ES ET FI FJ FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GT GW GY HK HN HR HT HU ID IE IL IM IN IQ IR IS IT JE JM JO JP KE KG KH KM "
    "KN KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MG MK ML MM MN MO MQ MR MT MU MV MW MX MY MZ NA NC NE NG NI NL NO NP NZ OM PA PE PF PG PH PK "
    "PL PS PT PY QA RE RO RS RU RW SA SC SD SE SG SI SK SL SM SN SO SR SS ST SV SY TC TD TG TH TJ TL TM TN TR TT TW TZ UA UG US UY UZ VA VC VE VG VN XK YE ZA ZM ZW"
).split())


def bic_ok(value: str) -> bool:
    compact = value.replace(" ", "")
    return re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", compact) is not None and compact[4:6] in COUNTRIES


def verify(name: str, value: str) -> bool | None:
    """Check digits of a labelled value. None when the value has no known check digit: that is not an error."""
    compact = re.sub(r"[^0-9A-Za-z]", "", value).upper()
    digits = compact if compact.isdigit() else ""
    if name == "rib":
        return rib_ok(value)
    if name == "iban":
        return iban_ok(value) if re.match(r"[A-Z]{2}\d{2}", compact) else rib_ok(value)
    if name == "card":
        return luhn_ok(digits) if 12 <= len(digits) <= 19 else None
    if name == "bic":
        return None if bic_ok(value) else False
    if name == "social":
        if re.fullmatch(r"[12]\d{4}(?:\d{2}|2[AB])\d{8}", compact):
            return nir_ok(value)
        return german_pension_ok(value) if re.fullmatch(r"\d{8}[A-Z]\d{3}", compact) else None
    if name == "tax":
        return french_tax_ok(digits) if len(digits) == 13 else german_tax_ok(digits) if len(digits) == 11 else None
    raise ValueError(name)
