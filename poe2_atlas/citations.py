"""Conservative bilingual review hints. These never certify a claim as true."""
import re

_NUMBER = r"\d+(?:[.,]\d+)?"
_RANGE = re.compile(rf"({_NUMBER})\s*%?\s*(?:to|до|[-–—])\s*({_NUMBER})", re.I)
_CONDITIONS = (
    (r"\bsocketed\b", r"socketed|вставл|вложен|гнезд|слот", "socketed"),
    (r"\bin your presence\b", r"presence|присутств|рядом|поблизости", "presence"),
    (r"\bon hit\b", r"on hit|попадан|при удар", "on_hit"),
    (r"\bwhile\b", r"\bwhile\b|\bwhen\b|пока|когда|во время|при ", "while"),
    (r"\bas extra life cost\b", r"extra|additional|дополн|сверх", "extra_cost"),
)


def named_subject(question, pages):
    """Infer a subject only for one unambiguous multiword page name in the statement."""
    names = {p for p in pages if "_" in p and
             re.search(r"(?<!\w)" + re.escape(p.replace("_", " ")) + r"(?!\w)", question, re.I)}
    return next(iter(names)) if len(names) == 1 else None


def inspect(claim, page, quote, subject=None):
    text = claim.casefold().replace(",", ".")
    source = quote.casefold().replace(",", ".")
    warnings = []
    if subject and subject.casefold() != page.casefold():
        warnings.append("check_subject")
    if re.search(r"\b(?:worth|price|costs? \d+ (?:chaos|divine)|стоит \d+|цена|монет\w*)\b", text):
        warnings.append("needs_market_data")
    if set(re.findall(_NUMBER, text)) - set(re.findall(_NUMBER, source)):
        warnings.append("number_missing")
    ranges = _RANGE.findall(text)
    if ranges:
        # Two variable endpoints describe separate rolls. A single interval may hide this.
        if re.search(r"\)\s*to\s*\(", source) and len(ranges) < 2:
            warnings.append("check_roll_endpoints")
        for a, b in ranges:
            if (a, b) not in _RANGE.findall(source):
                warnings.append("range_missing")
            if re.search(r"physical|физич", text) and "physical" in source:
                match = _RANGE.search(source.split("physical", 1)[0])
                if match and (a, b) != match.groups() and ") to (" not in source:
                    warnings.append("check_physical_range")
    for marker, equivalent, label in _CONDITIONS:
        if re.search(marker, source) and not re.search(equivalent, text):
            warnings.append("check_" + label)
    return list(dict.fromkeys(warnings))
