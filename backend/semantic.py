from __future__ import annotations

import re
import unicodedata
from typing import Any

try:
    from .llm_semantic import LlmConfigError, LlmSemanticError, llm_provider_enabled, request_semantic_frame
except ImportError:
    from llm_semantic import LlmConfigError, LlmSemanticError, llm_provider_enabled, request_semantic_frame


DIRECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "north": ("north", "norte", "arriba"),
    "south": ("south", "sur", "abajo"),
    "east": ("east", "este", "right side", "lado derecho"),
    "west": ("west", "oeste", "left side", "lado izquierdo"),
}

WING_ALIASES: dict[str, tuple[str, ...]] = {
    "right": ("right wing", "right arm", "right leg", "ala derecha", "brazo derecho", "lado derecho"),
    "left": ("left wing", "left arm", "left leg", "ala izquierda", "brazo izquierdo", "lado izquierdo"),
    "north": ("north wing", "north arm", "ala norte", "brazo norte"),
    "south": ("south wing", "south arm", "ala sur", "brazo sur"),
    "east": ("east wing", "east arm", "ala este", "brazo este"),
    "west": ("west wing", "west arm", "ala oeste", "brazo oeste"),
}

SHAPE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bl[- ]?shape(?:d)?\b|\bforma\s+l\b", "L"),
    (r"\bu[- ]?shape(?:d)?\b|\bforma\s+u\b|open courtyard", "U"),
    (r"\bo[- ]?shape(?:d)?\b|\bforma\s+o\b|central courtyard|courtyard[- ]?shape(?:d)?|courtyard building|\bcourtyard\b", "O"),
    (r"\bh[- ]?shape(?:d)?\b|\bforma\s+h\b", "H"),
    (r"\bt[- ]?shape(?:d)?\b|\bforma\s+t\b", "T"),
    (r"\bx[- ]?shape(?:d)?\b|\bforma\s+x\b", "X"),
    (r"\by[- ]?shape(?:d)?\b|\bforma\s+y\b", "Y"),
    (r"\bc[- ]?shape(?:d)?\b|\bforma\s+c\b", "C"),
    (r"\be[- ]?shape(?:d)?\b|\bforma\s+e\b", "E"),
    (r"\bbar\b|\blinear\b|\bbarra\b", "I"),
)

DIMENSION_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*m?\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)\s*m?",
)


def _plain(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(char for char in normalized if not unicodedata.combining(char)).lower().strip()


def _semantic_memory(current: dict[str, Any] | None) -> dict[str, Any]:
    backend = (current or {}).get("backend", {})
    memory = backend.get("semantic_memory", {})
    return memory if isinstance(memory, dict) else {}


def _direction_from_text(text: str, default: str | None = None) -> str | None:
    best: tuple[int, str] | None = None
    for direction, aliases in DIRECTION_ALIASES.items():
        for alias in aliases:
            index = text.find(alias)
            if index != -1 and (best is None or index < best[0]):
                best = (index, direction)
    return best[1] if best else default


def _direction_near(text: str, anchors: tuple[str, ...], default: str | None = None) -> str | None:
    for anchor in anchors:
        index = text.find(anchor)
        if index == -1:
            continue
        direction = _direction_from_text(text[index: index + 140])
        if direction:
            return direction
        direction = _direction_from_text(text[max(0, index - 35): index])
        if direction:
            return direction
    return default


def _shape_from_text(text: str) -> str | None:
    for pattern, building_type in SHAPE_PATTERNS:
        if re.search(pattern, text):
            return building_type
    return None


def _alternative_shape(rejected_shape: str | None, current: dict[str, Any] | None) -> str:
    current_type = str(((current or {}).get("backend") or {}).get("building_type", "I")).upper()
    rejected = (rejected_shape or current_type).upper()
    for candidate in ("H", "O", "U", "T", "L"):
        if candidate != rejected and candidate != current_type:
            return candidate
    return "H" if current_type != "H" else "O"


def _wing_target_from_text(text: str, memory: dict[str, Any] | None = None, default: str = "east") -> str:
    best: tuple[int, str] | None = None
    for wing, aliases in WING_ALIASES.items():
        for alias in aliases:
            index = text.find(alias)
            if index != -1 and (best is None or index < best[0]):
                best = (index, wing)
    if best:
        return best[1]
    remembered = ((memory or {}).get("target_elements") or {}).get("wing")
    if isinstance(remembered, str) and remembered:
        return remembered
    return default


def _resolve_wing(target: str) -> str:
    return {
        "right": "east",
        "left": "west",
        "up": "north",
        "down": "south",
    }.get(target, target)


def _program_from_text(text: str) -> str | None:
    program_terms = {
        "living_room": ("living room", "living", "sala", "salon", "estar"),
        "commercial": ("commercial", "retail", "comercial", "tienda"),
        "office": ("office", "oficina", "workspace"),
        "public_access": ("visitors", "visitantes", "access", "acceso", "entrada"),
    }
    for program, terms in program_terms.items():
        if any(term in text for term in terms):
            return program
    return None


def _building_program_from_text(text: str) -> str | None:
    program_terms = {
        "office": ("office", "offices", "workspace", "workplace", "oficina", "oficinas"),
        "housing": ("housing", "residential", "vivienda", "residencial"),
        "cultural_center": ("cultural center", "cultural centre", "centro cultural"),
        "education": ("school", "classroom", "education", "educational", "colegio", "aulas"),
        "mixed_use": ("mixed-use", "mixed use", "uso mixto"),
    }
    for program, terms in program_terms.items():
        if any(term in text for term in terms):
            return program
    return None


def _height_category_from_text(text: str) -> tuple[str, int] | None:
    if re.search(r"\bmid[- ]?rise|media altura\b", text):
        return "mid-rise", 6
    if re.search(r"\blow[- ]?rise|baja altura\b", text):
        return "low-rise", 3
    if re.search(r"\bhigh[- ]?rise|alta altura\b", text):
        return "high-rise", 12
    return None


def _site_dimensions_from_text(text: str) -> tuple[float, float] | None:
    match = DIMENSION_PATTERN.search(text)
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


def _criteria_from_text(text: str) -> list[str]:
    criteria: list[str] = []
    if re.search(r"\bcompact|compacta|compacto\b", text):
        criteria.append("compactness")
    if re.search(r"\bdaylight|sunlight|light|luz|iluminacion\b", text):
        criteria.append("daylight")
    if re.search(r"\baccess|entrada|acceso|public|visitors\b", text):
        criteria.append("access")
    if re.search(r"\bprogram flexibility|future program|flexible|flexibilidad|programa futuro\b", text):
        criteria.append("program_flexibility")
    if re.search(r"\bopen space|outdoor|patio|courtyard|void\b", text):
        criteria.append("open_space")
    return list(dict.fromkeys(criteria))


def _shape_selection_target(criteria: list[str], avoid_shape: str | None) -> str:
    if "open_space" in criteria:
        return "O" if avoid_shape != "O" else "U"
    if {"daylight", "program_flexibility"} & set(criteria):
        return "H" if avoid_shape != "H" else "U"
    return "H" if avoid_shape != "H" else "O"


def _is_shape_selection_request(text: str, criteria: list[str]) -> bool:
    asks_shape_choice = bool(
        re.search(r"\b(choose|select|pick|suggest|decide|elige|escoge|selecciona|dame)\b", text)
        and re.search(r"\b(footprint|shape|forma|massing|building|edificio|plan)\b", text)
    )
    broad_initial_brief = bool(
        re.search(r"\b(i need|necesito|quiero)\b", text)
        and re.search(r"\b(building|edificio)\b", text)
        and criteria
    )
    return asks_shape_choice or broad_initial_brief


def _semantic_factor(text: str, default: float = 1.15) -> float:
    percent = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    reduce = bool(re.search(r"\b(reduce|decrease|smaller|less|reducir|disminuir|menos|mas pequeno)\b", text))
    if percent:
        value = float(percent.group(1)) / 100
        return max(0.05, 1 - value) if reduce else 1 + value
    if reduce:
        return 0.88
    return default


def _constraints(text: str) -> dict[str, bool]:
    preserve_placement = bool(
        re.search(r"\b(keep|preserve|maintain|mant[eé]n|mantener|conserva)\b", text)
        and re.search(r"\b(previous|placement|ubicacion|emplazamiento|site|sitio)\b", text)
    )
    return {
        "preserve_site": True,
        "preserve_floors": True,
        "preserve_style": True,
        "preserve_height_metadata": True,
        "preserve_placement": preserve_placement,
    }


def _operation(operation_type: str, **kwargs: Any) -> dict[str, Any]:
    return {"type": operation_type, **{key: value for key, value in kwargs.items() if value is not None}}


def _intent(
    *,
    action: str,
    family: str,
    targets: dict[str, Any],
    operations: list[dict[str, Any]],
    text: str,
    factor: float | None = None,
    memory: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    frame = {
        "intent_family": family,
        "targets": targets,
        "operations": operations,
        "constraints": _constraints(text),
    }
    if factor is not None:
        frame["factor"] = factor
    result = {
        "command_type": "semantic_manipulation",
        "action": action,
        "intent_family": family,
        "targets": targets,
        "semantic_frame": frame,
    }
    if factor is not None:
        result["factor"] = factor
    if memory and memory.get("last_intent_family"):
        result["previous_intent_family"] = memory["last_intent_family"]
    if extra:
        result.update(extra)
    return result


def _llm_error_intent(message: str) -> dict[str, Any]:
    trace = {
        "provider": "cloudflare",
        "called": False,
        "valid_json": False,
        "error": message,
    }
    return {
        "command_type": "semantic_manipulation",
        "action": "llm_error",
        "intent_family": "llm_error",
        "targets": {"error": message},
        "semantic_frame": {
            "intent_family": "llm_error",
            "targets": {"error": message},
            "operations": [],
            "selected_operations": [],
            "llm_trace": trace,
        },
    }


def _family_from_operations(operations: list[dict[str, Any]]) -> tuple[str, str]:
    names = {str(operation.get("type", "")) for operation in operations}
    for tool in (
        "adjust_footprint_preserve_gfa",
        "prioritize_directional_views",
        "place_access_point",
        "reselect_shape_with_constraints",
        "set_height_category",
        "set_building_program",
    ):
        if tool in names:
            return "architectural_tool_router", tool
    if {"courtyard_creation", "courtyard_orientation"} & names:
        return "courtyard_facade_orientation", "orient_courtyard_facade"
    if {"resize_wing", "assign_program_to_wing"} & names:
        return "wing_manipulation", "resize_wing"
    if "extend_facade" in names:
        return "facade_edge_manipulation", "extend_facade"
    if "shape_reselection" in names:
        return "shape_reselection", "reselect_shape"
    if "shape_selection" in names or "evaluate_candidate_shapes" in names:
        return "shape_selection_by_criteria", "select_shape_by_criteria"
    if "area_adjustment" in names:
        return "area_proportion", "adjust_area_proportion"
    return "llm_semantic_frame", "semantic_manipulation"


def _targets_from_llm_frame(frame: dict[str, Any]) -> dict[str, Any]:
    targets: dict[str, Any] = {
        "criteria": frame.get("design_goals", []),
        "references": frame.get("references", {}),
    }
    avoid = frame.get("avoid", [])
    if avoid:
        targets["avoid"] = avoid
    if any(item in avoid for item in ("simple_bar", "bar", "linear")):
        targets["avoid_shape"] = "I"
    candidate_shapes = frame.get("candidate_shapes", [])
    if candidate_shapes:
        targets["candidate_shapes"] = [
            candidate.get("shape")
            for candidate in candidate_shapes
            if isinstance(candidate, dict) and candidate.get("shape")
        ]

    operations = frame.get("selected_operations") or frame.get("operations") or []
    for operation in operations:
        if not isinstance(operation, dict):
            continue
        operation_type = operation.get("type")
        if operation_type in {"shape_selection", "shape_reselection"}:
            target_shape = operation.get("target_shape") or operation.get("shape")
            if target_shape:
                targets["target_shape"] = target_shape
        if operation_type in {"resize_wing", "assign_program_to_wing"}:
            target = operation.get("target") or operation.get("user_target")
            if target:
                targets["wing"] = target
                targets["resolved_wing"] = _resolve_wing(str(target))
            if operation.get("program"):
                targets["program"] = operation["program"]
        if operation_type in {"orientation_alignment", "courtyard_orientation"} and operation.get("direction"):
            key = "facade_orientation" if operation_type == "orientation_alignment" else "courtyard_orientation"
            targets[key] = operation["direction"]
        if operation_type == "area_adjustment" and operation.get("factor"):
            targets["area"] = operation.get("target", "footprint")
        if operation_type == "set_building_program" and operation.get("program"):
            targets["program"] = operation["program"]
        if operation_type == "set_height_category":
            if operation.get("category"):
                targets["height_category"] = operation["category"]
            if operation.get("floors"):
                targets["floors"] = operation["floors"]
        if operation_type == "prioritize_directional_views" and operation.get("direction"):
            targets["view_direction"] = operation["direction"]
        if operation_type == "place_access_point":
            if operation.get("direction"):
                targets["access_direction"] = operation["direction"]
            if operation.get("access_type"):
                targets["access_type"] = operation["access_type"]
        if operation_type == "adjust_footprint_preserve_gfa":
            targets["area"] = "footprint"
            targets["preserve_gfa"] = True
        if operation_type == "reselect_shape_with_constraints":
            if operation.get("avoid"):
                targets["avoid"] = operation["avoid"]
            if operation.get("prefer"):
                targets["candidate_shapes"] = operation["prefer"]
    return targets


def _should_try_llm(text: str) -> bool:
    simple_floor_change = re.search(r"\b(make|set|change|haz|hacer)\b.{0,20}\b\d+\s*[- ]?(?:storey|story|floors?|pisos?)\b", text)
    simple_generation = (
        re.search(r"\b(build|create|generate|design|construye|crea|genera)\b", text)
        and DIMENSION_PATTERN.search(text)
        and not _criteria_from_text(text)
    )
    if simple_floor_change or simple_generation:
        return False
    return bool(
        _criteria_from_text(text)
        or re.search(
            r"\b(rigid|flexible|better|compact|daylight|access|program|patio|courtyard|wing|facade|fachada|ala|"
            r"rigida|flexible|mejor|compacta|compacto|luz|acceso|programa|simple bar|barra)\b",
            text,
        )
    )


def _intent_from_llm_frame(prompt: str, current: dict[str, Any] | None, text: str) -> dict[str, Any] | None:
    if not _should_try_llm(text) or not llm_provider_enabled():
        return None
    try:
        frame = request_semantic_frame(prompt, current)
    except (LlmConfigError, LlmSemanticError) as error:
        return _llm_error_intent(str(error))

    operations = [operation for operation in frame.get("selected_operations", []) if isinstance(operation, dict)]
    family, action = _family_from_operations(operations)
    targets = _targets_from_llm_frame(frame)
    frame["intent_family"] = family
    frame["targets"] = targets
    frame["operations"] = operations
    frame["constraints"] = frame.get("constraints") or _constraints(_plain(prompt))
    result = {
        "command_type": "semantic_manipulation",
        "action": action,
        "intent_family": family,
        "targets": targets,
        "semantic_frame": frame,
    }
    factor = next((operation.get("factor") for operation in operations if operation.get("factor")), None)
    if factor is not None:
        result["factor"] = factor
    memory = _semantic_memory(current)
    if memory.get("last_intent_family"):
        result["previous_intent_family"] = memory["last_intent_family"]
    return result


def _architectural_tool_intent(text: str, memory: dict[str, Any]) -> dict[str, Any] | None:
    if re.search(r"\b(patio|courtyard|court|void|vacio|jardin|patios)\b", text):
        return None

    operations: list[dict[str, Any]] = []
    targets: dict[str, Any] = {}

    program = _building_program_from_text(text)
    if program and re.search(r"\b(generate|create|build|design|building|edificio|housing|center|centre|school)\b", text):
        operations.append(_operation("set_building_program", program=program))
        targets["program"] = program

    height = _height_category_from_text(text)
    if height:
        category, floors = height
        operations.append(_operation("set_height_category", category=category, floors=floors))
        targets["height_category"] = category
        targets["floors"] = floors

    if re.search(r"\b(view|views|vista|vistas|face|facing|orient)\b", text):
        direction = _direction_near(text, ("view", "views", "vista", "vistas", "face", "facing", "orient"), None)
        if direction:
            operations.append(_operation(
                "prioritize_directional_views",
                direction=direction,
                target="main_wings",
            ))
            targets["view_direction"] = direction
            targets["view_target"] = "main_wings"

    access_requested = re.search(r"\b(pedestrian|entrance|entry|arrival|plaza|access|acceso|entrada)\b", text)
    if access_requested:
        direction = _direction_near(text, ("pedestrian", "entrance", "entry", "arrival", "plaza", "access", "acceso", "entrada"), None)
        if direction:
            operations.append(_operation(
                "place_access_point",
                access_type="pedestrian",
                direction=direction,
                with_plaza=bool(re.search(r"\b(plaza|arrival|llegada)\b", text)),
            ))
            targets["access_type"] = "pedestrian"
            targets["access_direction"] = direction

    preserve_gfa = bool(re.search(r"\b(preserve|keep|maintain)\b.{0,40}\b(gfa|area)\b|\b(gfa|area)\b.{0,40}\b(preserve|keep|maintain)\b", text))
    reduce_footprint = bool(re.search(r"\b(reduce|smaller|less|decrease)\b.{0,40}\b(footprint|huella)\b|\b(footprint|huella)\b.{0,40}\b(reduce|smaller|less|decrease)\b", text))
    if reduce_footprint and preserve_gfa:
        factor = _semantic_factor(text, 0.82)
        operations.append(_operation(
            "adjust_footprint_preserve_gfa",
            target="footprint",
            factor=factor,
            compensate_with_floors=True,
        ))
        targets["area"] = "footprint"
        targets["preserve_gfa"] = True
        targets["footprint_factor"] = factor

    avoid_simple_bar = bool(re.search(r"\b(avoid|not|no|sin)\b.{0,35}\b(simple\s+)?bar\b|\b(simple\s+)?bar[- ]?shaped\b", text))
    if avoid_simple_bar and not _is_shape_selection_request(text, _criteria_from_text(text)):
        preferred = ["H", "U", "O", "S"]
        operations.append(_operation(
            "reselect_shape_with_constraints",
            avoid=["simple_bar", "I"],
            prefer=preferred,
            must_fit_site=True,
        ))
        targets["avoid"] = ["simple_bar", "I"]
        targets["candidate_shapes"] = preferred

    if not operations:
        return None

    if "adjust_footprint_preserve_gfa" in {operation["type"] for operation in operations}:
        action = "adjust_footprint_preserve_gfa"
    elif "prioritize_directional_views" in {operation["type"] for operation in operations}:
        action = "prioritize_directional_views"
    elif "place_access_point" in {operation["type"] for operation in operations}:
        action = "place_access_point"
    elif "reselect_shape_with_constraints" in {operation["type"] for operation in operations}:
        action = "reselect_shape_with_constraints"
    elif "set_height_category" in {operation["type"] for operation in operations}:
        action = "set_height_category"
    else:
        action = "set_building_program"

    return _intent(
        action=action,
        family="architectural_tool_router",
        targets=targets,
        operations=operations,
        text=text,
        memory=memory,
    )


def parse_semantic_intent(prompt: str, current: dict[str, Any] | None) -> dict[str, Any] | None:
    text = _plain(prompt)
    memory = _semantic_memory(current)

    architectural_tool = _architectural_tool_intent(text, memory)
    if architectural_tool:
        return architectural_tool

    llm_intent = _intent_from_llm_frame(prompt, current, text)
    if llm_intent:
        return llm_intent

    criteria = _criteria_from_text(text)
    avoid_shape = "I" if re.search(r"\b(not|avoid|no|sin)\b.{0,28}\b(simple\s+)?bar\b", text) else None
    if _is_shape_selection_request(text, criteria):
        dimensions = _site_dimensions_from_text(text)
        target_shape = _shape_selection_target(criteria, avoid_shape)
        targets: dict[str, Any] = {
            "criteria": criteria or ["architectural_fit"],
            "target_shape": target_shape,
            "candidate_shapes": ["H", "U", "O"],
        }
        if avoid_shape:
            targets["avoid_shape"] = avoid_shape
        if dimensions:
            targets["site_width"], targets["site_depth"] = dimensions
        return _intent(
            action="select_shape_by_criteria",
            family="shape_selection_by_criteria",
            targets=targets,
            operations=[
                _operation(
                    "evaluate_candidate_shapes",
                    candidates=targets["candidate_shapes"],
                    criteria=targets["criteria"],
                    avoid_shape=avoid_shape,
                ),
                _operation("shape_selection", target_shape=target_shape, reason="criteria_fit"),
            ],
            text=text,
            memory=memory,
        )

    has_courtyard = bool(re.search(r"\b(patio|courtyard|court|void|vacio|jardin|carve|patios)\b", text))
    has_facade = bool(re.search(r"\b(fachada|facade|edge|street|calle|access|acceso|entrada|frontage)\b", text))
    has_wing_word = bool(re.search(r"\b(wing|ala|arm|brazo|leg|pierna)\b", text))
    asks_bigger = bool(
        re.search(r"\b(mas grande|larger|bigger|extend|stretch|aumenta|increase|asimetr|asymmetr|larger than)\b", text)
    )
    asks_narrow = bool(re.search(r"\b(too narrow|narrow|angosta|estrecha|muy delgada|too thin)\b", text))
    side = _wing_target_from_text(text, None, "")
    program = _program_from_text(text)
    localized_area = bool(re.search(r"\b(mas area|more area|area)\b", text) and side)

    if (
        re.search(r"\b(change|turn|convert)\b", text)
        and re.search(r"\b(shape|building|plan|massing|courtyard)\b", text)
        and _shape_from_text(text)
    ):
        return None

    if re.search(r"\b(do not like|don't like|no me gusta|otra forma|another shape|another option|otra opcion)\b", text):
        rejected_shape = _shape_from_text(text)
        target_shape = _alternative_shape(rejected_shape, current)
        targets = {"rejected_shape": rejected_shape, "target_shape": target_shape}
        return _intent(
            action="reselect_shape",
            family="shape_reselection",
            targets=targets,
            operations=[
                _operation("shape_reselection", rejected_shape=rejected_shape, target_shape=target_shape),
                _operation("shape_selection", target_shape=target_shape),
            ],
            text=text,
            memory=memory,
        )

    if (program and side) or ((has_wing_word or localized_area) and asks_bigger):
        target = side or _wing_target_from_text(text, memory)
        resolved = _resolve_wing(target)
        factor = _semantic_factor(text, 1.18)
        operations: list[dict[str, Any]] = []
        if program:
            operations.append(_operation("assign_program_to_wing", target=resolved, user_target=target, program=program))
        operations.append(_operation("resize_wing", target=resolved, user_target=target, factor=factor))
        targets = {"wing": target, "resolved_wing": resolved}
        if program:
            targets["program"] = program
        return _intent(
            action="resize_wing",
            family="wing_manipulation",
            targets=targets,
            operations=operations,
            text=text,
            factor=factor,
            memory=memory,
        )

    if has_facade and asks_narrow:
        direction = _direction_near(text, ("facade", "fachada", "edge", "street", "calle"))
        targets = {"facade": "long_facade"}
        if direction:
            targets["facade_orientation"] = direction
        return _intent(
            action="extend_facade",
            family="facade_edge_manipulation",
            targets=targets,
            operations=[_operation("extend_facade", target="long_facade", direction=direction, factor=1.12)],
            text=text,
            factor=1.12,
            memory=memory,
        )

    if has_courtyard:
        courtyard_direction = _direction_near(text, ("patio", "courtyard", "court", "void", "vacio"), None)
        if courtyard_direction is None and re.search(r"\b(facing|oriented|orientado|orientada)\b", text):
            courtyard_direction = _direction_from_text(text)
        facade_direction = _direction_near(text, ("fachada", "facade", "street", "calle", "access", "acceso"), None)
        target_shape = "S" if re.search(r"\b(two|dos)\b.*\b(patios|courtyards|patio|courtyard)\b", text) else "O"
        if re.search(r"\b(open courtyard|u[- ]?shape|forma u)\b", text):
            target_shape = "U"
        targets = {"courtyard": "primary", "target_shape": target_shape}
        if courtyard_direction:
            targets["courtyard_orientation"] = courtyard_direction
        if facade_direction or has_facade:
            targets["facade_orientation"] = facade_direction or "north"
        operations = [
            _operation("shape_selection", target_shape=target_shape, reason="courtyard_affordance"),
            _operation("courtyard_creation", target="primary_courtyard"),
        ]
        if courtyard_direction:
            operations.append(_operation("courtyard_orientation", target="primary_courtyard", direction=courtyard_direction))
        if targets.get("facade_orientation"):
            operations.append(
                _operation("orientation_alignment", target="long_facade", direction=targets["facade_orientation"])
            )
        return _intent(
            action="orient_courtyard_facade",
            family="courtyard_facade_orientation",
            targets=targets,
            operations=operations,
            text=text,
            memory=memory,
        )

    if re.search(r"\b(area|footprint|program|programa|small|pequeno|pequena|gfa)\b", text) and re.search(
        r"\b(increase|aumenta|larger|bigger|mas grande|too small|not enough|se siente pequeno)\b",
        text,
    ):
        factor = _semantic_factor(text, 1.2)
        return _intent(
            action="adjust_area_proportion",
            family="area_proportion",
            targets={"area": "footprint"},
            operations=[_operation("area_adjustment", target="footprint", factor=factor)],
            text=text,
            factor=factor,
            memory=memory,
        )

    is_followup = bool(
        memory
        and re.search(
            r"\b(hazlo|hacerlo|make it|move it|try another|otra opcion|otro intento|mas grande|larger|bigger|refine)\b",
            text,
        )
    )
    if is_followup:
        factor = _semantic_factor(text, 1.12)
        remembered_targets = dict(memory.get("target_elements", {}))
        operations = list(((memory.get("semantic_frame") or {}).get("operations") or []))
        if re.search(r"\b(try another|otra opcion|otro intento)\b", text):
            target_shape = _alternative_shape(remembered_targets.get("target_shape"), current)
            operations = [_operation("shape_reselection", target_shape=target_shape)]
            remembered_targets["target_shape"] = target_shape
        elif remembered_targets.get("wing"):
            resolved = _resolve_wing(str(remembered_targets["wing"]))
            operations = [_operation("resize_wing", target=resolved, user_target=remembered_targets["wing"], factor=factor)]
        else:
            operations = [_operation("area_adjustment", target="footprint", factor=factor)]
        return _intent(
            action="semantic_follow_up",
            family="follow_up",
            targets=remembered_targets,
            operations=operations,
            text=text,
            factor=factor,
            memory=memory,
            extra={"follow_up_action": "increase_previous_target"},
        )

    return None
