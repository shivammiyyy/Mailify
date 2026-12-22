import re
from dataclasses import dataclass
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent
REQUIRED_SECTIONS = (
    "what it will do",
    "input",
    "output",
    "how it will do",
    "versioning",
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
        sections = {
            match.group(1).strip().lower(): match.group(2).strip()
            for match in re.finditer(
                r"^##\s+(.+?)\s*\n(.*?)(?=^##\s+|\Z)",
                content,
                re.MULTILINE | re.DOTALL,
            )
        }
        missing = [section for section in REQUIRED_SECTIONS if section not in sections]
        empty = [section for section in REQUIRED_SECTIONS if not sections.get(section)]
        if not heading or missing or empty:
            invalid = sorted(set(missing + empty))
            raise ValueError(f"{path.name} has missing or empty skill sections: {invalid}")

        intent_match = re.search(r"^Intent:\s*([a-z_]+)\s*$", sections["versioning"], re.MULTILINE)
        version_match = re.search(r"^Version:\s*(\d+\.\d+\.\d+)\s*$", sections["versioning"], re.MULTILINE)
        if not intent_match or not version_match:
            raise ValueError(
                f"{path.name} versioning section must define Intent and semantic Version"
            )

        summary = sections["what it will do"].splitlines()[0].strip()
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
