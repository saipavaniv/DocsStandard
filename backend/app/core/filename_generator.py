import re
from pathlib import Path
from datetime import datetime


DEFAULT_OPTIONS = {
    "include_company": True,
    "include_title": False,
    "include_document_type": True,
    "include_reference_id": True,
    "include_date": True,
    "short_mode": True,
    "separator": "_",
    "case": "original",
    "max_length": 100,
}


GENERIC_FILENAMES = {
    "scan",
    "scanned",
    "document",
    "doc",
    "file",
    "new",
    "final",
    "untitled",
    "attachment",
    "image",
    "photo",
    "pdf",
}


def sanitize_part(value: str) -> str:
    if not value:
        return "UNKNOWN"

    value = str(value).strip()
    value = value.replace("&", "And")
    value = re.sub(r"[^A-Za-z0-9_\-\s]", "", value)
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"_+", "_", value)
    value = value.strip("_-")

    return value if value else "UNKNOWN"


def clean_original_filename(original_filename: str) -> str:
    stem = Path(original_filename).stem
    cleaned = sanitize_part(stem)

    parts = [part for part in re.split(r"[_\-]+", cleaned) if part]

    while parts and parts[0].lower() in GENERIC_FILENAMES:
        parts.pop(0)

    cleaned = "_".join(parts)
    cleaned = re.sub(r"^\d+[_\-]*", "", cleaned)
    cleaned = cleaned.strip("_-")

    return cleaned if cleaned else "Document"


def shorten_company(company: str) -> str:
    cleaned = sanitize_part(company)

    remove_words = [
        "Pvt_Ltd",
        "Pvt",
        "Ltd",
        "Limited",
        "GmbH",
        "AG",
        "KG",
        "LLC",
        "Inc",
        "Corporation",
        "Company",
        "Co",
    ]

    for word in remove_words:
        cleaned = cleaned.replace(f"_{word}", "")
        cleaned = cleaned.replace(word, "")

    cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
    return cleaned or sanitize_part(company)


def apply_case(value: str, case: str) -> str:
    if case == "lowercase":
        return value.lower()

    if case == "uppercase":
        return value.upper()

    return value


def normalize_separator(separator: str) -> str:
    if separator == "-":
        return "-"

    return "_"


def is_unknown(value: str, unknown_values: set[str]) -> bool:
    if not value:
        return True

    cleaned = sanitize_part(value)
    return cleaned.upper() in {item.upper() for item in unknown_values}


def generate_filename(
    metadata: dict,
    original_filename: str,
    options: dict | None = None,
) -> str:
    options = {**DEFAULT_OPTIONS, **(options or {})}

    extension = Path(original_filename).suffix.lower()
    separator = normalize_separator(options.get("separator", "_"))

    date_value = metadata.get("date", "UNKNOWN-DATE")
    if is_unknown(date_value, {"UNKNOWN-DATE", "UNKNOWN", "NONE"}):
        date_value = datetime.now().strftime("%Y-%m-%d")

    company = metadata.get("company_name", "UNKNOWN-COMPANY")
    document_type = metadata.get("document_type", "UnknownDocument")
    reference_id = metadata.get("reference_id", "UNKNOWN")
    title = metadata.get("title", "UNKNOWN-TITLE")

    parts = []

    has_company = not is_unknown(company, {"UNKNOWN-COMPANY", "UNKNOWN"})
    has_document_type = not is_unknown(document_type, {"UnknownDocument", "UNKNOWN"})
    has_reference_id = not is_unknown(reference_id, {"UNKNOWN"})
    has_title = not is_unknown(title, {"UNKNOWN-TITLE", "UNKNOWN"})

    has_useful_metadata = any(
        [
            has_company,
            has_document_type,
            has_reference_id,
            has_title,
        ]
    )

    if has_useful_metadata:
        if options.get("include_company", True) and has_company:
            company_value = shorten_company(company) if options.get("short_mode", True) else sanitize_part(company)
            parts.append(company_value)

        if options.get("include_title", False) and has_title:
            parts.append(sanitize_part(title))

        if options.get("include_document_type", True) and has_document_type:
            parts.append(sanitize_part(document_type))

        if options.get("include_reference_id", True) and has_reference_id:
            parts.append(sanitize_part(reference_id))

        if options.get("include_date", True):
            parts.append(sanitize_part(date_value))

    else:
        parts.append(clean_original_filename(original_filename))

        if options.get("include_date", True):
            parts.append(sanitize_part(date_value))

    if not parts:
        parts = [clean_original_filename(original_filename), sanitize_part(date_value)]

    safe_name = separator.join(parts)
    safe_name = re.sub(rf"{re.escape(separator)}+", separator, safe_name)
    safe_name = safe_name.strip(separator)

    max_length = int(options.get("max_length", 100))
    safe_name = safe_name[:max_length].rstrip(separator)

    safe_name = apply_case(safe_name, options.get("case", "original"))

    return f"{safe_name}{extension}"