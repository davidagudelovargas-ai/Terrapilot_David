import json
import os
import re


SUPPORTED_ACTIONS = {"move", "rotate", "scale", "height_change", "bay_change", "create_building"}

ZH_BUILD = "\u5efa"
ZH_BUILDING = "\u5efa\u7b51"
ZH_RESIDENTIAL = "\u4f4f\u5b85"
ZH_SOUTH_1 = "\u5411\u5357"
ZH_SOUTH_2 = "\u671d\u5357"
ZH_NORTH_1 = "\u5411\u5317"
ZH_NORTH_2 = "\u671d\u5317"
ZH_EAST_1 = "\u5411\u4e1c"
ZH_EAST_2 = "\u671d\u4e1c"
ZH_WEST_1 = "\u5411\u897f"
ZH_WEST_2 = "\u671d\u897f"
ZH_METRE = "\u7c73"
ZH_HIGH = "\u9ad8"
ZH_FLOOR = "\u5c42"
ZH_CURTAIN_WALL = "\u5e55\u5899"

ZH_NUMBERS = {
    "\u4e00": 1,
    "\u4e8c": 2,
    "\u4e24": 2,
    "\u4e09": 3,
    "\u56db": 4,
    "\u4e94": 5,
    "\u516d": 6,
    "\u4e03": 7,
    "\u516b": 8,
    "\u4e5d": 9,
    "\u5341": 10,
}


def normalize_command(command):
    if not isinstance(command, dict):
        return None

    action = command.get("action")
    params = command.get("params", {})
    if action not in SUPPORTED_ACTIONS or not isinstance(params, dict):
        return None

    return {"action": action, "params": params}


def llm_parse(text):
    """
    Optional OpenAI parser.

    Set OPENAI_API_KEY and SHAPE_AGENT_MODEL to enable this. If the package,
    model, or credentials are unavailable, the rule parser below still works.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("SHAPE_AGENT_MODEL")
    if not api_key or not model:
        return None

    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Convert shape and site planning text into JSON only. "
                        "Allowed actions: move, rotate, scale, height_change, bay_change, create_building. "
                        "Return exactly {\"action\": string, \"params\": object}. "
                        "Move params use dx, dy, dz in metres. Rotate uses angle_deg. "
                        "Scale uses factor and optional target canopy_projection. "
                        "Height change uses delta_pct or delta_abs. Bay change uses delta. "
                        "Create building uses building_use, orientation, height, floors, facade_system."
                    ),
                },
                {"role": "user", "content": text},
            ],
        )
        raw = response.output_text.strip()
        return normalize_command(json.loads(raw))
    except Exception:
        return None


def _unit_to_metres(value, unit):
    if unit == "cm":
        return value / 100
    if unit == "mm":
        return value / 1000
    return value


def _normalize_direction(direction):
    typos = {
        "lfet": "left",
        "lef": "left",
        "lft": "left",
        "rgiht": "right",
        "rigth": "right",
        "rght": "right",
        "foward": "forward",
        "forwards": "forward",
        "bak": "back",
        "backwards": "backward",
    }
    return typos.get(direction, direction)


def _parse_floor_count(text):
    m = re.search(r"(\d+)\s*(?:storey|storeys|story|stories|floor|floors)", text)
    if m:
        return int(m.group(1))

    m = re.search(r"(\d+)\s*" + ZH_FLOOR, text)
    if m:
        return int(m.group(1))

    m = re.search(r"([" + "".join(ZH_NUMBERS.keys()) + r"])\s*" + ZH_FLOOR, text)
    if m:
        return ZH_NUMBERS.get(m.group(1))

    if "two storey" in text or "two story" in text or "two floor" in text:
        return 2

    return None


def _parse_orientation(text):
    if ZH_SOUTH_1 in text or ZH_SOUTH_2 in text or "south" in text:
        return "south"
    if ZH_NORTH_1 in text or ZH_NORTH_2 in text or "north" in text:
        return "north"
    if ZH_EAST_1 in text or ZH_EAST_2 in text or "east" in text:
        return "east"
    if ZH_WEST_1 in text or ZH_WEST_2 in text or "west" in text:
        return "west"
    return None


def _parse_building_command(text):
    has_building_intent = (
        re.search(r"\b(build|create|generate|building|house|residential|dwelling)\b", text)
        or ZH_BUILD in text
        or ZH_BUILDING in text
        or ZH_RESIDENTIAL in text
    )
    if not has_building_intent:
        return None

    height = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|" + ZH_METRE + r")\s*(?:" + ZH_HIGH + r"|height|tall|high)?", text)
    if m:
        height = float(m.group(1))

    floors = _parse_floor_count(text)
    orientation = _parse_orientation(text)
    building_use = "residential" if (ZH_RESIDENTIAL in text or "residential" in text or "house" in text or "dwelling" in text) else "mixed_use"
    facade_system = "curtain_wall" if ("curtain" in text or "cutain" in text or ZH_CURTAIN_WALL in text) else "standard"

    return {
        "action": "create_building",
        "params": {
            "building_use": building_use,
            "orientation": orientation or "south",
            "height": height or 6.0,
            "floors": floors or 2,
            "facade_system": facade_system,
        },
        "source": "rules",
    }


def parse_text_command(text):
    original_text = text.strip()
    text = original_text.lower()

    parsed = llm_parse(original_text)
    if parsed:
        parsed["source"] = "llm"
        return parsed

    building_command = _parse_building_command(text)
    if building_command:
        return building_command

    if "taller" in text or "increase height" in text:
        amount = re.search(r"(-?\d+(?:\.\d+)?)\s*(m|cm|mm|%)?", text)
        if amount and amount.group(2) != "%":
            return {
                "action": "height_change",
                "params": {"delta_abs": _unit_to_metres(float(amount.group(1)), amount.group(2))},
                "source": "rules",
            }
        return {"action": "height_change", "params": {"delta_pct": 0.1}, "source": "rules"}

    if "shorter" in text or "decrease height" in text or "reduce height" in text:
        amount = re.search(r"(-?\d+(?:\.\d+)?)\s*(m|cm|mm|%)?", text)
        if amount and amount.group(2) != "%":
            return {
                "action": "height_change",
                "params": {"delta_abs": -_unit_to_metres(float(amount.group(1)), amount.group(2))},
                "source": "rules",
            }
        return {"action": "height_change", "params": {"delta_pct": -0.1}, "source": "rules"}

    if "canopy" in text and ("increase" in text or "extend" in text or "larger" in text):
        return {
            "action": "scale",
            "params": {"target": "canopy_projection", "factor": 1.1},
            "source": "rules",
        }

    if "canopy" in text and ("decrease" in text or "reduce" in text or "smaller" in text):
        return {
            "action": "scale",
            "params": {"target": "canopy_projection", "factor": 0.9},
            "source": "rules",
        }

    m = re.search(r"move\s+(-?\d+(?:\.\d+)?)\s*(m|cm|mm)?\s*(\w+)?", text)
    if m:
        value = _unit_to_metres(float(m.group(1)), m.group(2))
        direction = _normalize_direction(m.group(3) or "right")
        dx = dy = dz = 0.0
        if direction in ("left", "right"):
            dx = -value if direction == "left" else value
        elif direction in ("up", "down"):
            dz = value if direction == "up" else -value
        elif direction in ("forward", "back", "backward"):
            dy = value if direction == "forward" else -value
        else:
            return None
        return {"action": "move", "params": {"dx": dx, "dy": dy, "dz": dz}, "source": "rules"}

    m = re.search(r"rotate\s+(-?\d+(?:\.\d+)?)", text)
    if m:
        return {"action": "rotate", "params": {"angle_deg": float(m.group(1))}, "source": "rules"}

    m = re.search(r"scale(?:\s+by)?\s+(-?\d+(?:\.\d+)?)", text)
    if m:
        return {"action": "scale", "params": {"factor": float(m.group(1))}, "source": "rules"}

    if "bigger" in text or "increase size" in text:
        return {"action": "scale", "params": {"factor": 1.1}, "source": "rules"}
    if "smaller" in text or "decrease size" in text:
        return {"action": "scale", "params": {"factor": 0.9}, "source": "rules"}

    m = re.search(r"(reduce|remove|decrease)\s+(one|1|\d+)?\s*bay", text)
    if m:
        delta = -int(1 if m.group(2) in (None, "one") else m.group(2))
        return {"action": "bay_change", "params": {"delta": delta}, "source": "rules"}

    m = re.search(r"(increase|add)\s+(one|1|\d+)?\s*bay", text)
    if m:
        delta = int(1 if m.group(2) in (None, "one") else m.group(2))
        return {"action": "bay_change", "params": {"delta": delta}, "source": "rules"}

    m = re.search(r"bay\s+change\s+by\s+(-?\d+)", text)
    if m:
        return {"action": "bay_change", "params": {"delta": int(m.group(1))}, "source": "rules"}

    return None
