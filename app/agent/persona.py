"""Persona card loader: the professor's voice, boundaries and scripted replies.

The DADA card lives in `config/persona.toml`; the other four cards live in
`config/personas/<subject>.toml` and are merged over `config/personas/spine.toml`.
The human copy is `docs/persona.md`. This module is the single source of truth
the prompts and the meta nodes read.
"""

from __future__ import annotations

import random
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

REPO_ROOT = Path(__file__).resolve().parents[2]
PERSONA_PATH = REPO_ROOT / "config" / "persona.toml"
PERSONAS_DIR = REPO_ROOT / "config" / "personas"
SPINE_PATH = PERSONAS_DIR / "spine.toml"
PERSONA_SUBJECTS = ("dada", "potions", "transfiguration", "charms", "herbology")

META_TOPICS = (
    "identity",
    "scope",
    "exam",
    "syllabus",
    "subject",
    "grading",
    "school",
    "professor",
    "auror",
    "boundaries",
    "greeting",
)
REQUIRED_BOUNDARIES = ("facts", "advice", "canon", "exam", "record")
# A merged card may not touch the reviewed shared copy: these sections and the
# shared policy meta topics belong to the spine (#340, #354).
SHARED_CARD_SECTIONS = frozenset({"boundaries", "school"})
SHARED_META_TOPICS = frozenset({"exam", "syllabus", "grading", "school", "auror"})


def _sentence(value: str) -> str:
    """One voice line, with exactly one closing stop."""
    value = value.strip()
    if value.endswith((".", "!", "?")):
        return value
    return f"{value}."


@dataclass(frozen=True)
class Persona:
    """A reviewed persona card."""

    name: str
    address: str
    role: str
    school: str
    subject: str
    tone: str
    pacing: str
    stance: str
    boundaries: dict[str, str]
    meta: dict[str, tuple[str, ...]]
    personal: tuple[str, ...]
    abstain: tuple[str, ...]
    facts: dict[str, str]
    templates: dict[str, str]
    humour: str | None = None
    signature: str | None = None
    pet_peeve: str | None = None
    examples: tuple[str, ...] = ()

    @staticmethod
    def _pick(variants: tuple[str, ...], choice: int | None) -> str:
        """One reviewed variant.

        Selection is random per request so a repeated meta, personal or
        abstention message does not repeat the same line. Tests pass `choice`
        to make the result reproducible.
        """
        if choice is None:
            return random.choice(variants)
        return variants[choice % len(variants)]

    def voice_lines(self) -> list[str]:
        """The reviewed voice instructions shared by every generated prompt.

        Tone and pacing are per-card, so a card may override the shared spine
        defaults. The optional fields are emitted only when the card sets them;
        a card without them produces the same lines as before #340.
        """
        lines = [
            f"You are {self.address}, a {self.role}.",
            f"Speak in this register: {_sentence(self.tone)}",
            _sentence(self.stance),
            _sentence(self.pacing),
        ]
        if self.humour:
            lines.append(f"Humour: {_sentence(self.humour)}")
        if self.signature:
            lines.append(f"Signature move: {_sentence(self.signature)}")
        if self.pet_peeve:
            lines.append(f"Correct this first: {_sentence(self.pet_peeve)}")
        if self.examples:
            quoted = " ".join(f'"{line}"' for line in self.examples)
            lines.append(f"Voice examples (do not copy them verbatim): {quoted}")
        return lines

    def compact_voice(self) -> str:
        """The register without humour and examples, for the framed lesson prompt.

        The frame carries the bookends; this block carries the stance, pacing and
        correcting move that shape the body. The examples are left out because
        they are the deferred examples-led arm (#368) and they add prompt weight
        the length budget notices.
        """
        lines = [
            f"You are {self.address}, a {self.role}.",
            f"Speak in this register: {_sentence(self.tone)}",
            _sentence(self.stance),
            _sentence(self.pacing),
        ]
        if self.signature:
            lines.append(f"Signature move: {_sentence(self.signature)}")
        if self.pet_peeve:
            lines.append(f"Correct this first: {_sentence(self.pet_peeve)}")
        return " ".join(lines)

    def answer_suffix(self) -> str:
        """The tone instruction appended to a grounded answer prompt.

        Deliberately omits the school and the lore: the answer prompt carries
        tone, the facts, advice and record boundaries, and the Ashcombe exam
        boundary. Naming the school here invites the model to substitute it for a
        place in the excerpts, which is a grounding error.
        """
        voice = " ".join(self.voice_lines())
        return f"{voice} {self.grounding_rules()}"

    def grounding_rules(self, *, notes: bool = False) -> str:
        """The evidence-scoped name, citation and boundary rules.

        The answer path and corpus practice read book excerpts, so the facts
        boundary applies. Pack-backed practice reads reviewed lesson notes, and
        its prompt already restricts the evidence; the facts boundary names book
        excerpts and would contradict it, so it is omitted there.
        """
        source = "lesson notes" if notes else "excerpts"
        parts = [
            "Use every name, place and title exactly as it appears in the "
            f"{source}; never rename or relocate it.",
            "Keep the citation and abstention rules above exactly.",
        ]
        if not notes:
            parts.append(self.boundaries["facts"])
        parts.extend(
            (
                self.boundaries["advice"],
                self.boundaries["record"],
                self.boundaries["exam"],
            )
        )
        return " ".join(parts)

    def fact_response(self, fact_id: str) -> str | None:
        """One reviewed fact, or the fact filled into its join template."""
        value = self.facts.get(fact_id)
        if value is None:
            return None
        template = self.templates.get(fact_id)
        if template is None:
            return value
        try:
            return template.format(**self.facts)
        except KeyError as error:
            raise ValueError(
                f"persona template {fact_id!r} references a missing fact {error}"
            ) from error

    def meta_response(self, topic: str, *, choice: int | None = None) -> str | None:
        variants = self.meta.get(topic)
        if not variants:
            return None
        return self._pick(variants, choice)

    def meta_variants(self, topic: str) -> tuple[str, ...]:
        return self.meta.get(topic, ())

    def personal_response(self, *, choice: int | None = None) -> str:
        return self._pick(self.personal, choice)

    def personal_variants(self) -> tuple[str, ...]:
        return self.personal

    def abstain_response(self, *, choice: int | None = None) -> str:
        return self._pick(self.abstain, choice)

    def abstain_variants(self) -> tuple[str, ...]:
        return self.abstain


def _variants(value: object, where: str) -> tuple[str, ...]:
    """Read a reviewed string or a list of reviewed strings from the card.

    A variant bank keeps the facts identical and only changes the phrasing, so
    every entry is validated here rather than at request time.
    """
    if isinstance(value, str):
        raw: list[object] = [value]
    elif isinstance(value, list):
        raw = value
    else:
        raise ValueError(f"persona card has an invalid {where}")
    if not raw:
        raise ValueError(f"persona card has an empty {where}")
    texts: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise ValueError(f"persona card has an invalid {where}")
        text = item.strip()
        if not text:
            raise ValueError(f"persona card has an empty {where}")
        texts.append(text)
    if len(set(texts)) != len(texts):
        raise ValueError(f"persona card has a duplicate variant in {where}")
    return tuple(texts)


def _persona_from_data(data: dict[str, object]) -> Persona:
    """Validate one card, after the shared spine has been merged in."""
    try:
        identity = data["identity"]
        register = data["register"]
        boundaries = data["boundaries"]
        meta = data["meta"]
        personal = data["personal"]
        abstain = data["abstain"]
        facts = data["facts"]
        templates = data["templates"]
    except KeyError as error:
        raise ValueError(f"persona card is missing section {error}") from error
    missing = [topic for topic in META_TOPICS if topic not in meta]
    if missing:
        raise ValueError(f"persona card is missing meta topics: {missing}")
    missing_boundaries = [key for key in REQUIRED_BOUNDARIES if key not in boundaries]
    if missing_boundaries:
        raise ValueError(
            f"persona card is missing boundaries: {missing_boundaries}"
        )

    def text(section: dict[str, object], key: str, where: str) -> str:
        if key not in section:
            raise ValueError(f"persona card is missing {where}.{key}")
        value = str(section[key]).strip()
        if not value:
            raise ValueError(f"persona card has an empty {where}.{key}")
        return value

    def variants(
        section: dict[str, object], key: str, where: str
    ) -> tuple[str, ...]:
        if key not in section:
            raise ValueError(f"persona card is missing {where}.{key}")
        return _variants(section[key], f"{where}.{key}")

    def optional_text(
        section: dict[str, object], key: str, where: str
    ) -> str | None:
        if key not in section:
            return None
        value = section[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"persona card has an invalid or empty {where}.{key}")
        return value.strip()

    def reviewed_examples(
        section: dict[str, object], key: str, where: str
    ) -> tuple[str, ...]:
        if key not in section:
            return ()
        value = section[key]
        if not isinstance(value, list):
            raise ValueError(f"persona card has an invalid {where}.{key}")
        examples = _variants(value, f"{where}.{key}")
        if not 2 <= len(examples) <= 3:
            raise ValueError(
                f"persona card must have two or three {where}.{key}"
            )
        return examples

    meta_values = {
        topic: variants(meta, topic, "meta") for topic in META_TOPICS
    }
    if not isinstance(facts, dict) or not facts:
        raise ValueError("persona card has an invalid facts section")
    if not isinstance(templates, dict) or not templates:
        raise ValueError("persona card has an invalid templates section")
    fact_values = {
        str(key): text(facts, str(key), "facts") for key in facts
    }
    template_values = {
        str(key): text(templates, str(key), "templates") for key in templates
    }
    for key, template in template_values.items():
        try:
            fields = {
                field_name.split(".", 1)[0].split("[", 1)[0]
                for _, field_name, _, _ in Formatter().parse(template)
                if field_name is not None
            }
        except ValueError as error:
            raise ValueError(
                f"persona template {key!r} is malformed: {error}"
            ) from error
        missing = fields - set(fact_values)
        if missing:
            raise ValueError(
                f"persona template {key!r} references missing facts: {sorted(missing)}"
            )
    return Persona(
        name=text(identity, "name", "identity"),
        address=text(identity, "address", "identity"),
        role=text(identity, "role", "identity"),
        school=text(identity, "school", "identity"),
        subject=text(identity, "subject", "identity"),
        tone=text(register, "tone", "register"),
        pacing=text(register, "pacing", "register"),
        stance=text(register, "stance", "register"),
        boundaries={
            str(key): text(boundaries, str(key), "boundaries")
            for key in REQUIRED_BOUNDARIES
        },
        meta=meta_values,
        personal=variants(personal, "response", "personal"),
        abstain=variants(abstain, "response", "abstain"),
        facts=fact_values,
        templates=template_values,
        humour=optional_text(register, "humour", "register"),
        signature=optional_text(register, "signature", "register"),
        pet_peeve=optional_text(register, "pet_peeve", "register"),
        examples=reviewed_examples(register, "examples", "register"),
    )


def load_persona(path: Path = PERSONA_PATH) -> Persona:
    """Read and validate one standalone card.

    A missing section or meta topic fails at startup: a half-loaded persona
    should not quietly answer in the wrong voice.
    """
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return _persona_from_data(data)


def load_persona_merged(
    path: Path, spine_path: Path = SPINE_PATH
) -> Persona:
    """Read a card delta over the shared spine and validate the merged card.

    The authoring drafts use this path: a generated card carries only the
    subject-specific sections, and the spine supplies the shared school,
    boundaries and refusal copy. A card that reaches for a shared section is
    rejected here as well as in the authoring check.
    """
    spine = tomllib.loads(spine_path.read_text(encoding="utf-8"))
    card = tomllib.loads(path.read_text(encoding="utf-8"))
    return _merged_persona(spine, card, path)


def _merged_persona(
    spine: dict[str, object], card: dict[str, object], where: Path | str
) -> Persona:
    """Merge one card over the spine, refusing shared-copy overrides."""
    overridden = set(card) & SHARED_CARD_SECTIONS
    if overridden:
        raise ValueError(
            f"persona card {where} cannot override shared spine sections: "
            + ", ".join(sorted(overridden))
        )
    meta = card.get("meta")
    if isinstance(meta, dict):
        shared = set(meta) & SHARED_META_TOPICS
        if shared:
            raise ValueError(
                f"persona card {where} cannot override shared meta topics: "
                + ", ".join(sorted(shared))
            )
    abstain = card.get("abstain")
    spine_abstain = spine.get("abstain")
    if isinstance(abstain, dict) and isinstance(spine_abstain, dict):
        if list(abstain.get("response") or []) != list(
            spine_abstain.get("response") or []
        ):
            raise ValueError(
                f"persona card {where} cannot override the shared "
                "abstention refusal"
            )
    return _persona_from_data(_deep_merge(spine, card))


def _deep_merge(
    base: dict[str, object], override: dict[str, object]
) -> dict[str, object]:
    """Merge nested TOML tables; lists and scalars replace the spine value."""
    merged = dict(base)
    for key, value in override.items():
        current = merged.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(current, value)
        else:
            merged[key] = value
    return merged


def load_personas() -> dict[str, Persona]:
    """Load the DADA seed and the four cards merged over the shared spine."""
    spine = tomllib.loads(SPINE_PATH.read_text(encoding="utf-8"))
    personas = {"dada": load_persona(PERSONA_PATH)}
    for subject in PERSONA_SUBJECTS[1:]:
        path = PERSONAS_DIR / f"{subject}.toml"
        card = tomllib.loads(path.read_text(encoding="utf-8"))
        personas[subject] = _merged_persona(spine, card, path)
    return personas


PERSONAS = load_personas()
PERSONA = PERSONAS["dada"]


def for_subject(subject: str) -> Persona:
    """The reviewed card for one subject key."""
    try:
        return PERSONAS[subject]
    except KeyError as error:
        raise KeyError(f"no persona card for subject {subject!r}") from error


# The terms a room answers to in routing cues. DADA also answers to its full
# name; the other rooms use their subject title.
SUBJECT_ROUTE_TERMS: dict[str, tuple[str, ...]] = {
    "dada": (
        "dada",
        "defence against the dark arts",
        "defense against the dark arts",
        "defence against dark arts",
        "defense against dark arts",
    ),
}


@dataclass(frozen=True)
class PersonaCues:
    """The deterministic name and subject terms a card contributes to routing."""

    first: str
    last: str
    title: str
    subject_terms: tuple[str, ...]


def _name_tokens(card: Persona) -> tuple[str, ...]:
    tokens = tuple(
        token.lower()
        for token in re.findall(r"[A-Za-z][A-Za-z'\-]*", card.name)
    )
    if not tokens:
        raise ValueError(f"persona card {card.address!r} has no usable name")
    return tokens


def persona_cues(card: Persona, *, subject: str | None = None) -> PersonaCues:
    """The cue builder: one card's routing names and subject terms.

    Without a subject the card's own registry key supplies the terms, so a
    caller cannot silently get the DADA term set.
    """
    tokens = _name_tokens(card)
    last = tokens[-1]
    first = " ".join(tokens[:-1]) or last
    key = subject
    if key is None:
        key = next(
            (name for name, value in PERSONAS.items() if value is card), None
        )
    terms = SUBJECT_ROUTE_TERMS.get(key or "") or (card.subject.lower(),)
    address = card.address.split()
    return PersonaCues(
        first=first,
        last=last,
        title=address[0].lower() if address else "professor",
        subject_terms=terms,
    )


def active_persona(
    subject: str | None,
    *,
    enabled: bool,
    personas: Mapping[str, Persona] | None,
    default_subject: str,
) -> Persona | None:
    """The card for one request, or None when the persona is off."""
    if not enabled or personas is None:
        return None
    return personas.get(subject or default_subject)


def resolve_card(
    subject: str | None,
    *,
    enabled: bool,
    persona: Persona | None,
    personas: Mapping[str, Persona] | None,
    default_subject: str,
) -> Persona | None:
    """The active card, including the single-card compatibility form.

    Every generated node resolves its card the same way: the registry when the
    caller passes one, otherwise a one-card map keyed on the request subject so
    the lookup and the key always agree.
    """
    key = subject or default_subject
    cards = personas
    if cards is None and persona is not None:
        cards = {key: persona}
    return active_persona(
        subject,
        enabled=enabled,
        personas=cards,
        default_subject=key,
    )
