import requests
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import date
import re

API_URL = "https://finalfantasy.fandom.com/api.php"

def fetch_page_html(title: str) -> str:
    params = {
        "action": "parse",
        "page": title,
        "prop": "text",
        "format": "json",
        "formatversion": 2,
    }

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    r = requests.get(API_URL, params=params, headers=headers, timeout=30)
    r.raise_for_status()
    data = r.json()

    if "error" in data:
        raise RuntimeError(data["error"])

    return data["parse"]["text"]


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "sup", "table", "aside", "figure", "img", "noscript"]):
        tag.decompose()

    # Remove common table-of-contents containers if present
    for toc in soup.select(".toc, #toc"):
        toc.decompose()

    stop_sections = {
        "gallery",
        "citations",
        "references",
        "external links",
        "trivia",
        "behind the scenes",
        "merchandise",
        "etymology and symbolism",
        "other appearances",
        "other media",
        "voice",
    }

    paragraphs = []
    heading_level_map = {
        "h2": "##",
        "h3": "###",
        "h4": "####",
    }
    in_contents = False

    for el in soup.find_all(["p", "li", "h2", "h3", "h4"]):
        text = el.get_text(" ", strip=True)
        if not text:
            continue

        normalized_text = re.sub(r"\[.*?\]", "", text.lower())
        normalized_text = re.sub(r"^\d+(\.\d+)*\s*", "", normalized_text)
        normalized_text = normalized_text.strip(" :.-")

        # Debug
        # (debug prints removed)

        # Skip the contents block
        if normalized_text == "contents":
            in_contents = True
            continue

        if in_contents:
            # Stay in contents mode while entries are just numbered section names
            if el.name == "li" or re.match(r"^\d", text.strip()):
                continue
            # First real content section ends contents mode
            in_contents = False

        # Stop completely once we hit unwanted sections
        if normalized_text in stop_sections:
            print("STOPPING AT:", repr(normalized_text))
            break

        # Skip standalone container headings that are not useful in the markdown output
        if normalized_text in {"profile", "story", "gameplay", "musical themes"} and el.name in ["h2", "h3", "h4"]:
            continue

        if el.name in heading_level_map:
            paragraphs.append(f"{heading_level_map[el.name]} {normalized_text.title()}")
            continue

        paragraphs.append(text)

    return "\n\n".join(paragraphs).strip()


def render_lore_markdown(data):

    return f"""
---
title: {data['title']}
source_url: {data['source_url']}
category: {data['category']}
game: {data['game']}
last_scraped: {date.today()}
---

# Summary

{data['summary']}

# Detailed Lore

{data['detailed_lore']}
"""


title = "Yevon"

# Fetch and extract text
html = fetch_page_html(title)
text = html_to_text(html)

# Parse text into structured fields
paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
summary = paragraphs[1] if paragraphs else ""
detailed_lore = "\n\n".join(paragraphs[2:]) if len(paragraphs) > 1 else ""

data = {
    "title": title,
    "source_url": f"https://finalfantasy.fandom.com/wiki/{title.replace(' ', '_')}",
    "category": "Group",
    "game": "Final Fantasy X",
    "summary": summary,
    "detailed_lore": detailed_lore,
}

# Render markdown
formatted = render_lore_markdown(data)

# Save file
base_dir = Path(__file__).resolve().parent.parent
output_dir = base_dir / "data" / "lore_clean"
output_dir.mkdir(parents=True, exist_ok=True)

filename = title.lower().replace(" ", "_") + ".md"
output_path = output_dir / filename

with open(output_path, "w", encoding="utf-8") as f:
    f.write(formatted)

print("Saved to:", output_path)
