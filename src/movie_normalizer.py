"""
Elokuvien nimien normalisointi fuzzy matchingilla.

Yhdistää samaa elokuvaa tarkoittavat eri kirjoitusasut:
- "Sorry, Baby" vs "Sorry, baby"
- "Springsteen: Deliver Me from Nowhere" vs "Springsteen: Deliver Me From Nowhere"
"""

import re
from functools import lru_cache
from typing import Optional
from difflib import SequenceMatcher


# Pure function of (title, strip_parentheses); the importer re-normalises the
# same catalogue titles for every imported review, so cache them (bounded).
@lru_cache(maxsize=8192)
def normalize_movie_title(title: str, strip_parentheses: bool = False) -> str:
    """
    Normalisoi elokuvan nimen vertailua varten.
    
    Poistaa välimerkit, muuttaa pieniksi kirjaimiksi ja normalisoi välilyönnit.
    
    Args:
        title: Alkuperäinen elokuvan nimi
        strip_parentheses: Poistetaanko sulut ja niiden sisältö (esim. englantilainen nimi)
        
    Returns:
        Normalisoitu nimi
    """
    if not title:
        return ""
    
    # Poista sulut ja niiden sisältö jos pyydetty (esim. "Leffa (The Movie)" -> "Leffa")
    if strip_parentheses:
        title = re.sub(r'\(.*?\)', '', title)
    
    # Pienillä kirjaimilla
    normalized = title.lower()
    
    # Poista välimerkit (säilytä välilyönnit)
    normalized = re.sub(r'[^\w\s]', '', normalized)
    
    # Normalisoi välilyönnit (useampi välilyönti -> yksi)
    normalized = re.sub(r'\s+', ' ', normalized)
    
    # Poista tyhjät alusta ja lopusta
    normalized = normalized.strip()
    
    return normalized


def _similarity_from_normalized(norm1: str, norm2: str, strip1: str, strip2: str) -> float:
    """similarity_ratio logic on pre-normalised titles (exact same order)."""
    # 1. Kokeillaan täyttä matchia normalisoituna
    if norm1 == norm2 and norm1 != "":
        return 1.0

    ratio = SequenceMatcher(None, norm1, norm2).ratio()
    if ratio >= 0.9:
        return ratio

    # 2. Kokeillaan ilman sulkuja (poistetaan esim. "(The Thing with Feathers)")
    if strip1 == strip2 and strip1 != "":
        return 1.0

    strip_ratio = SequenceMatcher(None, strip1, strip2).ratio()
    if strip_ratio >= 0.9:
        return strip_ratio

    # 3. Kokeillaan jos toinen on toisen alku (esim. "Leffa" vs "Leffa (The Movie)")
    if strip1 and strip2:
        if strip1.startswith(strip2) or strip2.startswith(strip1):
            shorter = strip1 if len(strip1) < len(strip2) else strip2
            longer = strip2 if len(strip1) < len(strip2) else strip1
            # Jos alku on sama ja lyhyempi on vähintään 5 merkkiä
            # ja vähintään 50% pituudesta (välttää "A..." vs "Alien")
            if len(shorter) >= 5 and len(shorter) >= len(longer) * 0.5:
                return 0.95

    return max(ratio, strip_ratio)


def similarity_ratio(title1: str, title2: str) -> float:
    """
    Laskee kahden elokuvan nimen samankaltaisuuden (0.0 - 1.0).

    Kokeilee useita strategioita:
    1. Täysi match normalisoituna
    2. Match ilman sulkuja (esim. englanninkieliset nimet pois)
    3. Alkuosan match (jos toinen on toisen alkuosa)

    Args:
        title1: Ensimmäinen elokuvan nimi
        title2: Toinen elokuvan nimi

    Returns:
        Samankaltaisuus 0.0 (täysin erilaiset) - 1.0 (identtiset tai erittäin lähellä)
    """
    return _similarity_from_normalized(
        normalize_movie_title(title1),
        normalize_movie_title(title2),
        normalize_movie_title(title1, strip_parentheses=True),
        normalize_movie_title(title2, strip_parentheses=True),
    )


def _length_bound(a: str, b: str) -> float:
    """Upper bound on SequenceMatcher.ratio() from lengths alone.

    ratio() = 2*M/(len(a)+len(b)) with M <= min(len(a), len(b)); two empty
    strings have ratio 1.0.
    """
    total = len(a) + len(b)
    if total == 0:
        return 1.0
    return 2.0 * min(len(a), len(b)) / total


def _prefix_bonus_possible(strip1: str, strip2: str) -> bool:
    """Whether the 0.95 prefix rule in _similarity_from_normalized can fire."""
    if not strip1 or not strip2:
        return False
    if not (strip1.startswith(strip2) or strip2.startswith(strip1)):
        return False
    shorter, longer = sorted((strip1, strip2), key=len)
    return len(shorter) >= 5 and len(shorter) >= len(longer) * 0.5


def are_same_movie(title1: str, title2: str, threshold: float = 0.9) -> bool:
    """
    Tarkistaa ovatko kaksi nimeä todennäköisesti sama elokuva.
    
    Args:
        title1: Ensimmäinen elokuvan nimi
        title2: Toinen elokuvan nimi
        threshold: Minimitarkkuus (0.0-1.0), oletus 0.9 (90%)
        
    Returns:
        True jos nimet ovat riittävän samankaltaiset
    
    Examples:
        >>> are_same_movie("Sorry, Baby", "Sorry, baby")
        True
        >>> are_same_movie("Springsteen: Deliver Me from Nowhere", 
        ...                "Springsteen: Deliver Me From Nowhere")
        True
        >>> are_same_movie("Bugonia", "Exit 8")
        False
    """
    return similarity_ratio(title1, title2) >= threshold


def find_matching_movie(new_title: str, existing_titles: list[str], 
                        threshold: float = 0.9) -> Optional[str]:
    """
    Etsii vastaavan elokuvan nimen olemassa olevista nimistä.
    
    Args:
        new_title: Uusi elokuvan nimi
        existing_titles: Lista olemassa olevista nimistä
        threshold: Minimitarkkuus matchille
        
    Returns:
        Löydetty vastaava nimi tai None jos ei löydy
        
    Example:
        >>> existing = ["Sorry, Baby", "Bugonia", "Exit 8"]
        >>> find_matching_movie("Sorry, baby", existing)
        'Sorry, Baby'
    """
    best_match = None
    best_ratio = 0.0

    norm1 = normalize_movie_title(new_title)
    strip1 = normalize_movie_title(new_title, strip_parentheses=True)

    for existing_title in existing_titles:
        norm2 = normalize_movie_title(existing_title)
        # An exact normalised match scores 1.0, which no later title can
        # beat (selection needs a strictly greater ratio), so the first
        # one in scan order is the answer the full scan would return.
        if norm1 and norm1 == norm2:
            return existing_title if 1.0 >= threshold else None
        strip2 = normalize_movie_title(existing_title, strip_parentheses=True)
        # Prune with upper bounds on _similarity_from_normalized: every
        # return path is bounded by max(ratio, strip_ratio, 0.95-prefix),
        # ratio by its length bound and by quick_ratio(). A candidate whose
        # bound is below threshold, or not above the current best, cannot
        # be selected, so skipping its exact ratio changes nothing.
        bonus = 0.95 if _prefix_bonus_possible(strip1, strip2) else 0.0
        bound = max(_length_bound(norm1, norm2), _length_bound(strip1, strip2), bonus)
        if bound < threshold or bound <= best_ratio:
            continue
        bound = max(
            SequenceMatcher(None, norm1, norm2).quick_ratio(),
            SequenceMatcher(None, strip1, strip2).quick_ratio(),
            bonus,
        )
        if bound < threshold or bound <= best_ratio:
            continue
        ratio = _similarity_from_normalized(norm1, norm2, strip1, strip2)
        if ratio > best_ratio and ratio >= threshold:
            best_ratio = ratio
            best_match = existing_title
            if best_ratio == 1.0:
                # Nothing later can beat 1.0 (strictly-greater selection);
                # this also covers strip-equal candidates scoring 1.0
                # before a later exact-normalised match.
                return best_match

    return best_match


def get_canonical_title(new_title: str, existing_titles: list[str],
                        threshold: float = 0.9) -> str:
    """
    Palauttaa kanonisen (ensimmäisen) version elokuvan nimestä.
    
    Jos löytyy vastaava olemassa oleva nimi, palautetaan se.
    Muuten palautetaan uusi nimi sellaisenaan.
    
    Args:
        new_title: Uusi elokuvan nimi
        existing_titles: Lista olemassa olevista nimistä
        threshold: Minimitarkkuus matchille
        
    Returns:
        Kanoninen elokuvan nimi (joko olemassa oleva tai uusi)
        
    Example:
        >>> existing = ["Sorry, Baby", "Bugonia"]
        >>> get_canonical_title("Sorry, baby", existing)
        'Sorry, Baby'
        >>> get_canonical_title("Exit 8", existing)
        'Exit 8'
    """
    match = find_matching_movie(new_title, existing_titles, threshold)
    return match if match else new_title
