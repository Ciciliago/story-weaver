from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
import re
from statistics import mean
from typing import List, Optional

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_A_DIR = ROOT_DIR / "repo_algo_a"
REPO_B_DIR = ROOT_DIR / "repo_algo_b"
REPO_B_SCRIPTS_DIR = REPO_B_DIR / "scripts"


def _ensure_path(path: Path) -> None:
    resolved = str(path.resolve())
    if resolved not in sys.path:
        sys.path.insert(0, resolved)


@dataclass
class BackendSnapshot:
    title: str
    story: str
    options: List[str]
    summary: str
    metrics: str
    role_choices: List[str]
    role_required: bool
    status: str
    game_over: bool = False


class BaseBackend:
    backend_id = "base"
    display_name = "Base Backend"
    description = ""
    supports_free_text = True

    def start(self, role: Optional[str] = None) -> BackendSnapshot:
        raise NotImplementedError

    def submit_text(self, text: str) -> BackendSnapshot:
        raise NotImplementedError

    def choose_option(self, index: int) -> BackendSnapshot:
        raise NotImplementedError

    def restart(self) -> BackendSnapshot:
        raise NotImplementedError

    def get_role_choices(self) -> List[str]:
        return []

    def role_required(self) -> bool:
        return False


class OfflineDemoBackend(BaseBackend):
    backend_id = "offline_demo"
    display_name = "Offline Demo Backend"
    description = "Rule-based fallback for local demos without API keys or model downloads."
    supports_free_text = True

    def __init__(self) -> None:
        self.max_turns = 6
        self._reset_state()

    def _reset_state(self) -> None:
        self.turn = 0
        self.scene = "Forest Edge"
        self.history = [
            "You wake beneath silver pines at the edge of an abandoned frontier village. A rumor says the lost magic gem was taken into the ruins beyond the forest."
        ]
        self.options = [
            "Inspect the tracks leading toward the ruins.",
            "Ask the nearby village scout what happened here.",
            "Rush the shadow moving between the trees.",
        ]
        self.last_intent = "EXPLORE"

    def _detect_intent(self, text: str) -> str:
        lowered = text.lower()
        if any(word in lowered for word in ("ask", "talk", "speak", "negot", "persuade")):
            return "NEGOTIATE"
        if any(word in lowered for word in ("attack", "rush", "strike", "fight", "charge")):
            return "ATTACK"
        return "EXPLORE"

    def _generate_segment(self, player_text: str, intent: str) -> str:
        if intent == "NEGOTIATE":
            self.scene = "Village Gate"
            return (
                f"You steady your voice and {player_text.lower()}. "
                "The scout glances around, then admits the village elder sealed the ruins after hearing whispers under the stone. "
                "She points you toward a hidden side path that avoids the main guard post."
            )
        if intent == "ATTACK":
            self.scene = "Battle Clearing"
            return (
                f"You commit to force and {player_text.lower()}. "
                "A feral guardian bursts from the brush, but your sudden aggression keeps it from surrounding you. "
                "When the dust settles, a cracked bronze charm drops beside an ancient trail marker."
            )
        self.scene = "Ruins Approach"
        return (
            f"You move carefully and {player_text.lower()}. "
            "Fresh footprints, torch ash, and a broken prayer tablet suggest someone entered the ruins only hours ago. "
            "Beyond the trees, moonlight catches a half-open stone door humming with faint blue light."
        )

    def _refresh_options(self, intent: str) -> None:
        if intent == "NEGOTIATE":
            self.options = [
                "Follow the side path toward the ruins entrance.",
                "Question the elder about the gem's last keeper.",
                "Threaten the guard to hand over the seal key.",
            ]
        elif intent == "ATTACK":
            self.options = [
                "Search the battlefield for clues about the ruins.",
                "Interrogate the wounded scout before they flee.",
                "Kick open the ruin door before anything else emerges.",
            ]
        else:
            self.options = [
                "Study the glowing symbols on the ruin door.",
                "Call out to see who is hiding inside.",
                "Break the lock before the trail goes cold.",
            ]

    def _snapshot(self, status: str, game_over: bool = False) -> BackendSnapshot:
        turns_left = max(self.max_turns - self.turn, 0)
        summary = (
            f"Backend: {self.display_name}\n"
            f"Current scene: {self.scene}\n"
            f"Turns played: {self.turn}/{self.max_turns}\n"
            f"Last intent: {self.last_intent}"
        )
        metrics = (
            "Offline demo metrics\n"
            f"- Turns played: {self.turn}\n"
            f"- Estimated coherence: 0.72\n"
            f"- Estimated response time: instant\n"
            f"- Turns remaining: {turns_left}"
        )
        return BackendSnapshot(
            title=self.display_name,
            story="\n\n".join(self.history),
            options=self.options,
            summary=summary,
            metrics=metrics,
            role_choices=[],
            role_required=False,
            status=status,
            game_over=game_over,
        )

    def start(self, role: Optional[str] = None) -> BackendSnapshot:
        return self._snapshot("Offline demo is ready.")

    def submit_text(self, text: str) -> BackendSnapshot:
        if not text.strip():
            return self._snapshot("Enter a player action first.")
        intent = self._detect_intent(text)
        self.last_intent = intent
        self.turn += 1
        self.history.append(self._generate_segment(text, intent))
        self._refresh_options(intent)
        game_over = self.turn >= self.max_turns
        if game_over:
            self.history.append(
                "At the heart of the ruins, the gem answers your choices: diplomacy opened its chamber, curiosity decoded its wards, and courage carried you through the final test."
            )
        return self._snapshot("Processed a free-text action in offline mode.", game_over=game_over)

    def choose_option(self, index: int) -> BackendSnapshot:
        if index < 0 or index >= len(self.options):
            return self._snapshot("Selected option is out of range.")
        return self.submit_text(self.options[index])

    def restart(self) -> BackendSnapshot:
        self._reset_state()
        return self._snapshot("Offline demo restarted.")


class AlgorithmABackend(BaseBackend):
    backend_id = "algo_a_cloud"
    display_name = "Algorithm A: Modular Cloud Adventure"
    description = "Uses repo_algo_a for intent recognition, state tracking, and cloud-based story generation."
    supports_free_text = True

    def __init__(self) -> None:
        _ensure_path(REPO_A_DIR)
        self._game_cls = None
        self.game = None
        self._config_hint = (
            "Algorithm A needs a cloud API key. Create "
            f"{REPO_A_DIR / '.env'} based on .env.example and fill in STORYWEAVER_API_KEY."
        )

    def _is_api_configured(self) -> bool:
        env_path = REPO_A_DIR / ".env"
        if env_path.exists():
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if line.startswith("STORYWEAVER_API_KEY=") or line.startswith("OPENAI_API_KEY="):
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if value and "your_api_key" not in value.lower():
                        return True
        return bool(os.getenv("STORYWEAVER_API_KEY") or os.getenv("OPENAI_API_KEY"))

    def _ensure_game(self) -> None:
        if self.game is None:
            if not self._is_api_configured():
                raise RuntimeError(self._config_hint)
            if self._game_cls is None:
                from main import StoryWeaverGame
                self._game_cls = StoryWeaverGame
            self.game = self._game_cls()

    def _history_text(self) -> str:
        blocks = []
        for idx, turn in enumerate(self.game.game_state.history, start=1):
            blocks.append(f"Turn {idx}\nNarrator: {turn['narrator']}\nPlayer: {turn['player']}")
        return "\n\n".join(blocks)

    def _summary_text(self) -> str:
        return (
            f"Backend: {self.display_name}\n"
            f"Current scene: {self.game.game_state.get_scene_label()}\n"
            f"Turns played: {self.game.current_turn}\n"
            f"Fast mode: {self.game.fast_mode}\n"
            f"Consistency interval: {self.game.consistency_check_interval}\n\n"
            f"{self.game.game_state.get_state_summary()}"
        )

    def _metrics_text(self) -> str:
        turns = self.game.current_turn
        return (
            "System metrics\n"
            f"- Turns played: {turns}\n"
            f"- Available actions: {len(self.game.get_display_options())}\n"
            f"- Current scene: {self.game.game_state.get_scene_label()}\n"
            f"- API configured: {bool(os.getenv('STORYWEAVER_API_KEY') or os.getenv('OPENAI_API_KEY'))}"
        )

    def _snapshot(self, status: str, game_over: bool = False) -> BackendSnapshot:
        return BackendSnapshot(
            title=self.display_name,
            story=self._history_text(),
            options=[item["text"] for item in self.game.get_display_options()],
            summary=self._summary_text(),
            metrics=self._metrics_text(),
            role_choices=[],
            role_required=False,
            status=status,
            game_over=game_over,
        )

    def start(self, role: Optional[str] = None) -> BackendSnapshot:
        if not self._is_api_configured():
            return BackendSnapshot(
                title=self.display_name,
                story="",
                options=[],
                summary="Backend not started yet.",
                metrics="System metrics\n- API configured: False",
                role_choices=[],
                role_required=False,
                status=self._config_hint,
            )
        self._ensure_game()
        if not self.game.game_state.history:
            initial_story = (
                "You wake up in an unfamiliar forest. Sunlight filters through the leaves, "
                "and a winding path stretches out ahead."
            )
            self.game.game_state.add_turn(initial_story, "Game Start")
            self.game.refresh_current_options(initial_story)
        return self._snapshot("Algorithm A backend is ready.")

    def submit_text(self, text: str) -> BackendSnapshot:
        self._ensure_game()
        result = self.game.process_player_input(text)
        if result is None:
            return self._snapshot("Algorithm A could not process that action. Check API configuration or model access.")
        return self._snapshot("Processed free-text input with Algorithm A.")

    def choose_option(self, index: int) -> BackendSnapshot:
        self._ensure_game()
        options = self.game.get_display_options()
        if index < 0 or index >= len(options):
            return self._snapshot("Selected option is out of range.")
        option = options[index]
        result = self.game.process_player_input(option["text"], selected_intent=option["intent"])
        if result is None:
            return self._snapshot("Algorithm A failed while processing the selected option.")
        return self._snapshot(f"Processed option {index + 1} with Algorithm A.")

    def restart(self) -> BackendSnapshot:
        self.game = None
        return self.start()


class AlgorithmBBackend(BaseBackend):
    backend_id = "algo_b_ff7"
    display_name = "Algorithm B: FF7 Local Adventure"
    description = "Uses repo_algo_b for the FF7-themed local model pipeline and evaluation metrics."
    supports_free_text = True

    def __init__(self) -> None:
        _ensure_path(REPO_B_DIR)
        _ensure_path(REPO_B_SCRIPTS_DIR)
        _ensure_path(REPO_A_DIR)
        self._engine_cls = None
        self.engine = None
        self.lite_mode = False
        self._startup_message = (
            "Algorithm B uses local Hugging Face models. On first real start it may need model downloads, "
            "which can take several minutes."
        )
        self._model_cache_ready = self._check_model_cache_ready()
        self._roles = self._load_roles()
        self._plot_units = self._load_plot_units()
        self._lite_role = None
        self._lite_history = []
        self._lite_options = []
        self._lite_round_count = 0
        self._lite_max_rounds = 10
        self._lite_current_candidates = pd.DataFrame()
        self._lite_current_plot_unit_id = None
        self._cloud_option_client = None
        self._cloud_option_model = None
        self._init_cloud_option_generator()

    def _check_model_cache_ready(self) -> bool:
        cache_root = Path.home() / ".cache" / "huggingface" / "hub"
        expected = [
            "models--TinyLlama--TinyLlama-1.1B-Chat-v1.0",
            "models--facebook--bart-large-mnli",
            "models--sentence-transformers--all-MiniLM-L6-v2",
        ]
        return all((cache_root / name).exists() for name in expected)

    def _load_roles(self) -> List[str]:
        roles_path = REPO_B_DIR / "data" / "processed" / "character_roles.csv"
        if roles_path.exists():
            try:
                df = pd.read_csv(roles_path)
                if "character" in df.columns:
                    return df["character"].dropna().astype(str).head(12).tolist()
            except Exception:
                pass
        return []

    def _load_plot_units(self) -> pd.DataFrame:
        plot_units_path = REPO_B_DIR / "data" / "processed" / "plot_units.csv"
        if plot_units_path.exists():
            return pd.read_csv(plot_units_path)
        return pd.DataFrame(columns=["plot_unit_id", "character_list", "dialogue_count", "narrative_types", "full_plot_text"])

    def _init_cloud_option_generator(self) -> None:
        try:
            from cloud_llm import CloudLLMClient, load_local_env_file

            load_local_env_file(ROOT_DIR / ".env")
            load_local_env_file(REPO_A_DIR / ".env")
            client = CloudLLMClient()
            if client.is_configured():
                self._cloud_option_client = client
                self._cloud_option_model = (
                    os.getenv("STORYWEAVER_STORY_MODEL")
                    or os.getenv("STORYWEAVER_INTENT_MODEL")
                    or "gpt-4o-mini"
                )
        except Exception:
            self._cloud_option_client = None
            self._cloud_option_model = None

    def _parse_cloud_generated_options(self, raw_text: str) -> List[str]:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()

        try:
            parsed = json.loads(cleaned)
        except Exception:
            parsed = None

        if isinstance(parsed, dict):
            options = [
                str(parsed.get("EXPLORE", "")).strip(),
                str(parsed.get("NEGOTIATE", "")).strip(),
                str(parsed.get("ATTACK", "")).strip(),
            ]
            if all(options):
                return options

        numbered = []
        for line in cleaned.splitlines():
            match = re.match(r"^\s*(?:[123]|[A-C])[\.\)\:]\s*(.+)$", line.strip())
            if match:
                numbered.append(match.group(1).strip())

        if len(numbered) >= 3:
            return numbered[:3]

        lines = [line.strip("- ").strip() for line in cleaned.splitlines() if line.strip()]
        if len(lines) >= 3:
            return lines[:3]

        raise ValueError("Unable to parse cloud-generated options")

    def _build_cloud_option_prompt(self, story_text: str, candidates: pd.DataFrame) -> str:
        candidate_hints = []
        for idx, (_, row) in enumerate(candidates.head(3).iterrows(), start=1):
            lead = self._extract_action_cues(str(row["full_plot_text"]))["lead"]
            candidate_hints.append(f"{idx}. {lead}")

        hints_block = "\n".join(candidate_hints) if candidate_hints else "1. Follow the strongest clue\n2. Question the nearest ally\n3. Force the situation forward"
        return (
            f"Current role: {self._lite_role or 'Unknown'}\n"
            f"Current story segment:\n{story_text.strip()}\n\n"
            f"Possible upcoming beats:\n{hints_block}\n\n"
            "Write exactly three distinct next actions for a text adventure.\n"
            "They must feel natural, specific, and grounded in the current scene.\n"
            "The first should lean EXPLORE, the second should lean NEGOTIATE, and the third should lean ATTACK.\n"
            "Return JSON with exactly these keys: EXPLORE, NEGOTIATE, ATTACK."
        )

    def _cloud_options_max_tokens(self) -> int:
        model_name = str(self._cloud_option_model or "").lower()
        if model_name.startswith("o4") or model_name.startswith("o3"):
            return 900
        return 500

    def _build_fallback_lite_options_from_candidates(self, candidates: pd.DataFrame) -> List[str]:
        if candidates.empty:
            return [
                "Explore the next scene for more clues.",
                "Talk to your ally about what should happen next.",
                "Force the story forward with a risky move.",
            ]

        modes = ["EXPLORE", "NEGOTIATE", "ATTACK"]
        options = []
        for idx, mode in enumerate(modes):
            if idx >= len(candidates):
                break
            text = str(candidates.iloc[idx]["full_plot_text"])
            option = self._summarize_plot_unit_as_action(text, mode)
            if option not in options:
                options.append(option)

        while len(options) < 3:
            filler = [
                "Explore the next scene for more clues.",
                "Talk to your ally about what should happen next.",
                "Force the story forward with a risky move.",
            ][len(options)]
            options.append(filler)
        return options[:3]

    def _extract_scene_hint(self, text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip()
        lowered = cleaned.lower()
        for candidate in [
            "reactor", "bridge", "slum", "church", "market", "sector", "shinra",
            "avalanche", "flower", "soldier", "guard", "door", "code", "train",
        ]:
            if candidate in lowered:
                return candidate
        return "the next scene"

    def _extract_character_hint(self, text: str) -> str:
        lowered = text.lower()
        for role in self._roles:
            if role and role.lower() in lowered:
                return role
        return "your ally"

    def _extract_action_cues(self, text: str) -> dict:
        scene = self._extract_scene_hint(text)
        character = self._extract_character_hint(text)
        cleaned = re.sub(r"\s+", " ", text).strip()
        lowered = cleaned.lower()
        fragments = [
            frag.strip(" -,:;\"'")
            for frag in re.split(r"[.!?]", cleaned)
            if frag.strip()
        ]
        meaningful = [
            frag for frag in fragments
            if len(frag.split()) >= 4
            and "button" not in frag.lower()
            and "press the" not in frag.lower()
            and "directional" not in frag.lower()
            and "menu" not in frag.lower()
        ]
        lead = (meaningful[0] if meaningful else (fragments[0] if fragments else cleaned))[:80].strip()
        if lead:
            lead = lead[0].upper() + lead[1:]

        threat = None
        for candidate in [
            "soldier", "guards", "guard", "enemy", "reactor", "shinra", "helicopter",
            "alarm", "counterattack", "laser", "pillar", "door", "code", "train",
            "slums", "sector", "flowers", "church", "market",
        ]:
            if candidate in lowered:
                threat = candidate
                break

        objective = None
        for candidate in [
            "escape", "rescue", "code", "reactor", "train", "mission", "flowers",
            "pillar", "sector", "bridge", "door", "weapon", "bar", "slums",
        ]:
            if candidate in lowered:
                objective = candidate
                break

        tone = "tense"
        if any(word in lowered for word in ["thanks", "glad", "safe", "helping", "wonderful"]):
            tone = "warm"
        elif any(word in lowered for word in ["halt", "attack", "dangerous", "enemy", "counterattack"]):
            tone = "hostile"
        elif any(word in lowered for word in ["sorry", "worried", "don't trust", "care about"]):
            tone = "uncertain"

        return {
            "scene": scene,
            "character": character,
            "lead": lead or "this sudden turn",
            "threat": threat or "the pressure ahead",
            "objective": objective or scene,
            "tone": tone,
        }

    def _summarize_plot_unit_as_action(self, text: str, mode: str) -> str:
        cues = self._extract_action_cues(text)
        scene = cues["scene"]
        character = cues["character"]
        lead = cues["lead"]
        threat = cues["threat"]
        objective = cues["objective"]
        tone = cues["tone"]

        if mode == "EXPLORE":
            if tone == "warm":
                return f"Look into what \"{lead}\" reveals before the moment passes."
            if "code" in threat or "door" in threat:
                return f"Check the {threat} carefully and see where it opens a path."
            if "train" in objective or "bridge" in objective:
                return f"Scout the route around the {objective} before the team moves."
            return f"Investigate the situation around {scene} and follow the clue behind \"{lead}\"."

        if mode == "NEGOTIATE":
            if tone == "hostile":
                return f"Press {character} for answers before {threat} turns into a fight."
            if tone == "warm":
                return f"Ask {character} what \"{lead}\" really means for the team."
            return f"Talk to {character} about \"{lead}\" and get a clearer read on the next move."

        if "soldier" in threat or "guard" in threat or "enemy" in threat:
            return f"Move first and break through the {threat} before they lock the scene down."
        if "reactor" in objective or "pillar" in objective:
            return f"Force your way forward and act before the {objective} situation gets worse."
        return f"Take the risk and act on \"{lead}\" before {threat} closes in."

    def _build_lite_options_from_candidates(self, candidates: pd.DataFrame) -> List[str]:
        fallback = self._build_fallback_lite_options_from_candidates(candidates)
        if self._cloud_option_client is None or self._cloud_option_model is None:
            return fallback

        story_text = self._lite_history[-1] if self._lite_history else ""
        try:
            raw = self._cloud_option_client.chat_completion(
                model=self._cloud_option_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a text-adventure action writer. "
                            "Return concise, playable next actions only."
                        ),
                    },
                    {"role": "user", "content": self._build_cloud_option_prompt(story_text, candidates)},
                ],
                temperature=0.6,
                max_tokens=self._cloud_options_max_tokens(),
            )
            if not raw.strip():
                raw = self._cloud_option_client.chat_completion(
                    model=self._cloud_option_model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a text-adventure action writer. "
                                "Return concise, playable next actions only. "
                                "Your response must not be empty."
                            ),
                        },
                        {"role": "user", "content": self._build_cloud_option_prompt(story_text, candidates)},
                    ],
                    temperature=0.5,
                    max_tokens=max(self._cloud_options_max_tokens(), 1000),
                )
            options = self._parse_cloud_generated_options(raw)
            if len(options) == 3 and all(option.strip() for option in options):
                return options
        except Exception:
            pass

        return fallback

    def _lite_candidates_for_role(self, role: str) -> pd.DataFrame:
        if self._plot_units.empty:
            return self._plot_units
        mask = self._plot_units["character_list"].fillna("").str.contains(role, case=False, na=False)
        matched = self._plot_units[mask]
        return matched if not matched.empty else self._plot_units.head(50)

    def _build_lite_candidate_window(self, role: str, current_plot_unit_id: Optional[int]) -> pd.DataFrame:
        if self._plot_units.empty:
            return self._plot_units

        all_future = self._plot_units
        if current_plot_unit_id is not None:
            all_future = self._plot_units[self._plot_units["plot_unit_id"] > current_plot_unit_id]
            if all_future.empty:
                all_future = self._plot_units.head(40)

        role_future = all_future[
            all_future["character_list"].fillna("").str.contains(role, case=False, na=False)
        ]

        combined = pd.concat(
            [
                role_future.head(6),
                all_future.head(12),
            ],
            ignore_index=True,
        ).drop_duplicates(subset=["plot_unit_id"])

        if combined.empty:
            combined = self._plot_units.head(12)

        return combined.sort_values("plot_unit_id").reset_index(drop=True)

    def _start_lite_mode(self, role: str) -> None:
        self.lite_mode = True
        self._lite_role = role
        self._lite_round_count = 0
        role_candidates = self._lite_candidates_for_role(role).reset_index(drop=True)
        opening_row = role_candidates.iloc[0] if not role_candidates.empty else None
        self._lite_current_plot_unit_id = int(opening_row["plot_unit_id"]) if opening_row is not None else None
        opening = opening_row["full_plot_text"] if opening_row is not None else "A new FF7 scene begins."
        self._lite_current_candidates = self._build_lite_candidate_window(role, self._lite_current_plot_unit_id)
        intro = (
            f"[Lite Mode | Role: {role}]\n"
            f"{opening}"
        )
        self._lite_history = [intro]
        self._lite_options = self._build_lite_options_from_candidates(self._lite_current_candidates)

    def _advance_lite_mode(self, player_text: str, selected_index: Optional[int] = None) -> BackendSnapshot:
        candidates = self._lite_current_candidates if not self._lite_current_candidates.empty else self._build_lite_candidate_window(self._lite_role or "", self._lite_current_plot_unit_id)
        if candidates.empty:
            next_text = "The story pushes forward, but the lightweight dataset mode has no more plot units to show."
        else:
            chosen_idx = min(selected_index if selected_index is not None else 0, len(candidates) - 1)
            row = candidates.iloc[chosen_idx]
            self._lite_current_plot_unit_id = int(row["plot_unit_id"])
            next_text = str(row["full_plot_text"])

        self._lite_round_count += 1
        self._lite_history.append(f"[PLAYER ACTION] {player_text}")
        self._lite_history.append(next_text)
        self._lite_current_candidates = self._build_lite_candidate_window(self._lite_role or "", self._lite_current_plot_unit_id)
        self._lite_options = self._build_lite_options_from_candidates(self._lite_current_candidates)
        game_over = self._lite_round_count >= self._lite_max_rounds
        if game_over:
            self._lite_history.append("[ENDING] The lightweight FF7 route closes on a provisional ending built from the dataset storyline.")

        return BackendSnapshot(
            title=f"{self.display_name} (Lite)",
            story="\n\n".join(self._lite_history),
            options=[] if game_over else self._lite_options,
            summary=(
                f"Backend: {self.display_name} (Lite)\n"
                f"Role: {self._lite_role}\n"
                f"Round: {self._lite_round_count}/{self._lite_max_rounds}\n"
                f"Model cache ready: {self._model_cache_ready}"
            ),
            metrics=(
                "System metrics\n"
                f"- Mode: lite dataset mode\n"
                f"- Rounds played: {self._lite_round_count}\n"
                f"- Role-filtered plot units: {len(candidates)}\n"
                "- Model inference: skipped"
            ),
            role_choices=self.get_role_choices(),
            role_required=True,
            status="Algorithm B is running in lightweight dataset mode for faster testing.",
            game_over=game_over,
        )

    def _ensure_engine(self) -> None:
        if self.engine is None:
            if self._engine_cls is None:
                from core_algorithms import FF7AdventureEngine
                self._engine_cls = FF7AdventureEngine
            self.engine = self._engine_cls()

    def role_required(self) -> bool:
        return True

    def get_role_choices(self) -> List[str]:
        if self.engine is not None:
            return list(self.engine.available_roles)
        return list(self._roles)

    def _summary_text(self) -> str:
        avg_coherence = mean(self.engine.consistency_scores) if self.engine.consistency_scores else 0.0
        return (
            f"Backend: {self.display_name}\n"
            f"Role: {self.engine.player_role or 'Not selected'}\n"
            f"Round: {self.engine.round_count}/{self.engine.MAX_ROUNDS}\n"
            f"Current plot unit: {self.engine.current_plot_unit_id}\n"
            f"Current characters: {self.engine.current_characters}\n"
            f"Average coherence: {avg_coherence:.4f}"
        )

    def _metrics_text(self) -> str:
        avg_response = mean(self.engine.response_times) if self.engine.response_times else 0.0
        avg_intent = mean(self.engine.intent_confidences) if self.engine.intent_confidences else 0.0
        avg_coherence = mean(self.engine.consistency_scores) if self.engine.consistency_scores else 0.0
        return (
            "System metrics\n"
            f"- Rounds played: {self.engine.round_count}\n"
            f"- Avg coherence: {avg_coherence:.4f}\n"
            f"- Avg response time: {avg_response:.2f}s\n"
            f"- Avg intent confidence: {avg_intent:.4f}\n"
            f"- Memory items: {len(self.engine.memory_heap)}"
        )

    def _snapshot(self, status: str, game_over: bool = False) -> BackendSnapshot:
        if self.lite_mode:
            return BackendSnapshot(
                title=f"{self.display_name} (Lite)",
                story="\n\n".join(self._lite_history),
                options=self._lite_options,
                summary=(
                    f"Backend: {self.display_name} (Lite)\n"
                    f"Role: {self._lite_role or 'Not selected'}\n"
                    f"Round: {self._lite_round_count}/{self._lite_max_rounds}\n"
                    f"Current plot unit: {self._lite_current_plot_unit_id}\n"
                    f"Model cache ready: {self._model_cache_ready}"
                ),
                metrics=(
                    "System metrics\n"
                    "- Mode: lite dataset mode\n"
                    f"- Rounds played: {self._lite_round_count}\n"
                    f"- Role-filtered plot units: {len(self._lite_candidates_for_role(self._lite_role or ''))}\n"
                    "- Model inference: skipped"
                ),
                role_choices=self.get_role_choices(),
                role_required=True,
                status=status,
                game_over=game_over,
            )
        role_not_selected = self.engine is not None and not getattr(self.engine, "player_role", None)
        options = [] if role_not_selected else list(getattr(self.engine, "action_options", []))
        summary = self._summary_text() if self.engine is not None else (
            f"Backend: {self.display_name}\n"
            f"Role: Not selected\n"
            f"Model cache ready: {self._model_cache_ready}\n"
            f"Available roles: {len(self.get_role_choices())}"
        )
        metrics = self._metrics_text() if self.engine is not None else (
            "System metrics\n"
            f"- Local model cache ready: {self._model_cache_ready}\n"
            f"- Role choices loaded: {len(self.get_role_choices())}\n"
            "- Engine loaded: False"
        )
        return BackendSnapshot(
            title=self.display_name,
            story=self.engine.global_story_history.strip() if self.engine is not None else "",
            options=options,
            summary=summary,
            metrics=metrics,
            role_choices=self.get_role_choices(),
            role_required=True,
            status=(
                "Select a role from the dropdown and click 'Start With Role' before using the action buttons."
                if role_not_selected and "Select a role" not in status
                else status
            ),
            game_over=game_over,
        )

    def start(self, role: Optional[str] = None) -> BackendSnapshot:
        if role is None:
            try:
                # Eager-load the full engine so the UI can display the real valid
                # role list instead of the noisy CSV-derived fallback roles.
                self._ensure_engine()
                return self._snapshot(
                    "Algorithm B backend is prepared. Select a role, then click 'Start With Role'. "
                    "The role list below now comes from the original full-model engine."
                )
            except Exception:
                return self._snapshot(
                    "Algorithm B backend is prepared. Select a role, then click 'Start With Role'. "
                    + self._startup_message
                )
        try:
            self._ensure_engine()
            if not self.engine.player_role:
                if not self.engine.set_player_role(role):
                    return self._snapshot("Selected role is invalid for Algorithm B.")
                intro = self.engine.introduce_story()
                return self._snapshot(f"Algorithm B started with role '{role}'. Intro generated: {intro[:80]}...")
            return self._snapshot("Algorithm B backend is ready.")
        except Exception as error:
            self._start_lite_mode(role)
            return self._snapshot(
                "Algorithm B full-model startup failed, so the system fell back to lightweight mode. "
                f"Reason: {error}"
            )

    def _match_free_text_to_option(self, text: str) -> int:
        best_idx = 0
        best_score = -1.0
        lowered = text.lower()
        for idx, option in enumerate(self.engine.action_options):
            score = SequenceMatcher(None, lowered, option.lower()).ratio()
            if score > best_score:
                best_score = score
                best_idx = idx
        return best_idx

    def submit_text(self, text: str) -> BackendSnapshot:
        if self.lite_mode:
            if not self._lite_role:
                return self._snapshot("Select a role before sending a free-text action to Algorithm B.")
            if not text.strip():
                return self._snapshot("Enter a player action first.")
            return self._advance_lite_mode(text)
        self._ensure_engine()
        if not self.engine.player_role:
            return self._snapshot("Select a role before sending a free-text action to Algorithm B.")
        if not text.strip():
            return self._snapshot("Enter a player action first.")
        matched_idx = self._match_free_text_to_option(text)
        result = self.engine.player_action(matched_idx)
        if result["game_over"]:
            conclusion = self.engine.conclude_story()
            status = f"Free-text input matched to option {matched_idx + 1}. Game concluded."
            return BackendSnapshot(
                title=self.display_name,
                story=conclusion["full_history"],
                options=[],
                summary=self._summary_text(),
                metrics=self._metrics_text(),
                role_choices=list(self.engine.available_roles),
                role_required=True,
                status=status,
                game_over=True,
            )
        return self._snapshot(f"Free-text input matched to option {matched_idx + 1} for Algorithm B.")

    def choose_option(self, index: int) -> BackendSnapshot:
        if self.lite_mode:
            if not self._lite_role:
                return self._snapshot("Select a role before playing Algorithm B.")
            if index < 0 or index >= len(self._lite_options):
                return self._snapshot("Selected option is out of range.")
            return self._advance_lite_mode(self._lite_options[index], selected_index=index)
        self._ensure_engine()
        if not self.engine.player_role:
            return self._snapshot("Select a role before playing Algorithm B.")
        if index < 0 or index >= len(self.engine.action_options):
            return self._snapshot("Selected option is out of range.")
        result = self.engine.player_action(index)
        if result["game_over"]:
            conclusion = self.engine.conclude_story()
            return BackendSnapshot(
                title=self.display_name,
                story=conclusion["full_history"],
                options=[],
                summary=self._summary_text(),
                metrics=self._metrics_text(),
                role_choices=list(self.engine.available_roles),
                role_required=True,
                status=f"Processed option {index + 1}. Game concluded.",
                game_over=True,
            )
        return self._snapshot(f"Processed option {index + 1} with Algorithm B.")

    def restart(self) -> BackendSnapshot:
        if self.lite_mode:
            self.lite_mode = False
            self._lite_role = None
            self._lite_history = []
            self._lite_options = []
            self._lite_round_count = 0
            self._lite_current_candidates = pd.DataFrame()
            self._lite_current_plot_unit_id = None
            return self._snapshot("Algorithm B restarted. Select a role to begin again.")
        self._ensure_engine()
        self.engine.reset()
        return self._snapshot("Algorithm B restarted. Select a role to begin again.")


BACKEND_REGISTRY = {
    OfflineDemoBackend.backend_id: OfflineDemoBackend,
    AlgorithmABackend.backend_id: AlgorithmABackend,
    AlgorithmBBackend.backend_id: AlgorithmBBackend,
}


def create_backend(backend_id: str) -> BaseBackend:
    backend_cls = BACKEND_REGISTRY.get(backend_id)
    if backend_cls is None:
        raise ValueError(f"Unknown backend: {backend_id}")
    return backend_cls()
