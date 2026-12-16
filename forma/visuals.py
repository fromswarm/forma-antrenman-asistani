from pathlib import Path
from typing import Iterable, Tuple

from .models import MUSCLE_LABELS


ANATOMY_DIR = Path(__file__).resolve().parent.parent / "assets" / "anatomy"


def select_anatomy_plate(primary_muscles: Iterable[str]) -> Tuple[Path, str]:
    """Select the most accurate realistic anatomical illustration for the day's target muscles."""
    muscles = {m for m in primary_muscles if m != "kardiyo"}

    has_lower = "bacak" in muscles
    has_push = bool({"gogus", "omuz"} & muscles)
    has_pull = "sirt" in muscles

    if has_lower and (has_push or has_pull):
        filename, label = "full_body.jpg", "Tüm Vücut Aktivasyonu"
    elif has_lower and not (has_push or has_pull):
        filename, label = "lower_body.jpg", "Alt Vücut & Merkez Aktivasyonu"
    elif has_push and has_pull:
        filename, label = "upper_body.jpg", "Üst Vücut Aktivasyonu"
    elif has_push and not has_pull:
        filename, label = "push.jpg", "İtiş Grubu (Göğüs / Omuz / Triceps)"
    elif has_pull and not has_push:
        filename, label = "pull.jpg", "Çekiş Grubu (Sırt / Biceps / Arka Omuz)"
    else:
        filename, label = "full_body.jpg", "Genel Kas Aktivasyonu"

    return ANATOMY_DIR / filename, label


def render_muscle_tags_html(
    primary_muscles: Iterable[str],
    secondary_muscles: Iterable[str] = (),
) -> str:
    """Return minimal, clean HTML legend pills for primary and secondary worked muscles."""
    primary = sorted({m for m in primary_muscles if m != "kardiyo"})
    secondary = sorted({m for m in secondary_muscles if m != "kardiyo"} - set(primary))

    p_tags = "".join(
        f'<span class="m-tag m-primary">{MUSCLE_LABELS.get(m, m)}</span>'
        for m in primary
    )
    s_tags = "".join(
        f'<span class="m-tag m-secondary">{MUSCLE_LABELS.get(m, m)}</span>'
        for m in secondary
    )

    return (
        f'<div class="m-tags-wrap">'
        f'{p_tags}{s_tags}'
        f'</div>'
        f'<div class="m-legend">'
        f'<span><i class="dot dot-p"></i>Birincil</span>'
        f'<span><i class="dot dot-s"></i>İkincil</span>'
        f'<span><i class="dot dot-t"></i>Yardımcı</span>'
        f'</div>'
    )
