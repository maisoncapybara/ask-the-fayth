import json
import re
from pathlib import Path


NON_LORE_SECTION_TERMS = {
    "boss and party member",
    "quests",
    "theme",
    "musical themes",
    "gameplay",
    "stats",
    "battle",
    "abilities",
    "weapons",
    "boss",
    "sphere break",
    "inside sin",
    "dungeon",
    "minigame",
    "creature creator",
    "sphere theater",
    "original soundtrack",
    "soundtrack",
    "theme",
    "playable",
}

NON_LORE_TEXT_TERMS = {
    "sphere grid",
    "overdrive",
    "celestial weapon",
    "hp",
    "mp",
    "strength",
    "magic",
    "agility",
    "accuracy",
    "evasion",
    "boss fight",
    "playable character",
    "recruitable",
    "final dungeon",
    "ap",
    "boss",
    "bosses",
    "minigame",
}


def parse_frontmatter_and_body(text: str) -> tuple[dict, str]:
    """
    Split a markdown file into frontmatter and body.
    Assumes frontmatter is wrapped in --- ... --- at the top of the file.
    """
    text = text.lstrip()

    if not text.startswith("---"):
        return {}, text

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    closing_index = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            closing_index = i
            break

    if closing_index is None:
        return {}, text

    frontmatter_lines = lines[1:closing_index]
    body_lines = lines[closing_index + 1:]

    metadata = {}
    for line in frontmatter_lines:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip()

    body = "\n".join(body_lines).strip()
    return metadata, body


def split_markdown_sections(body: str) -> list[dict]:
    """
    Split markdown into sections using # / ## / ### / #### headings.
    Returns a list of dicts with heading metadata, heading path, and text.
    """
    lines = body.splitlines()

    sections = []
    current_section = {
        "heading": None,
        "level": None,
        "heading_path": [],
        "text_lines": [],
    }

    heading_stack: list[tuple[int, str]] = []
    heading_pattern = re.compile(r"^(#{1,4})\s+(.*)$")

    for line in lines:
        match = heading_pattern.match(line.strip())

        if match:
            # Save previous section before starting a new one
            if current_section["heading"] or current_section["text_lines"]:
                sections.append({
                    "heading": current_section["heading"],
                    "level": current_section["level"],
                    "heading_path": current_section["heading_path"],
                    "text": "\n".join(current_section["text_lines"]).strip(),
                })

            hashes, heading_text = match.groups()
            level = len(hashes)
            heading_text = heading_text.strip()

            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading_text))

            current_section = {
                "heading": heading_text,
                "level": level,
                "heading_path": [heading for _, heading in heading_stack],
                "text_lines": [],
            }
        else:
            current_section["text_lines"].append(line)

    # Save the final section
    if current_section["heading"] or current_section["text_lines"]:
        sections.append({
            "heading": current_section["heading"],
            "level": current_section["level"],
            "heading_path": current_section["heading_path"],
            "text": "\n".join(current_section["text_lines"]).strip(),
        })

    return sections


def is_lore_chunk(section_with_context: str, text: str) -> bool:
    """
    Return True if a chunk looks like lore/worldbuilding content and False
    if it looks like gameplay, mechanics, or other non-lore material.
    """
    normalized_section = section_with_context.lower()
    normalized_text = text.lower()

    if any(term in normalized_section for term in NON_LORE_SECTION_TERMS):
        return False

    text_matches = sum(
        1 for term in NON_LORE_TEXT_TERMS if term in normalized_text
    )
    if text_matches >= 2:
        return False

    return True


def build_chunks_from_file(path: Path) -> list[dict]:
    """
    Read one lore markdown file and convert it into structured chunks.
    """
    text = path.read_text(encoding="utf-8")
    metadata, body = parse_frontmatter_and_body(text)
    sections = split_markdown_sections(body)

    doc_id = path.stem

    chunks = []
    chunk_index = 0

    for section in sections:
        section_text = section["text"].strip()
        heading = section["heading"] or "Introduction"
        heading_path = section.get("heading_path", [heading])
        parent_headings = heading_path[:-1]

        if not section_text:
            continue

        if heading == "Detailed Lore":
            continue

        chunk = {
            "chunk_id": f"{doc_id}:{chunk_index}",
            "doc_id": doc_id,
            "title": metadata.get("title", doc_id),
            "category": metadata.get("category", ""),
            "game": metadata.get("game", ""),
            "source_url": metadata.get("source_url", ""),
            "section": heading,
            "section_slug": heading.lower().replace(" ", "_"),
            "heading_level": section["level"],
            "heading_path": heading_path,
            "parent_headings": parent_headings,
            "section_with_context": " > ".join(heading_path),
            "section_context_slug": "__".join(
                part.lower().replace(" ", "_") for part in heading_path
            ),
            "text": section_text,
        }
        if chunk["section_with_context"] == "Detailed Lore":
            continue
        if not is_lore_chunk(chunk["section_with_context"], chunk["text"]):
            continue
        chunks.append(chunk)
        chunk_index += 1

    return chunks


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    input_dir = base_dir / "data" / "lore_clean"
    output_dir = base_dir / "data" / "chunks"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "lore_chunks.jsonl"

    markdown_files = sorted(input_dir.glob("*.md"))

    all_chunks = []
    for md_file in markdown_files:
        file_chunks = build_chunks_from_file(md_file)
        all_chunks.extend(file_chunks)
        print(f"Processed {md_file.name}: kept {len(file_chunks)} lore chunks")

    with open(output_path, "w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"\nWrote {len(all_chunks)} chunks to {output_path}")


if __name__ == "__main__":
    main()