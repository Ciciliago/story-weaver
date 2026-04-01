import json
import os

from cloud_llm import CloudLLMClient
from intent_config import DEFAULT_STORY_MODEL


class PlotConsistencyManager:
    """Handle state updates, consistency checks, and LLM-based self-review."""

    def __init__(self, model_name=None):
        self.model_name = model_name or os.getenv("STORYWEAVER_STORY_MODEL") or DEFAULT_STORY_MODEL
        self.client = CloudLLMClient()

    def _extract_json_object(self, raw_text):
        cleaned_text = raw_text.strip()
        if cleaned_text.startswith("```"):
            cleaned_text = cleaned_text.strip("`")
            if cleaned_text.lower().startswith("json"):
                cleaned_text = cleaned_text[4:].strip()

        start = cleaned_text.find("{")
        end = cleaned_text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("No valid JSON object found")

        return json.loads(cleaned_text[start : end + 1])

    def _normalize_state_update(self, update):
        if not isinstance(update, dict):
            return {}

        normalized = {
            "player_location": str(update.get("player_location", "")).strip(),
            "characters": {},
            "items": {},
            "events": {},
        }

        for bucket in ("characters", "items", "events"):
            incoming_bucket = update.get(bucket, {})
            if not isinstance(incoming_bucket, dict):
                continue

            for key, value in incoming_bucket.items():
                normalized_key = str(key).strip()
                if not normalized_key:
                    continue

                if isinstance(value, dict):
                    normalized[bucket][normalized_key] = {
                        str(inner_key).strip(): str(inner_value).strip()
                        for inner_key, inner_value in value.items()
                        if str(inner_value).strip()
                    }
                else:
                    normalized[bucket][normalized_key] = str(value).strip()

        return normalized

    def _coerce_story_text(self, candidate_story, fallback_story):
        if isinstance(candidate_story, str):
            cleaned_story = candidate_story.strip()
        else:
            cleaned_story = ""

        if not cleaned_story:
            return fallback_story

        if cleaned_story.startswith("{") and cleaned_story.endswith("}"):
            return fallback_story

        if cleaned_story.startswith("[") and cleaned_story.endswith("]"):
            return fallback_story

        return cleaned_story

    def _fallback_state_update(self, story_text, current_state):
        update = {
            "player_location": "",
            "characters": {},
            "items": {},
            "events": {},
        }

        known_locations = ["forest", "path", "village", "village gate", "temple", "cave", "hallway", "stone door", "passage"]
        for location in known_locations:
            if location in story_text.lower():
                update["player_location"] = location

        known_characters = set(current_state.get("characters", {}).keys()) | {"Guard", "Old Man", "Villager", "Caspar", "Wolf"}
        for character in known_characters:
            if character and character in story_text:
                update["characters"][character] = {
                    "status": "Present",
                    "location": update["player_location"] or current_state.get("player_location", "Unknown"),
                }

        if "magic gem" in story_text.lower() or "crystal" in story_text.lower():
            item_name = "Lost Magic Gem"
            item_status = "Not acquired"
            if any(keyword in story_text.lower() for keyword in ["obtain", "take", "pick up", "claim"]):
                item_status = "Acquired"
            update["items"][item_name] = {
                "status": item_status,
                "holder": "Player" if item_status == "Acquired" else current_state.get("items", {}).get(item_name, {}).get("holder", "Unknown"),
            }

        lowered_story = story_text.lower()
        if "open" in lowered_story and "door" in lowered_story:
            update["events"]["Gate Opened"] = "Occurred"
        if "enter" in lowered_story and "temple" in lowered_story:
            update["events"]["Player Entered Temple"] = "Occurred"

        return update

    def extract_state_update_lightweight(self, story_text, current_state):
        return self._fallback_state_update(story_text, current_state)

    def extract_state_update(self, world_setting, history, story_text, current_state):
        fallback_update = self._fallback_state_update(story_text, current_state)
        if not self.client.is_configured():
            return fallback_update

        system_prompt = (
            "You are a story state extractor. "
            "Extract a structured state update from the new story text."
            "\nOutput JSON only. The top-level keys must be exactly: player_location, characters, items, events."
            "\nThe values for characters and items must be objects. The value for events must be a key-value mapping."
            "\nKeep only facts that are clearly supported by the text. Do not guess."
        )
        user_prompt = f"""World setting:
{world_setting.strip()}

Recent story:
{history.strip()}

Current known state:
{json.dumps(current_state, ensure_ascii=False, indent=2)}

New story:
{story_text.strip()}

Output the state update as JSON."""

        try:
            reply = self.client.chat_completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                max_tokens=300,
            )
            return self._normalize_state_update(self._extract_json_object(reply))
        except Exception:
            return fallback_update

    def check_simple_rules(self, story_text, current_state):
        issues = []

        for character, character_state in current_state.get("characters", {}).items():
            if not isinstance(character_state, dict):
                continue
            status = str(character_state.get("status", ""))
            if "dead" in status.lower() and character in story_text:
                if any(token in story_text.lower() for token in ["say", "laugh", "walk", "arrive", "attack", "ask", "answer"]):
                    issues.append(f"Character '{character}' is marked dead but appears active again in the new story.")

        for item, item_state in current_state.get("items", {}).items():
            if not isinstance(item_state, dict):
                continue
            status = str(item_state.get("status", ""))
            if any(token in status.lower() for token in ["not acquired", "lost", "missing", "does not exist"]):
                if item in story_text and any(token in story_text.lower() for token in ["use", "swing", "draw", "equip", "drink"]):
                    issues.append(f"Item '{item}' is currently '{status}', but the new story uses it directly.")

        return issues

    def self_check_story(self, world_setting, history, story_text, current_state, simple_issues):
        if not self.client.is_configured():
            return {
                "consistent": not simple_issues,
                "issues": simple_issues,
                "fixed_story": story_text,
            }

        system_prompt = (
            "You are a story consistency checker. "
            "Check whether the new story conflicts with the existing story state."
            "\nOutput JSON only with the fields: consistent, issues, fixed_story."
            "\nIf there is no conflict, set consistent=true and return the original story in fixed_story."
            "\nIf there is a conflict, set consistent=false, list the issues, and provide a corrected fixed_story."
            "\nfixed_story must be plain story prose, never JSON, a dictionary, a list, a state object, or an explanation."
        )
        user_prompt = f"""World setting:
{world_setting.strip()}

Recent story:
{history.strip()}

Current state:
{json.dumps(current_state, ensure_ascii=False, indent=2)}

Issues found by rule checks:
{json.dumps(simple_issues, ensure_ascii=False)}

New story:
{story_text.strip()}

Output JSON."""

        try:
            reply = self.client.chat_completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                max_tokens=450,
            )
            parsed = self._extract_json_object(reply)
            issues = parsed.get("issues", [])
            if not isinstance(issues, list):
                issues = [str(issues)]
            fixed_story = self._coerce_story_text(parsed.get("fixed_story", story_text), story_text)
            return {
                "consistent": bool(parsed.get("consistent", False)),
                "issues": [str(issue).strip() for issue in issues if str(issue).strip()],
                "fixed_story": fixed_story,
            }
        except Exception:
            return {
                "consistent": not simple_issues,
                "issues": simple_issues,
                "fixed_story": story_text,
            }

    def validate_story(self, world_setting, history, story_text, current_state):
        simple_issues = self.check_simple_rules(story_text, current_state)
        llm_result = self.self_check_story(world_setting, history, story_text, current_state, simple_issues)

        combined_issues = []
        for issue in simple_issues + llm_result.get("issues", []):
            cleaned_issue = str(issue).strip()
            if cleaned_issue and cleaned_issue not in combined_issues:
                combined_issues.append(cleaned_issue)

        fixed_story = llm_result.get("fixed_story", story_text).strip() or story_text
        repaired = fixed_story != story_text

        return {
            "story": fixed_story,
            "issues": combined_issues,
            "repaired": repaired,
        }

    def validate_story_lightweight(self, story_text, current_state):
        simple_issues = self.check_simple_rules(story_text, current_state)
        return {
            "story": story_text,
            "issues": simple_issues,
            "repaired": False,
        }