"""
Einfache Stadt mit Hochhäusern und persischen Buchstaben auf den Dächern.
"""
from dataclasses import dataclass
from typing import List
import random

# Persische Buchstaben für Kinder (vollständig)
PERSIAN_LETTERS = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")

@dataclass
class Skyscraper:
    x: float
    width: float
    height: float
    letter: str
    collected: bool = False

    @property
    def roof_y(self) -> float:
        return self.height


class City:
    def __init__(self, num_buildings: int = 16, world_width: float = 2400.0):
        self.world_width = world_width
        self.buildings: List[Skyscraper] = []
        self._generate(num_buildings)

    def _generate(self, n: int):
        spacing = self.world_width / (n + 1)
        # Mehr Abwechslung: nicht alle Buchstaben doppelt
        letters = random.sample(PERSIAN_LETTERS, min(n, len(PERSIAN_LETTERS)))
        while len(letters) < n:
            letters.append(random.choice(PERSIAN_LETTERS))

        for i in range(n):
            x = spacing * (i + 1) + random.uniform(-40, 40)
            width = random.uniform(55, 115)
            height = random.uniform(110, 340)
            letter = letters[i]
            self.buildings.append(Skyscraper(x=x, width=width, height=height, letter=letter))

    def get_nearest_building(self, heli_x: float, heli_alt: float, max_dist: float = 100.0):
        """Gibt das nächste Hochhaus zurück, wenn nah genug und auf Dachhöhe."""
        best = None
        best_d = max_dist
        for b in self.buildings:
            if b.collected:
                continue
            dx = abs(b.x - heli_x)
            # Großzügigerer Höhenbereich für Kinder
            if dx < best_d and abs(heli_alt - b.height) < 55:
                best_d = dx
                best = b
        return best

    def reset_collected(self):
        for b in self.buildings:
            b.collected = False

    def remaining_letters(self) -> list:
        return [b.letter for b in self.buildings if not b.collected]
