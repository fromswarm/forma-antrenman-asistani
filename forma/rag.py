import json
from pathlib import Path
from typing import Dict, List, Optional

import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .models import GOAL_LABELS, INJURY_LABELS, MUSCLE_LABELS, PrescribedExercise, UserProfile, WeeklyPlan


class RagExplainer:
    """TF-IDF based lightweight RAG retriever with optional Groq LLM and offline template fallback."""

    def __init__(self, kb_path: Optional[Path] = None):
        path = kb_path or (Path(__file__).resolve().parent.parent / "data" / "knowledge_base.json")
        with open(path, "r", encoding="utf-8") as f:
            self.documents: List[Dict[str, str]] = json.load(f)

        corpus = [f"{d['topic']} {d['title']} {d['content']}" for d in self.documents]
        self.vectorizer = TfidfVectorizer()
        self.doc_matrix = self.vectorizer.fit_transform(corpus)

    def retrieve(self, query: str, top_k: int = 2) -> List[Dict[str, str]]:
        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.doc_matrix).flatten()
        top_indices = sims.argsort()[::-1][:top_k]
        return [self.documents[int(i)] for i in top_indices]

    def _build_query(self, item: PrescribedExercise, profile: UserProfile) -> str:
        injury_terms = " ".join(INJURY_LABELS.get(i, i) for i in profile.injuries)
        goal_term = GOAL_LABELS.get(profile.goal, profile.goal)
        muscle_term = MUSCLE_LABELS.get(item.exercise.muscle_group, item.exercise.muscle_group)
        return f"{goal_term} {muscle_term} {item.exercise.name} {item.exercise.mechanic} {injury_terms}"

    def _offline_explanation(
        self,
        item: PrescribedExercise,
        profile: UserProfile,
        snippets: List[Dict[str, str]],
    ) -> str:
        goal_label = GOAL_LABELS.get(profile.goal, profile.goal)
        muscle_label = MUSCLE_LABELS.get(item.exercise.muscle_group, item.exercise.muscle_group)
        primary_snippet = snippets[0] if snippets else None

        parts = [
            f"**Neden Seçildi?** {item.exercise.name}, **{muscle_label}** grubu için "
            f"**{goal_label}** hedefinize göre TOPSIS puanında **{item.topsis_score:.2f}** skoru almıştır."
        ]
        if profile.injuries:
            inj_text = ", ".join(INJURY_LABELS.get(i, i) for i in profile.injuries)
            parts.append(f"Seçilen hareket, belirttiğiniz **{inj_text}** kısıtlarına karşı güvenli havuzdan seçilmiştir.")
        if primary_snippet:
            parts.append(f"**Bilimsel Dayanak ({primary_snippet['source']}):** {primary_snippet['content']}")
        parts.append(f"**Teknik İpucu:** {item.exercise.cues}")
        return " ".join(parts)

    def _groq_explanation(
        self,
        item: PrescribedExercise,
        profile: UserProfile,
        snippets: List[Dict[str, str]],
        api_key: str,
        model: str = "llama-3.1-8b-instant",
    ) -> Optional[str]:
        context = "\n".join(f"- [{s['source']}] {s['content']}" for s in snippets)
        injuries_text = ", ".join(profile.injuries) if profile.injuries else "Yok"
        prompt = (
            "Sen FORMA antrenman asistanısın. Egzersiz seçimi matematiksel olarak yapılmıştır, "
            "programı değiştirme. Yalnızca aşağıdaki kaynaklara ve teknik bilgilere dayanarak "
            "2-3 cümlelik kısa, net ve Türkçe bir açıklama yaz.\n\n"
            f"Hedef: {GOAL_LABELS.get(profile.goal, profile.goal)}\n"
            f"Sakatlık Kısıtları: {injuries_text}\n"
            f"Egzersiz: {item.exercise.name} (TOPSIS Skoru: {item.topsis_score:.2f})\n"
            f"Teknik İpucu: {item.exercise.cues}\n"
            f"Kaynak Metinler:\n{context}\n"
        )
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "max_tokens": 220,
                },
                timeout=8,
            )
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception:
            return None
        return None

    def enrich_plan_with_explanations(
        self,
        plan: WeeklyPlan,
        groq_api_key: Optional[str] = None,
    ) -> WeeklyPlan:
        """Attach RAG-grounded explanations and source citations to every prescribed exercise."""
        for day in plan.days:
            for item in day.exercises:
                query = self._build_query(item, plan.profile)
                snippets = self.retrieve(query, top_k=2)
                item.sources = [s["source"] for s in snippets]

                explanation = None
                if groq_api_key and groq_api_key.strip():
                    explanation = self._groq_explanation(item, plan.profile, snippets, groq_api_key.strip())

                if not explanation:
                    explanation = self._offline_explanation(item, plan.profile, snippets)

                item.explanation = explanation
        return plan
