from __future__ import annotations

import json
import unittest
from io import BytesIO
from unittest.mock import patch

from backend.agent import run_agent
from backend.llm_semantic import LlmConfigError, request_semantic_frame
from backend.parser import parse_prompt


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return BytesIO(self._body).read()


class _FakeUrlopen:
    def __init__(self, *payloads: dict[str, object]) -> None:
        self.payloads = list(payloads)
        self.requests = []

    def __call__(self, request: object, timeout: int = 0) -> _FakeResponse:
        self.requests.append((request, timeout))
        return _FakeResponse(self.payloads.pop(0))


def _env(**overrides: str) -> dict[str, str]:
    env = {
        "LLM_PROVIDER": "cloudflare",
        "CF_ACCOUNT_ID": "account-123",
        "CF_API_TOKEN": "token-123",
        "CF_MODEL": "@cf/qwen/qwen3-30b-a3b-fp8",
    }
    env.update(overrides)
    return env


def _frame_json() -> str:
    return json.dumps({
        "mode": "modify",
        "design_goals": ["daylight", "access", "program_flexibility"],
        "references": {"current_shape": "L", "mentioned_shape": "L"},
        "constraints": {"preserve_site": True, "preserve_floors": True, "preserve_style": True},
        "avoid": ["simple_bar", "too_rigid"],
        "candidate_shapes": [
            {"shape": "H", "score": 0.91, "reason": "more daylight and access"},
            {"shape": "U", "score": 0.84, "reason": "courtyard potential"},
        ],
        "selected_operations": [
            {"type": "shape_reselection", "target_shape": "H", "reason": "criteria_fit"}
        ],
        "evaluation_criteria": ["daylight", "access", "program_flexibility", "site_fit"],
    })


class CloudflareLlmSemanticTests(unittest.TestCase):
    def test_cloudflare_response_becomes_valid_semantic_frame(self) -> None:
        fake = _FakeUrlopen({
            "success": True,
            "result": {"response": _frame_json()},
        })

        frame = request_semantic_frame(
            "This L shape feels too rigid. Adjust it into a more flexible footprint.",
            {"building": {"buildingType": "L"}},
            env=_env(),
            urlopen=fake,
        )

        self.assertEqual(frame["llm_trace"]["provider"], "cloudflare")
        self.assertEqual(frame["llm_trace"]["model"], "@cf/qwen/qwen3-30b-a3b-fp8")
        self.assertTrue(frame["llm_trace"]["called"])
        self.assertTrue(frame["llm_trace"]["valid_json"])
        self.assertEqual(frame["llm_trace"]["retry_count"], 0)
        self.assertIn("daylight", frame["design_goals"])
        self.assertEqual(frame["selected_operations"][0]["type"], "shape_reselection")
        self.assertIn("simple_bar", frame["avoid"])
        self.assertEqual(len(fake.requests), 1)

    def test_cloudflare_non_json_response_retries_once(self) -> None:
        fake = _FakeUrlopen(
            {"success": True, "result": {"response": "not json"}},
            {"success": True, "result": {"response": _frame_json()}},
        )

        frame = request_semantic_frame(
            "Make this L shape better for daylight and access.",
            {"building": {"buildingType": "L"}},
            env=_env(),
            urlopen=fake,
        )

        self.assertTrue(frame["llm_trace"]["valid_json"])
        self.assertEqual(frame["llm_trace"]["retry_count"], 1)
        self.assertEqual(len(fake.requests), 2)

    def test_missing_cloudflare_configuration_is_clear(self) -> None:
        with self.assertRaises(LlmConfigError) as error:
            request_semantic_frame(
                "Make this L shape better.",
                {},
                env={"LLM_PROVIDER": "cloudflare", "CF_MODEL": "@cf/qwen/qwen3-30b-a3b-fp8"},
                urlopen=_FakeUrlopen(),
            )

        self.assertIn("CF_ACCOUNT_ID", str(error.exception))
        self.assertIn("CF_API_TOKEN", str(error.exception))

    def test_parser_and_agent_use_llm_frame_when_provider_is_enabled(self) -> None:
        llm_frame = json.loads(_frame_json())
        llm_frame["llm_trace"] = {
            "provider": "cloudflare",
            "model": "@cf/qwen/qwen3-30b-a3b-fp8",
            "called": True,
            "valid_json": True,
            "retry_count": 0,
        }

        with patch.dict("os.environ", {"LLM_PROVIDER": "cloudflare"}, clear=True), patch(
            "backend.semantic.request_semantic_frame",
            return_value=llm_frame,
        ):
            intent = parse_prompt(
                "This L shape feels too rigid. Adjust it into a more flexible footprint.",
                {"backend": {"building_type": "L"}},
            )

        self.assertEqual(intent["command_type"], "semantic_manipulation")
        self.assertEqual(intent["intent_family"], "shape_reselection")
        self.assertEqual(intent["semantic_frame"]["llm_trace"]["provider"], "cloudflare")
        self.assertTrue(intent["semantic_frame"]["llm_trace"]["called"])

        with patch.dict("os.environ", {}, clear=True):
            initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        with patch.dict("os.environ", {"LLM_PROVIDER": "cloudflare"}, clear=True), patch(
            "backend.semantic.request_semantic_frame",
            return_value=llm_frame,
        ):
            result = run_agent(
                "This L shape feels too rigid. Adjust it into a more flexible footprint.",
                initial["state"],
            )

        self.assertEqual(result["command_type"], "semantic_manipulation")
        self.assertEqual(result["state"]["reasoning"]["evaluation"]["llm_trace"]["provider"], "cloudflare")
        self.assertTrue(result["state"]["reasoning"]["evaluation"]["llm_trace"]["called"])
        self.assertEqual(result["state"]["site"], initial["state"]["site"])


if __name__ == "__main__":
    unittest.main()
