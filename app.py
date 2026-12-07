import os
import shutil
import pandas as pd
import plotly.express as px
import streamlit as st

from main import run_pipeline
from src.load import init_db

DB_PATH = "data/youtube.db"

st.set_page_config(
    page_title="YouTube Channel Analytics",
    page_icon="📊",
    layout="wide",
)


def load_data(channel_ids: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    if (not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) < 20000) and os.path.exists("data/sample.db"):
        os.makedirs("data", exist_ok=True)
        shutil.copy("data/sample.db", DB_PATH)

    conn = init_db()
    if channel_ids:

        placeholders = ",".join("?" for _ in channel_ids)
        channels_df = pd.read_sql_query(
            f"SELECT * FROM channels WHERE channel_id IN ({placeholders})",
            conn,
            params=channel_ids,
        )
        videos_df = pd.read_sql_query(
            f"""
            SELECT v.*, c.title AS channel
            FROM videos v
            INNER JOIN channels c ON v.channel_id = c.channel_id
            WHERE v.channel_id IN ({placeholders})
              AND v.duration_seconds > 0
              AND v.views > 0
            """,
            conn,
            params=channel_ids,
        )
    else:
        channels_df = pd.read_sql_query("SELECT * FROM channels", conn)
        videos_df = pd.read_sql_query(
            """
            SELECT v.*, c.title AS channel
            FROM videos v
            INNER JOIN channels c ON v.channel_id = c.channel_id
            WHERE v.duration_seconds > 0
              AND v.views > 0
            """,
            conn,
        )
    conn.close()
    return channels_df, videos_df


def enrich_videos(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    df["duration_min"] = (df["duration_seconds"] / 60.0).round(2)
    df["like_rate"] = (df["likes"] * 100.0 / df["views"]).round(2)
    df["comment_rate"] = (df["comments"] * 100.0 / df["views"]).round(3)
    df["engagement_rate"] = ((df["likes"] + df["comments"]) * 100.0 / df["views"]).round(2)
    df["format"] = df["duration_seconds"].apply(
        lambda s: "Shorts (≤60s)" if s <= 60 else "Long (>60s)"
    )

    def bucket_duration(sec: int) -> str:
        if sec <= 60:
            return "1. Shorts (≤1 min)"
        if sec <= 600:
            return "2. Krótkie (1–10 min)"
        if sec <= 1500:
            return "3. Średnie (10–25 min)"
        return "4. Długie (25+ min)"

    df["duration_bucket"] = df["duration_seconds"].apply(bucket_duration)
    df["url"] = "https://www.youtube.com/watch?v=" + df["video_id"]
    return df


def generate_insights(channels_df: pd.DataFrame, videos_df: pd.DataFrame) -> list[str]:
    insights = []
    if videos_df.empty or channels_df.empty:
        return insights

    # 1. Optymalny przedział długości (tylko grupy z min. 2 filmami)
    bucket_stats = (
        videos_df.groupby("duration_bucket", as_index=False)
        .agg(
            count=("video_id", "count"),
            avg_er=("engagement_rate", "mean"),
            avg_views=("views", "mean"),
            avg_comments=("comment_rate", "mean"),
        )
    )
    reliable_buckets = bucket_stats[bucket_stats["count"] >= 2]
    if not reliable_buckets.empty:
        best_bucket = reliable_buckets.sort_values("avg_er", ascending=False).iloc[0]
        insights.append(
            f"**Najwyższe zaangażowanie generuje przedział `{best_bucket['duration_bucket'][3:]}`** — "
            f"średni Engagement Rate wynosi **{best_bucket['avg_er']:.2f}%** "
            f"(przy średnio **{best_bucket['avg_views']:,.0f}** wyświetleń na próbie {int(best_bucket['count'])} filmów)."
        )

    # 2. Ostrzeżenie o pojedynczych outlierach (pułapka średniej)
    small_buckets = bucket_stats[bucket_stats["count"] == 1]
    for _, row in small_buckets.iterrows():
        if row["avg_views"] > videos_df["views"].median() * 2:
            insights.append(
                f"**Uwaga na pojedynczy outlier w `{row['duration_bucket'][3:]}`:** "
                f"tylko 1 materiał w tej kategorii ma **{row['avg_views']:,.0f}** wyświetleń — "
                f"nie traktuj tego jako powtarzalnego wyniku formatu."
            )

    # 3. Korelacja czasu trwania z komentarzami i lajkami
    if len(videos_df) >= 5:
        corr_comments = videos_df["duration_seconds"].corr(videos_df["comment_rate"])
        corr_likes = videos_df["duration_seconds"].corr(videos_df["like_rate"])

        if pd.notna(corr_comments) and abs(corr_comments) >= 0.25:
            direction = "rośnie" if corr_comments > 0 else "spada"
            insights.append(
                f"**Długość a dyskusja (r = {corr_comments:.2f}):** wraz z wydłużaniem materiału "
                f"odsetek komentarzy wyraźnie **{direction}**."
            )
        elif pd.notna(corr_comments):
            insights.append(
                f"**Brak liniowej zależności między czasem trwania a liczbą komentarzy (r = {corr_comments:.2f})** — "
                f"o dyskusji decyduje temat filmu, a nie sama długość."
            )

        if pd.notna(corr_likes) and abs(corr_likes) >= 0.25:
            direction = "wyższy" if corr_likes > 0 else "niższy"
            insights.append(
                f"**Długość a reakcje (r = {corr_likes:.2f}):** dłuższe filmy osiągają **{direction}** stosunek lajków do wyświetleń."
            )

    # 4. Zjawisko "zimnego ruchu" na viralach (top 10% wyświetleń vs mediana ER)
    if len(videos_df) >= 10:
        top_threshold = videos_df["views"].quantile(0.9)
        top_er = videos_df[videos_df["views"] >= top_threshold]["engagement_rate"].mean()
        median_er = videos_df["engagement_rate"].median()
        if top_er < median_er * 0.8:
            insights.append(
                f"**Efekt zimnego ruchu na hitach:** 10% najpopularniejszych filmów ma średni ER **{top_er:.2f}%** "
                f"(poniżej mediany **{median_er:.2f}%**). Gdy algorytm wypycha film szeroko poza subskrybentów, "
                f"rośnie zasięg, ale spada odsetek aktywnych reakcji."
            )

    # 5. Porównanie między kanałami lub audyt skali pojedynczego kanału
    merged = videos_df.groupby("channel_id", as_index=False).agg(
        avg_views=("views", "mean"),
        sum_views=("views", "sum"),
        avg_er=("engagement_rate", "mean"),
    ).merge(channels_df, on="channel_id")

    for _, ch in merged.iterrows():
        if ch["subscribers"] > 0:
            v_to_s = (ch["avg_views"] * 100.0) / ch["subscribers"]
            if v_to_s >= 100:
                insights.append(
                    f"**{ch['title']} — wysoka dynamika wzrostu:** średnia wyświetleń nowych filmów to **{v_to_s:.1f}%** "
                    f"liczby subskrybentów (kanał mocno przebija się w rekomendacjach poza stałą bazę widzów)."
                )

    if len(merged) > 1:
        er_leader = merged.sort_values("avg_er", ascending=False).iloc[0]
        views_leader = merged.sort_values("avg_views", ascending=False).iloc[0]
        if er_leader["channel_id"] != views_leader["channel_id"]:
            insights.append(
                f"**Zasięg vs lojalność:** `{views_leader['title']}` wygrywa zasięgiem "
                f"(śr. **{views_leader['avg_views']:,.0f}** wyświetleń), ale to `{er_leader['title']}` "
                f"ma najbardziej zaangażowaną widownię (**{er_leader['avg_er']:.2f}%** ER)."
            )

    return insights


# --- SIDEBAR ---
st.sidebar.header("Konfiguracja analizy")
handles_input = st.sidebar.text_area(
    "Wpisz @ kanałów (jeden lub kilka po przecinku / nowej linii):",
    value="@NatanZgorzykLive, @Graf, @lequlol",
    height=100,
)
video_limit = st.sidebar.slider("Liczba najnowszych filmów na kanał", min_value=10, max_value=100, value=50, step=10)

if st.sidebar.button("Pobierz i analizuj", type="primary", use_container_width=True):
    raw_items = handles_input.replace("\n", ",").split(",")
    parsed_handles = [h.strip() for h in raw_items if h.strip()]

    if not parsed_handles:
        st.sidebar.error("Wpisz przynajmniej jeden @handle.")
    else:
        with st.spinner("Pobieranie danych z YouTube API i zapis do SQLite..."):
            processed_ids = run_pipeline(handles=parsed_handles, limit=video_limit)
            if processed_ids:
                st.session_state["active_ids"] = processed_ids
            else:
                st.sidebar.error("Nie znaleziono żadnego z podanych kanałów. Sprawdź pisownię @handle.")

# --- GŁÓWNY WIDOK ---
st.title("📊 YouTube Channel & Engagement Analytics")

active_ids = st.session_state.get("active_ids")
channels_df, raw_videos_df = load_data(active_ids)
videos_df = enrich_videos(raw_videos_df)

if videos_df.empty:
    st.info(
        "Baza jest pusta lub nie wybrano jeszcze kanałów. "
        "Wpisz jeden lub kilka `@handle` w panelu po lewej stronie i kliknij **Pobierz i analizuj**."
    )
    st.stop()

selected_names = ", ".join(channels_df["title"].tolist())
st.caption(f"Analizowane kanały: **{selected_names}** | Próba: **{len(videos_df)}** opublikowanych materiałów")

# KPI
col1, col2, col3, col4 = st.columns(4)
col1.metric("Przeanalizowane filmy", f"{len(videos_df)}")
col2.metric("Śr. wyświetlenia", f"{videos_df['views'].mean():,.0f}")
col3.metric("Śr. Engagement Rate", f"{videos_df['engagement_rate'].mean():.2f}%")
col4.metric("Śr. długość materiału", f"{videos_df['duration_min'].mean():.1f} min")

st.divider()

# WNIOSKI
st.subheader("Wnioski wyliczone z danych")
insights = generate_insights(channels_df, videos_df)
for item in insights:
    st.markdown(f"- {item}")

st.divider()

# WYKRES 1: Długość filmu vs Engagement (Lajki + Komentarze)
st.subheader("Czas trwania materiału a zaangażowanie (lajki + komentarze)")
fig_scatter = px.scatter(
    videos_df,
    x="duration_min",
    y="engagement_rate",
    size="views",
    color="channel",
    hover_name="title",
    hover_data={
        "duration_min": ":.1f",
        "views": ":,",
        "likes": ":,",
        "comments": ":,",
        "like_rate": ":.2f",
        "comment_rate": ":.3f",
        "engagement_rate": ":.2f",
    },
    labels={
        "duration_min": "Długość filmu (minuty)",
        "engagement_rate": "Engagement Rate (%)",
        "channel": "Kanał",
        "views": "Wyświetlenia",
    },
)
st.plotly_chart(fig_scatter, use_container_width=True)

# WYKRES 2 i 3 obok siebie
left_col, right_col = st.columns(2)

with left_col:
    st.subheader("Przedziały czasowe: Like Rate vs Comment Rate")
    bucket_agg = (
        videos_df.groupby("duration_bucket", as_index=False)
        .agg(
            like_rate=("like_rate", "mean"),
            comment_rate=("comment_rate", "mean"),
            count=("video_id", "count"),
        )
        .sort_values("duration_bucket")
    )
    bucket_melted = bucket_agg.melt(
        id_vars=["duration_bucket", "count"],
        value_vars=["like_rate", "comment_rate"],
        var_name="Metryka",
        value_name="Procent (%)",
    )
    bucket_melted["Metryka"] = bucket_melted["Metryka"].map(
        {"like_rate": "Like Rate (%)", "comment_rate": "Comment Rate (%)"}
    )
    fig_buckets = px.bar(
        bucket_melted,
        x="duration_bucket",
        y="Procent (%)",
        color="Metryka",
        barmode="group",
        labels={"duration_bucket": "Przedział długości filmu"},
    )
    st.plotly_chart(fig_buckets, use_container_width=True)

with right_col:
    if len(channels_df) > 1:
        st.subheader("Porównanie kanałów: konwersja subów na wyświetlenia")
        comp_df = (
            videos_df.groupby("channel_id", as_index=False)
            .agg(avg_views=("views", "mean"), avg_er=("engagement_rate", "mean"))
            .merge(channels_df, on="channel_id")
        )
        comp_df["views_to_subs_pct"] = (
            comp_df["avg_views"] * 100.0 / comp_df["subscribers"].replace(0, pd.NA)
        ).round(1)
        fig_comp = px.bar(
            comp_df,
            x="title",
            y="views_to_subs_pct",
            color="title",
            text="views_to_subs_pct",
            labels={
                "title": "Kanał",
                "views_to_subs_pct": "Śr. wyświetlenia / Subskrybenci (%)",
            },
        )
        fig_comp.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_comp.update_layout(showlegend=False)
        st.plotly_chart(fig_comp, use_container_width=True)
    else:
        st.subheader("Shorts vs Long: średnie wyświetlenia")
        fmt_df = (
            videos_df.groupby("format", as_index=False)
            .agg(avg_views=("views", "mean"), count=("video_id", "count"))
        )
        fig_fmt = px.bar(
            fmt_df,
            x="format",
            y="avg_views",
            color="format",
            text="count",
            labels={"format": "Format", "avg_views": "Średnie wyświetlenia"},
        )
        fig_fmt.update_traces(texttemplate="%{text} filmów", textposition="outside")
        fig_fmt.update_layout(showlegend=False)
        st.plotly_chart(fig_fmt, use_container_width=True)

# TABELA SZCZEGÓŁOWA
st.subheader("Szczegółowe zestawienie materiałów")
display_cols = [
    "channel",
    "title",
    "duration_min",
    "views",
    "likes",
    "comments",
    "engagement_rate",
    "url",
]
st.dataframe(
    videos_df[display_cols].sort_values("views", ascending=False),
    use_container_width=True,
    hide_index=True,
    column_config={
        "channel": "Kanał",
        "title": "Tytuł",
        "duration_min": st.column_config.NumberColumn("Czas (min)", format="%.1f"),
        "views": st.column_config.NumberColumn("Wyświetlenia", format="%d"),
        "likes": st.column_config.NumberColumn("Lajki", format="%d"),
        "comments": st.column_config.NumberColumn("Komentarze", format="%d"),
        "engagement_rate": st.column_config.NumberColumn("ER (%)", format="%.2f%%"),
        "url": st.column_config.LinkColumn("Link", display_text="Otwórz"),
    },
)