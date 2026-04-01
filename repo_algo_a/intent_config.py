INTENT_LABELS = [
    "EXPLORE",
    "NEGOTIATE",
    "ATTACK",
]

DEFAULT_INTENT = "EXPLORE"
DEFAULT_INTENT_MODEL = "deepseek/deepseek-chat"
DEFAULT_STORY_MODEL = "qwen/qwen-2.5-72b-instruct"
DEFAULT_CONTEXT_TURNS = 5
FAST_CONTEXT_TURNS = 3
DEFAULT_FAST_MODE = True
DEFAULT_CONSISTENCY_CHECK_INTERVAL = 3

INTENT_MENU = {
    "EXPLORE": {
        "name": "Explore",
        "description": "Inspect the area, investigate the environment, or move to a new location.",
        "example": "Explore the cave ahead",
    },
    "NEGOTIATE": {
        "name": "Negotiate",
        "description": "Talk, negotiate, persuade, or gather information from characters.",
        "example": "Talk to the guard",
    },
    "ATTACK": {
        "name": "Attack",
        "description": "Start a fight, strike first, or engage a threat head-on.",
        "example": "Attack the wolf ahead",
    },
}

DEFAULT_RECOMMENDED_INTENTS = ["EXPLORE", "NEGOTIATE", "ATTACK"]

INTENT_RECOMMENDATION_KEYWORDS = {
    "EXPLORE": [
        "forest",
        "cave",
        "path",
        "road",
        "village",
        "tower",
        "ruins",
        "hallway",
        "door",
        "trail",
    ],
    "NEGOTIATE": [
        "guard",
        "merchant",
        "villager",
        "chief",
        "priest",
        "wizard",
        "captain",
        "innkeeper",
        "stranger",
    ],
    "ATTACK": [
        "wolf",
        "goblin",
        "dragon",
        "monster",
        "enemy",
        "bandit",
        "spider",
        "skeleton",
        "beast",
        "jaws",
    ],
}

INTENT_KEYWORDS = {
    "EXPLORE": [
        "explore",
        "look",
        "go",
        "move",
        "enter",
        "check",
        "search",
        "investigate",
        "inspect",
        "run",
        "escape",
        "retreat",
        "leave",
        "flee",
        "withdraw",
        "back away",
        "use",
        "take",
        "equip",
        "pick up",
        "hold",
        "drink",
        "open",
    ],
    "NEGOTIATE": [
        "talk",
        "speak",
        "negotiate",
        "convince",
        "chat",
        "communicate",
        "persuade",
        "bargain",
        "ask",
        "question",
        "inquire",
        "learn",
        "info",
        "information",
        "ask about",
        "find out",
    ],
    "ATTACK": [
        "attack",
        "fight",
        "hit",
        "slash",
        "battle",
        "strike",
        "charge",
    ],
}