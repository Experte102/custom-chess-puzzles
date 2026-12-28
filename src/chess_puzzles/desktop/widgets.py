"""Pure widget models for the pygame desktop UI (no display/pygame needed)."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

THEME_LABELS: dict[str, str] = {
    "advancedPawn": "Advanced pawn",
    "advantage": "Advantage",
    "anastasiaMate": "Anastasia's mate",
    "arabianMate": "Arabian mate",
    "attackingF2F7": "Attacking f2/f7",
    "attraction": "Attraction (decoy)",
    "backRankMate": "Back rank mate",
    "balestraMate": "Balestra mate",
    "bishopEndgame": "Bishop endgame",
    "blindSwineMate": "Blind swine mate",
    "bodenMate": "Boden's mate",
    "capturingDefender": "Capturing the defender",
    "castling": "Castling",
    "clearance": "Clearance",
    "collinearMove": "Collinear move",
    "cornerMate": "Corner mate",
    "crushing": "Crushing",
    "defensiveMove": "Defensive move",
    "deflection": "Deflection",
    "discoveredAttack": "Discovered attack",
    "discoveredCheck": "Discovered check",
    "doubleBishopMate": "Double bishop mate",
    "doubleCheck": "Double check",
    "dovetailMate": "Dovetail mate",
    "enPassant": "En passant",
    "endgame": "Endgame (any)",
    "epauletteMate": "Epaulette mate",
    "equality": "Equality (draw)",
    "exposedKing": "Exposed king",
    "fork": "Fork",
    "hangingPiece": "Hanging piece",
    "hookMate": "Hook mate",
    "interference": "Interference",
    "intermezzo": "Intermezzo (zwischenzug)",
    "killBoxMate": "Kill box mate",
    "kingsideAttack": "Kingside attack",
    "knightEndgame": "Knight endgame",
    "long": "Long (3 moves)",
    "master": "Master games",
    "masterVsMaster": "Master vs master",
    "mate": "Checkmate (any)",
    "mateIn1": "Mate in 1",
    "mateIn2": "Mate in 2",
    "mateIn3": "Mate in 3",
    "mateIn4": "Mate in 4",
    "mateIn5": "Mate in 5",
    "middlegame": "Middlegame",
    "morphysMate": "Morphy's mate",
    "oneMove": "One move",
    "opening": "Opening",
    "operaMate": "Opera mate",
    "pawnEndgame": "Pawn endgame",
    "pillsburysMate": "Pillsbury's mate",
    "pin": "Pin",
    "promotion": "Promotion",
    "queenEndgame": "Queen endgame",
    "queenRookEndgame": "Queen & rook endgame",
    "queensideAttack": "Queenside attack",
    "quietMove": "Quiet move",
    "rookEndgame": "Rook endgame",
    "sacrifice": "Sacrifice",
    "short": "Short (2 moves)",
    "skewer": "Skewer",
    "smotheredMate": "Smothered mate",
    "superGM": "Super GM games",
    "swallowstailMate": "Swallow's tail mate",
    "trappedPiece": "Trapped piece",
    "triangleMate": "Triangle mate",
    "underPromotion": "Underpromotion",
    "veryLong": "Very long (4+ moves)",
    "vukovicMate": "Vukovic's mate",
    "xRayAttack": "X-ray attack",
    "zugzwang": "Zugzwang",
}

CATEGORY_ORDER = (
    "Mates",
    "Tactics",
    "Endgames",
    "Phases & special moves",
    "Puzzle tags",
)

TAG_THEMES = frozenset(
    {
        "advantage",
        "crushing",
        "equality",
        "long",
        "master",
        "masterVsMaster",
        "oneMove",
        "short",
        "superGM",
        "veryLong",
    }
)

PHASE_THEMES = frozenset({"opening", "middlegame", "castling", "enPassant"})

def theme_label(slug: str) -> str:
    if slug in THEME_LABELS:
        return THEME_LABELS[slug]
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", slug)
    text = re.sub(r"([A-Za-z])(\d+)", r"\1 \2", text).replace("_", " ").strip()
    if not text:
        return slug
    return text[0].upper() + text[1:].lower()


def theme_category(slug: str) -> str:
    if slug == "mate" or slug.startswith("mateIn") or slug.endswith("Mate"):
        return "Mates"
    if slug == "endgame" or slug.endswith("Endgame"):
        return "Endgames"
    if slug in TAG_THEMES:
        return "Puzzle tags"
    if slug in PHASE_THEMES:
        return "Phases & special moves"
    return "Tactics"


@dataclass
class Button:
    label: str
    rect: tuple[int, int, int, int]
    action: str
    enabled: bool = True
    primary: bool = False
    danger: bool = False


@dataclass(frozen=True)
class ThemeOption:
    slug: str
    label: str
    count: int
    category: str


def build_theme_options(counts: dict[str, int]) -> list[ThemeOption]:
    options = [
        ThemeOption(
            slug=slug,
            label=theme_label(slug),
            count=int(count),
            category=theme_category(slug),
        )
        for slug, count in counts.items()
        if int(count) > 0
    ]
    cat_rank = {name: idx for idx, name in enumerate(CATEGORY_ORDER)}
    options.sort(key=lambda o: (cat_rank.get(o.category, 99), -o.count, o.label.lower()))
    return options


@dataclass
class TextEditor:
    """Single-line text buffer with cursor, selection, and editing commands."""

    value: str = ""
    cursor: int = 0
    anchor: int | None = None
    max_length: int = 80
    numeric: bool = False
    scroll_x: int = 0

    def __post_init__(self) -> None:
        self.value = self._clean(self.value)[: self.max_length]
        self.cursor = max(0, min(len(self.value), self.cursor))
        if self.anchor is not None:
            self.anchor = max(0, min(len(self.value), self.anchor))

    def _clean(self, text: str) -> str:
        text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
        text = "".join(ch for ch in text if ch.isprintable())
        if self.numeric:
            text = "".join(ch for ch in text if ch.isascii() and ch.isdigit())
        return text

    def set_value(self, text: str) -> None:
        self.value = self._clean(text)[: self.max_length]
        self.cursor = len(self.value)
        self.anchor = None
        self.scroll_x = 0

    def selection_bounds(self) -> tuple[int, int]:
        if self.anchor is None or self.anchor == self.cursor:
            return (self.cursor, self.cursor)
        return (min(self.cursor, self.anchor), max(self.cursor, self.anchor))

    def has_selection(self) -> bool:
        start, end = self.selection_bounds()
        return end > start

    def selected_text(self) -> str:
        start, end = self.selection_bounds()
        return self.value[start:end]

    def select_all(self) -> None:
        self.anchor = 0
        self.cursor = len(self.value)

    def _delete_selection(self) -> bool:
        start, end = self.selection_bounds()
        if end > start:
            self.value = self.value[:start] + self.value[end:]
            self.cursor = start
            self.anchor = None
            return True
        self.anchor = None
        return False

    def insert(self, text: str) -> None:
        cleaned = self._clean(text)
        start, end = self.selection_bounds()
        available = self.max_length - (len(self.value) - (end - start))
        if not cleaned or available <= 0:
            self.anchor = None
            return
        cleaned = cleaned[:available]
        self.value = self.value[:start] + cleaned + self.value[end:]
        self.cursor = start + len(cleaned)
        self.anchor = None

    def _word_left(self) -> int:
        return len(re.sub(r"\S*\s*$", "", self.value[: self.cursor]))

    def _word_right(self) -> int:
        return self.cursor + re.match(r"\s*\S*", self.value[self.cursor :]).end()

    def backspace(self, word: bool = False) -> None:
        if self._delete_selection():
            return
        start = self._word_left() if word else max(0, self.cursor - 1)
        self.value = self.value[:start] + self.value[self.cursor :]
        self.cursor = start

    def delete(self, word: bool = False) -> None:
        if self._delete_selection():
            return
        end = self._word_right() if word else self.cursor + 1
        self.value = self.value[: self.cursor] + self.value[end:]

    def move_to(self, target: int, extend: bool = False) -> None:
        target = max(0, min(len(self.value), target))
        if extend:
            if self.anchor is None:
                self.anchor = self.cursor
        else:
            self.anchor = None
        self.cursor = target

    def move_left(self, extend: bool = False, word: bool = False) -> None:
        if not extend and self.has_selection():
            self.cursor = self.selection_bounds()[0]
            self.anchor = None
            return
        self.move_to(self._word_left() if word else self.cursor - 1, extend)

    def move_right(self, extend: bool = False, word: bool = False) -> None:
        if not extend and self.has_selection():
            self.cursor = self.selection_bounds()[1]
            self.anchor = None
            return
        self.move_to(self._word_right() if word else self.cursor + 1, extend)

    def move_home(self, extend: bool = False) -> None:
        self.move_to(0, extend)

    def move_end(self, extend: bool = False) -> None:
        self.move_to(len(self.value), extend)


def fit_text(text: str, max_width: int, measure: Callable[[str], int]) -> str:
    """Shorten ``text`` with an ellipsis so it measures at most ``max_width``."""
    if measure(text) <= max_width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid].rstrip() + "…") <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "…"


def cursor_index_for_x(
    text: str, rel_x: float, measure: Callable[[str], int]
) -> int:
    """Return the character index nearest to pixel offset ``rel_x`` in ``text``."""
    if not text or rel_x <= 0:
        return 0
    total = len(text)
    lo, hi = 0, total
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid]) <= rel_x:
            lo = mid
        else:
            hi = mid - 1
    if lo >= total:
        return total
    left_w = measure(text[:lo])
    right_w = measure(text[: lo + 1])
    return lo + 1 if (rel_x - left_w) >= (right_w - rel_x) else lo


@dataclass
class ThemeDropdown:
    """Multi-select dropdown model with search filter and keyboard highlight."""

    options: list[ThemeOption] = field(default_factory=list)
    selected: list[str] = field(default_factory=list)
    is_open: bool = False
    query: str = ""
    highlight: int = 0
    scroll: int = 0

    def filtered(self) -> list[ThemeOption]:
        q = self.query.strip().lower()
        if not q:
            return list(self.options)
        q_compact = q.replace(" ", "")
        result = []
        for opt in self.options:
            label_l = opt.label.lower()
            slug_l = opt.slug.lower()
            if (
                q in label_l
                or q in slug_l
                or q in opt.category.lower()
                or q_compact in label_l.replace(" ", "")
            ):
                result.append(opt)
        return result

    def open(self) -> None:
        self.is_open = True
        self.query = ""
        self.highlight = 0
        self.scroll = 0

    def close(self) -> None:
        self.is_open = False
        self.query = ""
        self.scroll = 0

    def set_query(self, query: str) -> None:
        if query != self.query:
            self.query = query
            self.highlight = 0
            self.scroll = 0

    def toggle(self, slug: str) -> None:
        if slug in self.selected:
            self.selected = [s for s in self.selected if s != slug]
        else:
            self.selected.append(slug)

    def remove(self, slug: str) -> None:
        self.selected = [s for s in self.selected if s != slug]

    def clear(self) -> None:
        self.selected = []

    def set_selected(self, slugs: Iterable[str]) -> None:
        self.selected = list(dict.fromkeys(slugs))

    def move_highlight(self, delta: int, page_size: int) -> None:
        items = self.filtered()
        if not items:
            self.highlight = 0
            self.scroll = 0
            return
        self.highlight = max(0, min(len(items) - 1, self.highlight + delta))
        self.ensure_visible(page_size)

    def ensure_visible(self, page_size: int) -> None:
        items = self.filtered()
        max_scroll = max(0, len(items) - page_size)
        if self.highlight < self.scroll:
            self.scroll = self.highlight
        elif self.highlight >= self.scroll + page_size:
            self.scroll = self.highlight - page_size + 1
        self.scroll = max(0, min(self.scroll, max_scroll))

    def scroll_by(self, delta_rows: int, page_size: int) -> None:
        max_scroll = max(0, len(self.filtered()) - page_size)
        self.scroll = max(0, min(max_scroll, self.scroll + delta_rows))

    def activate_highlight(self) -> str | None:
        items = self.filtered()
        if not items or not (0 <= self.highlight < len(items)):
            return None
        slug = items[self.highlight].slug
        self.toggle(slug)
        return slug


def count_matching_puzzles(
    index: Iterable[tuple[int, frozenset[str]]],
    themes_any: Iterable[str],
    rating_min: int | None,
    rating_max: int | None,
) -> int:
    wanted = set(themes_any)
    total = 0
    for rating, themes in index:
        if rating_min is not None and rating < rating_min:
            continue
        if rating_max is not None and rating > rating_max:
            continue
        if wanted and not wanted.intersection(themes):
            continue
        total += 1
    return total


def format_duration_ms(ms: int | None) -> str:
    seconds = max(0, int(ms or 0)) / 1000.0
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes = int(seconds // 60)
    rem = int(seconds % 60)
    return f"{minutes}m {rem:02d}s"
