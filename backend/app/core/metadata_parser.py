import re
from datetime import datetime


DOCUMENT_KEYWORDS = {
    "Invoice": ["invoice", "rechnung", "tax invoice", "commercial invoice"],
    "PurchaseOrder": ["purchase order", "po number", "po no", "bestellung", "auftrag"],
    "Quotation": ["quotation", "quote", "angebot"],
    "DeliveryNote": ["delivery note", "delivery challan", "lieferschein"],
    "TechnicalDrawing": ["drawing", "technical drawing", "zeichnung", "part drawing"],
    "InspectionReport": ["inspection report", "quality report", "prüfbericht", "pruefbericht"],
    "Specification": ["specification", "spec sheet", "spezifikation", "datenblatt"],
    "Contract": ["contract", "agreement", "vertrag"],
    "Manual": ["manual", "protocol", "instructions", "anleitung"],
}


REFERENCE_PATTERNS = [
    r"\b(?:invoice|rechnung)\s*(?:no\.?|number|nr\.?)?\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
    r"\b(?:po|purchase order|bestellung)\s*(?:no\.?|number|nr\.?)?\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
    r"\b(?:quotation|quote|angebot)\s*(?:no\.?|number|nr\.?)?\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
    r"\b(?:drawing|zeichnung)\s*(?:no\.?|number|nr\.?)?\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
    r"\b(?:part|artikel|item)\s*(?:no\.?|number|nr\.?)?\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
    r"\b(?:product code|material no\.?|mat\. no\.?|material number)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,})\b",
]


DATE_PATTERNS = [
    r"\b(\d{4}[-\/.]\d{1,2}[-\/.]\d{1,2})\b",
    r"\b(\d{1,2}[-\/.]\d{1,2}[-\/.]\d{4})\b",
    r"\b(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\b",
]


COMPANY_PATTERNS = [
    r"\b([A-Z][A-Za-z0-9&.,\- ]{2,60}\s(?:GmbH|AG|KG|Ltd|Limited|Pvt Ltd|Pvt\. Ltd\.|LLC|Inc|Corporation|Company))\b",
    r"\b([A-Z][A-Za-z0-9&.,\- ]{2,60}\s(?:Automation|Industries|Manufacturing|Technologies|Laboratories|Systems|Solutions))\b",
]


NOISE_WORDS = [
    "registered office",
    "customer care",
    "phone",
    "fax",
    "email",
    "website",
    "www",
    "page",
    "road",
    "plot",
    "industrial area",
]


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[^\S\r\n]+", " ", text)
    return text.strip()


def is_valid_reference(value: str) -> bool:
    if not value:
        return False

    value = value.strip()

    if len(value) < 4:
        return False

    if not re.search(r"\d", value):
        return False

    if re.search(r"^[a-z]+$", value):
        return False

    return True


def detect_document_type(text: str) -> tuple[str, float]:
    lower_text = text.lower()
    best_type = "UnknownDocument"
    best_score = 0

    for doc_type, keywords in DOCUMENT_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in lower_text)
        if score > best_score:
            best_score = score
            best_type = doc_type

    if best_score == 0:
        return best_type, 0.0

    confidence = min(0.35 + (best_score * 0.15), 0.9)
    return best_type, confidence


def extract_reference_id(text: str) -> tuple[str, float]:
    for pattern in REFERENCE_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip().replace(" ", "")
            if is_valid_reference(value):
                return value, 0.85

    fallback = re.search(r"\b[A-Z]{2,8}[-\/]?\d{3,}[A-Z0-9\-\/]*\b", text)
    if fallback and is_valid_reference(fallback.group(0)):
        return fallback.group(0), 0.45

    return "UNKNOWN", 0.0


def normalize_date(date_text: str) -> str | None:
    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%d %B %Y",
        "%d %b %Y",
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(date_text.strip(), fmt)

            if parsed.year < 1990 or parsed.year > 2100:
                return None

            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


def extract_date(text: str) -> tuple[str, float]:
    for pattern in DATE_PATTERNS:
        matches = re.findall(pattern, text, flags=re.IGNORECASE)

        for value in matches:
            normalized = normalize_date(value)
            if normalized:
                return normalized, 0.75

    return "UNKNOWN-DATE", 0.0


def extract_company_name(text: str) -> tuple[str, float]:
    for pattern in COMPANY_PATTERNS:
        match = re.search(pattern, text)
        if match:
            company = match.group(1).strip()
            company = re.sub(r"\s+", " ", company)
            return company, 0.75

    return "UNKNOWN-COMPANY", 0.0


def extract_title(text: str) -> tuple[str, float]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines[:30]:
        lower_line = line.lower()

        if any(noise in lower_line for noise in NOISE_WORDS):
            continue

        if len(line) < 12 or len(line) > 90:
            continue

        if re.search(r"\d{4,}", line):
            continue

        cleaned = re.sub(r"[^A-Za-z0-9\s\-()]", "", line)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        if len(cleaned) < 12:
            continue

        word_count = len(cleaned.split())

        if word_count < 2:
            continue

        alpha_chars = sum(char.isalpha() for char in cleaned)
        total_chars = len(cleaned)

        if total_chars == 0:
            continue

        alpha_ratio = alpha_chars / total_chars

        if alpha_ratio < 0.65:
            continue

        if cleaned.isupper() and len(cleaned) < 20:
            continue

        return cleaned.title().replace(" ", ""), 0.35

    return "UNKNOWN-TITLE", 0.0


def parse_metadata(text: str) -> dict:
    cleaned = clean_text(text)

    document_type, doc_conf = detect_document_type(cleaned)
    company_name, company_conf = extract_company_name(cleaned)
    reference_id, ref_conf = extract_reference_id(cleaned)
    date, date_conf = extract_date(cleaned)
    title, title_conf = extract_title(cleaned)

    confidence_parts = [
        doc_conf,
        company_conf,
        ref_conf,
        date_conf,
        title_conf,
    ]

    overall_confidence = round(sum(confidence_parts) / len(confidence_parts), 2)

    return {
        "document_type": document_type,
        "company_name": company_name,
        "reference_id": reference_id,
        "date": date,
        "title": title,
        "confidence": overall_confidence,
        "field_confidence": {
            "document_type": doc_conf,
            "company_name": company_conf,
            "reference_id": ref_conf,
            "date": date_conf,
            "title": title_conf,
        },
    }