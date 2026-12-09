"""Typed command registry. Importing this package registers every command."""

from ._base import (CARD_MIN, CARD_SHAPE, CARD_TYPES, DEFAULT_SIZE, CommandError,
                    Ctx, REGISTRY, apply_cmd, catalog, command, get, inv, new_id)
from . import cards  # noqa: F401  (registers card.*, board.clear)
from . import view   # noqa: F401  (registers view.set)
from . import gen    # noqa: F401  (registers gen.run)

__all__ = [
    "CARD_MIN", "CARD_SHAPE", "CARD_TYPES", "DEFAULT_SIZE", "CommandError",
    "Ctx", "REGISTRY", "apply_cmd", "catalog", "command", "get", "inv", "new_id",
]
