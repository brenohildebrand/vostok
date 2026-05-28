import sys


def _stats():
    import db
    from rich.console import Console

    db.init()
    s = db.stats()
    c = Console()
    D = "#2A4A2A"
    M = "#3A6A3A"
    G = "#39D353"

    def row(key, val):
        c.print(f"  [{D}]{key:<26}[/]  [{G}]{val}[/]")

    def section(title):
        c.print()
        c.print(f"  [{G}]{title}[/]")
        c.print(f"  [{D}]{'─' * 40}[/]")

    c.print()
    c.print(f"  [{G}]В О С Т О К[/]  [{D}]·  статистика[/]")
    c.print(f"  [{D}]{'─' * 40}[/]")

    section("колода")
    row("всего карточек", s["total"])
    row("сегодня к повтору", s["due"])
    row("освоено  (≥3 пов, ≥7 дн)", s["consolidated"])
    row("изучается", s["learning"])

    section("диктант")
    if s["avg_accuracy"] is None:
        c.print(f"  [{M}]диктант ещё не запускался[/]")
    else:
        row("карточек пройдено", s["dictation_attempted"])
        row("средняя точность", f"{s['avg_accuracy'] * 100:.0f}%")
        best_front, best_pct = s["best"]
        worst_front, worst_pct = s["worst"]
        row("лучшая", f"{best_pct * 100:.0f}%  {best_front[:30]}")
        row("худшая", f"{worst_pct * 100:.0f}%  {worst_front[:30]}")

    c.print()


def _help():
    from rich.console import Console

    c = Console()
    D = "#2A4A2A"
    M = "#3A6A3A"
    G = "#39D353"

    def row(key, desc):
        c.print(f"  [{D}]{key:<22}[/]  [{M}]{desc}[/]")

    def section(title):
        c.print()
        c.print(f"  [{G}]{title}[/]")
        c.print(f"  [{D}]{'─' * 40}[/]")

    c.print()
    c.print(f"  [{G}]В О С Т О К[/]  [{D}]·  справка[/]")
    c.print(f"  [{D}]{'─' * 40}[/]")

    section("команды")
    row("vostok",               "запустить сессию")
    row("vostok dictate",       "режим диктанта (освоенные карточки)")
    row("vostok generate",      "добавить карточки (AI · i+1)")
    row("vostok add",           "добавить одну карточку (AI)")
    row("vostok stats",         "статистика колоды")
    row("vostok help",          "эта справка")

    section("основной режим  ·  управление")
    row("ПРОБЕЛ",               "открыть карточку")
    row("1",                    "снова  (возврат в очередь)")
    row("2",                    "трудно")
    row("3",                    "хорошо")
    row("4",                    "легко  (интервал растёт)")
    row("A",                    "воспроизвести аудио")
    row("V",                    "сменить голос  (01 – 10)")
    row("Q  /  Ctrl-C",         "выход")

    section("диктант  ·  управление")
    row("ПРОБЕЛ",               "начать ввод")
    row("ENTER",                "отправить ответ")
    row("ESC",                  "слушать снова")
    row("A",                    "повторить аудио")
    row("Q  /  Ctrl-C",         "выход")

    section("алгоритм · SM-2")
    row("лк  (лёгкость)",       "коэффициент запоминания")
    row("инт  (интервал)",      "дней до следующего повтора")
    row("пов  (повторения)",    "кол-во успешных повторов")

    section("generate  ·  алгоритм")
    row("пустая колода",        "спросит уровень и темы")
    row("есть карточки",        "применяет i+1 на освоенном")
    row("освоено",              "≥ 3 повторов, интервал ≥ 7 дней")

    c.print()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""

    if cmd == "generate":
        from generate import generate_cmd
        generate_cmd()
    elif cmd == "add":
        from add import main
        main()
    elif cmd == "dictate":
        from dictate import DictationApp
        DictationApp().run()
    elif cmd == "stats":
        _stats()
    elif cmd in ("help", "--help", "-h"):
        _help()
    else:
        from app import VostokApp
        VostokApp().run()
