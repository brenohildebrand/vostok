#!/usr/bin/env python3
"""vostok generate — seed or grow the deck with Russian sentences."""
import json
import os
import sys

from dotenv import load_dotenv

load_dotenv()

import db
from cards import Card
from add import _ask, _cmd, _console, _show_card


# ── shared Claude call ─────────────────────────────────────────────────────────

def _claude(prompt: str, max_tokens: int = 2048):
    import anthropic

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = msg.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].lstrip("json").strip()
    return json.loads(text)


# ── one-by-one review ──────────────────────────────────────────────────────────

def _review_batch(cards: list[dict]) -> int:
    """Show generated cards one by one. Returns count saved."""
    c = _console()
    saved = 0
    total = len(cards)

    for i, data in enumerate(cards):
        front = data["front"]

        while True:
            c.print()
            c.print(
                f"  [#2A4A2A]{i + 1} / {total}[/]"
                f"  [#1A3A1A]·  сохранено: {saved}[/]"
            )
            _show_card(front, data)
            c.print()

            key = _cmd(
                "[#2A4A2A]Y[/] [#3A6A3A]сохранить[/]"
                "    [#2A4A2A]E[/] [#3A6A3A]редактировать[/]"
                "    [#2A4A2A]S[/] [#3A6A3A]пропустить[/]"
                "    [#2A4A2A]Q[/] [#3A6A3A]выйти[/]"
            )

            if key in ("y", ""):
                ok = db.add_card(Card(
                    front=front,
                    back=data["back"],
                    pronunciation=data["pronunciation"],
                    hint=data["hint"],
                    speaker_gender=data.get("speaker_gender", "n"),
                ))
                if ok:
                    c.print(f"\n  [#39D353]✓[/]  [bold #D4FFD4]{front}[/]\n")
                    saved += 1
                else:
                    c.print(f"\n  [#3A6A3A]уже существует, пропускаю[/]\n")
                break

            elif key == "e":
                c.print()
                front                 = _ask("предложение:", front)
                data["back"]          = _ask("перевод:", data["back"])
                data["pronunciation"] = _ask("произношение:", data["pronunciation"])
                data["hint"]          = _ask("подсказка:", data["hint"])

            elif key == "s":
                c.print(f"\n  [#2A4A2A]пропущено[/]\n")
                break

            elif key == "q":
                c.print(
                    f"\n  [#2A4A2A]выход[/]  [#3A6A3A]·  сохранено[/] "
                    f"[bold #D4FFD4]{saved}[/] [#3A6A3A]из {total}[/]\n"
                )
                return saved

    return saved


# ── generate ───────────────────────────────────────────────────────────────────

def generate_cmd():
    c = _console()
    db.init()

    c.print()
    c.print("  [#39D353]В О С Т О К[/]  [#2A4A2A]·  генерация[/]")
    c.print("  [#2A4A2A]" + "─" * 38 + "[/]")
    c.print()

    consolidated, learning = db.srs_tiers()
    empty = not consolidated and not learning

    if empty:
        # first run — no cards yet, ask for level + topics
        level  = _ask("уровень  (beginner / intermediate / advanced):", "beginner")
        topics = _ask("темы  (e.g. daily life, travel):", "daily life, travel")
        count  = _ask("количество карточек:", "10")
        c.print()
        c.print("  [#2A4A2A]генерирую...[/]")

        prompt = f"""Generate {count} Russian sentences for a {level} Russian learner interested in: {topics}.

Rules:
- Each sentence must be complete and meaningful — no isolated words
- Vocabulary and grammar must match {level} level
- Varied: mix different structures, verb forms, tenses, and registers
- Practical: things a person would actually say or hear

Return a JSON array. Each object must have exactly these keys:
- "front": the Russian sentence in Cyrillic
- "back": natural English translation
- "pronunciation": romanized pronunciation, stressed syllable in CAPS, syllables separated by ·
- "hint": brief grammatical or contextual label in Russian lowercase
- "speaker_gender": "f" if the sentence uses feminine grammatical forms (я пошла, я рада, etc.), "m" if masculine (я пошёл, я рад, etc.), "n" if gender-neutral or unclear

Return only the JSON array, no markdown, no explanation."""

    else:
        # deck exists — apply i+1
        c.print(
            f"  [#2A4A2A]освоено[/]   [bold #D4FFD4]{len(consolidated)}[/]  [#2A4A2A]карточек[/]"
        )
        c.print(
            f"  [#2A4A2A]изучается[/] [bold #D4FFD4]{len(learning)}[/]  [#2A4A2A]карточек[/]"
        )
        c.print()

        count  = _ask("сколько генерировать:", "10")
        topics = _ask("тема или акцент  (enter чтобы пропустить):", "")
        c.print()
        c.print("  [#2A4A2A]генерирую i+1...[/]")

        known_block    = "\n".join(f"- {s}" for s in consolidated) or "(none yet)"
        learning_block = "\n".join(f"- {s}" for s in learning)     or "(none yet)"
        topic_line     = f"\nFocus on this topic or domain if possible: {topics}" if topics else ""

        prompt = f"""You are a Russian language teacher applying Krashen's i+1 comprehensible input principle.

The learner has consolidated these sentences (knows them well):
{known_block}

The learner is still acquiring these sentences:
{learning_block}

Generate {count} new Russian sentences at i+1 level — one step beyond what they have consolidated.
Each sentence must:
- Use mostly vocabulary and structures from the consolidated list
- Introduce exactly 1–2 new words OR one new grammatical structure per sentence
- Be complete, natural, and meaningful
- Not duplicate any sentence already in either list{topic_line}

Return a JSON array. Each object must have exactly these keys:
- "front": the Russian sentence in Cyrillic
- "back": natural English translation
- "pronunciation": romanized, stressed syllable in CAPS, syllables separated by ·
- "hint": brief grammatical or contextual label in Russian lowercase
- "speaker_gender": "f" if the sentence uses feminine grammatical forms (я пошла, я рада, etc.), "m" if masculine (я пошёл, я рад, etc.), "n" if gender-neutral or unclear

Return only the JSON array, no markdown, no explanation."""

    try:
        cards = _claude(prompt)
    except Exception as e:
        c.print(f"\n  [red]ошибка API:[/] {e}\n")
        sys.exit(1)

    c.print(f"  [#39D353]готово[/]  [#2A4A2A]·  {len(cards)} карточек[/]")

    saved = _review_batch(cards)

    c.print(f"  [#2A4A2A]{'─' * 38}[/]")
    c.print(
        f"  [#3A6A3A]добавлено[/]  [bold #D4FFD4]{saved}[/]"
        f"  [#3A6A3A]из {len(cards)}[/]\n"
    )
