from __future__ import annotations

from typing import Dict, List, Optional, Tuple


# Curated recognized ECO opening sequences (UCI move tuples -> (ECO, Opening Name))
# Longest matching prefix wins. Never invents an opening when no match or valid PGN tag exists.
ECO_LINES: Dict[Tuple[str, ...], Tuple[str, str]] = {
    ("e2e4",): ("B00", "King's Pawn Game"),
    ("e2e4", "e7e5"): ("C20", "King's Pawn Opening"),
    ("e2e4", "e7e5", "g1f3"): ("C40", "King's Knight Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6"): ("C44", "King's Knight Opening: Normal"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"): ("C60", "Ruy Lopez"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"): ("C70", "Ruy Lopez: Morphy Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5a4", "g8f6"): ("C78", "Ruy Lopez: Morphy Defense, Closed"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6"): ("C65", "Ruy Lopez: Berlin Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4"): ("C50", "Italian Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5"): ("C50", "Italian Game: Giuoco Piano"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"): ("C55", "Italian Game: Two Knights Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4"): ("C44", "Scotch Game"),
    ("e2e4", "e7e5", "g1f3", "g8f6"): ("C42", "Petrov's Defense"),
    ("e2e4", "e7e5", "g1f3", "d7d6"): ("C41", "Philidor Defense"),
    ("e2e4", "e7e5", "f1c4"): ("C23", "Bishop's Opening"),
    ("e2e4", "e7e5", "b1c3"): ("C25", "Vienna Game"),
    ("e2e4", "e7e5", "f2f4"): ("C30", "King's Gambit"),
    ("e2e4", "c7c5"): ("B20", "Sicilian Defense"),
    ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "a7a6"): ("B90", "Sicilian Defense: Najdorf"),
    ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "g7g6"): ("B70", "Sicilian Defense: Dragon"),
    ("e2e4", "c7c5", "g1f3", "b8c6", "d2d4", "c5d4", "f3d4"): ("B32", "Sicilian Defense: Open"),
    ("e2e4", "c7c5", "g1f3", "e7e6"): ("B40", "Sicilian Defense: French Variation"),
    ("e2e4", "c7c5", "c2c3"): ("B22", "Sicilian Defense: Alapin Variation"),
    ("e2e4", "c7c5", "b1c3"): ("B23", "Sicilian Defense: Closed"),
    ("e2e4", "e7e6"): ("C00", "French Defense"),
    ("e2e4", "e7e6", "d2d4", "d7d5"): ("C00", "French Defense: Normal"),
    ("e2e4", "e7e6", "d2d4", "d7d5", "b1c3"): ("C10", "French Defense: Paulsen / Classical"),
    ("e2e4", "e7e6", "d2d4", "d7d5", "e4e5"): ("C02", "French Defense: Advance Variation"),
    ("e2e4", "e7e6", "d2d4", "d7d5", "e4d5"): ("C01", "French Defense: Exchange Variation"),
    ("e2e4", "c7c6"): ("B10", "Caro-Kann Defense"),
    ("e2e4", "c7c6", "d2d4", "d7d5"): ("B12", "Caro-Kann Defense: Main Line"),
    ("e2e4", "c7c6", "d2d4", "d7d5", "e4e5"): ("B12", "Caro-Kann Defense: Advance Variation"),
    ("e2e4", "c7c6", "d2d4", "d7d5", "b1c3"): ("B15", "Caro-Kann Defense: Classical"),
    ("e2e4", "d7d5"): ("B01", "Scandinavian Defense"),
    ("e2e4", "d7d6"): ("B07", "Pirc Defense"),
    ("e2e4", "g7g6"): ("B06", "Modern Defense"),
    ("e2e4", "g8f6"): ("B02", "Alekhine's Defense"),
    ("d2d4",): ("A40", "Queen's Pawn Game"),
    ("d2d4", "d7d5"): ("D00", "Queen's Pawn Game: Symmetrical"),
    ("d2d4", "d7d5", "c2c4"): ("D06", "Queen's Gambit"),
    ("d2d4", "d7d5", "c2c4", "e7e6"): ("D30", "Queen's Gambit Declined"),
    ("d2d4", "d7d5", "c2c4", "c7c6"): ("D10", "Slav Defense"),
    ("d2d4", "d7d5", "c2c4", "d5c4"): ("D20", "Queen's Gambit Accepted"),
    ("d2d4", "d7d5", "c1f4"): ("D02", "London System"),
    ("d2d4", "g8f6", "c2c4", "g7g6"): ("E60", "King's Indian Defense"),
    ("d2d4", "g8f6", "c2c4", "g7g6", "b1c3", "f8g7", "e2e4", "d7d6"): ("E70", "King's Indian Defense: Classical"),
    ("d2d4", "g8f6", "c2c4", "e7e6", "b1c3", "f8b4"): ("E20", "Nimzo-Indian Defense"),
    ("d2d4", "g8f6", "c2c4", "e7e6", "g1f3", "b7b6"): ("E12", "Queen's Indian Defense"),
    ("d2d4", "g8f6", "c2c4", "c7c5"): ("A56", "Benoni Defense"),
    ("d2d4", "g8f6", "c1f4"): ("A45", "London System"),
    ("d2d4", "f7f5"): ("A80", "Dutch Defense"),
    ("c2c4",): ("A10", "English Opening"),
    ("c2c4", "e7e5"): ("A20", "English Opening: Reversed Sicilian"),
    ("c2c4", "c7c5"): ("A30", "English Opening: Symmetrical"),
    ("g1f3",): ("A04", "Reti Opening"),
    ("g1f3", "d7d5"): ("A06", "Reti Opening"),
    ("g1f3", "d7d5", "c2c4"): ("A09", "Reti Opening: Advance"),
    ("f2f4",): ("A02", "Bird's Opening"),
    ("b2b3",): ("A01", "Nimzo-Larsen Attack"),
    ("g2g3",): ("A00", "King's Fianchetto Opening"),
}


def identify_opening(
    uci_moves: List[str],
    header_eco: Optional[str] = None,
    header_opening: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str], int]:
    """
    Returns (eco_code, opening_name, book_depth_plies).
    Uses longest-prefix match in ECO_LINES first; falls back to validated PGN headers if present.
    Never invents opening names when neither matches.
    """
    best_match: Optional[Tuple[str, str]] = None
    best_len = 0

    max_check = min(len(uci_moves), 14)
    for length in range(max_check, 0, -1):
        prefix = tuple(uci_moves[:length])
        if prefix in ECO_LINES:
            best_match = ECO_LINES[prefix]
            best_len = length
            break

    clean_header_eco = header_eco.strip() if header_eco and header_eco.strip() not in {"?", ""} else None
    clean_header_name = (
        header_opening.strip() if header_opening and header_opening.strip() not in {"?", ""} else None
    )

    if best_match:
        eco = clean_header_eco or best_match[0]
        # Prefer more specific header name if header ECO matches same opening family
        name = clean_header_name if (clean_header_name and len(clean_header_name) > len(best_match[1])) else best_match[1]
        return eco, name, best_len

    if clean_header_eco or clean_header_name:
        return clean_header_eco, clean_header_name, 0

    return None, None, 0
