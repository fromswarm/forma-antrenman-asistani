import csv
import io
import warnings

import altair as alt
import pandas as pd
import streamlit as st

from forma.filters import filter_exercises_with_report, load_exercises
from forma.mcdm import (
    CRITERIA_NAMES,
    build_ahp_matrix,
    compute_ahp_weights,
    rank_exercises_topsis,
)
from forma.models import (
    ACTIVITY_LABELS,
    EQUIPMENT_LABELS,
    GENDER_LABELS,
    GOAL_LABELS,
    INJURY_LABELS,
    LEVEL_LABELS,
    MUSCLE_LABELS,
    SUB_MUSCLE_LABELS,
    UserProfile,
    WeeklyPlan,
)
from forma.planner import (
    build_weekly_plan,
    find_swap_alternatives,
    swap_exercise_in_plan,
)
from forma.rag import RagExplainer
from forma.storage import (
    delete_named_profile,
    load_store,
    save_active_state,
    save_named_profile,
)
from forma.visuals import render_muscle_tags_html, select_anatomy_plate


st.set_page_config(
    page_title="FORMA — Antrenman & Enerji Planlayıcı",
    page_icon="F",
    layout="wide",
    initial_sidebar_state="expanded",
)

CRITERIA_LABELS = {
    "goal_fit": "Hedef Uyumu",
    "compound_bonus": "Bileşik / Metabolik",
    "level_match": "Seviye Uyumu",
    "joint_safety": "Eklem Güvenliği",
}

SHORT_SPLIT_NAMES = {
    "Tüm Vücut (Full Body)": "Full Body",
    "Üst / Alt Vücut (Upper / Lower)": "Üst / Alt",
    "İtiş / Çekiş / Bacak + Üst/Alt": "PPL + Üst/Alt",
    "İtiş / Çekiş / Bacak (6 Gün)": "PPL (6 Gün)",
}

DEMO_PRESETS = {
    "Spora Yeni Başlayan": {
        "goal": "hipertrofi",
        "level": "baslangic",
        "days": 3,
        "minutes": 45,
        "equipment": ["vucut_agirligi", "dambil"],
        "injuries": [],
        "gender": "erkek",
        "age": 22,
        "height": 175.0,
        "weight": 72.0,
        "know_bf": False,
        "bf": 18.0,
        "use_target_bf": False,
        "target_bf": 15.0,
        "activity": "hafif",
    },
    "Kas Gelişimi (Salon)": {
        "goal": "hipertrofi",
        "level": "orta",
        "days": 4,
        "minutes": 60,
        "equipment": ["dambil", "halter", "makine_kablo", "kardiyo_ekipmani"],
        "injuries": [],
        "gender": "erkek",
        "age": 24,
        "height": 178.0,
        "weight": 76.0,
        "know_bf": True,
        "bf": 15.0,
        "use_target_bf": False,
        "target_bf": 15.0,
        "activity": "orta",
    },
    "Yağ Yakımı & Form": {
        "goal": "yag_yakimi",
        "level": "orta",
        "days": 4,
        "minutes": 50,
        "equipment": ["dambil", "makine_kablo", "kardiyo_ekipmani"],
        "injuries": [],
        "gender": "kadin",
        "age": 25,
        "height": 166.0,
        "weight": 66.0,
        "know_bf": True,
        "bf": 27.0,
        "use_target_bf": True,
        "target_bf": 21.0,
        "activity": "hafif",
    },
    "Kuvvet & Performans": {
        "goal": "kuvvet",
        "level": "ileri",
        "days": 5,
        "minutes": 75,
        "equipment": ["dambil", "halter", "makine_kablo", "kardiyo_ekipmani"],
        "injuries": [],
        "gender": "erkek",
        "age": 26,
        "height": 182.0,
        "weight": 84.0,
        "know_bf": True,
        "bf": 14.0,
        "use_target_bf": False,
        "target_bf": 14.0,
        "activity": "orta",
    },
}

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .block-container {
        padding-top: 3.6rem !important;
        padding-bottom: 2.5rem;
        max-width: 1320px;
    }
    .stDeployButton {
        display: none;
    }
    /* Minimal Top Header */
    .top-bar {
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        padding-bottom: 14px;
        margin-bottom: 18px;
        border-bottom: 1px solid #1e293b;
    }
    .brand-title {
        font-size: 1.75rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: #f8fafc;
        margin: 0;
        line-height: 1.1;
    }
    .brand-dot {
        color: #e11d48;
    }
    .brand-sub {
        font-size: 0.86rem;
        color: #94a3b8;
        margin-top: 4px;
    }
    /* Custom Responsive KPI Strip (Zero Truncation) */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 18px;
    }
    @media (max-width: 1100px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .kpi-card {
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 12px;
        padding: 14px 16px;
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94a3b8;
        margin-bottom: 6px;
    }
    .kpi-val {
        font-size: 1.32rem;
        font-weight: 700;
        color: #f8fafc;
        line-height: 1.2;
        white-space: nowrap;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #64748b;
        margin-top: 4px;
    }
    .kpi-pos { color: #34d399; }
    .kpi-neg { color: #fb7185; }
    /* Clean Exercise Row Cards */
    .ex-row {
        background: #111827;
        border: 1px solid #1f2937;
        border-left: 3px solid #e11d48;
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 6px;
    }
    .ex-row-cardio {
        border-left-color: #14b8a6;
    }
    .ex-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        margin-bottom: 8px;
    }
    .ex-name {
        font-size: 0.98rem;
        font-weight: 600;
        color: #f8fafc;
    }
    .ex-score {
        font-size: 0.76rem;
        font-weight: 600;
        color: #fda4af;
        background: rgba(225, 29, 72, 0.14);
        border: 1px solid rgba(225, 29, 72, 0.35);
        padding: 2px 9px;
        border-radius: 6px;
        white-space: nowrap;
    }
    .ex-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
    }
    .chip {
        font-size: 0.76rem;
        color: #cbd5e1;
        background: #1e293b;
        border: 1px solid #293548;
        padding: 3px 9px;
        border-radius: 6px;
    }
    .chip-strong {
        color: #f8fafc;
        font-weight: 600;
        border-color: #334155;
    }
    /* Anatomy Panel */
    .anatomy-caption {
        font-size: 0.8rem;
        font-weight: 600;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 8px;
    }
    .m-tags-wrap {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
        margin-top: 10px;
    }
    .m-tag {
        font-size: 0.74rem;
        font-weight: 600;
        padding: 3px 9px;
        border-radius: 999px;
    }
    .m-primary {
        background: rgba(225, 29, 72, 0.16);
        color: #fda4af;
        border: 1px solid rgba(225, 29, 72, 0.4);
    }
    .m-secondary {
        background: rgba(245, 158, 11, 0.14);
        color: #fcd34d;
        border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .m-legend {
        display: flex;
        gap: 14px;
        margin-top: 10px;
        font-size: 0.75rem;
        color: #94a3b8;
    }
    .dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 5px;
    }
    .dot-p { background: #e11d48; }
    .dot-s { background: #f59e0b; }
    .dot-t { background: #14b8a6; }
    /* Knowledge Base Cards */
    .kb-item {
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 10px;
        padding: 13px 16px;
        margin-bottom: 10px;
    }
    .kb-title {
        font-size: 0.93rem;
        font-weight: 600;
        color: #f8fafc;
        margin-bottom: 3px;
    }
    .kb-src {
        font-size: 0.77rem;
        color: #fda4af;
        margin-bottom: 6px;
    }
    .kb-body {
        font-size: 0.85rem;
        color: #cbd5e1;
        line-height: 1.5;
    }
    /* Subtle Section Label */
    .sec-label {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #64748b;
        margin: 8px 0 6px 0;
    }
    .sidebar-note {
        font-size: 0.74rem;
        color: #64748b;
        line-height: 1.45;
        border-top: 1px solid #1e293b;
        padding-top: 10px;
        margin-top: 14px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_exercises():
    return load_exercises()


@st.cache_resource
def get_rag():
    return RagExplainer()


def build_plan_markdown(plan: WeeklyPlan) -> str:
    bio = plan.biometrics
    lines = [
        "# FORMA — Bilimsel Antrenman & Enerji Planı",
        f"- **Hedef:** {GOAL_LABELS.get(plan.profile.goal, plan.profile.goal)}",
        f"- **Seviye:** {LEVEL_LABELS.get(plan.profile.level, plan.profile.level)}",
        f"- **Program Yapısı:** {plan.split_name} ({len(plan.days)} Gün / Hafta)",
        f"- **Sakatlık Kısıtları:** {', '.join(INJURY_LABELS.get(i, i) for i in plan.profile.injuries) or 'Yok'}",
        f"- **AHP Tutarlılık Oranı (CR):** {plan.ahp_cr:.4f}",
    ]
    if bio:
        lines.extend([
            "",
            "## Biyometri & Haftalık Kalori Bütçesi",
            f"- **VKİ (BMI):** {bio.bmi} ({bio.bmi_category}) | **Yağ Oranı:** %{bio.body_fat_pct} | **LBM:** {bio.lean_body_mass_kg} kg",
            f"- **BMH (BMR):** {bio.bmr_kcal} kcal ({bio.bmr_formula}) | **TDEE:** {bio.tdee_kcal} kcal",
            f"- **Günlük Hedef:** **{bio.daily_target_kcal} kcal** ({bio.daily_delta_kcal:+d} kcal/gün) | **Haftalık:** **{bio.weekly_target_kcal:,} kcal**",
            f"- **Makrolar:** Protein {bio.protein_g} g | Karbonhidrat {bio.carbs_g} g | Yağ {bio.fat_g} g",
            f"- **Zone 2 Nabız (Tanaka):** {bio.zone2_hr_range} (Maks: {bio.max_hr_bpm} bpm)",
        ])
    if plan.muscle_frequency:
        freq_str = ", ".join(
            f"{MUSCLE_LABELS.get(m, m)}: {cnt}x/hafta"
            for m, cnt in plan.muscle_frequency.items()
            if cnt > 0
        )
        lines.append(f"- **Haftalık Frekans:** {freq_str}")
    if plan.mesocycle:
        lines.append("")
        lines.append("## 4 Haftalık İlerleme & Deload")
        for wk in plan.mesocycle:
            lines.append(f"- **{wk.phase_name}:** {wk.total_resistance_sets} set | {wk.rir_target} | {wk.progression_rule}")
    lines.append("")
    for day in plan.days:
        lines.append(f"## {day.day_title}")
        for idx, item in enumerate(day.exercises, start=1):
            m_lbl = MUSCLE_LABELS.get(item.exercise.muscle_group, item.exercise.muscle_group)
            eq_lbl = EQUIPMENT_LABELS.get(item.exercise.equipment, item.exercise.equipment)
            presc = f"**{item.reps}**" if item.exercise.mechanic == "cardio" else f"**{item.sets} set × {item.reps}** (Dinlenme: {item.rest_seconds} sn)"
            lines.append(f"{idx}. **{item.exercise.name}** ({m_lbl} | {eq_lbl}) — {presc} | TOPSIS: {item.topsis_score:.2f}")
            lines.append(f"   - *Teknik:* {item.exercise.cues}")
        lines.append("")
    lines.append("> Bilgilendirme amaçlıdır; tıbbi veya diyetisyen tavsiyesi yerine geçmez.")
    return "\n".join(lines)


def build_plan_csv(plan: WeeklyPlan) -> str:
    fieldnames = ["Gün", "Egzersiz", "Kas Grubu", "Ekipman", "Set", "Tekrar / Süre", "Dinlenme (sn)", "TOPSIS Skoru", "Kaynaklar"]
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for day in plan.days:
        for item in day.exercises:
            writer.writerow({
                "Gün": day.day_title,
                "Egzersiz": item.exercise.name,
                "Kas Grubu": MUSCLE_LABELS.get(item.exercise.muscle_group, item.exercise.muscle_group),
                "Ekipman": EQUIPMENT_LABELS.get(item.exercise.equipment, item.exercise.equipment),
                "Set": item.sets,
                "Tekrar / Süre": item.reps,
                "Dinlenme (sn)": item.rest_seconds,
                "TOPSIS Skoru": item.topsis_score,
                "Kaynaklar": "; ".join(item.sources),
            })
    return buf.getvalue()


def _apply_profile_to_state(cfg: dict) -> None:
    default_cfg = DEMO_PRESETS["Kas Gelişimi (Salon)"]
    merged = {**default_cfg, **(cfg or {})}
    st.session_state["goal_input"] = merged["goal"]
    st.session_state["level_input"] = merged["level"]
    st.session_state["days_input"] = int(merged["days"])
    st.session_state["minutes_input"] = int(merged["minutes"])
    st.session_state["equipment_input"] = list(merged["equipment"])
    st.session_state["injuries_input"] = list(merged["injuries"])
    st.session_state["gender_input"] = merged["gender"]
    st.session_state["age_input"] = int(merged["age"])
    st.session_state["height_input"] = float(merged["height"])
    st.session_state["weight_input"] = float(merged["weight"])
    st.session_state["know_bf_input"] = bool(merged["know_bf"])
    st.session_state["bf_input"] = float(merged["bf"])
    st.session_state["use_target_bf_input"] = bool(merged["use_target_bf"])
    st.session_state["target_bf_input"] = float(merged["target_bf"])
    st.session_state["activity_input"] = merged["activity"]


def _collect_current_cfg() -> dict:
    return {
        "goal": st.session_state["goal_input"],
        "level": st.session_state["level_input"],
        "days": int(st.session_state["days_input"]),
        "minutes": int(st.session_state["minutes_input"]),
        "equipment": list(st.session_state["equipment_input"]),
        "injuries": list(st.session_state["injuries_input"]),
        "gender": st.session_state["gender_input"],
        "age": int(st.session_state["age_input"]),
        "height": float(st.session_state["height_input"]),
        "weight": float(st.session_state["weight_input"]),
        "know_bf": bool(st.session_state["know_bf_input"]),
        "bf": float(st.session_state.get("bf_input", 18.0)),
        "use_target_bf": bool(st.session_state["use_target_bf_input"]),
        "target_bf": float(st.session_state.get("target_bf_input", 15.0)),
        "activity": st.session_state["activity_input"],
    }


# Load persisted state on startup (single source of truth)
profile_store = load_store()
saved_profiles = profile_store.get("saved_profiles", {})

TEMPLATE_PREFIX = "Şablon · "
USER_PREFIX = "Profil · "


def _option_key_for_user(name: str) -> str:
    return f"{USER_PREFIX}{name}"


def _option_key_for_template(name: str) -> str:
    return f"{TEMPLATE_PREFIX}{name}"


all_profile_options = (
    [_option_key_for_user(k) for k in saved_profiles.keys()]
    + [_option_key_for_template(k) for k in DEMO_PRESETS.keys()]
)

if "goal_input" not in st.session_state:
    active_saved = profile_store.get("active_profile_name")
    if active_saved and active_saved in saved_profiles:
        _apply_profile_to_state(saved_profiles[active_saved])
        st.session_state["active_profile_name"] = active_saved
        st.session_state["active_swaps"] = dict(saved_profiles[active_saved].get("_swaps", {}))
        st.session_state["profile_selector"] = _option_key_for_user(active_saved)
    elif profile_store.get("last_profile"):
        _apply_profile_to_state(profile_store["last_profile"])
        st.session_state["active_profile_name"] = None
        st.session_state["active_swaps"] = dict(profile_store.get("last_swaps", {}))
        st.session_state["profile_selector"] = _option_key_for_template("Kas Gelişimi (Salon)")
    else:
        _apply_profile_to_state(DEMO_PRESETS["Kas Gelişimi (Salon)"])
        st.session_state["active_profile_name"] = None
        st.session_state["active_swaps"] = {}
        st.session_state["profile_selector"] = _option_key_for_template("Kas Gelişimi (Salon)")

if st.session_state.get("profile_selector") not in all_profile_options:
    st.session_state["profile_selector"] = _option_key_for_template("Kas Gelişimi (Salon)")

# Show toast notification from previous action if any
if st.session_state.get("toast_msg"):
    st.toast(st.session_state.pop("toast_msg"))


def _on_profile_select_change() -> None:
    choice = st.session_state["profile_selector"]
    fresh_store = load_store()
    fresh_saved = fresh_store.get("saved_profiles", {})
    if choice.startswith(USER_PREFIX):
        name = choice[len(USER_PREFIX):]
        cfg = fresh_saved.get(name, DEMO_PRESETS["Kas Gelişimi (Salon)"])
        swaps = dict(cfg.get("_swaps", {}))
        _apply_profile_to_state(cfg)
        st.session_state["active_profile_name"] = name
        st.session_state["active_swaps"] = swaps
        save_active_state(cfg, swaps=swaps, active_name=name)
        st.session_state["toast_msg"] = f"'{name}' profili yüklendi."
    else:
        t_name = choice[len(TEMPLATE_PREFIX):]
        cfg = DEMO_PRESETS.get(t_name, DEMO_PRESETS["Kas Gelişimi (Salon)"])
        _apply_profile_to_state(cfg)
        st.session_state["active_profile_name"] = None
        st.session_state["active_swaps"] = {}
        save_active_state(cfg, swaps={}, active_name=None)
        st.session_state["toast_msg"] = f"'{t_name}' şablonu yüklendi."
    st.session_state["trigger_generate"] = True


# Sidebar
with st.sidebar:
    st.markdown('<div class="sec-label">Aktif Profil</div>', unsafe_allow_html=True)
    st.selectbox(
        "Profil veya Şablon Seç",
        options=all_profile_options,
        key="profile_selector",
        on_change=_on_profile_select_change,
        label_visibility="collapsed",
    )

    active_user_name = st.session_state.get("active_profile_name")
    act_c1, act_c2 = st.columns([1.4, 1] if active_user_name else [1, 0.01])
    with act_c1:
        with st.popover("Yeni Profil Kaydet", use_container_width=True):
            new_prof_name = st.text_input("Profil Adı", placeholder="Örn: Kendi Programım")
            if st.button("Kaydet", type="primary", use_container_width=True):
                clean = new_prof_name.strip()
                if clean:
                    cur_cfg = _collect_current_cfg()
                    cur_swaps = dict(st.session_state.get("active_swaps", {}))
                    save_named_profile(clean, cur_cfg, swaps=cur_swaps)
                    st.session_state["active_profile_name"] = clean
                    st.session_state["profile_selector"] = _option_key_for_user(clean)
                    st.session_state["toast_msg"] = f"'{clean}' kaydedildi."
                    st.rerun()
                else:
                    st.warning("Bir profil adı girin.")
    if active_user_name:
        if act_c2.button("Sil", use_container_width=True):
            delete_named_profile(active_user_name)
            fallback = DEMO_PRESETS["Kas Gelişimi (Salon)"]
            _apply_profile_to_state(fallback)
            st.session_state["active_profile_name"] = None
            st.session_state["active_swaps"] = {}
            st.session_state["profile_selector"] = _option_key_for_template("Kas Gelişimi (Salon)")
            save_active_state(fallback, swaps={}, active_name=None)
            st.session_state["trigger_generate"] = True
            st.session_state["toast_msg"] = f"'{active_user_name}' silindi."
            st.rerun()

    st.markdown('<div class="sec-label" style="margin-top:14px;">Biyometri</div>', unsafe_allow_html=True)
    g_col, a_col = st.columns(2)
    gender = g_col.selectbox("Cinsiyet", list(GENDER_LABELS.keys()), key="gender_input", format_func=lambda k: GENDER_LABELS[k])
    age = a_col.number_input("Yaş", min_value=15, max_value=80, step=1, key="age_input")

    h_col, w_col = st.columns(2)
    height_cm = h_col.number_input("Boy (cm)", min_value=130.0, max_value=220.0, step=1.0, format="%.0f", key="height_input")
    weight_kg = w_col.number_input("Kilo (kg)", min_value=40.0, max_value=180.0, step=0.5, format="%.1f", key="weight_input")

    know_bf = st.checkbox("Yağ oranımı biliyorum", key="know_bf_input")
    body_fat_pct = st.slider("Mevcut Yağ (%)", 6.0, 45.0, step=0.5, key="bf_input") if know_bf else None

    use_target_bf = st.checkbox("Hedef yağ oranı belirle", key="use_target_bf_input")
    target_body_fat_pct = st.slider("Hedef Yağ (%)", 8.0, 35.0, step=0.5, key="target_bf_input") if use_target_bf else None

    activity_level = st.selectbox("Günlük Aktivite", list(ACTIVITY_LABELS.keys()), key="activity_input", format_func=lambda k: ACTIVITY_LABELS[k])

    st.markdown('<div class="sec-label" style="margin-top:14px;">Antrenman & Kısıtlar</div>', unsafe_allow_html=True)
    goal = st.selectbox("Hedef", list(GOAL_LABELS.keys()), key="goal_input", format_func=lambda k: GOAL_LABELS[k])
    level = st.selectbox("Seviye", list(LEVEL_LABELS.keys()), key="level_input", format_func=lambda k: LEVEL_LABELS[k])
    days_per_week = st.slider("Haftalık Gün", 2, 6, key="days_input")
    session_minutes = st.slider("Seans Süresi (dk)", 30, 90, step=5, key="minutes_input")

    equipment = st.multiselect("Ekipmanlar", list(EQUIPMENT_LABELS.keys()), key="equipment_input", format_func=lambda k: EQUIPMENT_LABELS[k])
    injuries = st.multiselect("Sakatlık / Hassasiyet", list(INJURY_LABELS.keys()), key="injuries_input", format_func=lambda k: INJURY_LABELS[k])

    with st.expander("LLM / RAG Ayarı", expanded=False):
        use_groq = st.checkbox("Groq API kullan", value=False)
        groq_api_key = st.text_input("Groq API Key", type="password", placeholder="gsk_...") if use_groq else ""

    generate_btn = st.button("Planı Oluştur", type="primary", use_container_width=True)

    st.markdown(
        '<div class="sidebar-note">Tüm ayarların ve hareket değişikliklerin bu cihazda otomatik kaydedilir. '
        'FORMA bilgilendirme amaçlıdır; tıbbi tavsiye yerine geçmez.</div>',
        unsafe_allow_html=True,
    )

# Compute plan
should_run = generate_btn or st.session_state.pop("trigger_generate", False) or ("weekly_plan" not in st.session_state)
if should_run:
    if generate_btn:
        # User explicitly regenerated plan from sidebar settings -> clear old swaps and save new state
        st.session_state["active_swaps"] = {}
        save_active_state(
            _collect_current_cfg(),
            swaps={},
            active_name=st.session_state.get("active_profile_name"),
        )
        st.toast("Plan güncellendi ve kaydedildi.")

    profile = UserProfile(
        goal=goal,
        level=level,
        days_per_week=days_per_week,
        session_minutes=session_minutes,
        equipment=equipment or ["vucut_agirligi"],
        injuries=injuries,
        gender=gender,
        age=int(age),
        height_cm=float(height_cm),
        weight_kg=float(weight_kg),
        body_fat_pct=body_fat_pct,
        target_body_fat_pct=target_body_fat_pct,
        activity_level=activity_level,
    )
    all_exercises = get_exercises()
    safe_exercises, eliminated_report = filter_exercises_with_report(all_exercises, profile)
    weights, cr = compute_ahp_weights(profile)
    ranked = rank_exercises_topsis(safe_exercises, profile, weights)
    plan = build_weekly_plan(profile, ranked, weights, cr)
    rag = get_rag()
    plan = rag.enrich_plan_with_explanations(plan, groq_api_key=groq_api_key if use_groq else None)

    # Apply persisted swaps for the active profile/session
    active_swaps = dict(st.session_state.get("active_swaps", {}))
    if active_swaps:
        ranked_by_id = {r.exercise.id: r for r in ranked}
        for key_str, ex_id in active_swaps.items():
            try:
                d_i_str, e_i_str = key_str.split(":")
                d_i, e_i = int(d_i_str), int(e_i_str)
            except ValueError:
                continue
            if (
                ex_id in ranked_by_id
                and 0 <= d_i < len(plan.days)
                and 0 <= e_i < len(plan.days[d_i].exercises)
            ):
                plan = swap_exercise_in_plan(plan, d_i, e_i, ranked_by_id[ex_id], rag_explainer=rag)

    st.session_state["weekly_plan"] = plan
    st.session_state["total_count"] = len(all_exercises)
    st.session_state["safe_count"] = len(safe_exercises)
    st.session_state["eliminated_report"] = eliminated_report
    st.session_state["ranked_list"] = ranked

plan: WeeklyPlan = st.session_state["weekly_plan"]
bio = plan.biometrics
ranked_list = st.session_state["ranked_list"]
eliminated_report = st.session_state["eliminated_report"]

# Clean Minimal Top Header + Export Buttons
h_left, h_dl1, h_dl2 = st.columns([3.8, 0.9, 0.9])
with h_left:
    st.markdown(
        '<div class="brand-title">FORMA<span class="brand-dot">.</span></div>'
        '<div class="brand-sub">AHP-TOPSIS Karar Motoru · Biyometrik Enerji Modeli · 30 Hakemli Kaynak (RAG)</div>',
        unsafe_allow_html=True,
    )
with h_dl1:
    st.download_button("Rapor (.md)", data=build_plan_markdown(plan), file_name="forma_plan.md", mime="text/markdown", use_container_width=True)
with h_dl2:
    st.download_button("Tablo (.csv)", data=build_plan_csv(plan), file_name="forma_plan.csv", mime="text/csv", use_container_width=True)

st.markdown('<div style="border-bottom:1px solid #1e293b;margin:8px 0 16px 0;"></div>', unsafe_allow_html=True)

# Custom Responsive KPI Strip (No Ellipsis / Truncation!)
short_split = SHORT_SPLIT_NAMES.get(plan.split_name, plan.split_name)
delta_cls = "kpi-pos" if (bio and bio.daily_delta_kcal >= 0) else "kpi-neg"
delta_txt = f"{bio.daily_delta_kcal:+d} kcal / gün" if bio else "-"
cr_txt = "Tutarlı (< 0.10)" if plan.ahp_cr < 0.10 else "Kontrol Gerekli"

st.markdown(
    f"""
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Program Yapısı</div>
        <div class="kpi-val">{short_split}</div>
        <div class="kpi-sub">{len(plan.days)} gün · {plan.profile.session_minutes} dk</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Günlük Hedef</div>
        <div class="kpi-val">{bio.daily_target_kcal:,} kcal</div>
        <div class="kpi-sub {delta_cls}">{delta_txt}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Haftalık Bütçe</div>
        <div class="kpi-val">{bio.weekly_target_kcal:,} kcal</div>
        <div class="kpi-sub">Protein {bio.protein_g} g / gün</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Güvenli Havuz</div>
        <div class="kpi-val">{st.session_state['safe_count']} / {st.session_state['total_count']}</div>
        <div class="kpi-sub">{len(eliminated_report)} hareket elendi</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">AHP Tutarlılık</div>
        <div class="kpi-val">CR {plan.ahp_cr:.4f}</div>
        <div class="kpi-sub kpi-pos">{cr_txt}</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Clean Emoji-Free Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Antrenman Programı",
    "Biyometri & Kalori",
    "AHP & TOPSIS",
    "Kas Dengesi & Güvenlik",
    "Kaynaklar (30)",
])

with tab1:
    if st.session_state.get("active_swaps"):
        sw_info_col, sw_reset_col = st.columns([4, 1.3])
        sw_info_col.caption(
            f"Bu programda {len(st.session_state['active_swaps'])} özel hareket değişikliği aktif ve otomatik kaydedildi."
        )
        if sw_reset_col.button("Önerilenlere Dön", use_container_width=True):
            st.session_state["active_swaps"] = {}
            save_active_state(
                _collect_current_cfg(),
                swaps={},
                active_name=st.session_state.get("active_profile_name"),
            )
            st.session_state["trigger_generate"] = True
            st.session_state["toast_msg"] = "Varsayılan önerilen hareketlere dönüldü."
            st.rerun()

    day_tabs = st.tabs([f"{d.day_number}. Gün" for d in plan.days])

    for day_idx, (d_tab, day) in enumerate(zip(day_tabs, plan.days)):
        with d_tab:
            if not day.exercises:
                st.warning("Seçili ekipman ve sakatlık kısıtları için uygun egzersiz bulunamadı.")
                continue

            primary_muscles = {item.exercise.muscle_group for item in day.exercises if item.exercise.muscle_group != "kardiyo"}
            secondary_muscles = {sec for item in day.exercises for sec in item.exercise.secondary_muscles}
            plate_path, plate_label = select_anatomy_plate(primary_muscles)
            day_existing_ids = {item.exercise.id for item in day.exercises}

            vis_col, list_col = st.columns([1.05, 2.05], gap="large")
            with vis_col:
                st.markdown(f'<div class="anatomy-caption">{plate_label}</div>', unsafe_allow_html=True)
                if plate_path.exists():
                    st.image(str(plate_path), use_container_width=True)
                st.markdown(render_muscle_tags_html(primary_muscles, secondary_muscles), unsafe_allow_html=True)
                res_sets = sum(i.sets for i in day.exercises if i.exercise.mechanic != "cardio")
                has_cardio = any(i.exercise.mechanic == "cardio" for i in day.exercises)
                st.caption(f"{res_sets} çalışma seti" + (" · 1 kardiyo seansı" if has_cardio else ""))

            with list_col:
                st.markdown(f"**{day.day_title}**")
                for ex_idx, item in enumerate(day.exercises):
                    idx = ex_idx + 1
                    m_label = MUSCLE_LABELS.get(item.exercise.muscle_group, item.exercise.muscle_group)
                    sub_label = SUB_MUSCLE_LABELS.get(item.exercise.sub_muscle, m_label)
                    eq_label = EQUIPMENT_LABELS.get(item.exercise.equipment, item.exercise.equipment)
                    is_cardio = item.exercise.mechanic == "cardio"
                    row_cls = "ex-row ex-row-cardio" if is_cardio else "ex-row"

                    if is_cardio:
                        chips = (
                            f'<span class="chip chip-strong">{item.reps}</span>'
                            f'<span class="chip">{sub_label}</span>'
                            f'<span class="chip">{eq_label}</span>'
                        )
                    else:
                        parts = [p.strip() for p in item.reps.split("|")]
                        rep_chip = f'<span class="chip chip-strong">{item.sets} × {parts[0]}</span>'
                        extra_chips = "".join(f'<span class="chip">{p}</span>' for p in parts[1:])
                        chips = (
                            f'{rep_chip}{extra_chips}'
                            f'<span class="chip">{item.rest_seconds} sn</span>'
                            f'<span class="chip">{sub_label}</span>'
                            f'<span class="chip">{eq_label}</span>'
                        )

                    st.markdown(
                        f"""
                        <div class="{row_cls}">
                          <div class="ex-top">
                            <div class="ex-name">{idx}. {item.exercise.name}</div>
                            <span class="ex-score">TOPSIS {item.topsis_score:.2f}</span>
                          </div>
                          <div class="ex-chips">{chips}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    with st.expander("Teknik, Bilimsel Dayanak & Hareketi Değiştir", expanded=False):
                        st.markdown(item.explanation)
                        if item.sources:
                            st.caption("Kaynaklar: " + " · ".join(item.sources))

                        other_subs = {
                            other.exercise.sub_muscle
                            for k_i, other in enumerate(day.exercises)
                            if k_i != ex_idx and other.exercise.sub_muscle
                        }
                        alternatives = find_swap_alternatives(
                            item,
                            ranked_list,
                            exclude_ids=day_existing_ids - {item.exercise.id},
                            other_day_sub_muscles=other_subs,
                        )
                        if alternatives:
                            st.divider()
                            sw_c1, sw_c2 = st.columns([2.6, 1], vertical_alignment="bottom")
                            alt_options = list(range(len(alternatives)))

                            def _fmt_alt(opt_i: int, alts=alternatives) -> str:
                                cand, _sim, tag = alts[opt_i]
                                csub = SUB_MUSCLE_LABELS.get(
                                    cand.exercise.sub_muscle,
                                    MUSCLE_LABELS.get(cand.exercise.muscle_group, cand.exercise.muscle_group),
                                )
                                ceq = EQUIPMENT_LABELS.get(cand.exercise.equipment, cand.exercise.equipment)
                                return f"[{tag}] {cand.exercise.name} — {csub} · {ceq} (TOPSIS {cand.topsis_score:.2f})"

                            picked_idx = sw_c1.selectbox(
                                "Alternatif Hareket Seç (En Yakından Başlayarak)",
                                options=alt_options,
                                format_func=_fmt_alt,
                                key=f"swap_sel_{day_idx}_{ex_idx}_{item.exercise.id}",
                            )
                            if sw_c2.button(
                                "Değiştir",
                                key=f"swap_btn_{day_idx}_{ex_idx}_{item.exercise.id}",
                                use_container_width=True,
                            ):
                                chosen_cand = alternatives[picked_idx][0]
                                updated = swap_exercise_in_plan(
                                    plan,
                                    day_index=day_idx,
                                    exercise_index=ex_idx,
                                    replacement=chosen_cand,
                                    rag_explainer=get_rag(),
                                )
                                active_swaps = dict(st.session_state.get("active_swaps", {}))
                                active_swaps[f"{day_idx}:{ex_idx}"] = chosen_cand.exercise.id
                                st.session_state["active_swaps"] = active_swaps
                                save_active_state(
                                    _collect_current_cfg(),
                                    swaps=active_swaps,
                                    active_name=st.session_state.get("active_profile_name"),
                                )
                                st.session_state["weekly_plan"] = updated
                                st.session_state["toast_msg"] = f"'{chosen_cand.exercise.name}' kaydedildi."
                                st.rerun()

    if plan.mesocycle:
        st.divider()
        st.markdown("**4 Haftalık İlerleme & Deload Döngüsü**")
        m_col1, m_col2 = st.columns([1, 1.8], gap="large")
        with m_col1:
            meso_df = pd.DataFrame([
                {"Hafta": f"Hafta {wk.week_number}", "Set": wk.total_resistance_sets}
                for wk in plan.mesocycle
            ])
            meso_chart = (
                alt.Chart(meso_df)
                .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, color="#e11d48")
                .encode(
                    x=alt.X("Hafta:N", sort=None, title=""),
                    y=alt.Y("Set:Q", title="Haftalık Set"),
                    tooltip=["Hafta", "Set"],
                )
                .properties(height=200)
            )
            st.altair_chart(meso_chart, use_container_width=True)
        with m_col2:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Faz": wk.phase_name,
                        "Set": wk.total_resistance_sets,
                        "RIR": wk.rir_target,
                        "Kural": wk.progression_rule,
                    }
                    for wk in plan.mesocycle
                ]),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Faz": st.column_config.TextColumn("Faz", width="medium"),
                    "Set": st.column_config.NumberColumn("Set", width="small"),
                    "RIR": st.column_config.TextColumn("RIR", width="small"),
                    "Kural": st.column_config.TextColumn("İlerleme Kuralı", width="large"),
                },
            )

with tab2:
    if bio:
        st.markdown(f"**{bio.strategy_label}**")
        st.caption(bio.scientific_note)

        est_txt = f"~{bio.estimated_weeks_to_goal} Hafta (Hedef %{plan.profile.target_body_fat_pct})" if bio.estimated_weeks_to_goal else "Koruma / Performans"
        bf_src = "Deurenberg Tahmini" if bio.body_fat_estimated else "Kullanıcı Beyanı"
        st.markdown(
            f"""
            <div class="kpi-grid">
              <div class="kpi-card">
                <div class="kpi-label">VKİ (BMI)</div>
                <div class="kpi-val">{bio.bmi}</div>
                <div class="kpi-sub">{bio.bmi_category}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Yağ Oranı / LBM</div>
                <div class="kpi-val">%{bio.body_fat_pct} · {bio.lean_body_mass_kg} kg</div>
                <div class="kpi-sub">{bf_src}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">BMH (BMR)</div>
                <div class="kpi-val">{bio.bmr_kcal:,} kcal</div>
                <div class="kpi-sub">{bio.bmr_formula}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">TDEE</div>
                <div class="kpi-val">{bio.tdee_kcal:,} kcal</div>
                <div class="kpi-sub">{est_txt}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Zone 2 Nabız</div>
                <div class="kpi-val">{bio.zone2_hr_range}</div>
                <div class="kpi-sub">Maks: {bio.max_hr_bpm} bpm (Tanaka)</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        mc1, mc2 = st.columns([1, 1.3], gap="large")
        with mc1:
            macro_df = pd.DataFrame([
                {"Makro": "Protein", "Gram": bio.protein_g, "Kalori": bio.protein_g * 4},
                {"Makro": "Karbonhidrat", "Gram": bio.carbs_g, "Kalori": bio.carbs_g * 4},
                {"Makro": "Yağ", "Gram": bio.fat_g, "Kalori": bio.fat_g * 9},
            ])
            macro_chart = (
                alt.Chart(macro_df)
                .mark_arc(innerRadius=58)
                .encode(
                    theta=alt.Theta("Kalori:Q"),
                    color=alt.Color(
                        "Makro:N",
                        scale=alt.Scale(domain=["Protein", "Karbonhidrat", "Yağ"], range=["#e11d48", "#38bdf8", "#f59e0b"]),
                    ),
                    tooltip=["Makro", "Gram", "Kalori"],
                )
                .properties(height=240)
            )
            st.altair_chart(macro_chart, use_container_width=True)
        with mc2:
            st.dataframe(
                pd.DataFrame([
                    {"Makro": "Protein (4 kcal/g)", "Günlük (g)": bio.protein_g, "Haftalık (g)": bio.protein_g * 7, "Günlük kcal": bio.protein_g * 4},
                    {"Makro": "Karbonhidrat (4 kcal/g)", "Günlük (g)": bio.carbs_g, "Haftalık (g)": bio.carbs_g * 7, "Günlük kcal": bio.carbs_g * 4},
                    {"Makro": "Yağ (9 kcal/g)", "Günlük (g)": bio.fat_g, "Haftalık (g)": bio.fat_g * 7, "Günlük kcal": bio.fat_g * 9},
                ]),
                use_container_width=True,
                hide_index=True,
            )

with tab3:
    c_left, c_right = st.columns([1, 1.25], gap="large")
    with c_left:
        st.markdown("**AHP Kriter Ağırlıkları**")
        weights_df = pd.DataFrame([
            {"Kriter": CRITERIA_LABELS.get(k, k), "Ağırlık (%)": round(v * 100, 1)}
            for k, v in plan.ahp_weights.items()
        ])
        w_chart = (
            alt.Chart(weights_df)
            .mark_bar(cornerRadiusEnd=5, color="#e11d48")
            .encode(
                x=alt.X("Ağırlık (%):Q", title="Ağırlık (%)"),
                y=alt.Y("Kriter:N", sort="-x", title=""),
                tooltip=["Kriter", "Ağırlık (%)"],
            )
            .properties(height=210)
        )
        st.altair_chart(w_chart, use_container_width=True)

    with c_right:
        st.markdown("**Saaty İkili Karşılaştırma Matrisi (4×4)**")
        ahp_mat = build_ahp_matrix(plan.profile)
        short_lbls = ["Hedef", "Bileşik", "Seviye", "Güvenlik"]
        st.dataframe(
            pd.DataFrame(ahp_mat, index=short_lbls, columns=short_lbls).round(2),
            use_container_width=True,
        )
        st.caption(f"Tutarlılık Oranı: CR = {plan.ahp_cr:.4f} (Eşik: < 0.10)")

    st.divider()
    st.markdown("**TOPSIS Güvenli Egzersiz Sıralaması**")
    st.dataframe(
        pd.DataFrame([
            {
                "Sıra": idx,
                "Egzersiz": r.exercise.name,
                "Kategori": MUSCLE_LABELS.get(r.exercise.muscle_group, r.exercise.muscle_group),
                "Ekipman": EQUIPMENT_LABELS.get(r.exercise.equipment, r.exercise.equipment),
                "Eklem Yükü": int(r.criteria_values["joint_safety"]),
                "TOPSIS": r.topsis_score,
            }
            for idx, r in enumerate(ranked_list, start=1)
        ]),
        use_container_width=True,
        hide_index=True,
        column_config={
            "TOPSIS": st.column_config.ProgressColumn("TOPSIS", min_value=0.0, max_value=1.0, format="%.3f"),
            "Eklem Yükü": st.column_config.NumberColumn("Eklem Yükü", format="%d / 10"),
        },
    )

with tab4:
    b_left, b_right = st.columns([1.25, 1], gap="large")
    with b_left:
        st.markdown("**Haftalık Set Hacmi & Frekans**")
        muscle_df = pd.DataFrame([
            {
                "Kas Grubu": MUSCLE_LABELS.get(m, m),
                "Set": s,
                "Frekans": f"{plan.muscle_frequency.get(m, 0)}x / hafta",
            }
            for m, s in plan.muscle_set_totals.items()
        ])
        m_chart = (
            alt.Chart(muscle_df)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, color="#38bdf8")
            .encode(
                x=alt.X("Kas Grubu:N", sort=None, title=""),
                y=alt.Y("Set:Q", title="Haftalık Set"),
                tooltip=["Kas Grubu", "Set", "Frekans"],
            )
            .properties(height=230)
        )
        st.altair_chart(m_chart, use_container_width=True)

        st.dataframe(
            pd.DataFrame([
                {
                    "Bölge": MUSCLE_LABELS.get(m, m),
                    "Frekans": f"{cnt}x / hafta",
                    "Hacim": f"{plan.muscle_set_totals.get(m, 0)} set" if m != "kardiyo" else f"{cnt} seans",
                    "Durum": "Optimal (2–3x)" if (m != "kardiyo" and 2 <= cnt <= 3) else ("Aktif" if cnt > 0 else "Kısıt Dışı"),
                }
                for m, cnt in plan.muscle_frequency.items()
            ]),
            use_container_width=True,
            hide_index=True,
        )

    with b_right:
        st.markdown("**İtiş / Çekiş Dengesi & Eleme Raporu**")
        push_sets = plan.muscle_set_totals.get("gogus", 0) + plan.muscle_set_totals.get("omuz", 0)
        pull_sets = plan.muscle_set_totals.get("sirt", 0)
        ratio = round(push_sets / pull_sets, 2) if pull_sets > 0 else 0.0
        st.markdown(
            f"""
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px;">
              <div class="kpi-card"><div class="kpi-label">İtiş</div><div class="kpi-val">{push_sets} set</div></div>
              <div class="kpi-card"><div class="kpi-label">Çekiş</div><div class="kpi-val">{pull_sets} set</div></div>
              <div class="kpi-card"><div class="kpi-label">Oran</div><div class="kpi-val">{ratio}</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if pull_sets > 0 and push_sets > 0:
            if 0.7 <= ratio <= 1.65:
                st.success(f"Postür Dengesi: İtiş / Çekiş oranı ({ratio}) optimal aralıkta (0.7–1.65).")
            elif ratio > 1.65:
                st.warning(f"İtiş Baskın ({ratio}): Omuz sağlığı için 1 ek sırt/çekiş hareketi ile dengeleyebilirsiniz.")
            else:
                st.info(f"Çekiş Baskın ({ratio}): Postür açısından güvenli; dilerseniz 1 göğüs/omuz hareketi ekleyebilirsiniz.")

        if eliminated_report:
            st.caption(f"Kısıtlar nedeniyle elenen {len(eliminated_report)} egzersiz:")
            st.dataframe(
                pd.DataFrame([
                    {
                        "Egzersiz": row["Egzersiz"],
                        "Eleme Nedeni": row["Eleme Nedeni"],
                    }
                    for row in eliminated_report
                ]),
                use_container_width=True,
                hide_index=True,
                height=340,
                column_config={
                    "Egzersiz": st.column_config.TextColumn("Egzersiz", width="medium"),
                    "Eleme Nedeni": st.column_config.TextColumn("Eleme Nedeni", width="large"),
                },
            )
        else:
            st.success("Kısıt nedeniyle elenen egzersiz yok.")

with tab5:
    search_q = st.text_input("Kaynaklarda ara (yazar, konu, DOI...)", placeholder="Örn: Schoenfeld, RIR, Zone 2, protein...")
    docs = get_rag().documents
    if search_q.strip():
        q_low = search_q.strip().lower()
        docs = [d for d in docs if q_low in f"{d['title']} {d['source']} {d['content']} {d['topic']}".lower()]
    st.caption(f"{len(docs)} bilimsel kaynak listeleniyor")
    for doc in docs:
        st.markdown(
            f"""
            <div class="kb-item">
              <div class="kb-title">{doc['title']}</div>
              <div class="kb-src">{doc['source']}</div>
              <div class="kb-body">{doc['content']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
