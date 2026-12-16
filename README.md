# FORMA — Bilimsel Antrenman & Enerji Planlayıcı

**Tam Adı:** Çok Kriterli Karar Verme (AHP-TOPSIS), Biyometrik Enerji Metabolizması ve RAG Tabanlı Kişiselleştirilmiş Antrenman Programı Asistanı  
**Akronim:** **FORMA** *(Fiziksel Optimizasyon ve Rehberlik için Matematiksel Asistan)*

## Sistem Mimarisi

```
Kullanıcı Profili & Biyometri (Boy, Kilo, Yaş, Cinsiyet, Yağ %, Hedef, Ekipman, Sakatlık)
   → Deterministik Sakatlık & Ekipman Güvenlik Filtresi (%100 Eleme + Eleme Raporu)
   → 4×4 AHP (CR < 0.10) + TOPSIS Çok Kriterli Puanlama
   → Alt-Kas Çeşitlilikli Haftalık Program + 4 Haftalık Progressive Overload & Deload
   → Biyometrik Enerji & Nabız Modeli (Katch-McArdle / Mifflin-St Jeor + Tanaka Zone 2)
   → TF-IDF RAG (30 Hakemli DOI/PMID Makale + Opsiyonel Groq LLM)
   → Minimalist Streamlit Arayüzü (Anatomik Haritalar, Akıllı Hareket Değiştirme, .md/.csv)
```

## Öne Çıkan Özellikler
- **53 Bilimsel Egzersiz & 7 Kardiyo Modalitesi** (`data/exercises.json`): Alt kas bölgesi (`sub_muscle`) etiketli, aynı günde aynı hareket veya aynı kas başını tekrar etmeyen programlama.
- **30 Hakemli DOI/PMID Kaynaklı RAG** (`data/knowledge_base.json`): 2001–2025 arası güncel meta-analizler (Schoenfeld, Robinson 2024, Currier 2023, Singer 2024, Pelland 2025, Maeo, Murphy & Koehler 2022, Slater 2019, Jäger 2017, Morton 2018, Schumann 2022, Bell 2023, Lamon 2021, Tanaka 2001).
- **Biyometri & Enerji Motoru** (`forma/biometrics.py`): VKİ, LBM, BMH, TDEE, kas koruyucu kalori bütçesi ($\le 500$ kcal açık / $+200\text{--}350$ kcal fazlalık), makro dağılımı ve kişisel Zone 2 nabız aralığı.
- **Akıllı Hareket Değiştirme (Swap) & Yerel Profil Kalıcılığı** (`forma/planner.py`, `forma/storage.py`): Benzerlik + TOPSIS sırasıyla güvenli alternatif önerisi ve KVKK uyumlu yerel kayıt.
- **Gerçekçi Ön/Arka Anatomik Kas Haritaları** (`assets/anatomy/`).

## Proje Yapısı
- `app.py` — Streamlit web arayüzü
- `baslat.bat` — Windows için tek tıkla başlatıcı
- `forma/` — `models.py`, `filters.py`, `mcdm.py`, `biometrics.py`, `planner.py`, `rag.py`, `storage.py`, `visuals.py`
- `data/` — `exercises.json` (53 egzersiz), `knowledge_base.json` (30 DOI/PMID kaynak)
- `assets/anatomy/` — 5 yüksek çözünürlüklü anatomik kas aktivasyon görseli
- `tests/test_scenarios.py` — 20 otomatik doğrulama testi (**20 / 20 PASSED**)
- `FORMA_Proje_Sunum_ve_Raporu.docx` — PDF şablonuna uygun Word proje raporu
- `FORMA_Sunum.pptx` — 10 slaytlık sınıf içi sunum destesi

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py
```

Otomatik testleri çalıştırmak için:

```bash
pytest -v
```

> **Etik & Sorumluluk Notu:** Bu sistem bilgilendirme amaçlı matematiksel karar destek aracıdır; doktor, diyetisyen veya fizyoterapist tavsiyesi yerine geçmez. Kişisel veriler harici sunucuya gönderilmez.
