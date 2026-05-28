import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from cards import Card, DECK

DB_PATH = Path("vostok.db")


def stats() -> dict:
    today = date.today().isoformat()
    with _conn() as c:
        total = c.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        due   = c.execute("SELECT COUNT(*) FROM cards WHERE due_date <= ?", (today,)).fetchone()[0]
        rows  = c.execute(
            "SELECT repetitions, interval, ease_factor, "
            "dictation_correct, dictation_attempts, front FROM cards"
        ).fetchall()

    consolidated = sum(
        1 for r in rows
        if r["repetitions"] >= 3 and r["interval"] >= 7 and r["ease_factor"] >= 2.0
    )
    learning = total - consolidated

    attempted = [r for r in rows if r["dictation_attempts"] > 0]
    if attempted:
        accuracies = [
            (r["front"], r["dictation_correct"] / r["dictation_attempts"])
            for r in attempted
        ]
        avg_acc = sum(a for _, a in accuracies) / len(accuracies)
        best    = max(accuracies, key=lambda x: x[1])
        worst   = min(accuracies, key=lambda x: x[1])
    else:
        avg_acc = best = worst = None

    return {
        "total": total,
        "due": due,
        "consolidated": consolidated,
        "learning": learning,
        "dictation_attempted": len(attempted),
        "avg_accuracy": avg_acc,
        "best": best,
        "worst": worst,
    }


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _migrate(c: sqlite3.Connection) -> None:
    migrations = [
        "ALTER TABLE cards ADD COLUMN dictation_correct  INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE cards ADD COLUMN dictation_attempts INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE cards ADD COLUMN speaker_gender     TEXT    NOT NULL DEFAULT 'n'",
    ]
    for sql in migrations:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass


def init() -> None:
    with _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS cards (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                front              TEXT    NOT NULL UNIQUE,
                back               TEXT    NOT NULL,
                pronunciation      TEXT    NOT NULL,
                hint               TEXT    NOT NULL,
                ease_factor        REAL    NOT NULL DEFAULT 2.5,
                interval           INTEGER NOT NULL DEFAULT 0,
                repetitions        INTEGER NOT NULL DEFAULT 0,
                due_date           TEXT    NOT NULL DEFAULT (date('now')),
                dictation_correct  INTEGER NOT NULL DEFAULT 0,
                dictation_attempts INTEGER NOT NULL DEFAULT 0,
                speaker_gender     TEXT    NOT NULL DEFAULT 'n'
            )
        """)
        _migrate(c)
        for card in DECK:
            c.execute(
                "INSERT OR IGNORE INTO cards (front, back, pronunciation, hint) "
                "VALUES (?, ?, ?, ?)",
                (card.front, card.back, card.pronunciation, card.hint),
            )
        c.commit()


def due_cards() -> list[Card]:
    today = date.today().isoformat()
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM cards WHERE due_date <= ? ORDER BY due_date, id",
            (today,),
        ).fetchall()
    return [_to_card(r) for r in rows]


def due_count() -> int:
    today = date.today().isoformat()
    with _conn() as c:
        row = c.execute(
            "SELECT COUNT(*) as n FROM cards WHERE due_date <= ?", (today,)
        ).fetchone()
    return row["n"]


def add_card(card: Card) -> bool:
    """Insert a new card. Returns False if front already exists."""
    with _conn() as c:
        try:
            c.execute(
                "INSERT INTO cards (front, back, pronunciation, hint, speaker_gender) "
                "VALUES (?, ?, ?, ?, ?)",
                (card.front, card.back, card.pronunciation, card.hint, card.speaker_gender),
            )
            c.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def save(card: Card) -> None:
    next_due = (date.today() + timedelta(days=max(1, card.interval))).isoformat()
    with _conn() as c:
        c.execute(
            "UPDATE cards "
            "SET ease_factor=?, interval=?, repetitions=?, due_date=? "
            "WHERE front=?",
            (card.ease_factor, card.interval, card.repetitions, next_due, card.front),
        )
        c.commit()


def requeue(card: Card) -> None:
    """Save SRS state but keep due_date=today so the card stays in session on restart."""
    today = date.today().isoformat()
    with _conn() as c:
        c.execute(
            "UPDATE cards "
            "SET ease_factor=?, interval=?, repetitions=?, due_date=? "
            "WHERE front=?",
            (card.ease_factor, card.interval, card.repetitions, today, card.front),
        )
        c.commit()


def srs_tiers() -> tuple[list[str], list[str]]:
    """Return (consolidated, learning) front-text lists for i+1 generation.

    Consolidated: repetitions >= 3, interval >= 7 days, ease_factor >= 2.0
    Learning: everything else already in the deck.
    """
    with _conn() as c:
        rows = c.execute(
            "SELECT front, repetitions, interval, ease_factor FROM cards"
        ).fetchall()
    consolidated, learning = [], []
    for r in rows:
        if r["repetitions"] >= 3 and r["interval"] >= 7 and r["ease_factor"] >= 2.0:
            consolidated.append(r["front"])
        else:
            learning.append(r["front"])
    return consolidated, learning


def next_session_date() -> str:
    with _conn() as c:
        row = c.execute(
            "SELECT MIN(due_date) as d FROM cards WHERE due_date > date('now')"
        ).fetchone()
    return row["d"] or "—"


def dictation_pick() -> Card | None:
    """Return a weighted-random consolidated card for dictation, or None if none exist."""
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM cards "
            "WHERE repetitions >= 3 AND interval >= 7 AND ease_factor >= 2.0"
        ).fetchall()
    if not rows:
        return None
    cards = [_to_card(r) for r in rows]
    weights = []
    for card in cards:
        if card.dictation_attempts == 0:
            weights.append(2.5)
        else:
            error_rate = 1.0 - (card.dictation_correct / card.dictation_attempts)
            weights.append(1.0 + error_rate * 4.0)
    return random.choices(cards, weights=weights, k=1)[0]


def update_dictation(front: str, correct: bool) -> None:
    with _conn() as c:
        if correct:
            c.execute(
                "UPDATE cards "
                "SET dictation_correct = dictation_correct + 1, "
                "    dictation_attempts = dictation_attempts + 1 "
                "WHERE front = ?",
                (front,),
            )
        else:
            c.execute(
                "UPDATE cards "
                "SET dictation_attempts = dictation_attempts + 1 "
                "WHERE front = ?",
                (front,),
            )
        c.commit()


def _to_card(row: sqlite3.Row) -> Card:
    return Card(
        front=row["front"],
        back=row["back"],
        pronunciation=row["pronunciation"],
        hint=row["hint"],
        ease_factor=row["ease_factor"],
        interval=row["interval"],
        repetitions=row["repetitions"],
        dictation_correct=row["dictation_correct"],
        dictation_attempts=row["dictation_attempts"],
        speaker_gender=row["speaker_gender"],
    )
