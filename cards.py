from dataclasses import dataclass
from typing import List


@dataclass
class Card:
    front: str          # Russian sentence
    back: str           # English translation
    pronunciation: str  # romanized
    hint: str           # part of speech / grammar label in Russian
    ease_factor: float = 2.5
    interval: int = 0
    repetitions: int = 0
    dictation_correct: int = 0
    dictation_attempts: int = 0
    speaker_gender: str = "n"  # "f" / "m" / "n" — for voice selection


DECK: List[Card] = []
