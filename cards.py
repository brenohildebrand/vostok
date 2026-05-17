from dataclasses import dataclass, field
from typing import List
import copy


@dataclass
class Card:
    front: str          # Russian word
    back: str           # English translation
    pronunciation: str  # romanized
    hint: str           # part of speech in Russian
    ease_factor: float = 2.5
    interval: int = 0
    repetitions: int = 0
    dictation_correct: int = 0
    dictation_attempts: int = 0


DECK: List[Card] = []  # populated via `vostok init`


def fresh_deck() -> List[Card]:
    return copy.deepcopy(DECK)
