import re


RFC_PATTERN = re.compile(
    r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$"
)


def validate_rfc(rfc: str) -> bool:

    if not isinstance(rfc, str):
        return False

    rfc = rfc.strip().upper()

    return bool(RFC_PATTERN.fullmatch(rfc))
