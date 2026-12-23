import re
from dataclasses import dataclass
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent
REQUIRED_SECTIONS = (
    "purpose & expected output",
    "instructions and rules",
    "output format",
    "examples",
    "reference and composition",
    "change logs",
)


@dataclass(frozen=True)
class Skill:
    name: str
    intent: str
    summary: str
    version: str


def load_skills() -> tuple[Skill, ...]:
    skills = []
    for path in sorted(SKILLS_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        heading = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        section_matches = list(
            re.finditer(
                r"^##\s+(.+?)\s*\n(.*?)(?=^##\s+|\Z)",
                content,
                re.MULTILINE | re.DOTALL,
            )
        )
        section_names = tuple(
            re.sub(r"^\d+\.\s*", "", match.group(1).strip()).lower()
            for match in section_matches
        )
        sections = {
            re.sub(r"^\d+\.\s*", "", match.group(1).strip()).lower(): match.group(2).strip()
            for match in section_matches
        }
        missing = [section for section in REQUIRED_SECTIONS if section not in sections]
        empty = [section for section in REQUIRED_SECTIONS if not sections.get(section)]
        if not heading or missing or empty or section_names != REQUIRED_SECTIONS:
            invalid = sorted(set(missing + empty))
            raise ValueError(
                f"{path.name} must use the required section order "
                f"{REQUIRED_SECTIONS}; missing or empty sections: {invalid}"
            )

        instructions = sections["instructions and rules"].lower()
        if not re.search(r"\b(do not|don't|must not|never)\b", instructions):
            raise ValueError(f"{path.name} must explicitly document prohibited actions")

        intent_match = re.search(
            r"^\s*[-*]?\s*Intent:\s*([a-z_]+)\s*$",
            sections["change logs"],
            re.MULTILINE,
        )
        version_match = re.search(
            r"^\s*[-*]?\s*Version:\s*(\d+\.\d+\.\d+)\b",
            sections["change logs"],
            re.MULTILINE,
        )
        if not intent_match or not version_match:
            raise ValueError(
                f"{path.name} change logs must define Intent and semantic Version"
            )

        purpose = sections["purpose & expected output"]
        summary = re.split(r"(?<=[.!?])\s+", purpose, maxsplit=1)[0].strip()
        skills.append(
            Skill(
                name=heading.group(1).strip(),
                intent=intent_match.group(1),
                summary=summary,
                version=version_match.group(1),
            )
        )

    if not skills:
        raise RuntimeError(f"No skill specifications found in {SKILLS_DIR}")
    intents = [skill.intent for skill in skills]
    if len(intents) != len(set(intents)):
        raise ValueError("Skill specifications must declare unique intents")
    return tuple(skills)


def intent_catalog() -> str:
    return "\n".join(
        f"- {skill.intent}: {skill.summary} (skill v{skill.version})"
        for skill in load_skills()
    )
