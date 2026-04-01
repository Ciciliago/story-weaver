import difflib
import os

from cloud_llm import CloudLLMClient, load_local_env_file
from intent_config import (
    DEFAULT_INTENT,
    DEFAULT_INTENT_MODEL,
    INTENT_KEYWORDS,
    INTENT_LABELS,
)


class IntentRecognizer:
    """Recognize player intent with an LLM-first strategy and keyword fallback."""

    def __init__(self, model_name=None):
        load_local_env_file()
        self.intent_keywords = INTENT_KEYWORDS
        self.default_intent = DEFAULT_INTENT
        self.model_name = model_name or os.getenv("STORYWEAVER_INTENT_MODEL") or DEFAULT_INTENT_MODEL
        self.client = CloudLLMClient()
        if self.client.is_configured():
            print(f"Cloud intent recognition enabled with model: {self.model_name}")
        else:
            print("Cloud intent API is not configured. Falling back to keywords only.")

    def _predict_with_llm(self, user_input):
        if not self.client.is_configured():
            return None

        system_prompt = (
            "You are a game intent classifier. "
            "You must choose exactly one of these labels: "
            "EXPLORE, NEGOTIATE, ATTACK."
            "\nRules:"
            "\n1. Output exactly one label."
            "\n2. Do not explain your answer."
            "\n3. Do not output any extra text."
            "\n4. Exploring, leaving, escaping, and using items all map to EXPLORE."
            "\n5. Talking, asking questions, gathering information, and persuading all map to NEGOTIATE."
            "\n6. Attacking, fighting, and striking first all map to ATTACK."
        )
        user_prompt = f"Player input: {user_input}\nLabel:"

        try:
            reply = self.client.chat_completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                max_tokens=8,
            ).upper().strip()
        except RuntimeError as error:
            print(f"Cloud intent recognition failed. Falling back to keywords. Error: {error}")
            return None

        for label in INTENT_LABELS:
            if label in reply:
                print(f"LLM predicted intent: {label}")
                return label

        print(f"LLM returned an invalid label: {reply}. Falling back to keywords.")
        return None

    def _match_current_options_with_llm(self, user_input, current_options):
        if not self.client.is_configured() or not current_options:
            return None

        options_text = "\n".join(
            f"{option['index']}. {option['text']} -> {option['intent']}"
            for option in current_options
        )
        system_prompt = (
            "You are a game input matcher. "
            "Your task is to decide which current option best matches the player's freeform input."
            "\nRules:"
            "\n1. Output only 1, 2, 3, or NONE."
            "\n2. Prefer semantic similarity over exact wording."
            "\n3. If the input clearly implies force, violence, or striking first, prefer the attack option."
            "\n4. If the input clearly implies asking, requesting, explaining, or talking, prefer the negotiate option."
            "\n5. If the input clearly implies observing, moving forward, investigating, or looking for clues, prefer the explore option."
            "\n6. Output NONE only if the input truly does not match any option."
        )
        user_prompt = f"Current options:\n{options_text}\n\nPlayer input: {user_input}\nOutput:"

        try:
            reply = self.client.chat_completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                max_tokens=8,
            ).upper().strip()
        except RuntimeError as error:
            print(f"Cloud option matching failed. Using local fallback. Error: {error}")
            return None

        for option in current_options:
            if str(option["index"]) in reply:
                print(f"LLM matched current option: #{option['index']}")
                return option

        return None

    def _match_current_options_with_heuristic(self, user_input, current_options):
        if not current_options:
            return None

        lowered_input = user_input.lower()
        best_option = None
        best_score = 0.0

        for option in current_options:
            score = difflib.SequenceMatcher(None, lowered_input, option["text"].lower()).ratio()

            for keyword in self.intent_keywords.get(option["intent"], []):
                if keyword in lowered_input:
                    score += 0.2

            if best_option is None or score > best_score:
                best_option = option
                best_score = score

        if best_option is not None and best_score >= 0.2:
            print(f"Heuristic option match: #{best_option['index']}")
            return best_option

        return None

    def _predict_with_keywords(self, user_input):
        text = user_input.lower()
        for intent, keywords in self.intent_keywords.items():
            for keyword in keywords:
                if keyword in text:
                    print(f"Keyword fallback predicted intent: {intent}")
                    return intent
        return None

    def recognize_choice(self, user_input, current_options=None):
        matched_option = self._match_current_options_with_llm(user_input, current_options)
        if matched_option is not None:
            return {
                "intent": matched_option["intent"],
                "option_index": matched_option["index"],
                "matched_by_option": True,
            }

        matched_option = self._match_current_options_with_heuristic(user_input, current_options)
        if matched_option is not None:
            return {
                "intent": matched_option["intent"],
                "option_index": matched_option["index"],
                "matched_by_option": True,
            }

        predicted_intent = self._predict_with_llm(user_input)
        if predicted_intent is not None:
            return {
                "intent": predicted_intent,
                "option_index": None,
                "matched_by_option": False,
            }

        predicted_intent = self._predict_with_keywords(user_input)
        if predicted_intent is not None:
            return {
                "intent": predicted_intent,
                "option_index": None,
                "matched_by_option": False,
            }

        print(f"No intent matched. Using default intent: {self.default_intent}")
        return {
            "intent": self.default_intent,
            "option_index": None,
            "matched_by_option": False,
        }

    def recognize(self, user_input, current_options=None):
        return self.recognize_choice(user_input, current_options=current_options)["intent"]

if __name__ == '__main__':
    recognizer = IntentRecognizer()

    test_inputs = [
        "I want to explore the cave ahead.",
        "Talk to the guard.",
        "Attack that monster.",
        "I want to run away.",
        "Ask where the gem is.",
        "Use the healing potion.",
    ]

    for test in test_inputs:
        result = recognizer.recognize(test)
        print(f"Input: '{test}' -> Intent: {result}\n")
