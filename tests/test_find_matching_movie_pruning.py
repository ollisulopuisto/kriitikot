"""Differential test: pruned find_matching_movie vs the pre-change scan.

The reference below is the original implementation (full similarity_ratio
over every candidate, first strictly-greatest ratio at/above threshold
wins). The pruned version must return the identical title (or None) for
every generated catalogue/query/threshold combination.
"""
import random
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from movie_normalizer import find_matching_movie, normalize_movie_title


def _reference_similarity(title1, title2):
    norm1 = normalize_movie_title(title1)
    norm2 = normalize_movie_title(title2)
    if norm1 == norm2 and norm1 != "":
        return 1.0
    ratio = SequenceMatcher(None, norm1, norm2).ratio()
    if ratio >= 0.9:
        return ratio
    strip1 = normalize_movie_title(title1, strip_parentheses=True)
    strip2 = normalize_movie_title(title2, strip_parentheses=True)
    if strip1 == strip2 and strip1 != "":
        return 1.0
    strip_ratio = SequenceMatcher(None, strip1, strip2).ratio()
    if strip_ratio >= 0.9:
        return strip_ratio
    if strip1 and strip2:
        if strip1.startswith(strip2) or strip2.startswith(strip1):
            shorter = strip1 if len(strip1) < len(strip2) else strip2
            longer = strip2 if len(strip1) < len(strip2) else strip1
            if len(shorter) >= 5 and len(shorter) >= len(longer) * 0.5:
                return 0.95
    return max(ratio, strip_ratio)


def _reference_find(new_title, existing_titles, threshold=0.9):
    best_match = None
    best_ratio = 0.0
    for existing_title in existing_titles:
        ratio = _reference_similarity(new_title, existing_title)
        if ratio > best_ratio and ratio >= threshold:
            best_ratio = ratio
            best_match = existing_title
    return best_match


WORDS = [
    "the", "a", "elokuva", "yö", "päivä", "sorry", "baby", "springsteen",
    "deliver", "me", "from", "nowhere", "bugonia", "exit", "8", "alien",
    "aliens", "longtitle", "x", "angel's", "egg", "28", "vuotta", "2",
    "minotaur", "zootropolis", "kiss", "kissa", "talo", "house", "of",
]


def _random_title(rng):
    title = " ".join(rng.choices(WORDS, k=rng.randrange(0, 6)))
    if rng.random() < 0.3:
        title += f" ({' '.join(rng.choices(WORDS, k=rng.randrange(1, 4)))})"
    if rng.random() < 0.3:
        title = title.title()
    if rng.random() < 0.2:
        title = title.upper()
    return title


def test_pruned_scan_matches_reference_scan():
    rng = random.Random(20261213)
    thresholds = [0.0, 0.5, 0.8, 0.9, 0.95, 1.0, 1.1]
    cases = 0
    for _ in range(300):
        catalogue = [_random_title(rng) for _ in range(rng.randrange(0, 40))]
        # Bias queries towards near-duplicates of catalogue entries, where
        # pruning bounds are tightest.
        if catalogue and rng.random() < 0.7:
            query = rng.choice(catalogue)
            if rng.random() < 0.5 and query:
                pos = rng.randrange(len(query))
                query = query[:pos] + rng.choice("abcxyzäö ") + query[pos + 1:]
        else:
            query = _random_title(rng)
        for threshold in thresholds:
            expected = _reference_find(query, catalogue, threshold)
            actual = find_matching_movie(query, catalogue, threshold)
            assert actual == expected, (query, catalogue, threshold, expected, actual)
            cases += 1
    assert cases == 300 * len(thresholds)


def test_edge_cases_match_reference():
    catalogues = [
        ["", "()", "a", "Alien", "Longtitle (x)", "Longtitle"],
        ["Longtitle", "Longtitle (x)"],
        ["Foo (Bar)", "Foo"],
        ["", ""],
    ]
    queries = ["", "()", "a", "alien", "Longtitle", "longtitle (x)", "Foo", "foo (bar)"]
    for catalogue in catalogues:
        for query in queries:
            for threshold in [0.0, 0.9, 0.95, 1.0]:
                assert find_matching_movie(query, catalogue, threshold) == \
                    _reference_find(query, catalogue, threshold), (query, catalogue, threshold)


def test_hopeless_candidates_skip_exact_ratio(monkeypatch):
    """Pruning contract: clearly dissimilar titles never reach ratio().

    Deterministic stand-in for a timing assertion: the old full scan ran
    two exact SequenceMatcher.ratio() calls per candidate.
    """
    import movie_normalizer

    calls = {"ratio": 0}
    real = movie_normalizer.SequenceMatcher

    class CountingMatcher(real):
        def ratio(self):
            calls["ratio"] += 1
            return super().ratio()

    monkeypatch.setattr(movie_normalizer, "SequenceMatcher", CountingMatcher)
    catalogue = [f"Completely Different Film Number {i}" for i in range(50)]
    assert find_matching_movie("Zqxjkvb", catalogue) is None
    assert calls["ratio"] == 0
