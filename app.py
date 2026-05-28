import asyncio
import math

from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import Static
from textual.containers import Container
from textual import events

import db
import tts
from srs import review


# ── helpers ────────────────────────────────────────────────────────────────

def _bar(current: int, total: int, width: int = 24) -> str:
    filled = (current * width // total) if total else 0
    return (
        "[#2A4A2A][[/]"
        + f"[#39D353]{'█' * filled}[/]"
        + f"[#1A2A1A]{'░' * (width - filled)}[/]"
        + "[#2A4A2A]][/]"
    )


def _dim(text: str) -> str:
    return f"[#2A4A2A]{text}[/]"


def _muted(text: str) -> str:
    return f"[#3A6A3A]{text}[/]"


def _bright(text: str) -> str:
    return f"[bold #D4FFD4]{text}[/]"


def _accent(text: str) -> str:
    return f"[#39D353]{text}[/]"


_WAVE_CHARS = "▁▂▃▄▅▆▇█"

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


# ── welcome ────────────────────────────────────────────────────────────────

class WelcomeScreen(Screen):
    def compose(self) -> ComposeResult:
        yield Static(id="box")

    def on_mount(self) -> None:
        n = db.due_count()
        if n > 0:
            count_line = f"[bold #39D353]{n}[/]  " + _muted("карточек сегодня")
            cta = (_dim("ENTER") + "  " + _muted("начать") + "          "
                   + _dim("Q") + "  " + _muted("выход"))
        else:
            count_line = _dim("карточек на сегодня нет")
            cta = (_muted("следующая сессия") + "  " + _dim(db.next_session_date())
                   + "     " + _dim("Q") + "  " + _muted("выход"))
        self._has_cards = n > 0
        self.query_one("#box", Static).update(
            _accent("В О С Т О К") + "\n"
            + _dim("─" * 38) + "\n"
            + _muted("изучение русского языка") + "\n"
            "\n\n"
            + count_line + "\n"
            "\n\n"
            + cta
        )

    def on_key(self, event: events.Key) -> None:
        if event.key == "enter" and getattr(self, "_has_cards", False):
            self.app.switch_screen(ReviewScreen())
        elif event.key in ("q", "ctrl+c"):
            self.app.exit()


# ── review ─────────────────────────────────────────────────────────────────

class ReviewScreen(Screen):
    def __init__(self) -> None:
        super().__init__()
        self.cards = db.due_cards()
        self._total = len(self.cards)
        self._passed = 0
        self.index = 0
        self.revealed = False
        self._frame = 0

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Container(id="mid"):
            yield Static(id="card")
        yield Static(id="stats")
        yield Static(id="footer")

    def on_mount(self) -> None:
        self.set_interval(0.08, self._tick)
        self._update()

    def _tick(self) -> None:
        if self.revealed:
            return
        self._frame += 1
        self.query_one("#card", Static).update(
            "\n\n\n"
            + f"[#39D353]{_waveform(self._frame)}[/]" + "\n\n"
            + _dim("слушайте") + "\n\n\n"
        )

    def _update(self) -> None:
        card = self.cards[self.index]

        # header
        self.query_one("#header", Static).update(
            _accent("ВОСТОК")
            + _dim("  ·  ")
            + _muted(f"{self._passed:02d} из {self._total:02d}")
            + _dim("  ·  ")
            + _bar(self._passed, self._total)
        )

        # card content
        if self.revealed:
            divider = _dim("─" * 38)
            card_text = (
                "\n"
                + _bright(card.front) + "\n"
                + _muted(card.hint) + "\n"
                "\n"
                + divider + "\n"
                "\n"
                + f"[#A8FFA8]{card.back}[/]" + "\n"
                "\n"
                + _accent(card.pronunciation) + "\n"
            )
            interval = f"{card.interval}д" if card.interval > 0 else "─"
            stats_text = (
                _dim("инт") + " " + _muted(f"{interval:<5}") + "   "
                + _dim("пов") + " " + _muted(f"{card.repetitions:<3}") + "   "
                + _dim("лк")  + " " + _muted(f"{card.ease_factor:.2f}")
            )
            footer_text = (
                _dim("1") + "  [#FF4444]снова[/]"
                + "      "
                + _dim("2") + "  [#FF8C00]трудно[/]"
                + "      "
                + _dim("3") + "  [#39D353]хорошо[/]"
                + "      "
                + _dim("4") + "  [bold #FFD700]легко[/]"
                + "      "
                + _dim("A") + "  " + _muted("♪")
            )
        else:
            card_text = (
                "\n\n\n"
                + f"[#39D353]{_waveform(self._frame)}[/]" + "\n\n"
                + _dim("слушайте") + "\n\n\n"
            )
            stats_text = (
                _dim("инт") + " " + _dim("─") + "         "
                + _dim("пов") + " " + _dim("─") + "      "
                + _dim("лк")  + " " + _dim("─")
            )
            footer_text = (
                _dim("ПРОБЕЛ") + "  " + _muted("открыть")
                + "      " + _dim("A") + "  " + _muted("♪")
                + "      " + _dim("V") + "  " + _muted("голос")
            )

        self.query_one("#card",   Static).update(card_text)
        self.query_one("#stats",  Static).update(stats_text)
        self.query_one("#footer", Static).update(footer_text)

        # auto-play audio when a new card is shown (front side only)
        if not self.revealed:
            asyncio.create_task(tts.speak(card.front, card.speaker_gender))

    def on_key(self, event: events.Key) -> None:
        if event.key in ("q", "ctrl+c"):
            self.app.exit()
        elif event.key == "a":
            card = self.cards[self.index]
            path = tts.card_path(card.front, card.speaker_gender)
            if path.exists():
                tts.play(path)
            else:
                asyncio.create_task(tts.speak(card.front, card.speaker_gender))
        elif event.key == "v":
            n = tts.cycle_voice()
            if n:
                self.query_one("#footer", Static).update(
                    _muted("голос") + "  " + _accent(f"{n:02d} / {len(tts.VOICES):02d}")
                    + "      " + _dim("A") + "  " + _muted("♪  слушать")
                )
                card = self.cards[self.index]
                asyncio.create_task(tts.speak(card.front, card.speaker_gender))
        elif event.key == "space" and not self.revealed:
            self.revealed = True
            self._update()
        elif event.key in ("1", "2", "3", "4") and self.revealed:
            rating = int(event.key)
            updated = review(self.cards[self.index], rating)
            if rating == 1:
                db.requeue(updated)
                self.cards.append(updated)
            else:
                db.save(updated)
                self._passed += 1
            self.index += 1
            self.revealed = False
            self._frame = 0
            if self.index >= len(self.cards):
                self.app.switch_screen(CompleteScreen(self._passed))
            else:
                self._update()


# ── complete ───────────────────────────────────────────────────────────────

class CompleteScreen(Screen):
    def __init__(self, total: int) -> None:
        super().__init__()
        self.total = total

    def compose(self) -> ComposeResult:
        yield Static(id="box")

    def on_mount(self) -> None:
        next_date = db.next_session_date()
        self.query_one("#box", Static).update(
            _accent("СЕССИЯ ЗАВЕРШЕНА") + "\n"
            + _dim("─" * 28) + "\n"
            "\n"
            + _muted("выучено") + "  " + f"[bold #39D353]{self.total}[/]"
            + "  " + _muted("карточек") + "\n"
            "\n"
            + _dim("ты ближе, чем вчера") + "\n"
            "\n"
            + _muted("следующая сессия") + "  " + _dim(next_date) + "\n"
            "\n\n"
            + _dim("Q") + "  " + _muted("выход")
        )

    def on_key(self, event: events.Key) -> None:
        if event.key in ("q", "ctrl+c", "enter"):
            self.app.exit()


# ── app ────────────────────────────────────────────────────────────────────

class VostokApp(App):
    CSS = """
    Screen { background: #080808; }

    WelcomeScreen, CompleteScreen { align: center middle; }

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

    #stats {
        dock: bottom;
        height: 3;
        background: #060D06;
        border-top: solid #1A3A1A;
        padding: 0 3;
        content-align: left middle;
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
        self.push_screen(WelcomeScreen())
