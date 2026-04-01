import json
import os
import re

from cloud_llm import CloudLLMClient, load_local_env_file
from intent_config import DEFAULT_STORY_MODEL

class StoryGenerator:
    """Generate story continuations with a cloud LLM."""
    
    def __init__(self, model_name=None):
        """Initialize the cloud story generation model."""

        load_local_env_file()
        self.model_name = model_name or os.getenv("STORYWEAVER_STORY_MODEL") or DEFAULT_STORY_MODEL
        self.client = CloudLLMClient()
        print(f"Connecting to cloud story model: {self.model_name}...")
        self.client.require_configuration()
        print("Cloud story model is ready.")

    def _is_reasoning_model(self):
        lowered = str(self.model_name).lower()
        return lowered.startswith("o4") or lowered.startswith("o3")

    def _extract_prompt_section(self, prompt, header):
        pattern = rf"{re.escape(header)}:\n(.*?)(?:\n\s*[A-Z][^\n]*:\n|\Z)"
        match = re.search(pattern, prompt, flags=re.DOTALL)
        if not match:
            return ""
        return match.group(1).strip()

    def _extract_expected_scene(self, prompt):
        branch_section = self._extract_prompt_section(prompt, "Current branch control information")
        match = re.search(r"Expected branch state:\s*([A-Z_]+)\s*\(([^)]+)\)", branch_section)
        if match:
            return match.group(2).strip()
        match = re.search(r"Current scene state:\s*([A-Z_]+)\s*\(([^)]+)\)", branch_section)
        if match:
            return match.group(2).strip()
        return "the next area"

    def _clean_hint_text(self, text):
        cleaned = str(text or "")
        cleaned = re.sub(r"\[.*?\]", " ", cleaned)
        cleaned = re.sub(r"\bTurn\s+\d+\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bNarrator:\s*", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bPlayer:\s*", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" -,:;")
        return cleaned

    def _scene_flavor(self, scene):
        scene_key = str(scene or "").lower()
        if "forest" in scene_key:
            return "the trees crowd close, and every rustle feels half warning, half invitation"
        if "village" in scene_key:
            return "watchful eyes and low voices suggest the settlement is hiding more than it says openly"
        if "chief" in scene_key or "house" in scene_key:
            return "the room holds the hush of a place where important truths are spoken carefully"
        if "ruins entrance" in scene_key or "entrance" in scene_key:
            return "cold air spills from the stones as if the ruins themselves are breathing"
        if "ruins" in scene_key:
            return "old stone, dust, and magic press in from every side"
        if "battle" in scene_key:
            return "the moment is balanced on violence, and hesitation could cost you dearly"
        return "the atmosphere tightens around you as the next choice begins to matter more"

    def _scene_phrase(self, scene):
        scene_name = str(scene or "").strip()
        lowered = scene_name.lower()
        if not scene_name or lowered in {"the next area", "unknown scene"}:
            return "the area ahead"
        if lowered == "inside the ruins":
            return "the ruins interior"
        if lowered.startswith("inside "):
            return lowered
        return f"the {lowered}"

    def _extract_recent_story_hint(self, prompt):
        recent_story = self._extract_prompt_section(prompt, "Recent story")
        if not recent_story:
            return "the situation grows tenser"

        sentences = [segment.strip() for segment in re.split(r"[\n.!?]", recent_story) if segment.strip()]
        for sentence in reversed(sentences):
            lowered = sentence.lower()
            if len(sentence.split()) >= 5 and "turn " not in lowered and "narrator:" not in lowered and "player:" not in lowered:
                return self._clean_hint_text(sentence[:160])
        return self._clean_hint_text(sentences[-1][:160]) if sentences else "the situation grows tenser"

    def _extract_player_action(self, prompt):
        match = re.search(r"The player's current action:\n(.*?)\n\s*Continue what happens next", prompt, flags=re.DOTALL)
        if match:
            return self._clean_hint_text(match.group(1))
        return "move carefully"

    def _extract_option_cues(self, latest_story):
        text = self._clean_hint_text(latest_story)
        lowered = text.lower()

        location = "the path ahead"
        for candidate in [
            "gate", "village", "forge", "blacksmith", "forest", "woods", "ruins",
            "archway", "passage", "hall", "altar", "wolf", "guard", "chief",
            "inn", "temple", "clearing",
        ]:
            if candidate in lowered:
                location = candidate
                break

        character = "the figure in front of you"
        for candidate in [
            "guard", "marwen", "chief", "elder", "blacksmith", "wolf", "cloaked figure",
            "villager", "merchant", "sentinel",
        ]:
            if candidate in lowered:
                character = candidate
                break

        clue = None
        fragments = [frag.strip() for frag in re.split(r"[.!?]", text) if frag.strip()]
        for frag in fragments:
            lowered_frag = frag.lower()
            if len(frag.split()) >= 5 and not any(bad in lowered_frag for bad in ["player", "narrator", "turn "]):
                clue = frag[:90]
                break
        clue = clue or f"the disturbance around {location}"

        danger = "the tension in the air"
        for candidate in [
            "wolf", "wolves", "guard", "spear", "claws", "reinforcements", "runes",
            "shadows", "chanting", "beast", "archway", "mist", "glowing eyes",
        ]:
            if candidate in lowered:
                danger = candidate
                break

        return {
            "location": location,
            "character": character,
            "clue": clue.strip(" -,:;"),
            "danger": danger,
        }

    def build_fallback_intent_options(self, latest_story):
        cues = self._extract_option_cues(latest_story)
        location = cues["location"]
        character = cues["character"]
        clue = cues["clue"]
        danger = cues["danger"]

        return {
            "EXPLORE": f"Inspect {location} more closely and follow the clue behind \"{clue}\"",
            "NEGOTIATE": f"Question {character} about \"{clue}\" before the situation changes",
            "ATTACK": f"Act fast and strike before {danger} turns into a bigger threat",
        }

    def _build_fallback_story(self, prompt):
        scene = self._extract_expected_scene(prompt)
        action = self._extract_player_action(prompt)
        story_hint = self._extract_recent_story_hint(prompt)
        scene_flavor = self._scene_flavor(scene)
        lowered_action = action.lower()

        if story_hint.lower() in {"story history", "the situation grows tenser", ""}:
            story_hint = "something important has been drawing you onward"

        scene_phrase = self._scene_phrase(scene)

        if any(word in lowered_action for word in ["talk", "ask", "speak", "persuade", "reassure", "negot"]):
            return (
                f"In {scene_phrase}, you keep your voice measured and {lowered_action}, determined to turn tension into something useful. "
                f"The reply does not come easily, but it reveals one more thread connected to {story_hint.lower()}. "
                f"A brief silence follows, and {scene_flavor}, leaving you with the sense that the next answer may come only if you press a little further."
            )

        if any(word in lowered_action for word in ["attack", "strike", "fight", "charge", "lunge", "slash"]):
            return (
                f"You commit to the attack in {scene_phrase}, and quiet gives way to a burst of motion and impact. "
                f"The clash drives the danger back for a heartbeat, but also confirms that {story_hint.lower()} is bound to something larger and more threatening nearby. "
                f"When the immediate shock passes, you notice a fleeting opening in front of you, the kind that could shift the whole encounter if you act decisively."
            )

        return (
            f"You advance through {scene_phrase} and {lowered_action}, watching for the smallest change in the world around you. "
            f"Fresh details suggest that what you have noticed so far, especially {story_hint.lower()}, is no coincidence, but part of a pattern tightening around your search for the gem. "
            f"Then the way ahead shifts just enough to reveal a new point of interest, and {scene_flavor}."
        )
    
    def generate_story(self, prompt, max_new_tokens=400):
        """Generate story text from a prompt."""

        if self._is_reasoning_model():
            max_new_tokens = max(max_new_tokens, 800)

        system_prompt = (
            "You are an experienced dungeon master running a fantasy text adventure in English. "
            "Advance the plot from the player's action while keeping scenes vivid, tight, and coherent."
            "\nOutput requirements:"
            "\n1. Output story prose only. Do not output options."
            "\n2. Do not repeat the prompt, explain the rules, or prepend labels such as 'Story:' or 'Next options:'."
            "\n3. Write 1 to 2 paragraphs and stop at a moment that invites the player's next action."
            "\n4. Stay in narrator voice and never decide actions for the player."
            "\n5. End with a clear development, interaction, or threat that naturally supports explore, negotiate, or attack next turn."
            "\n6. Respect the story state constraints in the input. Do not contradict characters, locations, items, or prior events."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]

        story = self.client.chat_completion(
            model=self.model_name,
            messages=messages,
            temperature=0.9,
            max_tokens=max_new_tokens,
        ).strip()

        if story:
            return story

        retry_system_prompt = system_prompt + (
            "\n7. Your answer must contain at least 80 words of actual story prose."
            "\n8. Do not leave the response empty."
        )
        retry_story = self.client.chat_completion(
            model=self.model_name,
            messages=[
                {"role": "system", "content": retry_system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            max_tokens=max(max_new_tokens, 900 if self._is_reasoning_model() else max_new_tokens),
        ).strip()

        if retry_story:
            return retry_story

        return self._build_fallback_story(prompt)

    def generate_intent_options(self, world_setting, history, latest_story, state_summary=None, max_new_tokens=220):
        """Generate one concrete option each for explore, negotiate, and attack."""

        if self._is_reasoning_model():
            max_new_tokens = max(max_new_tokens, 900)

        system_prompt = (
            "You are an English text-adventure option generator. "
            "Based on the current story, generate three distinct and directly actionable next moves."
            "\nRules:"
            "\n1. Prefer JSON output. The JSON must contain exactly these keys: EXPLORE, NEGOTIATE, ATTACK."
            "\n2. If JSON is unstable, output exactly three plain-text lines in this format: 1. ... 2. ... 3. ...."
            "\n3. EXPLORE must involve exploring, observing, advancing, investigating, sneaking, or taking a detour."
            "\n4. NEGOTIATE must involve talking, asking, persuading, requesting help, or testing someone's reaction."
            "\n5. ATTACK must involve attacking, threatening, forcing action, or striking first."
            "\n6. Each option must be one short sentence in English with no extra explanation."
            "\n7. All three options must be grounded in the current scene's locations, characters, or threats."
        )

        user_prompt = f"""World setting:
{world_setting.strip()}

Recent story:
{history.strip()}

    Current structured state:
    {(state_summary or 'None').strip()}

Latest story segment:
{latest_story.strip()}

Output JSON."""

        reply = self.client.chat_completion(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.5,
            max_tokens=max_new_tokens,
        )

        cleaned_reply = reply.strip()
        if cleaned_reply.startswith("```"):
            cleaned_reply = cleaned_reply.strip("`")
            if cleaned_reply.lower().startswith("json"):
                cleaned_reply = cleaned_reply[4:].strip()
        try:
            return self._normalize_generated_options(cleaned_reply)
        except Exception:
            retry_system_prompt = system_prompt + (
                "\n8. Your response must not be empty."
                "\n9. Prefer strict JSON with only the three required keys."
            )
            retry_reply = self.client.chat_completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": retry_system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=max(max_new_tokens, 1000 if self._is_reasoning_model() else max_new_tokens),
            ).strip()

            if retry_reply.startswith("```"):
                retry_reply = retry_reply.strip("`")
                if retry_reply.lower().startswith("json"):
                    retry_reply = retry_reply[4:].strip()

            try:
                return self._normalize_generated_options(retry_reply)
            except Exception:
                return self.build_fallback_intent_options(latest_story)

    def _normalize_generated_options(self, raw_text):
        parsers = [
            self._parse_options_as_json,
            self._parse_options_with_fallback,
            self._parse_options_as_numbered_lines,
        ]

        for parser in parsers:
            try:
                options = parser(raw_text)
                return self._coerce_option_mapping(options)
            except Exception:
                continue

        raise ValueError("Unable to reliably extract the three intent options from the model response")

    def _coerce_option_mapping(self, options):
        if isinstance(options, list):
            if len(options) != 3:
                raise ValueError("Option list length is not 3")
            return {
                "EXPLORE": str(options[0]).strip(),
                "NEGOTIATE": str(options[1]).strip(),
                "ATTACK": str(options[2]).strip(),
            }

        if not isinstance(options, dict):
            raise ValueError("Option generation result is not a recognized mapping")

        alias_map = {
            "EXPLORE": "EXPLORE",
            "1": "EXPLORE",
            "NEGOTIATE": "NEGOTIATE",
            "2": "NEGOTIATE",
            "ATTACK": "ATTACK",
            "3": "ATTACK",
        }

        normalized_options = {}
        for raw_key, raw_value in options.items():
            normalized_key = alias_map.get(str(raw_key).strip().upper()) or alias_map.get(str(raw_key).strip())
            if normalized_key:
                normalized_options[normalized_key] = str(raw_value).strip()

        missing_keys = [key for key in ("EXPLORE", "NEGOTIATE", "ATTACK") if key not in normalized_options]
        if missing_keys:
            raise KeyError(", ".join(missing_keys))

        return {
            "EXPLORE": normalized_options["EXPLORE"],
            "NEGOTIATE": normalized_options["NEGOTIATE"],
            "ATTACK": normalized_options["ATTACK"],
        }

    def _parse_options_as_json(self, raw_text):
        options = json.loads(raw_text)
        if isinstance(options, list):
            return options
        if isinstance(options, dict):
            return options
        raise ValueError("JSON result is not an object or list")

    def _parse_options_with_fallback(self, raw_text):
        text = raw_text.strip()
        patterns = {
            "EXPLORE": r'"?EXPLORE"?\s*:\s*"?(.*?)"?\s*(?=("?NEGOTIATE"?\s*:|"?ATTACK"?\s*:|}$))',
            "NEGOTIATE": r'"?NEGOTIATE"?\s*:\s*"?(.*?)"?\s*(?=("?EXPLORE"?\s*:|"?ATTACK"?\s*:|}$))',
            "ATTACK": r'"?ATTACK"?\s*:\s*"?(.*?)"?\s*(?=("?EXPLORE"?\s*:|"?NEGOTIATE"?\s*:|}$))',
        }

        extracted = {}
        for key, pattern in patterns.items():
            match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
            if not match:
                continue

            value = match.group(1).strip().strip(',').strip().strip('"').strip("'")
            value = re.sub(r'\s+', ' ', value)
            if value:
                extracted[key] = value

        if len(extracted) == 3:
            return extracted

        raise ValueError("Unable to extract the three intent options from semi-structured key-value text")

    def _parse_options_as_numbered_lines(self, raw_text):
        lines = []
        for line in raw_text.splitlines():
            cleaned_line = line.strip()
            if not cleaned_line:
                continue
            match = re.match(r'^(?:1\.|1\)|1\s+)(.+)$', cleaned_line)
            if match:
                lines.append(match.group(1).strip())
                continue
            match = re.match(r'^(?:2\.|2\)|2\s+)(.+)$', cleaned_line)
            if match:
                lines.append(match.group(1).strip())
                continue
            match = re.match(r'^(?:3\.|3\)|3\s+)(.+)$', cleaned_line)
            if match:
                lines.append(match.group(1).strip())

        if len(lines) == 3:
            return lines

        compact_matches = re.findall(r'(?:^|\n)\s*[123]\s*[\.、\)]\s*(.+)', raw_text)
        compact_matches = [re.sub(r'\s+', ' ', item).strip() for item in compact_matches if item.strip()]
        if len(compact_matches) >= 3:
            return compact_matches[:3]

        raise ValueError("Unable to extract the three intent options from numbered text")


if __name__ == '__main__':
    generator = StoryGenerator()

    test_prompt = """You are a story narrator. Continue the following story:
    The hero walks into a dark forest. Suddenly, he hears a strange sound."""

    story = generator.generate_story(test_prompt, max_new_tokens=100)
    print("Generated story:")
    print(story)
