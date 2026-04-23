from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NavEntry:
    title: str
    filename: str
    anchor: str | None
    level: int
    children: list[NavEntry] = field(default_factory=list)

    def flat(self) -> list[NavEntry]:
        result = [self]
        for child in self.children:
            result.extend(child.flat())
        return result
