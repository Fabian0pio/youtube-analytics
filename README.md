# 📊 YouTube Channel & Engagement Analytics Pipeline

🔗 **Live Demo:** [Otwórz dashboard na Streamlit](https://youtube-analytics-94nkghdre86g3kr4fsdwkz.streamlit.app)

Kompleksowy projekt z obszaru Data Engineering i analityki danych, który pobiera statystyki kanałów oraz filmów z **YouTube Data API v3**, zapisuje je w relacyjnej bazie **SQLite**, przetwarza za pomocą zapytań **SQL** i prezentuje wnioski w interaktywnym dashboardzie **Streamlit**.

## 🏗 Architektura i przepływ danych

1. **Extract (`src/extract.py`):** Pobieranie metadanych kanału (`subscribers`, łączne `views`, ID playlisty `uploads`) oraz parsowanie czasu trwania filmów z formatu ISO 8601 na sekundy. Obsługa przypadków brzegowych, takich jak zaplanowane transmisje live (`0s`) oraz kanały bez publicznych materiałów.
2. **Load (`src/load.py`):** Inicjalizacja znormalizowanego schematu bazy SQLite (tabele `channels` oraz `videos` połączone kluczem obcym) i idempotentny zapis (`INSERT OR REPLACE`), który zapobiega duplikowaniu rekordów przy kolejnych uruchomieniach.
3. **Analyze (`sql/analysis.sql`):** Zapytania analityczne w SQL wykorzystujące kategoryzację `CASE WHEN`, agregacje oraz funkcje okna (`ROW_NUMBER() OVER (PARTITION BY ...)`) do oceny formatów wideo, efektywności zaangażowania i konwersji subskrybentów na wyświetlenia.
4. **Visualize (`app.py`):** Interaktywny dashboard w Streamlit i Plotly umożliwiający analizę dowolnych kanałów po wpisaniu ich `@handle`, badanie zależności między długością filmu a zaangażowaniem oraz automatyczne generowanie wniosków biznesowych na podstawie wyliczonych metryk.

## 🔍 Kluczowe wnioski z analizy (próbka 150 filmów)

Na podstawie analizy 50 najnowszych materiałów z trzech polskich kanałów gamingowo-rozrywkowych (`Graf`, `LeQu`, `Natan Zgorzyk Live`):

* **Zasięg vs lojalność społeczności:** `Graf` dominuje pod względem średnich wyświetleń długich materiałów (~126 tys. wyświetleń/film, Engagement Rate `1.34%`), natomiast `Natan Zgorzyk Live` generuje **ponad dwukrotnie wyższy Engagement Rate** (`3.19%` na Long-form, `3.97%` na Shorts) przy mniejszym zasięgu (~34 tys. wyświetleń), co odzwierciedla bardziej zaangażowaną społeczność wokół kanału live.
* **Efekt „zimnego ruchu” na hitach:** Najpopularniejsze materiały (>500 tys. wyświetleń) osiągają wyraźnie niższy Engagement Rate (`1.07%–2.04%`) niż mediana dla całego kanału. Gdy algorytm wypycha film szeroko poza stałych subskrybentów, rośnie zasięg, ale spada odsetek aktywnych reakcji (lajków i komentarzy).
* **Dynamika wzrostu vs dojrzałe archiwum:** `LeQu` osiąga średnio `111.1%` wyświetleń względem liczby subskrybentów, a ostatnie 50 filmów odpowiada za `38.69%` wszystkich wyświetleń w historii kanału (silny ruch z rekomendacji). Z kolei `Graf` (`665 tys.` subskrybentów) opiera się na dużym archiwum starszych materiałów — ostatnie 50 wrzutek stanowi u niego `2.62%` całkowitych wyświetleń.

## 🛠 Stack technologiczny

* **Język:** Python 3.12
* **Ekstrakcja danych:** `requests`, `python-dotenv`, YouTube Data API v3
* **Baza danych i analityka:** SQLite3, SQL (CTE, funkcje okna, agregacje)
* **Dashboard i wizualizacja:** Streamlit, Pandas, Plotly

## 📂 Struktura projektu

```text
yt_an/
├── data/
│   └── sample.db       # Przykładowa baza demo (youtube.db ignorowana w Git)
├── sql/
│   ├── schema.sql      # Definicje tabel i kluczy obcych
│   └── analysis.sql    # Zapytania analityczne (formaty, Top-N na kanał, dynamika)
├── src/
│   ├── extract.py      # Klient YouTube API i parser czasu trwania ISO 8601
│   └── load.py         # Obsługa połączenia SQLite i zapisu upsert
├── app.py              # Interaktywny dashboard Streamlit
├── main.py             # Skrypt uruchamiający pipeline ETL z poziomu terminala
├── .env.example        # Szablon zmiennych środowiskowych
└── requirements.txt    # Zależności projektu
```

## 🚀 Uruchomienie lokalne

```bash
git clone [https://github.com/Fabian0pio/youtube-analytics.git](https://github.com/Fabian0pio/youtube-analytics.git)
cd youtube-analytics
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # wpisz swój YOUTUBE_API_KEY
streamlit run app.py
```
