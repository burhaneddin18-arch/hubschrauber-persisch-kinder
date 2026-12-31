"""
Einfache Stadt mit Hochhäusern und persischen Buchstaben auf den Dächern.
"""
from dataclasses import dataclass
from typing import List
import random

# Persische Buchstaben für Kinder
PERSIAN_LETTERS = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")

@dataclass
class Skyscraper:
    x: float          # Position in Weltkoordinaten
    width: float
    height: float     # Dachhöhe
    letter: str
    collected: bool = False

    @property
    def roof_y(self) -> float:
        return self.height


class City:
    def __init__(self, num_buildings: int = 12, world_width: float = 2000.0):
        self.world_width = world_width
        self.buildings: List[Skyscraper] = []
        self._generate(num_buildings)

    def _generate(self, n: int):
        spacing = self.world_width / (n + 1)
        letters = random.sample(PERSIAN_LETTERS, min(n, len(PERSIAN_LETTERS)))
        for i in range(n):
            x = spacing * (i + 1) + random.uniform(-30, 30)
            width = random.uniform(60, 110)
            height = random.uniform(120, 320)
            letter = letters[i % len(letters)]
            self.buildings.append(Skyscraper(x=x, width=width, height=height, letter=letter))

    def get_nearest_building(self, heli_x: float, heli_alt: float, max_dist: float = 80.0):
        """Gibt das nächste Hochhaus zurück, wenn nah genug und auf Dachhöhe."""
        best = None
        best_d = max_dist
        for b in self.buildings:
            if b.collected:
                continue
            dx = abs(b.x - heli_x)
            if dx < best_d and abs(heli_alt - b.height) < 40:
                best_d = dx
                best = b
        return best

    def reset_collected(self):
        for b in self.buildings:
            b.collected = False
