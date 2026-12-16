from dataclasses import dataclass, field
from typing import Dict, List, Optional


GOAL_LABELS: Dict[str, str] = {
    "hipertrofi": "Kas Gelişimi (Hipertrofi)",
    "kuvvet": "Kuvvet Artışı",
    "yag_yakimi": "Yağ Yakımı & Kondisyon",
    "dayaniklilik": "Kas & Kardiyo Dayanıklılığı",
}

LEVEL_MAP: Dict[str, int] = {
    "baslangic": 1,
    "orta": 2,
    "ileri": 3,
}

LEVEL_LABELS: Dict[str, str] = {
    "baslangic": "Başlangıç",
    "orta": "Orta",
    "ileri": "İleri",
}

GENDER_LABELS: Dict[str, str] = {
    "erkek": "Erkek",
    "kadin": "Kadın",
}

ACTIVITY_LABELS: Dict[str, str] = {
    "sedanter": "Hareketsiz (Masa başı, <5.000 adım)",
    "hafif": "Hafif Aktif (5.000–7.500 adım)",
    "orta": "Orta Aktif (7.500–10.000 adım)",
    "yuksek": "Çok Aktif (10.000+ adım / fiziksel iş)",
}

EQUIPMENT_LABELS: Dict[str, str] = {
    "vucut_agirligi": "Vücut Ağırlığı",
    "dambil": "Dambıl",
    "halter": "Halter (Barbell)",
    "makine_kablo": "Makine / Kablo",
    "direnc_bandi": "Direnç Bandı",
    "kardiyo_ekipmani": "Kardiyo (Koşu Bandı / Bisiklet / Kürek)",
}

INJURY_LABELS: Dict[str, str] = {
    "diz": "Diz Hassasiyeti",
    "bel": "Bel Hassasiyeti",
    "omuz": "Omuz Hassasiyeti",
    "bilek": "Bilek Hassasiyeti",
}

MUSCLE_LABELS: Dict[str, str] = {
    "gogus": "Göğüs",
    "sirt": "Sırt",
    "omuz": "Omuz",
    "bacak": "Bacak",
    "kol": "Kol",
    "karin": "Karın / Merkez",
    "kardiyo": "Kardiyo / Metabolik",
}

SUB_MUSCLE_LABELS: Dict[str, str] = {
    "ust_gogus": "Üst Göğüs",
    "orta_gogus": "Orta Göğüs",
    "alt_gogus": "Alt Göğüs",
    "ic_izole_gogus": "Göğüs İzole (Fly)",
    "lat_dikey": "Kanat (Dikey Çekiş)",
    "orta_sirt_yatay": "Orta Sırt & Trapez",
    "lat_yatay": "Alt/Yan Sırt (Yatay)",
    "on_omuz": "Ön Omuz",
    "yan_omuz": "Yan Omuz (Lateral)",
    "arka_omuz": "Arka Omuz (Posterior)",
    "kuadriseps": "Ön Bacak (Kuadriseps)",
    "hamstring": "Arka Bacak (Hamstring)",
    "kalca": "Kalça (Gluteus)",
    "biceps_uzun": "Biceps Uzun Baş",
    "biceps_brakialis": "Biceps Kısa Baş / Brakialis",
    "triceps_uzun": "Triceps Uzun Baş",
    "triceps_lateral": "Triceps Lateral / Medial Baş",
    "rectus_abdominis": "Ön Karın",
    "derin_merkez": "Derin Merkez (Stabilizasyon)",
    "oblik_anti_rotasyon": "Oblik / Anti-Rotasyon",
    "zone2_yuruyus": "Zone 2 Yürüyüş",
    "zone2_bisiklet": "Zone 2 Bisiklet / Eliptik",
    "tum_vucut_kardiyo": "Tüm Vücut Kondisyon",
}


@dataclass
class UserProfile:
    goal: str
    level: str
    days_per_week: int
    session_minutes: int
    equipment: List[str]
    injuries: List[str] = field(default_factory=list)
    # Biometric & energy parameters (with sensible defaults for backward compatibility)
    gender: str = "erkek"
    age: int = 23
    height_cm: float = 176.0
    weight_kg: float = 75.0
    body_fat_pct: Optional[float] = None
    target_body_fat_pct: Optional[float] = None
    activity_level: str = "hafif"


@dataclass
class BiometricReport:
    bmi: float
    bmi_category: str
    body_fat_pct: float
    body_fat_estimated: bool
    lean_body_mass_kg: float
    fat_mass_kg: float
    bmr_kcal: int
    bmr_formula: str
    tdee_kcal: int
    daily_target_kcal: int
    weekly_target_kcal: int
    daily_delta_kcal: int
    strategy_label: str
    protein_g: int
    fat_g: int
    carbs_g: int
    recommended_cardio_sessions: int
    estimated_weeks_to_goal: Optional[int]
    scientific_note: str
    max_hr_bpm: int = 190
    zone2_hr_range: str = "114–133 bpm"


@dataclass
class MesocycleWeek:
    week_number: int
    phase_name: str
    volume_multiplier: float
    total_resistance_sets: int
    rir_target: str
    progression_rule: str
    cardio_adjustment: str


@dataclass
class Exercise:
    id: str
    name: str
    muscle_group: str
    secondary_muscles: List[str]
    equipment: str
    difficulty: int
    mechanic: str
    contraindications: List[str]
    scores: Dict[str, float]
    cues: str
    sub_muscle: str = ""


@dataclass
class RankedExercise:
    exercise: Exercise
    topsis_score: float
    criteria_values: Dict[str, float]


@dataclass
class PrescribedExercise:
    exercise: Exercise
    topsis_score: float
    sets: int
    reps: str
    rest_seconds: int
    explanation: str = ""
    sources: List[str] = field(default_factory=list)


@dataclass
class DayPlan:
    day_number: int
    day_title: str
    focus_muscles: List[str]
    exercises: List[PrescribedExercise]


@dataclass
class WeeklyPlan:
    profile: UserProfile
    ahp_weights: Dict[str, float]
    ahp_cr: float
    split_name: str
    days: List[DayPlan]
    muscle_set_totals: Dict[str, int]
    muscle_frequency: Dict[str, int] = field(default_factory=dict)
    biometrics: Optional[BiometricReport] = None
    mesocycle: List[MesocycleWeek] = field(default_factory=list)
