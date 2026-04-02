import os
import sys

from intent_recognition import IntentRecognizer
from intent_config import (
    DEFAULT_CONSISTENCY_CHECK_INTERVAL,
    DEFAULT_CONTEXT_TURNS,
    DEFAULT_FAST_MODE,
    DEFAULT_RECOMMENDED_INTENTS,
    FAST_CONTEXT_TURNS,
    INTENT_MENU,
)
from text_generation import StoryGenerator
from game_state import GameState
from plot_consistency import PlotConsistencyManager
from prompts import PromptTemplate


def configure_console_encoding():
    """Best-effort UTF-8 console setup for Windows terminals."""

    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")

    if os.name == "nt":
        os.system("chcp 65001 > nul")


def get_env_flag(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def get_env_int(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default

class StoryWeaverGame:
    """Main game loop for StoryWeaver."""
    
    def __init__(self):
        print("=" * 50)
        print("Welcome to StoryWeaver!")
        print("=" * 50)
        
        # Initialize core modules.
        self.intent_recognizer = IntentRecognizer()
        self.story_generator = StoryGenerator()
        self.consistency_manager = PlotConsistencyManager()
        self.game_state = GameState()
        self.current_turn = 0
        self.current_options = []
        self.fast_mode = get_env_flag("STORYWEAVER_FAST_MODE", DEFAULT_FAST_MODE)
        self.consistency_check_interval = max(
            1,
            get_env_int("STORYWEAVER_CONSISTENCY_CHECK_INTERVAL", DEFAULT_CONSISTENCY_CHECK_INTERVAL),
        )

        mode_label = "Fast Mode" if self.fast_mode else "Full Mode"
        print(f"[System] Current run mode: {mode_label}")

    def get_history_turn_count(self):
        return FAST_CONTEXT_TURNS if self.fast_mode else DEFAULT_CONTEXT_TURNS

    def should_run_full_consistency_check(self, intent, player_input):
        if not self.fast_mode:
            return True

        major_action_keywords = [
            "attack", "fight", "kill", "charge", "enter", "take", "use",
        ]
        lowered_input = player_input.lower()

        if intent == "ATTACK":
            return True

        if any(keyword in lowered_input for keyword in major_action_keywords):
            return True

        next_turn_number = self.current_turn + 1
        return next_turn_number % self.consistency_check_interval == 0

    def get_intent_name(self, intent):
        return INTENT_MENU[intent]["name"]

    def _build_fallback_options(self, latest_narration):
        latest_text = latest_narration.lower()

        if "guard" in latest_text:
            return {
                "EXPLORE": "Study the gate behind the guard and the surrounding area for a way into the village",
                "NEGOTIATE": "Ask the guard about the magic gem or the state of the village",
                "ATTACK": "Strike first while the guard is distracted and force your way into the village",
            }

        if "wolf" in latest_text:
            return {
                "EXPLORE": "Circle the wolf's territory and look for safer ground to move through",
                "NEGOTIATE": "Slow down and make calming sounds to see whether it will back off",
                "ATTACK": "Attack the wolf the moment it leaves an opening",
            }

        return {
            "EXPLORE": "Survey the surroundings for fresh clues and a way forward",
            "NEGOTIATE": "Speak with the relevant character in front of you and gather useful information",
            "ATTACK": "Strike first against the current threat and seize the initiative",
        }

    def build_options_for_story(self, latest_narration, history_text=None, state_summary=None, allow_fallback=True):
        history_text = history_text or self.game_state.get_recent_history(num_turns=self.get_history_turn_count())
        fallback_options = self._build_fallback_options(latest_narration)

        try:
            generated_options = self.story_generator.generate_intent_options(
                world_setting=self.game_state.world_setting,
                history=history_text,
                latest_story=latest_narration,
                state_summary=state_summary or self.game_state.get_state_summary(),
            )
        except Exception as error:
            if not allow_fallback:
                raise RuntimeError(f"Story option generation failed: {error}") from error

            print(f"[System] Story option generation failed. Using fallback options. Error: {error}")
            generated_options = fallback_options

        return [
            {
                "index": index,
                "intent": intent,
                "text": generated_options.get(intent, fallback_options[intent]),
            }
            for index, intent in enumerate(DEFAULT_RECOMMENDED_INTENTS, start=1)
        ]

    def refresh_current_options(self, latest_narration):
        self.current_options = self.build_options_for_story(latest_narration, allow_fallback=True)

    def get_display_options(self):
        return self.current_options

    def get_option_index_for_intent(self, intent):
        for option in self.get_display_options():
            if option["intent"] == intent:
                return option["index"]
        return None

    def show_available_intents(self):
        for option in self.get_display_options():
            print(f"{option['index']}. {option['text']}")
    
    def process_player_input(self, player_input, selected_intent=None):
        """Process player input and generate the next story beat."""

        print(f"\n[Player Input] {player_input}")

        # Step 1: recognize player intent.
        option_index = None
        matched_by_option = False

        if selected_intent is not None:
            intent = selected_intent
        else:
            recognition_result = self.intent_recognizer.recognize_choice(
                player_input,
                current_options=self.get_display_options(),
            )
            intent = recognition_result["intent"]
            option_index = recognition_result["option_index"]
            matched_by_option = recognition_result["matched_by_option"]

        if selected_intent is not None:
            print(f"[System] Action type locked by number selection: {self.get_intent_name(intent)}")
        else:
            print(f"[System] Recognized action type: {self.get_intent_name(intent)}")

        if option_index is None:
            option_index = self.get_option_index_for_intent(intent)

        if matched_by_option and option_index is not None:
            print(f"[System] Freeform input most closely matches option #{option_index}")
        if option_index is not None:
            print(f"[System] Player selected option #{option_index}")

        branch_summary = self.game_state.build_branch_summary(intent)
        print(f"[System] Current story branch: {self.game_state.get_scene_label(self.game_state.predict_next_scene(intent))}")

        # Step 2: build the generation prompt.
        prompt = PromptTemplate.get_story_generation_prompt(
            world_setting=self.game_state.world_setting,
            history=self.game_state.get_recent_history(num_turns=self.get_history_turn_count()),
            current_action=player_input,
            state_summary=self.game_state.get_state_summary(),
            branch_summary=branch_summary,
        )

        # Step 3: generate the next story segment.
        print("[System] Generating the next story segment...")
        try:
            draft_story = self.story_generator.generate_story(prompt)
            should_run_full_check = self.should_run_full_consistency_check(intent, player_input)
            if should_run_full_check:
                consistency_result = self.consistency_manager.validate_story(
                    world_setting=self.game_state.world_setting,
                    history=self.game_state.get_recent_history(num_turns=self.get_history_turn_count()),
                    story_text=draft_story,
                    current_state=self.game_state.story_state,
                )
            else:
                consistency_result = self.consistency_manager.validate_story_lightweight(
                    story_text=draft_story,
                    current_state=self.game_state.story_state,
                )
            new_story = consistency_result["story"]

            if should_run_full_check and consistency_result["issues"]:
                print("[System] Story consistency check completed.")
            if should_run_full_check and consistency_result["repaired"]:
                print("[System] Potential conflicts were detected and the story was auto-repaired.")
            if self.fast_mode and not should_run_full_check:
                print("[System] Fast path used this turn. Full consistency self-check was skipped.")

            if should_run_full_check:
                state_update = self.consistency_manager.extract_state_update(
                    world_setting=self.game_state.world_setting,
                    history=self.game_state.get_recent_history(num_turns=self.get_history_turn_count()),
                    story_text=new_story,
                    current_state=self.game_state.story_state,
                )
            else:
                state_update = self.consistency_manager.extract_state_update_lightweight(
                    story_text=new_story,
                    current_state=self.game_state.story_state,
                )

            state_update["scene_state"] = self.game_state.infer_scene_state(
                new_story,
                self.game_state.predict_next_scene(intent),
            )

            next_options = self.build_options_for_story(
                new_story,
                history_text=self.game_state.get_recent_history(num_turns=self.get_history_turn_count()),
                state_summary=self.game_state.get_state_summary(),
                allow_fallback=True,
            )
        except Exception as error:
            print(f"[System] Generation failed for this turn. Please try again. Error: {error}")
            return None

        # Step 4: save the completed turn.
        self.game_state.add_turn(new_story, player_input)
        self.game_state.apply_state_update(state_update)
        self.current_options = next_options
        self.current_turn += 1

        # Step 5: output the result.
        print(f"\n[Narrator]\n{new_story}\n")
        
        return new_story
    
    def run(self):
        """Run the main interactive game loop."""
        # Initial story.
        initial_story = "You wake up in an unfamiliar forest. Sunlight filters through the leaves, and a winding path stretches out ahead."
        print(f"\n[Game Start]\n{initial_story}\n")
        self.game_state.add_turn(initial_story, "Game Start")
        self.refresh_current_options(initial_story)

        # Main interaction loop.
        while True:
            print("\n" + "=" * 50)
            print("Choose your next move: explore, negotiate, or attack.")
            print("Type quit to exit the game.")
            self.show_available_intents()
            print("=" * 50)

            player_input = input("> ").strip()
            selected_intent = None

            if player_input in {"1", "2", "3"}:
                display_options = self.get_display_options()
                selected_option = next(
                    (option for option in display_options if str(option["index"]) == player_input),
                    None,
                )
                if selected_option is not None:
                    player_input = selected_option["text"]
                    selected_intent = selected_option["intent"]
                    print(f"[System] Selected option #{selected_option['index']}: {selected_option['text']}")

            if player_input.lower() == 'quit':
                print("\nThanks for playing. Game over.")
                break

            if not player_input:
                print("Please enter a valid command.")
                continue

            # Process player input.
            self.process_player_input(player_input, selected_intent=selected_intent)


if __name__ == '__main__':
    configure_console_encoding()
    game = StoryWeaverGame()
    game.run()
