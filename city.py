"""
Stadt mit Hochhäusern, Buchstaben und einfachen persischen Wörtern.
Unterstützt Level-System.
"""
from dataclasses import dataclass, field
from typing import List, Optional
import random

# Einzelbuchstaben
PERSIAN_LETTERS = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")

# Einfache Wörter für Kinder (Level 2+)
PERSIAN_WORDS = [
    ("آب", "Wasser"),
    ("بابا", "Papa"),
    ("مامان", "Mama"),
    ("سلام", "Hallo"),
    ("خوب", "gut"),
    ("نان", "Brot"),
    ("شیر", "Milch"),
    ("گل", "Blume"),
    ("آسمان", "Himmel"),
    ("خورشید", "Sonne"),
    ("ماه", "Mond"),
    ("دوست", "Freund"),
    ("کتاب", "Buch"),
    ("خانه", "Haus"),
    ("مدرسه", "Schule"),
]

@dataclass
class Skyscraper:
    x: float
    width: float
    height: float
    letter: str                 # Anzeige auf dem Dach (Buchstabe oder erstes Zeichen)
    full_word: str = ""         # Wenn Wort-Modus
    collected: bool = False

    @property
    def roof_y(self) -> float:
        return self.height


class City:
    def __init__(self, level: int = 1, world_width: float = 2600.0):
        self.level = level
        self.world_width = world_width
        self.buildings: List[Skyscraper] = []
        self.use_words = level >= 2
        self._generate()

    def _generate(self):
        # Mehr Gebäude und engere Abstände bei höheren Levels
        n = 12 + self.level * 3
        n = min(n, 22)
        spacing = self.world_width / (n + 1)

        if self.use_words:
            items = random.sample(PERSIAN_WORDS, min(n, len(PERSIAN_WORDS)))
            while len(items) < n:
                items.append(random.choice(PERSIAN_WORDS))
            for i, (word, _) in enumerate(items):
                x = spacing * (i + 1) + random.uniform(-35, 35)
                width = random.uniform(60, 120)
                height = random.uniform(100 + self.level * 10, 300 + self.level * 20)
                self.buildings.append(Skyscraper(
                    x=x, width=width, height=height,
                    letter=word[0], full_word=word
                ))
        else:
            letters = random.sample(PERSIAN_LETTERS, min(n, len(PERSIAN_LETTERS)))
            while len(letters) < n:
                letters.append(random.choice(PERSIAN_LETTERS))
            for i, letter in enumerate(letters):
                x = spacing * (i + 1) + random.uniform(-35, 35)
                width = random.uniform(55, 115)
                height = random.uniform(110, 320)
                self.buildings.append(Skyscraper(
                    x=x, width=width, height=height, letter=letter
                ))

    def get_nearest_building(self, heli_x: float, heli_alt: float, max_dist: float = 100.0):
        best = None
        best_d = max_dist
        # Höhere Levels = etwas schwieriger (engerer Höhenbereich)
        height_tol = max(35, 60 - self.level * 5)
        for b in self.buildings:
            if b.collected:
                continue
            dx = abs(b.x - heli_x)
            if dx < best_d and abs(heli_alt - b.height) < height_tol:
                best_d = dx
                best = b
        return best

    def reset_collected(self):
        for b in self.buildings:
            b.collected = False

    def remaining(self) -> list:
        return [b for b in self.buildings if not b.collected]

    def target_display(self, target: str) -> str:
        """Gibt den Anzeigetext für das Ziel zurück."""
        if self.use_words:
            for b in self.buildings:
                if b.full_word == target or b.letter == target:
                    return b.full_word or target
        return target
