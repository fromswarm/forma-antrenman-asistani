from collections import defaultdict
from typing import Dict, List, Tuple

from .biometrics import compute_biometrics
from .models import (
    DayPlan,
    MesocycleWeek,
    PrescribedExercise,
    RankedExercise,
    UserProfile,
    WeeklyPlan,
)


ALL_MUSCLES = ["gogus", "sirt", "omuz", "bacak", "kol", "karin"]

# Evidence-based prescriptions differentiated by goal & mechanic (compound vs isolation):
# Robinson et al. (2024) RIR meta-regression, Currier et al. (2023) BJSM load/rep, Singer et al. (2024) rest intervals
PRESCRIPTION_MATRIX: Dict[str, Dict[str, Tuple[int, str, int]]] = {
    "hipertrofi": {
        "compound": (3, "6-10 tekrar | %72-82 1RM | RIR 1-2", 120),
        "isolation": (3, "10-15 tekrar | %65-75 1RM | RIR 0-1", 90),
    },
    "kuvvet": {
        "compound": (4, "3-5 tekrar | %82-90 1RM | RIR 2-3", 180),
        "isolation": (3, "6-10 tekrar | %72-80 1RM | RIR 1-2", 120),
    },
    "yag_yakimi": {
        "compound": (3, "8-12 tekrar | %70-78 1RM | RIR 1-2", 90),
        "isolation": (3, "12-15 tekrar | %65-72 1RM | RIR 1-2", 60),
    },
    "dayaniklilik": {
        "compound": (3, "12-18 tekrar | %60-68 1RM | RIR 2", 60),
        "isolation": (3, "15-20 tekrar | %55-65 1RM | RIR 2", 60),
    },
}


# Time/control-based core & carry exercises that should NOT be prescribed with %1RM
SPECIAL_PRESCRIPTIONS: Dict[str, Tuple[int, str, int]] = {
    "ex_038": (3, "30-45 sn | İzometrik | RIR 2", 60),             # Plank
    "ex_050": (3, "30-40 sn (her kol) | Taşıma (Carry) | RIR 2", 60),  # Dumbbell Suitcase Carry
    "ex_039": (3, "10-12 tekrar (her taraf) | Kontrollü Tempo", 60),   # Dead Bug
    "ex_041": (3, "10-12 tekrar (her taraf) | Kontrollü Tempo", 60),   # Bird-Dog
}


def _prescribe_resistance(goal: str, mechanic: str, level: str, exercise_id: str = "") -> Tuple[int, str, int]:
    if exercise_id in SPECIAL_PRESCRIPTIONS:
        sets, reps, rest = SPECIAL_PRESCRIPTIONS[exercise_id]
        if level == "baslangic":
            sets = max(2, sets - 1)
        return sets, reps, rest
    goal_cfg = PRESCRIPTION_MATRIX.get(goal, PRESCRIPTION_MATRIX["hipertrofi"])
    mech_key = "compound" if mechanic == "compound" else "isolation"
    sets, reps, rest = goal_cfg[mech_key]
    if level == "baslangic":
        sets = max(2, sets - 1)
    return sets, reps, rest


def _select_split(days_per_week: int) -> Tuple[str, List[Tuple[str, List[str]]]]:
    if days_per_week <= 3:
        templates = [
            (f"{i + 1}. Gün — Tüm Vücut (Full Body)", ALL_MUSCLES)
            for i in range(days_per_week)
        ]
        return "Tüm Vücut (Full Body)", templates

    if days_per_week == 4:
        return "Üst / Alt Vücut (Upper / Lower)", [
            ("1. Gün — Üst Vücut A", ["gogus", "sirt", "omuz", "kol"]),
            ("2. Gün — Alt Vücut & Merkez A", ["bacak", "karin"]),
            ("3. Gün — Üst Vücut B", ["gogus", "sirt", "omuz", "kol"]),
            ("4. Gün — Alt Vücut & Merkez B", ["bacak", "karin"]),
        ]

    base_5 = [
        ("1. Gün — İtiş (Göğüs / Omuz / Kol)", ["gogus", "omuz", "kol"]),
        ("2. Gün — Çekiş (Sırt / Kol)", ["sirt", "kol"]),
        ("3. Gün — Bacak & Merkez", ["bacak", "karin"]),
        ("4. Gün — Üst Vücut Dengesi", ["gogus", "sirt", "omuz"]),
        ("5. Gün — Alt Vücut & Merkez", ["bacak", "karin"]),
    ]
    if days_per_week == 5:
        return "İtiş / Çekiş / Bacak + Üst/Alt", base_5
    return "İtiş / Çekiş / Bacak (6 Gün)", base_5 + [
        ("6. Gün — Tamamlayıcı İtiş/Çekiş", ["gogus", "sirt", "omuz", "karin"])
    ]


def _max_exercises_for_duration(session_minutes: int) -> int:
    if session_minutes <= 35:
        return 4
    if session_minutes <= 50:
        return 5
    if session_minutes <= 70:
        return 6
    return 7


def _cardio_prescription(goal: str, level: str, zone2_hr_range: str) -> str:
    if goal in ("yag_yakimi", "dayaniklilik"):
        dur = "20-25 dk" if level == "baslangic" else "25-35 dk"
        return f"{dur} | Zone 2 ({zone2_hr_range})"
    return f"15-20 dk | Zone 2 Toparlanma ({zone2_hr_range})"


def build_4week_mesocycle(base_total_sets: int, zone2_hr_range: str) -> List[MesocycleWeek]:
    """Generate a 4-week progressive overload + Week 4 deload mesocycle."""
    w1 = max(1, base_total_sets)
    w2 = max(1, int(round(w1 * 1.10)))
    w3 = max(1, int(round(w1 * 1.20)))
    w4 = max(1, int(round(w1 * 0.60)))
    return [
        MesocycleWeek(
            week_number=1,
            phase_name="1. Hafta — Temel Uyum (Baz)",
            volume_multiplier=1.00,
            total_resistance_sets=w1,
            rir_target="RIR 2–3",
            progression_rule="Teknik oturma ve baz ağırlıkların belirlenmesi.",
            cardio_adjustment=f"Standart süre | Zone 2 ({zone2_hr_range})",
        ),
        MesocycleWeek(
            week_number=2,
            phase_name="2. Hafta — Kademeli Yükleme",
            volume_multiplier=1.10,
            total_resistance_sets=w2,
            rir_target="RIR 2",
            progression_rule="Bileşik hareketlerde +%2.5 ağırlık veya +1–2 tekrar.",
            cardio_adjustment=f"+5 dk süre artışı | Zone 2 ({zone2_hr_range})",
        ),
        MesocycleWeek(
            week_number=3,
            phase_name="3. Hafta — Zirve Yükleme (Peak)",
            volume_multiplier=1.20,
            total_resistance_sets=w3,
            rir_target="RIR 1",
            progression_rule="Ana kas gruplarında +1 çalışma seti ve zirve yoğunluk.",
            cardio_adjustment=f"+5 dk süre veya +%1 eğim | Zone 2 ({zone2_hr_range})",
        ),
        MesocycleWeek(
            week_number=4,
            phase_name="4. Hafta — Aktif Toparlanma (Deload)",
            volume_multiplier=0.60,
            total_resistance_sets=w4,
            rir_target="RIR 3–4",
            progression_rule="Yorgunluk atımı için set hacmi -%40 azaltılır, ağırlıklar korunur.",
            cardio_adjustment=f"Hafif toparlanma (-%30 süre) | Zone 2 ({zone2_hr_range})",
        ),
    ]


def build_weekly_plan(
    profile: UserProfile,
    ranked_exercises: List[RankedExercise],
    ahp_weights: Dict[str, float],
    ahp_cr: float,
) -> WeeklyPlan:
    """Construct a balanced weekly workout plan with biometrics-driven cardio integration."""
    biometrics = compute_biometrics(profile)
    split_name, day_templates = _select_split(profile.days_per_week)
    max_ex_per_day = _max_exercises_for_duration(profile.session_minutes)

    by_muscle: Dict[str, List[RankedExercise]] = defaultdict(list)
    for item in ranked_exercises:
        by_muscle[item.exercise.muscle_group].append(item)

    muscle_usage_count: Dict[str, int] = defaultdict(int)
    muscle_set_totals: Dict[str, int] = {m: 0 for m in ALL_MUSCLES}
    muscle_frequency: Dict[str, int] = {m: 0 for m in ALL_MUSCLES + ["kardiyo"]}
    cardio_candidates = by_muscle.get("kardiyo", [])
    cardio_sessions_left = min(biometrics.recommended_cardio_sessions, len(day_templates))
    cardio_usage = 0
    days: List[DayPlan] = []

    for idx, (title, target_muscles) in enumerate(day_templates, start=1):
        day_exercises: List[PrescribedExercise] = []
        used_ids_today: set[str] = set()
        used_sub_muscles_today: set[str] = set()

        is_push_day = "İtiş" in title and "Çekiş" not in title
        is_pull_day = "Çekiş" in title and "İtiş" not in title

        def _eligible_candidates(muscle: str) -> List[RankedExercise]:
            cands = by_muscle.get(muscle, [])
            if muscle == "kol":
                if is_push_day:
                    triceps_only = [c for c in cands if c.exercise.sub_muscle.startswith("triceps")]
                    if triceps_only:
                        cands = triceps_only
                elif is_pull_day:
                    biceps_only = [c for c in cands if c.exercise.sub_muscle.startswith("biceps")]
                    if biceps_only:
                        cands = biceps_only
            return cands

        include_cardio_today = cardio_sessions_left > 0 and len(cardio_candidates) > 0
        resistance_cap = max(3, max_ex_per_day - (1 if include_cardio_today else 0))

        # First pass: 1 top exercise per target muscle (no duplicate IDs or duplicate sub-muscles)
        for muscle in target_muscles:
            if len(day_exercises) >= resistance_cap:
                break
            candidates = _eligible_candidates(muscle)
            if not candidates:
                continue
            start_offset = muscle_usage_count[muscle] % len(candidates)
            rotated = candidates[start_offset:] + candidates[:start_offset]
            chosen = next(
                (
                    c for c in rotated
                    if c.exercise.id not in used_ids_today
                    and (not c.exercise.sub_muscle or c.exercise.sub_muscle not in used_sub_muscles_today)
                ),
                None,
            )
            if chosen is None:
                continue
            muscle_usage_count[muscle] += 1
            used_ids_today.add(chosen.exercise.id)
            if chosen.exercise.sub_muscle:
                used_sub_muscles_today.add(chosen.exercise.sub_muscle)

            sets, reps, rest_sec = _prescribe_resistance(
                profile.goal, chosen.exercise.mechanic, profile.level, chosen.exercise.id
            )
            day_exercises.append(
                PrescribedExercise(
                    exercise=chosen.exercise,
                    topsis_score=chosen.topsis_score,
                    sets=sets,
                    reps=reps,
                    rest_seconds=rest_sec,
                )
            )
            muscle_set_totals[muscle] += sets

        # Second pass: fill remaining capacity ONLY with a different sub-muscle region (never same sub-muscle twice)
        if len(day_exercises) < resistance_cap:
            for muscle in target_muscles:
                if len(day_exercises) >= resistance_cap:
                    break
                for cand in _eligible_candidates(muscle):
                    if cand.exercise.id in used_ids_today:
                        continue
                    if cand.exercise.sub_muscle and cand.exercise.sub_muscle in used_sub_muscles_today:
                        continue
                    used_ids_today.add(cand.exercise.id)
                    if cand.exercise.sub_muscle:
                        used_sub_muscles_today.add(cand.exercise.sub_muscle)
                    sets, reps, rest_sec = _prescribe_resistance(
                        profile.goal, cand.exercise.mechanic, profile.level, cand.exercise.id
                    )
                    day_exercises.append(
                        PrescribedExercise(
                            exercise=cand.exercise,
                            topsis_score=cand.topsis_score,
                            sets=sets,
                            reps=reps,
                            rest_seconds=rest_sec,
                        )
                    )
                    muscle_set_totals[muscle] += sets
                    break

        # Append evidence-based cardio finisher when scheduled OR when user has only cardio equipment (prevent empty day)
        needs_cardio = include_cardio_today or (len(day_exercises) == 0 and len(cardio_candidates) > 0)
        if needs_cardio:
            avail_cardio = [c for c in cardio_candidates if c.exercise.id not in used_ids_today]
            if avail_cardio:
                chosen_cardio = avail_cardio[cardio_usage % len(avail_cardio)]
                cardio_usage += 1
                if cardio_sessions_left > 0:
                    cardio_sessions_left -= 1
                used_ids_today.add(chosen_cardio.exercise.id)
                day_exercises.append(
                    PrescribedExercise(
                        exercise=chosen_cardio.exercise,
                        topsis_score=chosen_cardio.topsis_score,
                        sets=1,
                        reps=_cardio_prescription(profile.goal, profile.level, biometrics.zone2_hr_range),
                        rest_seconds=0,
                    )
                )

        worked_today = {item.exercise.muscle_group for item in day_exercises}
        for m in worked_today:
            if m in muscle_frequency:
                muscle_frequency[m] += 1

        days.append(
            DayPlan(
                day_number=idx,
                day_title=title,
                focus_muscles=target_muscles,
                exercises=day_exercises,
            )
        )

    total_base_sets = sum(muscle_set_totals.values())
    mesocycle = build_4week_mesocycle(total_base_sets, biometrics.zone2_hr_range)

    return WeeklyPlan(
        profile=profile,
        ahp_weights=ahp_weights,
        ahp_cr=ahp_cr,
        split_name=split_name,
        days=days,
        muscle_set_totals=muscle_set_totals,
        muscle_frequency=muscle_frequency,
        biometrics=biometrics,
        mesocycle=mesocycle,
    )


def find_swap_alternatives(
    current_item: PrescribedExercise,
    ranked_exercises: List[RankedExercise],
    exclude_ids: set[str],
    other_day_sub_muscles: set[str] | None = None,
) -> List[Tuple[RankedExercise, float, str]]:
    """Rank safe alternative exercises by similarity, excluding exercises already in the day
    and avoiding duplicate sub-muscle regions already targeted by other exercises that day."""
    cur = current_item.exercise
    cur_sec = set(cur.secondary_muscles)
    blocked_subs = other_day_sub_muscles or set()
    scored: List[Tuple[RankedExercise, float, str]] = []

    for cand in ranked_exercises:
        ex = cand.exercise
        if ex.id == cur.id or ex.id in exclude_ids:
            continue
        # Avoid suggesting a sub-muscle region already targeted by another exercise on the same day
        if ex.sub_muscle and ex.sub_muscle in blocked_subs:
            continue

        same_muscle = ex.muscle_group == cur.muscle_group
        same_sub = bool(cur.sub_muscle and ex.sub_muscle == cur.sub_muscle)
        same_mech = ex.mechanic == cur.mechanic
        sec_overlap = (
            len(cur_sec & set(ex.secondary_muscles)) / max(1, len(cur_sec | set(ex.secondary_muscles)))
            if (cur_sec or ex.secondary_muscles)
            else 0.0
        )

        sim = (
            (0.45 if same_muscle else 0.0)
            + (0.20 if same_sub else 0.0)
            + (0.15 if same_mech else 0.0)
            + (0.15 * cand.topsis_score)
            + (0.05 * sec_overlap)
        )

        if same_sub and same_mech:
            tag = "Birebir Bölge · En Yakın"
        elif same_sub:
            tag = "Aynı Alt Bölge"
        elif same_muscle and same_mech:
            tag = "Aynı Kas · Farklı Alt Bölge"
        elif same_muscle:
            tag = "Aynı Kas Grubu"
        else:
            tag = "Diğer Güvenli Hareket"

        scored.append((cand, round(sim, 4), tag))

    scored.sort(key=lambda t: (t[1], t[0].topsis_score), reverse=True)
    return scored


def swap_exercise_in_plan(
    plan: WeeklyPlan,
    day_index: int,
    exercise_index: int,
    replacement: RankedExercise,
    rag_explainer=None,
) -> WeeklyPlan:
    """Replace an exercise in the weekly plan and recalculate prescriptions, RAG, totals, and mesocycle."""
    day = plan.days[day_index]
    ex = replacement.exercise
    zone2 = plan.biometrics.zone2_hr_range if plan.biometrics else "115–134 bpm"

    if ex.mechanic == "cardio":
        new_item = PrescribedExercise(
            exercise=ex,
            topsis_score=replacement.topsis_score,
            sets=1,
            reps=_cardio_prescription(plan.profile.goal, plan.profile.level, zone2),
            rest_seconds=0,
        )
    else:
        sets, reps, rest_sec = _prescribe_resistance(plan.profile.goal, ex.mechanic, plan.profile.level, ex.id)
        new_item = PrescribedExercise(
            exercise=ex,
            topsis_score=replacement.topsis_score,
            sets=sets,
            reps=reps,
            rest_seconds=rest_sec,
        )

    day.exercises[exercise_index] = new_item

    # Recompute weekly totals, frequencies, and 4-week mesocycle
    muscle_set_totals: Dict[str, int] = {m: 0 for m in ALL_MUSCLES}
    muscle_frequency: Dict[str, int] = {m: 0 for m in ALL_MUSCLES + ["kardiyo"]}
    for d in plan.days:
        worked = set()
        for item in d.exercises:
            mg = item.exercise.muscle_group
            worked.add(mg)
            if mg in muscle_set_totals:
                muscle_set_totals[mg] += item.sets
        for mg in worked:
            if mg in muscle_frequency:
                muscle_frequency[mg] += 1

    plan.muscle_set_totals = muscle_set_totals
    plan.muscle_frequency = muscle_frequency
    plan.mesocycle = build_4week_mesocycle(sum(muscle_set_totals.values()), zone2)

    if rag_explainer is not None:
        query = rag_explainer._build_query(new_item, plan.profile)
        snippets = rag_explainer.retrieve(query, top_k=2)
        new_item.sources = [s["source"] for s in snippets]
        new_item.explanation = rag_explainer._offline_explanation(new_item, plan.profile, snippets)

    return plan
