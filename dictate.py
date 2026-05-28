#!/usr/bin/env python3
"""vostok dictate — dictation mode for consolidated cards."""
import asyncio
import difflib
import math

from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Static, Input
from textual.containers import Container
from textual import events

import db
import tts
from cards import Card


_WAVE_CHARS = "▁▂▃▄▅▆▇█"

# ── colour helpers ─────────────────────────────────────────────────────────

def _dim(t: str) -> str:   return f"[#2A4A2A]{t}[/]"
def _muted(t: str) -> str: return f"[#3A6A3A]{t}[/]"
def _bright(t: str) -> str: return f"[bold #D4FFD4]{t}[/]"
def _accent(t: str) -> str: return f"[#39D353]{t}[/]"


def _waveform(frame: int, width: int = 36) -> str:
    bars = []
    for i in range(width):
        v = (
            math.sin(i * 0.40 + frame * 0.22) * 0.40
            + math.sin(i * 0.85 + frame * 0.37) * 0.30
            + math.sin(i * 0.18 + frame * 0.13) * 0.30
        )
        idx = round((v + 1) / 2 * (len(_WAVE_CHARS) - 1))
        bars.append(_WAVE_CHARS[max(0, min(idx, len(_WAVE_CHARS) - 1))])
    return "".join(bars)


def _diff_markup(typed: str, correct: str) -> str:
    sm = difflib.SequenceMatcher(None, typed, correct)
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            parts.append(f"[#39D353]{typed[i1:i2]}[/]")
        elif tag in ("replace", "delete"):
            parts.append(f"[red]{typed[i1:i2]}[/]")
        # "insert" = chars in correct absent from typed — visible via "правильно" line
    return "".join(parts)


# ── welcome ────────────────────────────────────────────────────────────────

class DictationWelcomeScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Static(id="box")

    def on_mount(self) -> None:
        probe = db.dictation_pick()
        if probe is not None:
            self._ready = True
            consolidated, _ = db.srs_tiers()
            n = len(consolidated)
            count_line = f"[bold #39D353]{n}[/]  " + _muted("карточек освоено")
            cta = (
                _dim("ENTER") + "  " + _muted("начать")
                + "     " + _dim("Q") + "  " + _muted("выход")
            )
        else:
            self._ready = False
            count_line = _dim("нет освоенных карточек")
            cta = (
                _muted("пройдите основной режим сначала") + "\n\n"
                + _dim("Q") + "  " + _muted("выход")
            )

        self.query_one("#box", Static).update(
            _accent("В О С Т О К") + "\n"
            + _dim("─" * 38) + "\n"
            + _muted("д и к т а н т") + "\n"
            "\n\n"
            + count_line + "\n"
            "\n\n"
            + cta
        )

    def on_key(self, event: events.Key) -> None:
        if event.key == "enter" and getattr(self, "_ready", False):
            self.app.switch_screen(DictationScreen())
        elif event.key in ("q", "ctrl+c"):
            self.app.exit()


# ── states ─────────────────────────────────────────────────────────────────

_LISTEN  = "listen"
_TYPING  = "typing"
_CORRECT = "correct"
_WRONG   = "wrong"


# ── dictation screen ───────────────────────────────────────────────────────

class DictationScreen(Screen):
    def __init__(self) -> None:
        super().__init__()
        self._state = _LISTEN
        self._card: Card = db.dictation_pick()  # non-None: welcome screen guards this
        self._frame = 0
        self._typed = ""

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Container(id="mid"):
            yield Static(id="card")
            yield Input(placeholder="введите по-русски…", id="input")
        yield Static(id="footer")

    def on_mount(self) -> None:
        self.set_interval(0.08, self._tick)
        self._enter_listen()

    # ── transitions ───────────────────────────────────────────────────────

    def _enter_listen(self) -> None:
        self._state = _LISTEN
        self._frame = 0
        self.query_one("#input", Input).display = False
        self._refresh()
        asyncio.create_task(tts.speak(self._card.front, self._card.speaker_gender))

    def _enter_typing(self) -> None:
        self._state = _TYPING
        inp = self.query_one("#input", Input)
        inp.display = True
        inp.clear()
        inp.focus()
        self._refresh()

    def _submit(self, typed: str) -> None:
        typed_clean = typed.strip()
        ok = typed_clean == self._card.front.strip()
        db.update_dictation(self._card.front, ok)
        self.query_one("#input", Input).display = False

        if ok:
            self._state = _CORRECT
            self._refresh()
            self.set_timer(1.5, self._advance)
        else:
            self._typed = typed_clean
            self._state = _WRONG
            self._refresh()
            path = tts.card_path(self._card.front, self._card.speaker_gender)
            if path.exists():
                tts.play(path)
            else:
                asyncio.create_task(tts.speak(self._card.front, self._card.speaker_gender))

    def _advance(self) -> None:
        card = db.dictation_pick()
        if card is None:
            self.app.exit()
            return
        self._card = card
        self._enter_listen()

    # ── display ───────────────────────────────────────────────────────────

    def _tick(self) -> None:
        if self._state == _LISTEN:
            self._frame += 1
            self.query_one("#card", Static).update(
                "\n\n\n"
                + f"[#39D353]{_waveform(self._frame)}[/]" + "\n\n"
                + _dim("слушайте") + "\n\n\n"
            )

    def _refresh(self) -> None:
        card = self._card

        if card.dictation_attempts > 0:
            pct = int(100 * card.dictation_correct / card.dictation_attempts)
            acc = f"  {_dim('·')}  {_muted('точность')} [#39D353]{pct}%[/]"
        else:
            acc = f"  {_dim('·')}  {_muted('первый раз')}"
        self.query_one("#header", Static).update(
            _accent("ВОСТОК") + _dim("  ·  ") + _muted("диктант") + acc
        )

        if self._state == _LISTEN:
            card_text = (
                "\n\n\n"
                + f"[#39D353]{_waveform(self._frame)}[/]" + "\n\n"
                + _dim("слушайте") + "\n\n\n"
            )
            footer_text = (
                _dim("ПРОБЕЛ") + "  " + _muted("начать ввод")
                + "      " + _dim("A") + "  " + _muted("повторить")
                + "      " + _dim("Q") + "  " + _muted("выход")
            )

        elif self._state == _TYPING:
            card_text = (
                "\n\n"
                + _muted("введите услышанное") + "\n\n\n\n\n"
            )
            footer_text = (
                _dim("ENTER") + "  " + _muted("отправить")
                + "      " + _dim("ESC") + "  " + _muted("слушать снова")
                + "      " + _dim("Ctrl-C") + "  " + _muted("выход")
            )

        elif self._state == _CORRECT:
            card_text = (
                "\n"
                + f"[bold #39D353]✓[/]" + "\n\n"
                + _bright(card.front) + "\n\n"
                + f"[#A8FFA8]{card.back}[/]" + "\n\n"
                + _accent(card.pronunciation) + "\n"
            )
            footer_text = _muted("следующая карточка…")

        else:  # _WRONG
            diff = _diff_markup(self._typed, card.front)
            card_text = (
                "\n"
                + _muted("вы написали:") + "\n"
                + (diff if diff else _dim("(пусто)")) + "\n\n"
                + _dim("─" * 36) + "\n\n"
                + _muted("правильно:") + "\n"
                + _bright(card.front) + "\n\n"
                + f"[#A8FFA8]{card.back}[/]" + "\n"
            )
            footer_text = (
                _dim("ПРОБЕЛ") + "  " + _muted("следующая")
                + "      " + _dim("A") + "  " + _muted("повторить")
                + "      " + _dim("Q") + "  " + _muted("выход")
            )

        self.query_one("#card",   Static).update(card_text)
        self.query_one("#footer", Static).update(footer_text)

    # ── input events ──────────────────────────────────────────────────────

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if self._state == _TYPING:
            self._submit(event.value)

    def on_key(self, event: events.Key) -> None:
        k = event.key

        if k == "ctrl+c":
            self.app.exit()
            return

        if k == "q" and self._state != _TYPING:
            self.app.exit()
            return

        if k == "space" and self._state == _LISTEN:
            event.stop()
            self._enter_typing()
        elif k == "space" and self._state == _WRONG:
            event.stop()
            self._advance()
        elif k == "escape" and self._state == _TYPING:
            self.query_one("#input", Input).display = False
            self._enter_listen()
        elif k == "a" and self._state in (_LISTEN, _WRONG, _CORRECT):
            path = tts.card_path(self._card.front, self._card.speaker_gender)
            if path.exists():
                tts.play(path)
            else:
                asyncio.create_task(tts.speak(self._card.front, self._card.speaker_gender))


# ── app ────────────────────────────────────────────────────────────────────

class DictationApp(App):
    CSS = """
    Screen { background: #080808; }

    DictationWelcomeScreen { align: center middle; }

    #box {
        width: 58;
        height: auto;
        border: double #1A3A1A;
        padding: 2 5;
        background: #080808;
        content-align: center middle;
    }

    #header {
        dock: top;
        height: 3;
        background: #060D06;
        border-bottom: solid #1A3A1A;
        padding: 0 2;
        content-align: left middle;
    }

    #mid {
        align: center middle;
        height: 1fr;
    }

    #card {
        border: double #1A3A1A;
        width: 80;
        min-height: 16;
        padding: 2 6;
        background: #080808;
        content-align: center middle;
    }

    #input {
        width: 80;
        background: #060D06;
        border: tall #2A4A2A;
        color: #D4FFD4;
        margin-top: 1;
    }

    #input:focus {
        border: tall #39D353;
    }

    #footer {
        dock: bottom;
        height: 3;
        background: #080808;
        content-align: center middle;
    }
    """

    def on_mount(self) -> None:
        db.init()
        self.push_screen(DictationWelcomeScreen())
