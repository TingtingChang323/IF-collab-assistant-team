"""De-identification: replace roster names with Speaker A, B, ... in speakers and text."""

import re
import string

_ANON_SPEAKER = re.compile(r"Speaker [A-Z]")


def deidentify(utterances: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Replace roster names with Speaker A, B, ... in the speaker field and inside text.

    Only names on the speaker roster are replaced; other people mentioned in the text are not detected.
    Returns the new utterances and the name-to-speaker map. The map must never reach the model or the API.
    """
    mapping: dict[str, str] = {}
    for u in utterances:
        if u["speaker"] not in mapping:
            mapping[u["speaker"]] = f"Speaker {string.ascii_uppercase[len(mapping)]}"

    terms: dict[str, str] = {}
    for name, anon in mapping.items():
        if _ANON_SPEAKER.fullmatch(name):
            continue
        terms[name] = anon
        for part in name.split():
            if len(part) >= 3:
                terms.setdefault(part, anon)

    def scrub(text: str) -> str:
        if not terms:
            return text
        pattern = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
        lookup = {t.lower(): anon for t, anon in terms.items()}
        return re.sub(rf"(?<!\w)({pattern})(?!\w)", lambda m: lookup[m.group(1).lower()], text, flags=re.I)

    return [{**u, "speaker": mapping[u["speaker"]], "text": scrub(u["text"])} for u in utterances], mapping
