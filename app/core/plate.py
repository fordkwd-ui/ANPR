import re

STANDARD_PLATE_REGEX = re.compile(r"^[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{4}$")

BH_SERIES_REGEX = re.compile(r"^\d{2}BH\d{4}[A-Z]{1,2}$")

CONFUSION_MAP_LETTERS = {
    "0": "O",
    "1": "I",
    "2": "Z",
    "3": "E",
    "4": "A",
    "5": "S",
    "6": "G",
    "7": "T",
    "8": "B",
    "9": "P",
}

CONFUSION_MAP_DIGITS = {
    "O": "0",
    "D": "0",
    "Q": "0",
    "I": "1",
    "L": "1",
    "J": "1",
    "Z": "2",
    "E": "3",
    "A": "4",
    "S": "5",
    "G": "6",
    "B": "8",
    "T": "7",
    "Y": "7",
    "P": "9",
}

STATE_FIXES = {
    "C6": "CG",
    "CO": "CG",
    "CQ": "CG",
    "C0": "CG",
    "0G": "CG",
    "OG": "CG",
    "D1": "DL",
    "DO": "DL",
    "DI": "DL",
    "0L": "DL",
    "OL": "DL",
    "M8": "MH",
    "MR": "MH",
    "MO": "MP",
    "M0": "MP",
    "K4": "KA",
    "KO": "KA",
    "K0": "KA",
    "U0": "UP",
    "UD": "UP",
    "T1": "TN",
    "G3": "GJ",
    "R3": "RJ",
    "H1": "HR",
    "HA": "HR",
    "W8": "WB",
    "B8": "BR",
    "OD": "OD",
    "0D": "OD",
    "OR": "OD",
    "PB": "PB",
    "CH": "CH",
    "JK": "JK",
    "UK": "UK",
}

VALID_INDIAN_STATE_CODES = {
    "AP",
    "AR",
    "AS",
    "BR",
    "CG",
    "GA",
    "GJ",
    "HR",
    "HP",
    "JH",
    "KA",
    "KL",
    "MP",
    "MH",
    "MN",
    "ML",
    "MZ",
    "NL",
    "OD",
    "PB",
    "RJ",
    "SK",
    "TN",
    "TS",
    "TR",
    "UP",
    "UK",
    "WB",
    "AN",
    "CH",
    "DH",
    "DL",
    "JK",
    "LA",
    "LD",
    "PY",
    "OR",
    "UA",
    "DD",
    "DN",
}

def normalize_plate(plate_raw: str) -> str:
    if not plate_raw:
        return ""
    normalized = re.sub(r"[\s\-\.=#_:;]+", "", plate_raw).upper()
    return normalized

def validate_plate(normalized: str) -> bool:
    if not normalized:
        return False
    if BH_SERIES_REGEX.match(normalized):
        return True
    if STANDARD_PLATE_REGEX.match(normalized):
        state_code = normalized[:2]
        if state_code in VALID_INDIAN_STATE_CODES:
            return True
    return False

def fix_optical_plate_confusion(raw_text: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", raw_text.upper())
    n = len(cleaned)
    if n < 8 or n > 11:
        return cleaned

    chars = list(cleaned)

    if n >= 4 and "".join(chars[2:4]) == "BH":
        for i in [0, 1]:
            if chars[i] in CONFUSION_MAP_DIGITS:
                chars[i] = CONFUSION_MAP_DIGITS[chars[i]]
        for i in range(4, min(8, n)):
            if chars[i] in CONFUSION_MAP_DIGITS:
                chars[i] = CONFUSION_MAP_DIGITS[chars[i]]
        for i in range(min(8, n), n):
            if chars[i] in CONFUSION_MAP_LETTERS:
                chars[i] = CONFUSION_MAP_LETTERS[chars[i]]
        return "".join(chars)

    for i in [0, 1]:
        if chars[i] in CONFUSION_MAP_LETTERS:
            chars[i] = CONFUSION_MAP_LETTERS[chars[i]]
    st = "".join(chars[:2])
    if st in STATE_FIXES:
        chars[0], chars[1] = STATE_FIXES[st][0], STATE_FIXES[st][1]

    for i in range(n - 4, n):
        if chars[i] in CONFUSION_MAP_DIGITS:
            chars[i] = CONFUSION_MAP_DIGITS[chars[i]]

    if n == 8:
        if chars[2] in CONFUSION_MAP_DIGITS:
            chars[2] = CONFUSION_MAP_DIGITS[chars[2]]
        if chars[3] in CONFUSION_MAP_LETTERS:
            chars[3] = CONFUSION_MAP_LETTERS[chars[3]]
    elif n == 9:
        if chars[2] in CONFUSION_MAP_DIGITS:
            chars[2] = CONFUSION_MAP_DIGITS[chars[2]]
        if chars[2] == "0" and chars[3] in ("Z", "T", "Y", "7"):
            chars[3] = "7"
        elif chars[3] in CONFUSION_MAP_DIGITS:
            chars[3] = CONFUSION_MAP_DIGITS[chars[3]]
        if chars[4] in CONFUSION_MAP_LETTERS:
            chars[4] = CONFUSION_MAP_LETTERS[chars[4]]
    elif n == 10:
        if chars[2] in CONFUSION_MAP_DIGITS:
            chars[2] = CONFUSION_MAP_DIGITS[chars[2]]
        if chars[2] == "0" and chars[3] in ("Z", "T", "Y", "7"):
            chars[3] = "7"
        elif chars[3] in CONFUSION_MAP_DIGITS:
            chars[3] = CONFUSION_MAP_DIGITS[chars[3]]

        if chars[4] in CONFUSION_MAP_LETTERS:
            chars[4] = CONFUSION_MAP_LETTERS[chars[4]]
        if chars[5] in ("0", "O"):
            chars[5] = "U"
        elif chars[5] in CONFUSION_MAP_LETTERS:
            chars[5] = CONFUSION_MAP_LETTERS[chars[5]]

    return "".join(chars)

fix_plate_chars = fix_optical_plate_confusion
