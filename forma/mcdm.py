from typing import Dict, List, Tuple
import numpy as np

from .models import Exercise, LEVEL_MAP, RankedExercise, UserProfile


CRITERIA_NAMES = ["goal_fit", "compound_bonus", "level_match", "joint_safety"]
# Random Index for n=4 in Saaty AHP
RI_4 = 0.90

GOAL_TO_SCORE_KEY = {
    "hipertrofi": "hypertrophy",
    "kuvvet": "strength",
    "yag_yakimi": "fat_loss",
    "dayaniklilik": "endurance",
}


def build_ahp_matrix(profile: UserProfile) -> np.ndarray:
    """Build a consistent 4x4 Saaty pairwise comparison matrix for the user profile."""
    has_injury = len(profile.injuries) > 0
    is_beginner = profile.level == "baslangic"

    if has_injury or is_beginner:
        # Prioritize joint_safety and goal_fit
        # Order: [goal_fit, compound_bonus, level_match, joint_safety]
        matrix = np.array([
            [1.0,   3.0,   2.0,   0.5],
            [1/3,   1.0,   0.5,   1/4],
            [0.5,   2.0,   1.0,   1/3],
            [2.0,   4.0,   3.0,   1.0],
        ], dtype=float)
    elif profile.goal == "kuvvet":
        # Prioritize goal_fit and compound_bonus
        matrix = np.array([
            [1.0,   2.0,   4.0,   3.0],
            [0.5,   1.0,   3.0,   2.0],
            [0.25,  1/3,   1.0,   0.5],
            [1/3,   0.5,   2.0,   1.0],
        ], dtype=float)
    else:
        # Balanced hypertrophy / fat_loss / endurance
        matrix = np.array([
            [1.0,   2.0,   3.0,   2.0],
            [0.5,   1.0,   2.0,   1.0],
            [1/3,   0.5,   1.0,   0.5],
            [0.5,   1.0,   2.0,   1.0],
        ], dtype=float)
    return matrix


def compute_ahp_weights(profile: UserProfile) -> Tuple[Dict[str, float], float]:
    """Compute AHP priority weights via principal eigenvector and return (weights_dict, CR)."""
    matrix = build_ahp_matrix(profile)
    n = matrix.shape[0]
    eigenvalues, eigenvectors = np.linalg.eig(matrix)
    max_idx = int(np.argmax(eigenvalues.real))
    lambda_max = float(eigenvalues[max_idx].real)
    principal_vec = np.abs(eigenvectors[:, max_idx].real)
    weights_arr = principal_vec / np.sum(principal_vec)

    ci = (lambda_max - n) / (n - 1)
    cr = float(ci / RI_4) if n == 4 else 0.0
    weights = {name: round(float(w), 4) for name, w in zip(CRITERIA_NAMES, weights_arr)}
    return weights, round(cr, 4)


def _extract_criteria(ex: Exercise, profile: UserProfile) -> Dict[str, float]:
    score_key = GOAL_TO_SCORE_KEY.get(profile.goal, "hypertrophy")
    goal_fit = float(ex.scores.get(score_key, 5.0))
    if ex.mechanic == "compound":
        compound_bonus = 9.0
    elif ex.mechanic == "cardio":
        compound_bonus = 9.0 if profile.goal in ("yag_yakimi", "dayaniklilik") else 6.0
    else:
        compound_bonus = 5.0

    user_lvl = LEVEL_MAP.get(profile.level, 1)
    diff_gap = abs(user_lvl - ex.difficulty)
    level_match = 10.0 if diff_gap == 0 else (7.0 if diff_gap == 1 else 4.0)

    joint_stress = float(ex.scores.get("joint_stress", 5.0))
    return {
        "goal_fit": goal_fit,
        "compound_bonus": compound_bonus,
        "level_match": level_match,
        "joint_safety": joint_stress,
    }


def rank_exercises_topsis(
    exercises: List[Exercise],
    profile: UserProfile,
    weights: Dict[str, float],
) -> List[RankedExercise]:
    """Rank filtered exercises using TOPSIS (goal_fit, compound_bonus, level_match = benefit; joint_safety = cost)."""
    if not exercises:
        return []

    raw_criteria = [_extract_criteria(ex, profile) for ex in exercises]
    if len(exercises) == 1:
        return [RankedExercise(exercise=exercises[0], topsis_score=1.0, criteria_values=raw_criteria[0])]

    decision_matrix = np.array(
        [[row[c] for c in CRITERIA_NAMES] for row in raw_criteria],
        dtype=float,
    )

    # Vector normalization
    norms = np.linalg.norm(decision_matrix, axis=0)
    norms[norms == 0] = 1.0
    norm_matrix = decision_matrix / norms

    w_vec = np.array([weights[c] for c in CRITERIA_NAMES], dtype=float)
    weighted_matrix = norm_matrix * w_vec

    # Benefit criteria: 0, 1, 2 (max); Cost criterion: 3 (min)
    ideal_best = np.array([
        np.max(weighted_matrix[:, 0]),
        np.max(weighted_matrix[:, 1]),
        np.max(weighted_matrix[:, 2]),
        np.min(weighted_matrix[:, 3]),
    ])
    ideal_worst = np.array([
        np.min(weighted_matrix[:, 0]),
        np.min(weighted_matrix[:, 1]),
        np.min(weighted_matrix[:, 2]),
        np.max(weighted_matrix[:, 3]),
    ])

    dist_best = np.linalg.norm(weighted_matrix - ideal_best, axis=1)
    dist_worst = np.linalg.norm(weighted_matrix - ideal_worst, axis=1)
    denom = dist_best + dist_worst
    scores = np.where(denom == 0, 0.5, dist_worst / denom)

    ranked = [
        RankedExercise(
            exercise=ex,
            topsis_score=round(float(sc), 4),
            criteria_values=crit,
        )
        for ex, sc, crit in zip(exercises, scores, raw_criteria)
    ]
    ranked.sort(key=lambda r: r.topsis_score, reverse=True)
    return ranked
