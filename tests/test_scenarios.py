import pytest

from forma.biometrics import compute_biometrics
from forma.filters import filter_exercises, load_exercises
from forma.mcdm import compute_ahp_weights, rank_exercises_topsis
from forma.models import LEVEL_MAP, UserProfile
from forma.planner import build_weekly_plan, find_swap_alternatives, swap_exercise_in_plan
from forma.rag import RagExplainer
from forma.storage import (
    delete_named_profile,
    load_store,
    reset_last_profile,
    save_active_state,
    save_named_profile,
)


SCENARIOS = [
    UserProfile("hipertrofi", "baslangic", 3, 45, ["vucut_agirligi"], []),
    UserProfile("hipertrofi", "orta", 4, 60, ["dambil", "makine_kablo", "kardiyo_ekipmani"], ["diz"]),
    UserProfile("kuvvet", "ileri", 4, 75, ["halter", "dambil", "makine_kablo"], []),
    UserProfile("yag_yakimi", "baslangic", 3, 35, ["vucut_agirligi", "direnc_bandi"], ["bel"]),
    UserProfile("dayaniklilik", "orta", 3, 45, ["direnc_bandi", "kardiyo_ekipmani"], ["omuz"]),
    UserProfile("hipertrofi", "orta", 5, 60, ["dambil", "halter", "makine_kablo"], ["bilek"]),
    UserProfile("kuvvet", "orta", 3, 60, ["halter", "dambil"], ["diz", "bel"]),
    UserProfile("yag_yakimi", "ileri", 6, 50, ["vucut_agirligi", "dambil", "kardiyo_ekipmani"], []),
    UserProfile("dayaniklilik", "baslangic", 2, 30, ["vucut_agirligi"], ["diz", "omuz"]),
    UserProfile("hipertrofi", "ileri", 4, 75, ["makine_kablo", "dambil"], ["bel", "bilek"]),
    UserProfile("kuvvet", "baslangic", 3, 45, ["dambil"], []),
    UserProfile("yag_yakimi", "orta", 4, 45, ["makine_kablo", "direnc_bandi", "kardiyo_ekipmani"], ["omuz", "diz"]),
    UserProfile("dayaniklilik", "ileri", 5, 60, ["vucut_agirligi", "dambil", "direnc_bandi"], []),
    UserProfile("hipertrofi", "baslangic", 2, 40, ["direnc_bandi", "dambil"], ["bel"]),
    UserProfile("kuvvet", "ileri", 5, 80, ["halter", "dambil", "makine_kablo"], ["bilek"]),
]


@pytest.mark.parametrize("profile", SCENARIOS)
def test_15_scenarios_compliance_and_rag(profile: UserProfile):
    exercises = load_exercises()
    safe = filter_exercises(exercises, profile)
    assert len(safe) > 0, "Uygun egzersiz havuzu boş olmamalı."

    weights, cr = compute_ahp_weights(profile)
    assert cr < 0.10, f"AHP tutarlılık oranı < 0.10 olmalı, elde edilen: {cr}"
    assert abs(sum(weights.values()) - 1.0) < 1e-2

    ranked = rank_exercises_topsis(safe, profile, weights)
    plan = build_weekly_plan(profile, ranked, weights, cr)

    rag = RagExplainer()
    plan = rag.enrich_plan_with_explanations(plan)

    assert len(plan.days) == profile.days_per_week
    assert plan.biometrics is not None
    allowed_eq = set(profile.equipment) if profile.equipment else {"vucut_agirligi"}
    max_diff = LEVEL_MAP[profile.level]
    injuries = set(profile.injuries)

    for day in plan.days:
        assert len(day.exercises) > 0, f"{day.day_title} boş olmamalı."
        day_ids = [item.exercise.id for item in day.exercises]
        assert len(day_ids) == len(set(day_ids)), f"{day.day_title} içinde tekrarlayan hareket var!"
        day_subs = [item.exercise.sub_muscle for item in day.exercises if item.exercise.sub_muscle]
        assert len(day_subs) == len(set(day_subs)), (
            f"{day.day_title} içinde aynı alt kas bölgesini hedefleyen 2 hareket var: {day_subs}"
        )
        for item in day.exercises:
            assert not injuries.intersection(item.exercise.contraindications), (
                f"Sakatlık kısıtı ihlali: {item.exercise.name}"
            )
            assert item.exercise.equipment in allowed_eq, (
                f"Ekipman kısıtı ihlali: {item.exercise.name}"
            )
            assert item.exercise.difficulty <= max_diff, (
                f"Seviye kısıtı ihlali: {item.exercise.name}"
            )
            assert len(item.explanation) > 20
            assert len(item.sources) >= 1


def test_biometrics_katch_mcardle_and_deficit_cap():
    profile = UserProfile(
        goal="yag_yakimi",
        level="orta",
        days_per_week=4,
        session_minutes=60,
        equipment=["dambil", "kardiyo_ekipmani"],
        injuries=["diz"],
        gender="erkek",
        age=24,
        height_cm=178.0,
        weight_kg=86.0,
        body_fat_pct=22.0,
        target_body_fat_pct=15.0,
        activity_level="hafif",
    )
    bio = compute_biometrics(profile)
    assert "Katch-McArdle" in bio.bmr_formula
    assert not bio.body_fat_estimated
    # Murphy & Koehler (2022) deficit cap: >= -500 kcal/day
    assert -500 <= bio.daily_delta_kcal <= -300
    assert bio.weekly_target_kcal == bio.daily_target_kcal * 7
    assert bio.estimated_weeks_to_goal is not None and bio.estimated_weeks_to_goal > 0
    assert bio.recommended_cardio_sessions == 3
    # Tanaka (2001): 208 - 0.7 * 24 = 191.2 -> 191 bpm
    assert bio.max_hr_bpm == 191
    assert "bpm" in bio.zone2_hr_range


def test_4week_mesocycle_progressive_overload_and_deload():
    profile = UserProfile("hipertrofi", "orta", 4, 60, ["dambil", "makine_kablo"], [], age=25)
    exercises = load_exercises()
    safe = filter_exercises(exercises, profile)
    weights, cr = compute_ahp_weights(profile)
    ranked = rank_exercises_topsis(safe, profile, weights)
    plan = build_weekly_plan(profile, ranked, weights, cr)

    assert len(plan.mesocycle) == 4
    w1, w2, w3, w4 = plan.mesocycle
    assert w1.total_resistance_sets < w2.total_resistance_sets < w3.total_resistance_sets
    assert w4.total_resistance_sets < w1.total_resistance_sets  # Week 4 deload drop


def test_biometrics_mifflin_st_jeor_female_hypertrophy():
    profile = UserProfile(
        goal="hipertrofi",
        level="orta",
        days_per_week=4,
        session_minutes=60,
        equipment=["dambil", "makine_kablo"],
        gender="kadin",
        age=22,
        height_cm=166.0,
        weight_kg=57.0,
        body_fat_pct=None,
        activity_level="orta",
    )
    bio = compute_biometrics(profile)
    assert "Mifflin-St Jeor" in bio.bmr_formula
    assert bio.body_fat_estimated
    # Slater et al. (2019) controlled lean bulk surplus
    assert 200 <= bio.daily_delta_kcal <= 350
    assert bio.protein_g >= int(round(57.0 * 1.6))


def test_local_profile_storage_persistence(tmp_path):
    store_file = tmp_path / "user_profiles.json"
    sample_cfg = {"goal": "hipertrofi", "days": 4, "weight": 78.0}

    assert load_store(store_file)["last_profile"] is None

    save_active_state(sample_cfg, swaps={"0:1": "ex_005"}, active_name=None, store_path=store_file)
    loaded = load_store(store_file)
    assert loaded["last_profile"]["weight"] == 78.0
    assert loaded["last_swaps"] == {"0:1": "ex_005"}

    save_named_profile("Kendi Programım", {**sample_cfg, "days": 5}, swaps={"0:1": "ex_005"}, store_path=store_file)
    loaded = load_store(store_file)
    assert loaded["active_profile_name"] == "Kendi Programım"
    assert loaded["saved_profiles"]["Kendi Programım"]["_swaps"] == {"0:1": "ex_005"}

    # Auto-sync swap into active named profile
    save_active_state({**sample_cfg, "days": 5}, swaps={"0:1": "ex_007"}, active_name="Kendi Programım", store_path=store_file)
    assert load_store(store_file)["saved_profiles"]["Kendi Programım"]["_swaps"] == {"0:1": "ex_007"}

    delete_named_profile("Kendi Programım", store_file)
    assert "Kendi Programım" not in load_store(store_file)["saved_profiles"]
    assert load_store(store_file)["active_profile_name"] is None

    reset_last_profile(store_file)
    assert load_store(store_file)["last_profile"] is None
    assert load_store(store_file)["last_swaps"] == {}


def test_exercise_swap_ranking_and_plan_update():
    profile = UserProfile(
        "hipertrofi",
        "orta",
        4,
        60,
        ["dambil", "halter", "makine_kablo", "kardiyo_ekipmani"],
        [],
    )
    exercises = load_exercises()
    safe = filter_exercises(exercises, profile)
    weights, cr = compute_ahp_weights(profile)
    ranked = rank_exercises_topsis(safe, profile, weights)
    plan = build_weekly_plan(profile, ranked, weights, cr)
    rag = RagExplainer()
    plan = rag.enrich_plan_with_explanations(plan)

    day0 = plan.days[0]
    target_item = day0.exercises[0]
    existing_ids = {i.exercise.id for i in day0.exercises} - {target_item.exercise.id}
    other_subs = {i.exercise.sub_muscle for i in day0.exercises[1:] if i.exercise.sub_muscle}
    alts = find_swap_alternatives(
        target_item, ranked, exclude_ids=existing_ids, other_day_sub_muscles=other_subs
    )

    assert len(alts) > 0
    # Ensure no exercise already in that day and no conflicting sub-muscle appears in alternatives
    for cand, _sim, _tag in alts:
        assert cand.exercise.id not in existing_ids
        assert cand.exercise.id != target_item.exercise.id
        assert cand.exercise.sub_muscle not in other_subs

    best_cand, best_sim, best_tag = alts[0]
    assert best_cand.exercise.muscle_group == target_item.exercise.muscle_group
    assert best_tag in (
        "Birebir Bölge · En Yakın",
        "Aynı Alt Bölge",
        "Aynı Kas · Farklı Alt Bölge",
        "Aynı Kas Grubu",
    )

    updated_plan = swap_exercise_in_plan(plan, 0, 0, best_cand, rag_explainer=rag)
    assert updated_plan.days[0].exercises[0].exercise.id == best_cand.exercise.id
    assert len(updated_plan.days[0].exercises[0].explanation) > 20
    assert len(updated_plan.days[0].exercises[0].sources) >= 1
