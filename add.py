#!/usr/bin/env python3
"""python main.py add  —  добавить карточку в колоду ВОСТОК"""
import json
import os
import sys

from dotenv import load_dotenv

load_dotenv()

import db
from cards import Card


# ── AI auto-fill ───────────────────────────────────────────────────────────────

def _autofill(word: str) -> dict:
    import anthropic

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=256,
        messages=[{
            "role": "user",
            "content": (
                f'Russian word or phrase: "{word}"\n\n'
                "Return a JSON object with exactly these keys:\n"
                '- "back": concise English translation (e.g. "to learn · to study")\n'
                '- "pronunciation": romanized, stressed syllable in CAPS, syllables separated by · '
                '(e.g. "oo·CHIT·sya")\n'
                '- "hint": grammatical label in Russian lowercase '
                '(e.g. "глагол · несовершенный" or "существ. · мужской" or "выражение")\n'
                '- "speaker_gender": "f" if the text uses feminine grammatical forms '
                '(e.g. я пошла, я рада), "m" if masculine (e.g. я пошёл, я рад), '
                '"n" if a single word, gender-neutral, or unclear\n\n'
                "Return only the JSON object, no markdown, no explanation."
            ),
        }],
    )
    text = msg.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].lstrip("json").strip()
    return json.loads(text)


# ── display helpers ────────────────────────────────────────────────────────────

def _console():
    from rich.console import Console
    return Console()


def _header():
    c = _console()
    c.print()
    c.print("  [#39D353]В О С Т О К[/]  [#2A4A2A]·  добавить карточку[/]")
    c.print("  [#2A4A2A]" + "─" * 38 + "[/]")
    c.print()


def _show_card(front: str, data: dict):
    from rich.panel import Panel
    from rich.text import Text

    c = _console()
    t = Text()
    t.append(f"\n  {front}\n", style="bold #D4FFD4")
    t.append(f"  {data['hint']}\n", style="#3A6A3A")
    t.append("\n  " + "─" * 32 + "\n\n", style="#2A4A2A")
    t.append(f"  {data['back']}\n", style="#A8FFA8")
    t.append(f"\n  {data['pronunciation']}\n\n", style="#39D353")
    c.print(Panel(t, border_style="#1A3A1A", width=46, padding=(0, 1)))


def _ask(label: str, default: str = "") -> str:
    c = _console()
    hint = f" [#1A3A1A]({default})[/]" if default else ""
    c.print(f"  [#2A4A2A]{label}[/]{hint} ", end="")
    try:
        val = sys.stdin.readline().rstrip("\n")
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)
    return val.strip() or default


def _cmd(options: str) -> str:
    c = _console()
    c.print(f"  {options}")
    c.print("  [#2A4A2A]>[/] ", end="")
    try:
        val = sys.stdin.readline().rstrip("\n").strip().lower()
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)
    return val


# ── main flow ──────────────────────────────────────────────────────────────────

def main():
    c = _console()
    db.init()
    _header()

    front = _ask("слово или фраза:")
    if not front:
        sys.exit(0)

    c.print("  [#2A4A2A]генерирую...[/]", end="\r")
    try:
        data = _autofill(front)
    except Exception as e:
        c.print(f"\n  [red]ошибка API:[/] {e}\n")
        sys.exit(1)
    c.print("                         ", end="\r")

    while True:
        c.print()
        _show_card(front, data)
        c.print()

        key = _cmd(
            "[#2A4A2A]Y[/] [#3A6A3A]сохранить[/]"
            "    [#2A4A2A]E[/] [#3A6A3A]редактировать[/]"
            "    [#2A4A2A]N[/] [#3A6A3A]отмена[/]"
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
                c.print(f"\n  [#39D353]✓[/]  [bold #D4FFD4]{front}[/] [#3A6A3A]добавлено[/]\n")
            else:
                c.print(
                    f"\n  [#3A6A3A]карточка уже существует:[/] "
                    f"[bold #D4FFD4]{front}[/]\n"
                )
            break

        elif key == "e":
            c.print()
            front               = _ask("слово:", front)
            data["back"]        = _ask("перевод:", data["back"])
            data["pronunciation"] = _ask("произношение:", data["pronunciation"])
            data["hint"]        = _ask("подсказка:", data["hint"])

        elif key == "n":
            c.print("\n  [#2A4A2A]отменено[/]\n")
            break
