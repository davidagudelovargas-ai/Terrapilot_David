import copy

from parser import normalize_command, parse_text_command


FORM_ACTIONS = {"scale", "height_change", "bay_change", "create_building"}
POSITION_ACTIONS = {"move", "rotate"}


class ShapeAgentGraph:
    """
    Lightweight graph orchestrator for the shape agent.

    This mirrors the intended LangGraph structure without requiring the
    LangGraph package yet. Each method is a graph node that receives and returns
    the shared graph state.
    """

    def __init__(self, shape_state):
        self.shape_state = shape_state

    def run_text(self, user_text):
        graph_state = self._initial_state(user_text=user_text)
        graph_state = self._reason(graph_state)
        return self._route_after_reason(graph_state)

    def run_json(self, command):
        graph_state = self._initial_state(command=normalize_command(command))
        graph_state = self._route_command(graph_state)
        return self._final_response(graph_state)

    def _initial_state(self, user_text="", command=None):
        return {
            "user_text": user_text,
            "parsed_command": command,
            "shape_state": copy.deepcopy(self.shape_state.state),
            "site_info": {},
            "geometry_payload": self.shape_state.to_geometry_payload(),
            "metrics": self.shape_state.get_metrics(),
            "score": None,
            "question": None,
            "errors": [],
            "route": None,
            "trace": [],
        }

    def _add_trace(self, graph_state, node_name):
        graph_state["trace"].append(node_name)
        return graph_state

    def _reason(self, graph_state):
        self._add_trace(graph_state, "Reason")
        command = parse_text_command(graph_state["user_text"])
        if not command:
            graph_state["route"] = "ask_user_question"
            graph_state["question"] = "I could not understand the command. Try a building command like: 向南 建一个10m高的curtain 两层高的住宅."
            return graph_state

        graph_state["parsed_command"] = command
        return self._route_command(graph_state)

    def _route_after_reason(self, graph_state):
        if graph_state["route"] == "ask_user_question":
            graph_state = self._ask_user_question(graph_state)
        return self._final_response(graph_state)

    def _route_command(self, graph_state):
        command = graph_state["parsed_command"]
        if not command:
            graph_state["route"] = "ask_user_question"
            graph_state["question"] = "The JSON command is invalid or unsupported."
            return graph_state

        action = command.get("action")
        if action in FORM_ACTIONS:
            graph_state["route"] = "generate_building_form"
        elif action in POSITION_ACTIONS:
            graph_state["route"] = "position"
        else:
            graph_state["route"] = "ask_user_question"
            graph_state["question"] = f"Unsupported action: {action}"

        if graph_state["route"] == "generate_building_form":
            graph_state = self._get_site_information(graph_state)
            graph_state = self._generate_building_form(graph_state)
            graph_state = self._score(graph_state)
        elif graph_state["route"] == "position":
            graph_state = self._position(graph_state)
            graph_state = self._score(graph_state)
        elif graph_state["route"] == "ask_user_question":
            graph_state = self._ask_user_question(graph_state)

        return graph_state

    def _ask_user_question(self, graph_state):
        self._add_trace(graph_state, "Ask User Question")
        if not graph_state["question"]:
            graph_state["question"] = "Can you clarify the shape change you want?"
        return graph_state

    def _get_site_information(self, graph_state):
        self._add_trace(graph_state, "Get Site Information")
        graph_state["site_info"] = {
            "boundary": None,
            "site_area": 1200,
            "max_far": 2.0,
            "north_angle_deg": 0,
            "setbacks": {
                "front": 3,
                "side": 1.5,
                "rear": 3,
            },
            "max_height": 12,
        }
        return graph_state

    def _generate_building_form(self, graph_state):
        self._add_trace(graph_state, "Generate Building Form")
        command = graph_state["parsed_command"]
        if command.get("action") == "create_building":
            params = command.setdefault("params", {})
            params.setdefault("site_area", graph_state["site_info"]["site_area"])
            params.setdefault("target_far", 0.5)
        return self._apply_shape_command(graph_state)

    def _position(self, graph_state):
        self._add_trace(graph_state, "Position")
        return self._apply_shape_command(graph_state)

    def _apply_shape_command(self, graph_state):
        try:
            result = self.shape_state.apply_command(graph_state["parsed_command"])
        except ValueError as exc:
            graph_state["errors"].append(str(exc))
            graph_state["route"] = "ask_user_question"
            graph_state["question"] = str(exc)
            return self._ask_user_question(graph_state)

        graph_state["shape_state"] = result["state"]
        graph_state["geometry_payload"] = result["geometry_payload"]
        graph_state["metrics"] = self.shape_state.get_metrics()
        graph_state["score"] = result["score"]
        return graph_state

    def _score(self, graph_state):
        self._add_trace(graph_state, "Score")
        if graph_state["score"] is None:
            graph_state["score"] = 0
        return graph_state

    def _final_response(self, graph_state):
        return {
            "ok": not graph_state["errors"] and not graph_state["question"],
            "command": graph_state["parsed_command"],
            "state": graph_state["shape_state"],
            "site_info": graph_state["site_info"],
            "geometry_payload": graph_state["geometry_payload"],
            "metrics": graph_state["metrics"],
            "score": graph_state["score"],
            "question": graph_state["question"],
            "errors": graph_state["errors"],
            "graph_trace": graph_state["trace"],
            "trace": graph_state["trace"],
            "route": graph_state["route"],
        }
