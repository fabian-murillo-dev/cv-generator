#!/usr/bin/env python3
"""
Generate a role-specific CV from the base CV and a role config.

Usage:
    python generate_cv.py <role_name>
    python generate_cv.py --list
    python generate_cv.py --cv-dir CVs/MyCV <role_name>

Examples:
    python generate_cv.py controls_engineer
    python generate_cv.py automation_engineer
    python generate_cv.py --list
    python generate_cv.py --cv-dir CVs/MyCV controls_engineer
"""

import sys
import re
import os
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required. Install it with: pip install pyyaml")
    sys.exit(1)

DEFAULT_CV_DIR = Path(__file__).parent / "CVs" / "Sample"

# Section name aliases — first entry is the canonical name used in feedback/logs
SECTION_ALIASES = {
    "summary": ["Professional Summary", "Perfil Profesional", "Resumen Profesional", "Resumen", "Summary", "Profile"],
    "skills": ["Core Skills", "Habilidades", "Competencias", "Skills", "Habilidades Principales"],
    "experience": ["Professional Experience", "Experiencia Laboral", "Experiencia Profesional", "Experiencia", "Experience"],
    "education": ["Education", "Educación", "Educacion", "Formación Académica", "Formacion Academica"],
    "certifications": ["Certifications", "Certificaciones", "Formación Complementaria", "Formacion Complementaria", "Cursos"],
    "memberships": ["Professional Memberships", "Membresías Profesionales", "Membresias Profesionales", "Memberships", "Datos de Interés", "Datos de Interes"],
    "languages": ["Languages", "Idiomas"],
}


def find_section(sections: dict, semantic: str):
    """Return (original_name, section_data) for the first alias found, else (None, None)."""
    for candidate in SECTION_ALIASES.get(semantic, []):
        if candidate in sections:
            return candidate, sections[candidate]
    return None, None


def get_cv_dir(args: list) -> tuple:
    """Extract --cv-dir from args, return (cv_dir, remaining_args)."""
    if "--cv-dir" in args:
        idx = args.index("--cv-dir")
        if idx + 1 >= len(args):
            print("Error: --cv-dir requires a path argument")
            sys.exit(1)
        cv_dir = Path(__file__).parent / args[idx + 1]
        remaining = args[:idx] + args[idx + 2:]
        return cv_dir, remaining
    return DEFAULT_CV_DIR, args


def get_paths(cv_dir: Path):
    return cv_dir / "cv_base.md", cv_dir / "roles", cv_dir / "output"


def application_dir(cv_dir: Path, role_name: str) -> Path:
    """Each application (role config) gets its own folder: output/<role_name>/."""
    return cv_dir / "output" / role_name


FLAT_OUTPUT_RE = re.compile(r"^(cv|cover)_(.+?)(_clean)?\.(md|pdf)$")
FLAT_LINK_RE = re.compile(r"\(output/(cv|cover)_([^/)]+?)\.pdf\)")


def migrate_flat_output(cv_dir: Path):
    """Move files from the old flat output/ layout into output/<role_name>/ and fix tracker links."""
    out = cv_dir / "output"
    moved = set()
    if out.exists():
        for f in sorted(out.iterdir()):
            m = FLAT_OUTPUT_RE.match(f.name) if f.is_file() else None
            if not m:
                continue
            dest = out / m.group(2)
            dest.mkdir(exist_ok=True)
            f.rename(dest / f.name)
            moved.add(m.group(2))

    tracker = cv_dir / "positions.md"
    if tracker.exists():
        text = tracker.read_text()
        new = FLAT_LINK_RE.sub(
            lambda m: f"(output/{m.group(2)}/{m.group(1)}_{m.group(2)}.pdf)", text)
        if new != text:
            tracker.write_text(new)

    if moved:
        print(f"Migrated:  {len(moved)} application(s) into output/<role_name>/ folders")


def list_roles(roles_dir: Path):
    roles = sorted(p.stem for p in roles_dir.glob("*.yaml"))
    if not roles:
        print(f"No role configs found in {roles_dir}")
        return
    print("Available roles:")
    for r in roles:
        config = yaml.safe_load((roles_dir / f"{r}.yaml").read_text())
        print(f"  {r:30s} -> {config.get('role', r)}")


def load_role(role_name: str, roles_dir: Path) -> dict:
    path = roles_dir / f"{role_name}.yaml"
    if not path.exists():
        print(f"Error: role config '{role_name}' not found at {path}")
        print("Use --list to see available roles.")
        sys.exit(1)
    return yaml.safe_load(path.read_text())


def parse_base_cv(text: str) -> dict:
    """Parse the base CV into sections, tracking tag comments."""
    sections = {}
    current_section = None
    current_content = []
    current_tags = set()

    for line in text.splitlines():
        # Detect section headers (## level)
        if line.startswith("## "):
            if current_section:
                sections[current_section] = {
                    "content": "\n".join(current_content),
                    "tags": current_tags,
                }
            current_section = line.lstrip("# ").strip()
            current_content = [line]
            current_tags = set()
            continue

        # Detect tag comments
        tag_match = re.match(r"<!--\s*tag:([\w,]+)\s*-->", line)
        if tag_match:
            current_tags.update(tag_match.group(1).split(","))

        current_content.append(line)

    if current_section:
        sections[current_section] = {
            "content": "\n".join(current_content),
            "tags": current_tags,
        }

    return sections


def filter_skills_section(section_text: str, include_tags: set) -> str:
    """Keep only skill groups whose tag is in include_tags."""
    lines = section_text.splitlines()
    result = []
    include_block = True

    for line in lines:
        tag_match = re.match(r"<!--\s*tag:([\w,]+)\s*-->", line)
        if tag_match:
            block_tags = set(tag_match.group(1).split(","))
            include_block = bool(block_tags & include_tags)
            if include_block:
                result.append(line)
            continue

        if line.startswith("## "):
            include_block = True
            result.append(line)
        elif include_block:
            result.append(line)

    return "\n".join(result)


def filter_experience_section(section_text: str, include_tags: set) -> str:
    """Keep only jobs whose primary (first) tag is in include_tags.

    A job's primary tag is the first tag in its <!-- tag:... --> comment.
    Jobs without a tag comment are always kept (defensive default).
    """
    lines = section_text.splitlines()
    indices = [i for i, line in enumerate(lines) if line.startswith("### ")]

    if not indices:
        return section_text

    result = lines[:indices[0]]
    for i, start in enumerate(indices):
        end = indices[i + 1] if i + 1 < len(indices) else len(lines)
        block = lines[start:end]

        primary_tag = None
        for line in block:
            tag_match = re.match(r"<!--\s*tag:([\w,]+)\s*-->", line)
            if tag_match:
                primary_tag = tag_match.group(1).split(",")[0].strip()
                break

        if primary_tag is None or primary_tag in include_tags:
            result.extend(block)

    return "\n".join(result)


def get_ats_keywords(role_config: dict) -> list:
    """Return ATS keywords as a list; accepts a YAML list or a comma-separated string."""
    ats = role_config.get("ats_keywords") or []
    if isinstance(ats, str):
        ats = [kw.strip() for kw in ats.split(",") if kw.strip()]
    return ats


def build_header(role_config: dict, base_cv: Path) -> str:
    """Return the base CV header (name, title, contact) with the role title swapped in."""
    base_text = base_cv.read_text()
    header_match = re.match(r"(.*?)(?=^## )", base_text, re.DOTALL | re.MULTILINE)
    header = header_match.group(1) if header_match else ""
    role_title = role_config.get("role")
    if role_title:
        header = re.sub(r"\*\*.+?\*\*", f"**{role_title}**", header, count=1)
    return header


def build_cv(role_config: dict, base_cv: Path) -> str:
    base_text = base_cv.read_text()
    include_tags = set(role_config.get("include_tags", []))

    sections = parse_base_cv(base_text)

    # Build the output
    parts = []

    # Header with swapped role title
    parts.append(build_header(role_config, base_cv).rstrip())

    # Professional Summary -- preserve original section name (e.g. "Perfil Profesional")
    summary_name, _ = find_section(sections, "summary")
    parts.append(f"## {summary_name or 'Professional Summary'}\n")
    parts.append(role_config["summary"].strip())
    parts.append("\n---\n")

    # Core Skills -- filtered by tags + extra skills
    skills_name, skills_data = find_section(sections, "skills")
    if skills_data:
        filtered = filter_skills_section(skills_data["content"], include_tags)
        # Drop the section's trailing "---" so extra skills join the same list
        filtered = re.sub(r"(\s*---\s*)+$", "", filtered)
        parts.append(filtered.rstrip())

        extra = role_config.get("extra_skills", [])
        if extra:
            parts.append("\n<!-- tag:role_specific -->")
            for skill in extra:
                parts.append(f"- {skill}")

        parts.append("\n\n---\n")

    # Experience -- filtered: keep only jobs whose primary tag is in include_tags
    _, exp_data = find_section(sections, "experience")
    if exp_data:
        filtered = filter_experience_section(exp_data["content"], include_tags)
        parts.append(filtered.rstrip())
        parts.append("\n---\n")

    # Education -- pass through (all degrees stay regardless of role)
    _, sec_data = find_section(sections, "education")
    if sec_data:
        parts.append(sec_data["content"].rstrip())
        parts.append("")

    # Certifications / Formación Complementaria -- filtered by tags like skills
    _, sec_data = find_section(sections, "certifications")
    if sec_data:
        filtered = filter_skills_section(sec_data["content"], include_tags)
        parts.append(filtered.rstrip())
        parts.append("")

    # Memberships / Datos de Interés and Languages -- pass through
    for semantic in ["memberships", "languages"]:
        _, sec_data = find_section(sections, semantic)
        if sec_data:
            parts.append(sec_data["content"].rstrip())
            parts.append("")

    # ATS keywords as hidden comment at the bottom
    ats = get_ats_keywords(role_config)
    if ats:
        parts.append(f"\n<!-- ATS Keywords: {', '.join(ats)} -->")

    output = "\n".join(parts)
    # Clean up extra blank lines
    output = re.sub(r"\n{3,}", "\n\n", output)
    return output


TRACKER_HEADER = (
    "# Positions Tracker\n\n"
    "| Date | Company | Position | Description | Source | CV Sent | Replied | Interview | CV | Cover | Match |\n"
    "|------|---------|----------|-------------|--------|---------|---------|-----------|-------|-------|-------|\n"
)


def _split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_separator(cells: list) -> bool:
    return all(c and set(c) <= set("-: ") for c in cells)


def ensure_cover_column(tracker_path: Path):
    """Add a 'Cover' column (before 'Match') to trackers created before it existed."""
    lines = tracker_path.read_text().splitlines()
    out, cover_idx = [], None
    for line in lines:
        if line.startswith("|"):
            cells = _split_row(line)
            if cover_idx is None:  # header row
                if "Cover" in cells:
                    return
                cover_idx = cells.index("Match") if "Match" in cells else len(cells)
                cells.insert(cover_idx, "Cover")
                line = "| " + " | ".join(cells) + " |"
            elif _is_separator(cells):
                cells.insert(cover_idx, "-------")
                line = "|" + "|".join(cells) + "|"
            else:
                cells.insert(cover_idx, "—")
                line = "| " + " | ".join(cells) + " |"
        out.append(line)
    if cover_idx is not None:
        tracker_path.write_text("\n".join(out) + "\n")


def set_tracker_cover(cv_dir: Path, role_name: str) -> bool:
    """Link output/cover_<role>.pdf in the tracker row for this role."""
    tracker_path = cv_dir / "positions.md"
    if not tracker_path.exists():
        return False
    ensure_cover_column(tracker_path)
    lines = tracker_path.read_text().splitlines()
    cv_link = f"output/{role_name}/cv_{role_name}.pdf"
    cover_link = f"[cover](output/{role_name}/cover_{role_name}.pdf)"
    cover_idx, found = None, False
    for n, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        cells = _split_row(line)
        if cover_idx is None:
            cover_idx = cells.index("Cover")
        elif f"({cv_link})" in line and len(cells) > cover_idx:
            cells[cover_idx] = cover_link
            lines[n] = "| " + " | ".join(cells) + " |"
            found = True
    if found:
        tracker_path.write_text("\n".join(lines) + "\n")
    return found


def update_positions_tracker(cv_dir: Path, role_name: str, role_config: dict):
    """Append an entry to positions.md in the CV directory."""
    tracker_path = cv_dir / "positions.md"
    company = role_config.get("company", "—")
    position = role_config.get("role", role_name)
    description = role_config.get("description", "—")
    cv_path = f"output/{role_name}/cv_{role_name}.pdf"
    today = date.today().strftime("%Y-%m-%d")

    if not tracker_path.exists():
        tracker_path.write_text(TRACKER_HEADER)
    else:
        ensure_cover_column(tracker_path)

    content = tracker_path.read_text()
    # Check if this role already has an entry (by CV path) to avoid duplicates
    if cv_path in content:
        print(f"Tracker:   entry already exists for {role_name}")
        return

    match_raw = role_config.get("match", "—")
    if match_raw != "—":
        match_str = str(match_raw).rstrip("%")
        match = f"{match_str}%"
    else:
        match = "—"
    source = role_config.get("source", "—")
    row = f"| {today} | {company} | {position} | {description} | {source} | [ ] | [ ] | [ ] | [{role_name}]({cv_path}) | — | {match} |\n"
    with open(tracker_path, "a") as f:
        f.write(row)

    print(f"Tracker:   added entry to {tracker_path}")


def main():
    if len(sys.argv) < 2:
        print(__doc__.strip())
        sys.exit(1)

    cv_dir, args = get_cv_dir(sys.argv[1:])
    base_cv, roles_dir, output_dir = get_paths(cv_dir)

    if not cv_dir.exists():
        print(f"Error: CV directory '{cv_dir}' does not exist")
        sys.exit(1)

    if not args:
        print(__doc__.strip())
        sys.exit(1)

    if args[0] == "--list":
        list_roles(roles_dir)
        return

    migrate_flat_output(cv_dir)

    role_name = args[0]
    role_config = load_role(role_name, roles_dir)

    cv_text = build_cv(role_config, base_cv)

    app_dir = application_dir(cv_dir, role_name)
    app_dir.mkdir(parents=True, exist_ok=True)
    out_path = app_dir / f"cv_{role_name}.md"
    out_path.write_text(cv_text)

    print(f"Generated: {out_path}")
    print(f"Role:      {role_config['role']}")
    print(f"Tags:      {', '.join(role_config.get('include_tags', []))}")
    ats = get_ats_keywords(role_config)
    if ats:
        print(f"ATS keys:  {len(ats)} keywords embedded")

    update_positions_tracker(cv_dir, role_name, role_config)


if __name__ == "__main__":
    main()
