import re

PATTERN = re.compile(r"[A-Za-z0-9._%+'-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}")


def validate(addresses):
    """Return (unique valid addresses, invalid entries)."""
    valid, invalid = [], []
    for raw in addresses:
        address = raw.strip().lower()
        if PATTERN.fullmatch(address) and ".." not in address:
            valid.append(address)
        else:
            invalid.append(raw)
    return list(dict.fromkeys(valid)), invalid
