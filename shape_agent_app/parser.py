from __future__ import annotations

import re

from .utils import clamp


NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def _site_dimensions(text: str) -> tuple[float, float] | None:
    for pattern in (
        r"(\d+(?:\.\d+)?)\s*m?\s*[x×]\s*(\d+(?:\.\d+)?)\s*m?",
        r"(\d+(?:\.\d+)?)\s*m?\s+by\s+(\d+(?:\.\d+)?)\s*m?",
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1)), float(match.group(2))
    return None


def _floors(text: str) -> int | None:
    match = re.search(r"(\d+)\s*[- ]?(?:storey|story|floors?)", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    for word, value in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\s*[- ]?(?:storey|story|floors?)", text, re.IGNORECASE):
            return value
    return None


def parse_prompt(prompt: str) -> dict[str, object]:
    text = prompt.strip()
    lower = text.lower()
    dimensions = _site_dimensions(text)
    floors = _floors(text)

    if any(word in lower for word in ("build", "create", "generate", "design", "propose")) and (
        dimensions or "site" in lower or "plot" in lower
    ):
        width, depth = dimensions or (20.0, 24.0)
        style_match = re.search(r"(french|modern|contemporary|traditional)", lower)
        style = f"{(style_match.group(1) if style_match else 'modern').title()} house"
        return {
            "action": "generate_house",
            "width": width,
            "depth": depth,
            "floors": floors or 2,
            "style": style,
            "site_shape": "L-shaped" if re.search(r"\bl[- ]?shaped", lower) else "Rectangle",
        }

    if "l-shaped" in lower and any(word in lower for word in ("site", "plot")):
        return {"action": "change_site_to_l_shape"}
    if "courtyard" in lower:
        return {"action": "add_courtyard"}
    if "wing" in lower or ("plan" in lower and "l-shaped" in lower):
        amount = re.search(r"(\d+(?:\.\d+)?)\s*m", lower)
        return {"action": "stretch_wing", "amount": float(amount.group(1)) if amount else 2.0}
    if "rotate" in lower:
        angle = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:degrees?|°)?", lower)
        return {"action": "rotate_house", "angle": float(angle.group(1)) if angle else 20.0}
    vertex = re.search(
        r"(?:move|shift)\s+(?:vertex\s*)?v?(\d+).*?(-?\d+(?:\.\d+)?)\s*m?\s*(left|right|up|down|north|south|east|west)",
        lower,
    )
    if vertex:
        distance = float(vertex.group(2))
        direction = vertex.group(3)
        dx = distance * (-1 if direction in ("left", "west") else 1 if direction in ("right", "east") else 0)
        dy = distance * (-1 if direction in ("down", "south") else 1 if direction in ("up", "north") else 0)
        return {"action": "move_vertex", "vertex_index": int(vertex.group(1)) - 1, "dx": dx, "dy": dy}
    if floors is not None:
        return {"action": "set_floors", "floors": floors}
    coverage = re.search(r"(?:coverage|use only)\D{0,12}(\d+(?:\.\d+)?)\s*%", lower)
    if coverage:
        return {"action": "set_coverage", "coverage": clamp(float(coverage.group(1)) / 100.0, 0.1, 0.85)}
    return {"action": "unknown", "prompt": text}
