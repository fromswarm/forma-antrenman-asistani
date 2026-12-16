from typing import Optional

from .models import BiometricReport, UserProfile


ACTIVITY_MULTIPLIERS = {
    "sedanter": 1.20,
    "hafif": 1.35,
    "orta": 1.50,
    "yuksek": 1.68,
}


def _bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return "Zayıf (<18.5)"
    if bmi < 25.0:
        return "Normal (18.5–24.9)"
    if bmi < 30.0:
        return "Fazla Kilolu (25.0–29.9)"
    return "Obezite (≥30.0)"


def compute_biometrics(profile: UserProfile) -> BiometricReport:
    """Compute BMI, body composition, BMR (Katch-McArdle or Mifflin-St Jeor), TDEE, and weekly calorie/macro plan."""
    h_m = max(profile.height_cm / 100.0, 1.0)
    w = max(profile.weight_kg, 35.0)
    bmi = round(w / (h_m * h_m), 1)
    bmi_cat = _bmi_category(bmi)

    is_male = profile.gender == "erkek"

    if profile.body_fat_pct is not None and profile.body_fat_pct > 0:
        bf_pct = float(profile.body_fat_pct)
        bf_estimated = False
    else:
        # Deurenberg et al. (1991) estimation from BMI, age, sex
        sex_val = 1.0 if is_male else 0.0
        est = (1.20 * bmi) + (0.23 * profile.age) - (10.8 * sex_val) - 5.4
        min_bf = 8.0 if is_male else 16.0
        max_bf = 45.0
        bf_pct = round(max(min_bf, min(max_bf, est)), 1)
        bf_estimated = True

    fat_mass = round(w * (bf_pct / 100.0), 1)
    lbm = round(w - fat_mass, 1)

    # BMR: Katch-McArdle when user provided body fat %, else Mifflin-St Jeor (1990)
    if not bf_estimated:
        bmr = 370.0 + (21.6 * lbm)
        bmr_formula = "Katch-McArdle (Yağsız Kütle Tabanlı)"
    else:
        bmr = (10.0 * w) + (6.25 * profile.height_cm) - (5.0 * profile.age) + (5.0 if is_male else -161.0)
        bmr_formula = "Mifflin-St Jeor (1990)"

    bmr_int = int(round(bmr))

    # TDEE = BMR * daily lifestyle multiplier + averaged daily workout expenditure
    base_mult = ACTIVITY_MULTIPLIERS.get(profile.activity_level, 1.35)
    # ~5.5 kcal/min average for resistance/cardio mixed session, averaged over 7 days
    daily_workout_kcal = (profile.days_per_week * profile.session_minutes * 5.5) / 7.0
    tdee_int = int(round(bmr * base_mult + daily_workout_kcal))

    # Determine caloric strategy from goal + target body fat %
    target_bf = profile.target_body_fat_pct
    wants_fat_loss = (
        profile.goal == "yag_yakimi"
        or (target_bf is not None and target_bf < bf_pct - 1.0)
    )
    wants_surplus = (
        profile.goal == "hipertrofi"
        and not (target_bf is not None and target_bf < bf_pct - 1.0)
    )

    if wants_fat_loss:
        # Murphy & Koehler (2022): cap deficit <= ~500 kcal/day to protect lean body mass
        raw_deficit = int(round(tdee_int * 0.18))
        delta = -min(500, max(300, raw_deficit))
        strategy = "Kontrollü Yağ Yakımı Açığı (Kas Koruyucu)"
        protein_per_kg = 2.1  # Jäger et al. (2017) ISSN deficit range
        cardio_sessions = 3 if profile.days_per_week >= 4 else 2
        sci_note = (
            "Murphy & Koehler (2022) meta-regresyonuna göre günlük ~500 kcal altındaki kontrollü açık "
            "ve Jäger et al. (2017) ISSN kılavuzuna göre yüksek protein (2.1 g/kg) yağsız kas kütlesini korur."
        )
    elif wants_surplus:
        # Slater et al. (2019): modest +10% surplus (+220–350 kcal/day) minimizes excess fat gain
        raw_surplus = int(round(tdee_int * 0.10))
        delta = min(350, max(200, raw_surplus))
        strategy = "Ölçülü Hipertrofi Kalori Fazlası (Lean Bulk)"
        protein_per_kg = 1.8  # Morton et al. (2018) >= 1.6 g/kg
        cardio_sessions = 1
        sci_note = (
            "Slater et al. (2019) derlemesine göre %5–15 aralığındaki ölçülü kalori fazlası (+200–350 kcal/gün) "
            "ve Morton et al. (2018) eşiği üzerindeki protein (1.8 g/kg) yağlanmayı sınırlayarak kas kazanımını optimize eder."
        )
    elif profile.goal == "dayaniklilik":
        delta = 0
        strategy = "Performans & Dayanıklılık Enerji Dengesi"
        protein_per_kg = 1.6
        cardio_sessions = 3 if profile.days_per_week >= 4 else 2
        sci_note = (
            "Aerobik kapasite ve kas dayanıklılığı için bakım kalorisiyle yeterli glikojen (karbonhidrat) "
            "desteği ve Zone 2 kardiyo seansları önerilir (Achten et al., 2003; Gagnon et al., 2021)."
        )
    else:
        # Kuvvet / Rekompozisyon (Barakat et al., 2020)
        delta = 0
        strategy = "Kuvvet & Vücut Rekompozisyonu (Bakım Kalorisi)"
        protein_per_kg = 1.9
        cardio_sessions = 1
        sci_note = (
            "Barakat et al. (2020) çalışmasına göre yüksek protein (1.9 g/kg) ve kademeli direnç yüklemesiyle "
            "bakım kalorisinde eş zamanlı güç artışı ve vücut rekompozisyonu sağlanabilir."
        )

    min_safe_kcal = 1500 if is_male else 1250
    daily_target = max(min_safe_kcal, tdee_int + delta)
    actual_delta = daily_target - tdee_int
    weekly_target = daily_target * 7

    # Macros
    protein_g = int(round(w * protein_per_kg))
    fat_g = int(round(max(w * 0.8, (daily_target * 0.25) / 9.0)))
    remaining_kcal = max(200, daily_target - (protein_g * 4) - (fat_g * 9))
    carbs_g = int(round(remaining_kcal / 4.0))

    # Estimated weeks to target body fat %
    est_weeks: Optional[int] = None
    if target_bf is not None and abs(target_bf - bf_pct) >= 0.5:
        if target_bf < bf_pct and actual_delta < 0:
            # Target fat mass assuming LBM preserved
            target_weight = lbm / (1.0 - (target_bf / 100.0))
            kg_to_lose = max(0.0, w - target_weight)
            weekly_loss_kg = (abs(actual_delta) * 7.0) / 7700.0
            if weekly_loss_kg > 0:
                est_weeks = max(1, int(round(kg_to_lose / weekly_loss_kg)))
        elif target_bf > bf_pct and actual_delta > 0:
            target_weight = lbm / (1.0 - (target_bf / 100.0))
            kg_to_gain = max(0.0, target_weight - w)
            weekly_gain_kg = (actual_delta * 7.0) / 7700.0
            if weekly_gain_kg > 0:
                est_weeks = max(1, int(round(kg_to_gain / weekly_gain_kg)))

    # Tanaka, Monahan & Seals (2001) HR_max = 208 - 0.7 * age
    max_hr = int(round(208.0 - 0.7 * profile.age))
    z2_low = int(round(max_hr * 0.60))
    z2_high = int(round(max_hr * 0.70))
    zone2_range = f"{z2_low}–{z2_high} bpm"

    return BiometricReport(
        bmi=bmi,
        bmi_category=bmi_cat,
        body_fat_pct=bf_pct,
        body_fat_estimated=bf_estimated,
        lean_body_mass_kg=lbm,
        fat_mass_kg=fat_mass,
        bmr_kcal=bmr_int,
        bmr_formula=bmr_formula,
        tdee_kcal=tdee_int,
        daily_target_kcal=daily_target,
        weekly_target_kcal=weekly_target,
        daily_delta_kcal=actual_delta,
        strategy_label=strategy,
        protein_g=protein_g,
        fat_g=fat_g,
        carbs_g=carbs_g,
        recommended_cardio_sessions=cardio_sessions,
        estimated_weeks_to_goal=est_weeks,
        scientific_note=sci_note,
        max_hr_bpm=max_hr,
        zone2_hr_range=zone2_range,
    )
