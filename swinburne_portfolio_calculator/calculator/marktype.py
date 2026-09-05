from enum import StrEnum, auto


class MarkType(StrEnum):
    ACTUAL = auto()
    BARE_MINIMUM = auto()
    BEST_POSSIBLE = auto()
