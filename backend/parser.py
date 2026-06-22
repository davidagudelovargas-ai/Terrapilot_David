from __future__ import annotations

import re
import unicodedata
from typing import Any

try:
    from .semantic import parse_semantic_intent
except ImportError:
    from semantic import parse_semantic_intent


SHAPE_PATTERNS = (
    (r"\bl[- ]?shape(?:d)?\b", "L"),
    (r"\bu[- ]?shape(?:d)?\b|courtyard open", "U"),
    (r"\bo[- ]?shape(?:d)?\b|central courtyard|\bcourtyard[- ]?shape(?:d)?\b|\bcourtyard\b", "O"),
    (r"\bh[- ]?shape(?:d)?\b", "H"),
    (r"\bt[- ]?shape(?:d)?\b", "T"),
    (r"\bbar\b|\blinear\b", "I"),
    (r"\bx[- ]?shape(?:d)?\b", "X"),
    (r"\by[- ]?shape(?:d)?\b", "Y"),
    (r"\bc[- ]?shape(?:d)?\b", "C"),
    (r"\be[- ]?shape(?:d)?\b", "E"),
)


DIRECTION_ALIASES = {
    "north": ("north", "norte", "arriba"),
    "south": ("south", "sur", "abajo"),
    "east": ("east", "este", "right", "derecha"),
    "west": ("west", "oeste", "left", "izquierda"),
}


def _plain(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(char for char in normalized if not unicodedata.combining(char)).lower().strip()


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def _direction_from_text(text: str, default: str | None = None) -> str | None:
    best: tuple[int, str] | None = None
    for direction, aliases in DIRECTION_ALIASES.items():
        for alias in aliases:
            index = text.find(alias)
            if index != -1 and (best is None or index < best[0]):
                best = (index, direction)
    return best[1] if best else default


def _wing_target_from_text(text: str, default: str = "east") -> str:
    side_aliases = {
        "right": ("right", "derecha"),
        "left": ("left", "izquierda"),
        "north": ("north", "norte", "arriba"),
        "south": ("south", "sur", "abajo"),
        "east": ("east", "este"),
        "west": ("west", "oeste"),
    }
    best: tuple[int, str] | None = None
    for side, aliases in side_aliases.items():
        for alias in aliases:
            index = text.find(alias)
            if index != -1 and (best is None or index < best[0]):
                best = (index, side)
    return best[1] if best else default


def _direction_near(text: str, anchors: tuple[str, ...], default: str | None = None) -> str | None:
    for anchor in anchors:
        index = text.find(anchor)
        if index == -1:
            continue
        window = text[index: index + 120]
        direction = _direction_from_text(window)
        if direction:
            return direction
    return default


def _semantic_memory(current: dict[str, Any] | None) -> dict[str, Any]:
    backend = (current or {}).get("backend", {})
    memory = backend.get("semantic_memory", {})
    return memory if isinstance(memory, dict) else {}


def _semantic_factor(text: str, default: float = 1.15) -> float:
    percent = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    if percent:
        return 1 + float(percent.group(1)) / 100
    if re.search(r"\b(too small|pequeno|pequena|chico|chica|not enough|mas grande|larger|bigger)\b", text):
        return default
    return default


def _semantic_intent(prompt: str, current: dict[str, Any] | None) -> dict[str, Any] | None:
    return parse_semantic_intent(prompt, current)


def infer_building_type(text: str, default: str = "I") -> str:
    for pattern, building_type in SHAPE_PATTERNS:
        if re.search(pattern, text):
            return building_type
    return default


def classify_command(prompt: str) -> str:
    lower = _plain(prompt)
    if _semantic_intent(prompt, None):
        return "semantic_manipulation"
    if re.search(r"\b(reset|start over|reset design|create a new design|generate a new project)\b", lower):
        return "new_design"
    if re.search(
        r"show fewer control points|show every angle point|show corner points|"
        r"show all footprint corners|show all control points|show semantic handles|"
        r"simplify the editing handles|make the shape easier to edit",
        lower,
    ):
        return "ui"
    if re.search(
        r"site coverage|target fsr|floor space ratio|same gfa|preserve gfa|target gfa|max height",
        lower,
    ):
        return "constraint"
    if re.search(r"\b(build|create|generate|design)\b", lower):
        return "new_design"
    if re.search(r"\bsite\b|\bplot\b", lower) and re.search(
        r"change|make|into|\d+(?:\.\d+)?\s*m?\s*(?:x|×|by)", lower
    ):
        return "site"
    return "building"


def parse_prompt(prompt: str, current: dict[str, Any] | None = None) -> dict[str, Any]:
    lower = _plain(prompt)
    pending_autofit = (
        (current or {})
        .get("backend", {})
        .get("semantic_memory", {})
        .get("pending_autofit")
    )
    if pending_autofit:
        if re.search(r"\b(apply it|yes|continue|si|aplicalo|apliquelo|ok|okay)\b", lower):
            return {"command_type": "autofit", "action": "apply_autofit"}
        if re.search(r"\b(cancel|no|mant[eé]n la anterior|manten la anterior|keep previous)\b", lower):
            return {"command_type": "autofit", "action": "cancel_autofit"}
    semantic = _semantic_intent(prompt, current)
    if semantic:
        return semantic
    command_type = classify_command(prompt)
    backend = (current or {}).get("backend", {})
    current_type = str(backend.get("building_type", "I"))
    current_floors = int(
        (current or {}).get("building", {}).get(
            "floors", backend.get("floors", (current or {}).get("floors", 2))
        )
    )
    site_match = re.search(
        r"(\d+(?:\.\d+)?)\s*m?\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)\s*m?",
        lower,
    )
    area_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:sqm|m2|m²|square metres?)", lower)
    floors_match = re.search(r"(\d+)\s*[- ]?(?:storey|story|floors?)", lower)
    rotate_match = re.search(
        r"rotate(?: the (?:house|building))?\s+(-?\d+(?:\.\d+)?)", lower
    )
    vertex_match = re.search(
        r"move vertex\s+(\d+)\s+(?:to the\s+)?(left|right|up|down)", lower
    )
    shape_type = infer_building_type(
        lower, "L" if "french" in lower else current_type
    )
    current_style = str(
        (current or {}).get("building", {}).get(
            "style", (current or {}).get("buildingStyle", "Contemporary")
        )
    )
    style = "French house" if "french" in lower else current_style
    floors = int(floors_match.group(1)) if floors_match else (
        2 if "french" in lower and command_type == "new_design" else current_floors
    )
    current_site_area = (current or {}).get("site", {}).get("area")
    site_area = float(current_site_area) if current_site_area else None
    default_area = float(backend.get("area", 900))
    if site_match:
        site_area = float(site_match.group(1)) * float(site_match.group(2))
        default_area = site_area * 0.45
    area = float(area_match.group(1)) if area_match else default_area

    if command_type == "ui":
        if re.search(r"show every angle point|show corner points|show all footprint corners", lower):
            mode = "corner"
        elif re.search(r"show all control points", lower):
            mode = "full"
        else:
            mode = "semantic"
        return {"command_type": "ui", "action": "set_handle_mode", "mode": mode}

    if command_type == "new_design":
        if re.search(r"\b(reset(?: design)?|start over)\b", lower):
            return {"command_type": "new_design", "action": "reset"}
        return {
            "command_type": "new_design",
            "action": "generate",
            "area": area,
            "site_area": site_area,
            "site_width": float(site_match.group(1)) if site_match else None,
            "site_depth": float(site_match.group(2)) if site_match else None,
            "building_type": shape_type,
            "floors": floors,
            "height_m": floors * 3.3,
            "style": style,
            "roof_type": "mansard" if style == "French house" else "flat",
        }

    if command_type == "site":
        if site_match:
            return {
                "command_type": "site",
                "action": "resize_site",
                "width": float(site_match.group(1)),
                "depth": float(site_match.group(2)),
                "shape": "l-shape" if re.search(r"l[- ]?shape", lower) else None,
            }
        if re.search(r"l[- ]?shape", lower):
            return {"command_type": "site", "action": "change_site_shape", "shape": "l-shape"}

    if command_type == "constraint":
        coverage = re.search(
            r"(?:use only|reduce (?:site )?coverage to|site coverage(?: to)?).*?(\d+(?:\.\d+)?)\s*%",
            lower,
        )
        if coverage:
            return {
                "command_type": "constraint",
                "action": "set_coverage",
                "coverage": float(coverage.group(1)) / 100,
            }
        fsr = re.search(r"(?:target\s+)?fsr\s*(?:to|of)?\s*(\d+(?:\.\d+)?)", lower)
        if fsr:
            return {
                "command_type": "constraint",
                "action": "set_fsr",
                "fsr": float(fsr.group(1)),
            }
        if re.search(r"same gfa|preserve gfa", lower):
            return {
                "command_type": "constraint",
                "action": "preserve_gfa_reduce_footprint",
            }

    if re.search(r"simplify the building shape|reduce the number of corners", lower):
        return {"command_type": "building", "action": "change_shape", "building_type": "I", "reason": "simplify"}
    if "make the shape more complex" in lower:
        return {"command_type": "building", "action": "change_shape", "building_type": "O" if current_type in {"U", "O"} else "H", "reason": "complex"}
    if re.search(r"add (?:a )?courtyard", lower):
        return {"command_type": "building", "action": "change_shape", "building_type": "O" if current_type == "U" else "U", "reason": "courtyard"}
    if re.search(r"make (?:the )?plan l[- ]?shape", lower):
        return {"command_type": "building", "action": "change_shape", "building_type": "L"}
    if (
        re.search(r"\b(change|make|turn|convert)\b", lower)
        and re.search(r"\b(building|plan|shape|massing|courtyard)\b", lower)
        and shape_type != current_type
    ):
        return {"command_type": "building", "action": "change_shape", "building_type": shape_type}
    if re.search(r"add (?:a )?side wing", lower):
        next_type = "L" if current_type == "I" else "T" if current_type == "L" else "H"
        return {"command_type": "building", "action": "change_shape", "building_type": next_type, "reason": "side_wing"}
    if "make the plan more articulated" in lower:
        return {"command_type": "building", "action": "change_shape", "building_type": "E", "reason": "articulated"}
    if re.search(r"\bchange to\b.*(?:shape|courtyard)", lower):
        return {"command_type": "building", "action": "change_shape", "building_type": shape_type}
    if floors_match:
        return {"command_type": "building", "action": "change_floors", "floors": floors}
    if "make it taller" in lower:
        return {"command_type": "building", "action": "adjust_height", "height_delta": 3.3}
    if "footprint smaller" in lower:
        return {"command_type": "building", "action": "scale_footprint", "factor": 0.82}
    if rotate_match:
        return {"command_type": "building", "action": "rotate", "angle": float(rotate_match.group(1))}
    if re.search(r"north[- ]?east corner outward", lower):
        return {"command_type": "building", "action": "edit_control_point", "target": "north east corner", "move_by_xy": [1.5, 1.5]}
    if vertex_match:
        direction = vertex_match.group(2)
        vector = {"left": [-1, 0], "right": [1, 0], "up": [0, 1], "down": [0, -1]}[direction]
        return {"command_type": "building", "action": "edit_control_point", "vertex_number": int(vertex_match.group(1)), "move_by_xy": vector}
    return {"command_type": command_type, "action": "unknown"}
