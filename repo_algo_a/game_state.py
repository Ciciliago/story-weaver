import json


SCENE_FOREST_EDGE = "FOREST_EDGE"
SCENE_FOREST_PATH = "FOREST_PATH"
SCENE_VILLAGE_GATE = "VILLAGE_GATE"
SCENE_VILLAGE_CENTER = "VILLAGE_CENTER"
SCENE_CHIEF_HOUSE = "CHIEF_HOUSE"
SCENE_RUINS_ENTRANCE = "RUINS_ENTRANCE"
SCENE_RUINS_INSIDE = "RUINS_INSIDE"
SCENE_BATTLE = "BATTLE"

SCENE_LABELS = {
    SCENE_FOREST_EDGE: "Forest Edge",
    SCENE_FOREST_PATH: "Forest Path",
    SCENE_VILLAGE_GATE: "Village Gate",
    SCENE_VILLAGE_CENTER: "Village Center",
    SCENE_CHIEF_HOUSE: "Chief's House",
    SCENE_RUINS_ENTRANCE: "Ruins Entrance",
    SCENE_RUINS_INSIDE: "Inside the Ruins",
    SCENE_BATTLE: "Battle Scene",
}

SCENE_TRANSITIONS = {
    SCENE_FOREST_EDGE: {
        "EXPLORE": SCENE_FOREST_PATH,
        "NEGOTIATE": SCENE_VILLAGE_GATE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_FOREST_PATH: {
        "EXPLORE": SCENE_RUINS_ENTRANCE,
        "NEGOTIATE": SCENE_VILLAGE_GATE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_VILLAGE_GATE: {
        "EXPLORE": SCENE_VILLAGE_CENTER,
        "NEGOTIATE": SCENE_VILLAGE_GATE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_VILLAGE_CENTER: {
        "EXPLORE": SCENE_CHIEF_HOUSE,
        "NEGOTIATE": SCENE_CHIEF_HOUSE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_CHIEF_HOUSE: {
        "EXPLORE": SCENE_RUINS_ENTRANCE,
        "NEGOTIATE": SCENE_CHIEF_HOUSE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_RUINS_ENTRANCE: {
        "EXPLORE": SCENE_RUINS_INSIDE,
        "NEGOTIATE": SCENE_RUINS_ENTRANCE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_RUINS_INSIDE: {
        "EXPLORE": SCENE_RUINS_INSIDE,
        "NEGOTIATE": SCENE_RUINS_INSIDE,
        "ATTACK": SCENE_BATTLE,
    },
    SCENE_BATTLE: {
        "EXPLORE": SCENE_FOREST_PATH,
        "NEGOTIATE": SCENE_VILLAGE_GATE,
        "ATTACK": SCENE_BATTLE,
    },
}

SCENE_HINTS = {
    SCENE_FOREST_EDGE: "Opening exploration phase. Good for steering the player toward the forest path or village gate.",
    SCENE_FOREST_PATH: "Transition phase toward the ruins. Good for clues, monsters, or the ruins entrance.",
    SCENE_VILLAGE_GATE: "Village contact phase. Good for interactions with guards or villagers.",
    SCENE_VILLAGE_CENTER: "Village investigation phase. Good for locating the chief, clues, or side characters.",
    SCENE_CHIEF_HOUSE: "Key information phase. Good for advancing the main quest and ruins lore.",
    SCENE_RUINS_ENTRANCE: "Outer ruins exploration phase. Good for traps, guardian creatures, or entrance puzzles.",
    SCENE_RUINS_INSIDE: "Inner ruins progression phase. Good for mechanisms, combat, or moving closer to the gem.",
    SCENE_BATTLE: "High-risk conflict phase. Good for immediate pressure and combat decisions.",
}


class GameState:
    """Store world state and recent turn history."""
    
    def __init__(self):
        # World setting.
        self.world_setting = """
        [World Setting]
        You are in a mysterious medieval fantasy world.
        Main quest: find the lost magic gem.
        Current location: a small village at the edge of a forest.
        """

        # Maintain the latest turn history.
        self.history = []
        self.max_history = 10
        self.story_state = {
            "scene_state": SCENE_FOREST_EDGE,
            "player_location": "Forest Edge",
            "characters": {
                "Player": {
                    "status": "Alive",
                    "location": "Forest Edge",
                    "notes": "Just woke up and is searching for the lost magic gem",
                }
            },
            "items": {
                "Lost Magic Gem": {
                    "status": "Not acquired",
                    "holder": "Unknown",
                    "notes": "Primary quest objective",
                }
            },
            "events": {
                "Game Start": "Occurred",
            },
        }

    def get_scene_state(self):
        return self.story_state.get("scene_state", SCENE_FOREST_EDGE)

    def get_scene_label(self, scene_state=None):
        return SCENE_LABELS.get(scene_state or self.get_scene_state(), "Unknown Scene")

    def predict_next_scene(self, intent):
        current_scene = self.get_scene_state()
        return SCENE_TRANSITIONS.get(current_scene, {}).get(intent, current_scene)

    def infer_scene_state(self, narrator_text, fallback_scene):
        text = narrator_text.lower()

        if any(keyword in text for keyword in ["battle", "fight", "guardian beast", "enemy lunges"]):
            return SCENE_BATTLE
        if any(keyword in text for keyword in ["chief's house", "wooden house", "chief"]):
            return SCENE_CHIEF_HOUSE
        if any(keyword in text for keyword in ["ruins entrance", "temple entrance", "stone door", "near the entrance"]):
            return SCENE_RUINS_ENTRANCE
        if any(keyword in text for keyword in ["inside the ruins", "deep in the temple", "hall", "altar"]):
            return SCENE_RUINS_INSIDE
        if any(keyword in text for keyword in ["village gate", "guard", "village entrance"]):
            return SCENE_VILLAGE_GATE
        if any(keyword in text for keyword in ["village", "inn", "villager", "square"]):
            return SCENE_VILLAGE_CENTER
        if any(keyword in text for keyword in ["forest", "path", "woods", "trail"]):
            return SCENE_FOREST_PATH if fallback_scene != SCENE_FOREST_EDGE else fallback_scene

        return fallback_scene
    
    def add_turn(self, narrator_text, player_action):
        """Add a completed turn to the history."""
        turn = {
            'narrator': narrator_text,
            'player': player_action
        }
        self.history.append(turn)

        # Drop the oldest turn once the history exceeds the limit.
        if len(self.history) > self.max_history:
            self.history.pop(0)
    
    def get_recent_history(self, num_turns=5):
        """Return formatted text for the most recent turns."""
        recent = self.history[-num_turns:]

        history_text = "[Story History]\n"
        for i, turn in enumerate(recent, 1):
            history_text += f"Turn {i}:\n"
            history_text += f"  Narrator: {turn['narrator']}\n"
            history_text += f"  Player: {turn['player']}\n"
        
        return history_text

    def apply_state_update(self, state_update):
        """Merge a structured story state update into the current state."""

        if not isinstance(state_update, dict):
            return

        scene_state = state_update.get("scene_state")
        if scene_state:
            self.story_state["scene_state"] = str(scene_state).strip()

        player_location = state_update.get("player_location")
        if player_location:
            self.story_state["player_location"] = str(player_location).strip()
            self.story_state.setdefault("characters", {}).setdefault("Player", {})["location"] = str(player_location).strip()

        for bucket in ("characters", "items", "events"):
            incoming_bucket = state_update.get(bucket, {})
            if not isinstance(incoming_bucket, dict):
                continue

            current_bucket = self.story_state.setdefault(bucket, {})
            for key, value in incoming_bucket.items():
                normalized_key = str(key).strip()
                if not normalized_key:
                    continue

                if isinstance(value, dict):
                    current_bucket.setdefault(normalized_key, {}).update(
                        {
                            str(inner_key).strip(): str(inner_value).strip()
                            for inner_key, inner_value in value.items()
                            if str(inner_value).strip()
                        }
                    )
                else:
                    current_bucket[normalized_key] = str(value).strip()

    def get_state_summary(self):
        """Return a readable story state summary."""

        return "[Story State]\n" + json.dumps(self.story_state, ensure_ascii=False, indent=2)

    def build_branch_summary(self, intent):
        current_scene = self.get_scene_state()
        next_scene = self.predict_next_scene(intent)
        return (
            f"[FSM State]\n"
            f"Current scene state: {current_scene} ({self.get_scene_label(current_scene)})\n"
            f"Player intent this turn: {intent}\n"
            f"Expected branch state: {next_scene} ({self.get_scene_label(next_scene)})\n"
            f"Branch hint: {SCENE_HINTS.get(next_scene, 'Keep the story moving forward consistently.')}"
        )
    
    def get_full_context(self, current_player_action):
        """Build the full context block used for text generation."""
        context = f"""
{self.world_setting}

{self.get_recent_history(num_turns=5)}

    [Current Turn]
    Player action: {current_player_action}

    Generate the next part of the story from the information above.
"""
        return context


if __name__ == '__main__':
    state = GameState()

    state.add_turn(
        "You walk into the forest and see a wolf ahead.",
        "I want to approach the wolf."
    )

    state.add_turn(
        "The wolf notices you and opens its jaws.",
        "I turn and run away."
    )

    print(state.get_recent_history())