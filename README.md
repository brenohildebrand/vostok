# ВОСТОК

A terminal flashcard app for learning Russian. Built for daily use, designed to get out of your way.

![phosphor green on black, double borders, animated waveform]

---

## How it works

ВОСТОК has two modes.

### Review mode (`vostok`)

Each session surfaces every card due for review based on the **SM-2 spaced repetition** algorithm — the same one Anki uses. Cards you know well come back less often. Cards you struggle with come back until they stick.

The flow is listening-first:

1. Audio plays automatically — an animated waveform appears, no text
2. Press `SPACE` to reveal the Russian sentence, translation, and pronunciation
3. Rate yourself — `1` re-queues immediately, `2–4` schedules the card for a future date
4. Session ends when every due card has been rated 2 or higher

### Dictation mode (`vostok dictate`)

A harder mode that only unlocks cards you've already consolidated in the main mode (≥ 3 repetitions, interval ≥ 7 days, ease ≥ 2.0). Cards you struggle with appear more often.

1. Audio plays — you hear the Russian sentence
2. Press `SPACE` to start typing what you heard
3. Press `ENTER` to submit
4. Correct: green flash, auto-advance — and the card gets lighter weight
5. Wrong: character-level diff shows exactly what you missed, audio replays — the card stays heavy

Dictation runs infinitely. Press `Q` when you're done.

---

## Setup

**Requirements:** Python 3.11+

```zsh
git clone https://gitlab.com/your-username/vostok.git
cd vostok
pip install -r requirements.txt
cp .env.example .env   # fill in your API keys
```

### API keys

Edit `.env` with your keys:

| Key | Required for | Where to get it |
|---|---|---|
| `ELEVENLABS_API_KEY` | Audio pronunciation | [elevenlabs.io](https://elevenlabs.io) |
| `ELEVENLABS_VOICE_IDS` | Russian voices to cycle through | Browse at elevenlabs.io/voice-library — filter by Russian, add IDs comma-separated |
| `ANTHROPIC_API_KEY` | `vostok generate`, `vostok add` | [console.anthropic.com](https://console.anthropic.com) |

### Audio playback

No extra Python packages needed on macOS or Linux:

| Platform | Player | Install if missing |
|---|---|---|
| macOS | `afplay` (built-in) | — |
| Linux | `mpg123` → `mpg321` → `ffplay` → `cvlc` | `sudo apt install mpg123` |
| Windows | `playsound` | `pip install playsound` |

Audio is always optional — the app works silently if no player is found.

### Make `vostok` a global command

```zsh
chmod +x vostok
ln -s "$(pwd)/vostok" ~/.local/bin/vostok   # ensure ~/.local/bin is in your PATH
```

To remove it later: `rm ~/.local/bin/vostok`

---

## Commands

```zsh
vostok            # start a review session
vostok dictate    # dictation mode (consolidated cards only)
vostok generate   # generate new cards with AI
vostok add        # add a single card with AI auto-fill
vostok help       # keybindings and reference
```

### `vostok generate`

Detects where you are and adapts:

- **Empty deck** — asks for your level (beginner / intermediate / advanced) and topics, then generates a starter set
- **Existing deck** — applies Krashen's i+1 principle: reads your consolidated and learning cards, generates sentences that introduce exactly 1–2 new elements per sentence

Either way, you review each generated card before it's saved — accept, edit, or skip.

---

## In-app keys

### Review mode

| Key | Action |
|---|---|
| `SPACE` | Reveal translation |
| `1` | Again — re-queues immediately |
| `2` | Hard |
| `3` | Good |
| `4` | Easy — longest interval |
| `A` | Replay audio |
| `V` | Cycle through Russian voices |
| `Q` / `Ctrl-C` | Quit |

### Dictation mode

| Key | Action |
|---|---|
| `SPACE` | Start typing |
| `ENTER` | Submit answer |
| `ESC` | Go back to listening |
| `A` | Replay audio |
| `Q` / `Ctrl-C` | Quit |

---

## Stack

- [Textual](https://github.com/Textualize/textual) — terminal UI
- [ElevenLabs](https://elevenlabs.io) — Russian TTS
- [Anthropic](https://anthropic.com) — AI card generation (`claude-haiku`)
- SQLite — local SRS state, no server needed
- SM-2 — spaced repetition algorithm

---

## License

MIT
