#!/usr/bin/env python3
"""Standing performance template law (DR-0071).

Read-only checks shared by ``audit-production.py`` and the governed prepare
wrappers. Three laws apply to every sentence-timed dialogue shot card approved
at or after ``EFFECTIVE_FROM``:

1. Face per beat. Every micro-beat carries a ``face`` direction naming at least
   two of brow, gaze, mouth, jaw and breath, and the compiled prompt carries
   that direction verbatim.
2. Protected words. The card declares ``protected_words``. Every spoken domain
   token is protected. Each protected word is claimed by exactly one beat that
   states still-mouth margins of at least 0.15 seconds on both sides.
3. Restraint clause. Block 15 of the compiled prompt carries exactly one
   ``Restraint clause:`` stating the body, camera and expression ceilings in
   positive constructions.

Cards approved before ``EFFECTIVE_FROM`` are historical and return no
complaints. This module creates no generation, retry, select, lock, upload or
publication authority.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

DECISION_ID = "DR-0071"
EFFECTIVE_FROM = "2026-09-02T19:48:03Z"
SENTENCE_TIMING_TYPES = ("continuous-sentence", "continuous-with-sentence-resets")
MIN_STILL_MARGIN_SECONDS = 0.15
MIN_PROTECTED_BEAT_BODY_SECONDS = 0.4
RESTRAINT_MARKER = "Restraint clause:"
RESTRAINT_REQUIRED_TERMS = ("body", "camera", "expression")
NEGATION_PATTERN = re.compile(r"\b(?:no|not|never|without|avoid|nothing|none)\b", re.IGNORECASE)
DOMAIN_TOKEN_PATTERN = re.compile(r"\b[A-Za-z0-9-]+\.[A-Za-z]{2,}\b")
FACE_CUE_FAMILIES: Dict[str, tuple] = {
    "brow": ("brow", "brows", "eyebrow", "eyebrows"),
    "gaze": ("gaze", "eye", "eyes", "stare", "blink", "look", "lids"),
    "mouth": ("mouth", "lip", "lips", "smirk", "smile", "teeth"),
    "jaw": ("jaw", "chin", "cheek", "cheeks"),
    "breath": ("breath", "breathe", "breathing", "exhale", "inhale", "nostril", "nostrils"),
}
MIN_FACE_FAMILIES = 2
BLOCK_15_HEADING = re.compile(r"^##\s*15\b.*$", re.MULTILINE)
NEXT_HEADING = re.compile(r"^##\s", re.MULTILINE)


def parse_timestamp(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def effective_from() -> datetime:
    parsed = parse_timestamp(EFFECTIVE_FROM)
    assert parsed is not None
    return parsed


def applies(card: Any) -> bool:
    """True when the standing law governs this shot card."""
    if not isinstance(card, dict):
        return False
    if card.get("duration_mode") != "atomic":
        return False
    if card.get("action_timing_type") not in SENTENCE_TIMING_TYPES:
        return False
    approved_at = parse_timestamp(card.get("approved_at"))
    if approved_at is None:
        return False
    return approved_at >= effective_from()


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def face_families(direction: str) -> List[str]:
    lowered = direction.casefold()
    words = set(re.findall(r"[a-z]+", lowered))
    return [name for name, terms in FACE_CUE_FAMILIES.items() if any(term in words for term in terms)]


def spoken_domain_tokens(dialogue: str) -> List[str]:
    return sorted({token.casefold() for token in DOMAIN_TOKEN_PATTERN.findall(dialogue)})


def card_complaints(card: Dict[str, Any]) -> List[str]:
    """Return every DR-0071 complaint about a governed shot card."""
    complaints: List[str] = []
    if not applies(card):
        return complaints
    prefix = "%s: " % DECISION_ID
    beats = card.get("micro_beats")
    if not isinstance(beats, list) or not beats:
        return [prefix + "sentence-timed card lacks micro-beats to carry face directions"]
    lanes = card.get("lanes") if isinstance(card.get("lanes"), dict) else {}
    identity = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
    dialogue = identity.get("verbatim_dialogue")
    dialogue_text = dialogue if isinstance(dialogue, str) else ""

    claimed: Dict[str, List[int]] = {}
    for index, beat in enumerate(beats, start=1):
        if not isinstance(beat, dict):
            complaints.append(prefix + "micro-beat %d must be an object" % index)
            continue
        face = beat.get("face")
        if not isinstance(face, str) or not face.strip():
            complaints.append(prefix + "micro-beat %d lacks a face direction" % index)
        else:
            families = face_families(face)
            if len(families) < MIN_FACE_FAMILIES:
                complaints.append(
                    prefix
                    + "micro-beat %d face direction names %d of brow, gaze, mouth, jaw and breath; at least %d are required"
                    % (index, len(families), MIN_FACE_FAMILIES)
                )
        word = beat.get("protected_word")
        if word is None:
            continue
        if not isinstance(word, str) or not word.strip():
            complaints.append(prefix + "micro-beat %d protected_word must be a non-empty string" % index)
            continue
        claimed.setdefault(word.casefold(), []).append(index)
        margins = beat.get("still_margin_seconds")
        start = beat.get("start_seconds")
        end = beat.get("end_seconds")
        if (
            not isinstance(margins, dict)
            or set(margins) != {"before", "after"}
            or any(
                not isinstance(margins.get(side), (int, float))
                or isinstance(margins.get(side), bool)
                or margins.get(side) < MIN_STILL_MARGIN_SECONDS
                for side in ("before", "after")
            )
        ):
            complaints.append(
                prefix
                + "micro-beat %d protects %r without still-mouth margins of at least %.2f seconds before and after"
                % (index, word, MIN_STILL_MARGIN_SECONDS)
            )
        elif (
            isinstance(start, (int, float))
            and isinstance(end, (int, float))
            and not isinstance(start, bool)
            and not isinstance(end, bool)
            and (end - start) < margins["before"] + margins["after"] + MIN_PROTECTED_BEAT_BODY_SECONDS
        ):
            complaints.append(
                prefix
                + "micro-beat %d is too short to hold %r plus its still-mouth margins" % (index, word)
            )

    protected = card.get("protected_words")
    if not isinstance(protected, list) or any(not isinstance(item, str) or not item.strip() for item in protected):
        complaints.append(prefix + "card must declare protected_words as a list of non-empty strings")
        protected_words: List[str] = []
    else:
        protected_words = [item.casefold() for item in protected]
        if len(set(protected_words)) != len(protected_words):
            complaints.append(prefix + "protected_words contains duplicates")
    lowered_dialogue = dialogue_text.casefold()
    for word in sorted(set(protected_words)):
        if word not in lowered_dialogue:
            complaints.append(prefix + "protected word %r does not occur in the verbatim dialogue" % word)
        owners = claimed.get(word, [])
        if len(owners) != 1:
            complaints.append(
                prefix + "protected word %r must be claimed by exactly one micro-beat; found %d" % (word, len(owners))
            )
    for word in sorted(claimed):
        if word not in protected_words:
            complaints.append(prefix + "micro-beat claims %r which is not in protected_words" % word)
    for token in spoken_domain_tokens(dialogue_text):
        if token not in protected_words:
            complaints.append(prefix + "spoken domain %r must be a protected word" % token)
    return complaints


def block_15_text(prompt_text: str) -> Optional[str]:
    heading = BLOCK_15_HEADING.search(prompt_text)
    if heading is None:
        return None
    rest = prompt_text[heading.end():]
    following = NEXT_HEADING.search(rest)
    return rest[: following.start()] if following else rest


def restraint_clause(prompt_text: str) -> Optional[str]:
    block = block_15_text(prompt_text)
    if block is None:
        return None
    flat = normalize(block)
    if flat.count(RESTRAINT_MARKER) != 1:
        return None
    clause = flat.split(RESTRAINT_MARKER, 1)[1]
    return clause.strip()


def prompt_complaints(card: Dict[str, Any], prompt_text: str) -> List[str]:
    """Return every DR-0071 complaint about a compiled prose prompt."""
    complaints: List[str] = []
    if not applies(card):
        return complaints
    prefix = "%s: " % DECISION_ID
    flat = normalize(prompt_text)
    beats = card.get("micro_beats") if isinstance(card.get("micro_beats"), list) else []
    for index, beat in enumerate(beats, start=1):
        if not isinstance(beat, dict):
            continue
        face = beat.get("face")
        if isinstance(face, str) and face.strip() and normalize(face) not in flat:
            complaints.append(prefix + "micro-beat %d face direction is absent from the compiled prompt" % index)
    block = block_15_text(prompt_text)
    if block is None:
        complaints.append(prefix + "compiled prompt lacks block 15")
        return complaints
    if normalize(block).count(RESTRAINT_MARKER) != 1:
        complaints.append(prefix + "block 15 must carry exactly one %r" % RESTRAINT_MARKER)
        return complaints
    clause = restraint_clause(prompt_text) or ""
    lowered = clause.casefold()
    missing = [term for term in RESTRAINT_REQUIRED_TERMS if term not in lowered]
    if missing:
        complaints.append(prefix + "restraint clause omits: %s" % ", ".join(missing))
    negation = NEGATION_PATTERN.search(clause)
    if negation:
        complaints.append(prefix + "restraint clause uses the negation %r; state the ceiling positively" % negation.group(0))
    return complaints


def all_complaints(card: Dict[str, Any], prompt_text: Optional[str]) -> List[str]:
    complaints = card_complaints(card)
    if prompt_text is not None:
        complaints.extend(prompt_complaints(card, prompt_text))
    return complaints
