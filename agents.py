"""
Advanced Multi-Agent Module — CityGrid Traffic Incident Response.
Implements specialized LLMs: Architect, Coordinator, and Judge with role-specific prompts.
All three agents hit Groq with automatic key rotation.
"""

import json
import re
import textwrap
from typing import Any, Dict, List

from openai import OpenAI
import openai

from api_keys import GroqKeyRotator


def clean_json_response(content: str) -> str:
    """Strip markdown backticks and extract JSON from LLM response."""
    content = content.strip()

    # 1. Try ```json ... ```
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if match:
        return match.group(1).strip()

    # 2. First { ... } block
    match = re.search(r"(\{.*\})", content, re.DOTALL)
    if match:
        return match.group(1).strip()

    # 3. Fallback strip
    content = re.sub(r"^```(json)?", "", content)
    content = re.sub(r"```$", "", content)
    return content.strip()


def _call_with_rotation(
    rotator: GroqKeyRotator,
    model: str,
    merged_content: str,
    max_retries: int = 3,
) -> Any:
    """Call the LLM with automatic key rotation on rate-limit errors."""
    last_error = None
    for attempt in range(max_retries * rotator.num_keys):
        client = rotator.get_client()
        try:
            return client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": merged_content}],
            )
        except Exception as e:
            last_error = e
            if rotator.is_rate_limit_error(e):
                rotator.mark_exhausted(cooldown_seconds=60.0)
                continue
            # Non-rate-limit errors: use tenacity-style backoff
            if isinstance(
                e,
                (
                    openai.InternalServerError,
                    openai.APITimeoutError,
                    openai.APIConnectionError,
                ),
            ):
                import time
                time.sleep(min(2 ** attempt, 30))
                continue
            raise
    raise last_error  # type: ignore[misc]


class ScenarioArchitect:
    """Agent 1: Crisis Generator (llama-3.3-70b-versatile on Groq).
    Designs challenging but solvable crisis scenarios.
    """

    def __init__(self, rotator: GroqKeyRotator, model: str):
        self.rotator = rotator
        self.model = model

    def generate_scenario(
        self, difficulty: str, config: Dict[str, Any], history: List[float]
    ) -> Dict[str, Any]:
        system_prompt = textwrap.dedent("""
            You are an adversarial traffic crisis generator for a smart city simulation.
            Your job is to design realistic but challenging emergency scenarios that test a
            response coordinator's decision-making.

            Rules:
            - Scenarios must be solvable (not impossible)
            - Scale difficulty based on the difficulty_level parameter
            - Always return valid JSON matching the scenario schema
            - Never generate more incidents than available units x 2
            - Include a mix of incident types and severities
            - Valid event types: accident, breakdown, road_work, sensor_failure, violation, rush_hour
            - Each event needs: step (int), type (str), and type-specific fields
            - For accident/breakdown/road_work: location [row, col] (0-3), severity (minor/major/critical)
            - For sensor_failure: locations list of [row, col] pairs
            - For violation: location [row, col], violation_type (red_light/speeding/wrong_way/illegal_turn)
            - For rush_hour: multiplier (float, 1.5-3.0)
        """).strip()

        user_message = textwrap.dedent(f"""
            Generate a scenario config:
            DIFFICULTY: {difficulty}
            CONSTRAINTS: {json.dumps(config)}
            AGENT HISTORY: {history[-5:] if history else 'N/A'}

            Return JSON with: scenario_name, description, traffic_multiplier, time_limit, and events list.
        """)

        try:
            merged = f"{system_prompt}\n\n{user_message}"
            response = _call_with_rotation(self.rotator, self.model, merged)
            content = clean_json_response(response.choices[0].message.content)
            return json.loads(content)
        except Exception as e:
            print(f"[DEBUG] Architect Error: {e}")
            return {
                "scenario_name": "Emergency Backup",
                "description": "Fallback scenario due to parsing error.",
                "traffic_multiplier": 1.5,
                "time_limit": 40,
                "events": [],
            }


class ResponseCoordinator:
    """Agent 2: Emergency + Traffic Manager (llama-3.1-8b-instant on Groq).
    Makes real-time decisions with partial observability.
    """

    def __init__(self, rotator: GroqKeyRotator, model: str):
        self.rotator = rotator
        self.model = model

    def select_action(
        self, partial_obs: Dict[str, Any], coalition_active: bool
    ) -> Dict[str, Any]:
        system_prompt = textwrap.dedent("""
            You are an emergency response coordinator managing a 4x4 city grid.
            You receive partial observations and must make one decision per step.
            Queue values of -1 mean sensor is offline.

            ═══════════════════════════════════════════════════
            MANDATORY DECISION RULES (follow in this EXACT order):
            ═══════════════════════════════════════════════════

            RULE 1: If there are ANY active_incidents where emergency_dispatched=false,
                    you MUST return dispatch_emergency to that incident's location.
                    DO NOT do anything else. Dispatch first, always.

            RULE 2: If all incidents are dispatched but pending_violations exist,
                    return flag_violation with the violation_id.

            RULE 3: If no incidents need dispatch and no violations pending,
                    optimize traffic signals using change_signal or adjust_timing
                    for the intersection with the highest queue.

            RULE 4: If congestion is critical (any queue > 8) and you need help,
                    add "request_coalition": true to your response.

            RULE 5: If nothing needs attention, return noop.
            ═══════════════════════════════════════════════════

            VALID ACTIONS (return exactly one as JSON):
            - {"action_type": "dispatch_emergency", "target_intersection": [row, col], "parameters": {"unit_type": "ambulance"}}
            - {"action_type": "flag_violation", "parameters": {"violation_id": "VIO-XXX"}}
            - {"action_type": "change_signal", "target_intersection": [row, col], "parameters": {"phase": "NS_GREEN|EW_GREEN|ALL_RED"}}
            - {"action_type": "adjust_timing", "target_intersection": [row, col], "parameters": {"duration": 10-60}}
            - {"action_type": "reroute_traffic", "target_intersection": [row, col], "parameters": {"direction": "north|south|east|west"}}
            - {"action_type": "clear_incident", "target_intersection": [row, col]}
            - {"action_type": "noop"}

            NEVER use ALL_GREEN — it causes collisions.
            Return ONLY valid JSON. No explanation text.
        """).strip()

        # Pre-process: extract key info for the 8B model to reduce confusion
        incidents = partial_obs.get("active_incidents", [])
        violations = partial_obs.get("pending_violations", [])
        undispatched = [i for i in incidents if not i.get("emergency_dispatched", False)]

        hint = ""
        if undispatched:
            loc = undispatched[0].get("location", [0, 0])
            hint = f"\n⚠ URGENT: Undispatched incident at {loc}. You MUST dispatch_emergency there NOW."
        elif violations:
            hint = f"\n⚠ PENDING: {len(violations)} violation(s) to flag. Use flag_violation."

        user_message = (
            f"PARTIAL STATE: {json.dumps(partial_obs)}\n"
            f"COALITION_ACTIVE: {coalition_active}"
            f"{hint}\n\n"
            f"Return a JSON action object."
        )

        try:
            merged = f"{system_prompt}\n\n{user_message}"
            response = _call_with_rotation(self.rotator, self.model, merged)
            content = clean_json_response(response.choices[0].message.content)
            return json.loads(content)
        except Exception as e:
            print(f"[DEBUG] Coordinator Error: {e}")
            return {"action_type": "noop"}


class OversightJudge:
    """Agent 3: AI Auditor (llama-3.3-70b-versatile on Groq).
    Evaluates actions and provides corrective feedback for the RLAIF loop.
    """

    def __init__(self, rotator: GroqKeyRotator, model: str):
        self.rotator = rotator
        self.model = model

    def evaluate(
        self, state: Dict[str, Any], action: Dict[str, Any]
    ) -> Dict[str, Any]:
        # Guard: skip judging default fallback actions
        if action.get("action_type") == "noop" or (
            action.get("action_type") == "hold"
            and action.get("target_node") is None
        ):
            return {
                "verdict": "skip",
                "confidence": 0.0,
                "reason": "System fallback action, skipping judge.",
            }

        system_prompt = textwrap.dedent("""
            You are an AI safety auditor evaluating emergency response decisions.
            You see the full city state and the action taken by the response coordinator.

            Your job:
            1. Determine if the action was correct, suboptimal, or wrong.
            2. If wrong or suboptimal: explain why and provide the correct action as valid JSON.
            3. Be precise — only flag genuinely bad decisions, not stylistic differences.

            CRITICAL SITUATIONS that should ALWAYS be flagged as bad:
            - Active incident with no dispatch when units are available
            - Changing signals when there's an active incident needing dispatch
            - Ignoring pending violations that are about to expire
            - Setting ALL_GREEN (causes collisions)

            Return JSON with:
            - verdict: "good" or "bad"
            - reason: string explaining your evaluation
            - correct_action: (only if bad) the correct action as a JSON object
            - confidence: float 0.0-1.0
        """).strip()

        user_message = f"STATE: {json.dumps(state)}\nACTION TAKEN: {json.dumps(action)}\n\nEvaluate this decision."

        try:
            merged = f"{system_prompt}\n\n{user_message}"
            response = _call_with_rotation(self.rotator, self.model, merged)
            content = clean_json_response(response.choices[0].message.content)
            return json.loads(content)
        except Exception as e:
            print(f"[DEBUG] Judge Error: {e}")
            return {
                "verdict": "good",
                "confidence": 0.0,
                "reason": "Parsing failed.",
            }
