import json
from pathlib import Path
from typing import Dict, List, Tuple

from .models import EQUIPMENT_LABELS, Exercise, INJURY_LABELS, LEVEL_MAP, UserProfile


def load_exercises(data_path: Path | None = None) -> List[Exercise]:
    """Load exercises from JSON file."""
    path = data_path or (Path(__file__).resolve().parent.parent / "data" / "exercises.json")
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [Exercise(**item) for item in raw]


def filter_exercises_with_report(
    exercises: List[Exercise],
    profile: UserProfile,
) -> Tuple[List[Exercise], List[Dict[str, str]]]:
    """Filter exercises deterministically and return (safe_exercises, eliminated_report)."""
    user_injuries = set(profile.injuries)
    allowed_equipment = set(profile.equipment) if profile.equipment else {"vucut_agirligi"}
    max_difficulty = LEVEL_MAP.get(profile.level, 1)

    safe_exercises: List[Exercise] = []
    eliminated: List[Dict[str, str]] = []

    for ex in exercises:
        reasons: List[str] = []
        matched_injuries = user_injuries.intersection(ex.contraindications)
        if matched_injuries:
            inj_names = ", ".join(INJURY_LABELS.get(i, i) for i in sorted(matched_injuries))
            reasons.append(f"Sakatlık kısıtı ({inj_names})")
        if ex.equipment not in allowed_equipment:
            eq_name = EQUIPMENT_LABELS.get(ex.equipment, ex.equipment)
            reasons.append(f"Ekipman mevcut değil ({eq_name})")
        if ex.difficulty > max_difficulty:
            reasons.append(f"Seviye üstü (Zorluk {ex.difficulty}/3)")

        if reasons:
            eliminated.append({
                "Egzersiz": ex.name,
                "Kas Grubu": ex.muscle_group,
                "Eleme Nedeni": " • ".join(reasons),
            })
        else:
            safe_exercises.append(ex)

    return safe_exercises, eliminated


def filter_exercises(exercises: List[Exercise], profile: UserProfile) -> List[Exercise]:
    """Deterministically exclude exercises that violate injury, equipment, or level constraints."""
    safe_exercises, _ = filter_exercises_with_report(exercises, profile)
    return safe_exercises
