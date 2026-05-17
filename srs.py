from cards import Card


def review(card: Card, rating: int) -> Card:
    """SM-2. rating: 1=again, 2=hard, 3=good, 4=easy."""
    if rating < 3:
        card.repetitions = 0
        card.interval = 1
    else:
        if card.repetitions == 0:
            card.interval = 1
        elif card.repetitions == 1:
            card.interval = 6
        else:
            card.interval = round(card.interval * card.ease_factor)
        card.repetitions += 1

    card.ease_factor += 0.1 - (4 - rating) * (0.08 + (4 - rating) * 0.02)
    card.ease_factor = max(1.3, card.ease_factor)
    return card
