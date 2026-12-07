import os
import re
import sqlite3

DB_PATH = "data/youtube.db"
SCHEMA_PATH = "sql/schema.sql"


def parse_duration(duration: str) -> int:
    if not duration:
        return 0
    match = re.match(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", duration)
    if not match:
        return 0
    days, hours, minutes, seconds = (int(x) if x else 0 for x in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def init_db() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    return conn


def save_channel(conn: sqlite3.Connection, channel: dict) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO channels (channel_id, title, subscribers, views, video_count)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            channel["channel_id"],
            channel["title"],
            channel["subscribers"],
            channel["views"],
            channel["video_count"],
        ),
    )
    conn.commit()


def save_videos(conn: sqlite3.Connection, channel_id: str, videos: list[dict]) -> None:
    rows = [
        (
            v["video_id"],
            channel_id,
            v["title"],
            v["published_at"],
            parse_duration(v["duration"]),
            v["views"],
            v["likes"],
            v["comments"],
        )
        for v in videos
    ]
    conn.executemany(
        """
        INSERT OR REPLACE INTO videos (
            video_id, channel_id, title, published_at,
            duration_seconds, views, likes, comments
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()

def save_channel(conn:sqlite3.Connection, channel: dict) -> None:
    conn.execute("""INSERT OR REPLACE INTO channels 
                 (channel_id, title, subscribers, views, video_count) 
                 VALUES (?, ?, ?, ?, ?)""", (channel["channel_id"], channel["title"], channel["subscribers"], channel["views"], channel["video_count"] ))
    conn.commit()

def parse_duration(duration: str) -> int:
    pattern = r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$"
    match = re.match(pattern, duration)
    if match is None:
        return 0
    days, hours, minutes, seconds = match.groups()
    days = int(days) if days else 0
    hours = int(hours) if hours else 0
    minutes = int(minutes) if minutes else 0
    seconds = int(seconds) if seconds else 0
    return days * 86400 + hours * 3600 + minutes * 60 + seconds

def save_videos (conn: sqlite3.Connection, channel_id: str, videos: list[dict]) -> None:
    rows = []
    for v in videos:
        rows.append((v["video_id"], channel_id, v["title"], v["published_at"], parse_duration(v["duration"]), v["views"], v["likes"], v["comments"]))
    conn.executemany("""INSERT OR REPLACE INTO videos (video_id, channel_id, title, published_at, duration_seconds, views, likes, comments) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", rows)
    conn.commit()

if __name__ == "__main__":
    conn = init_db()

    test_channel = {
        "channel_id": "UC_test_123",
        "title": "Testowy Kanal",
        "subscribers": 1000,
        "views": 50000,
        "video_count": 10,
    }
    test_videos = [
        {
            "video_id": "vid_test_1",
            "title": "Testowy Film",
            "published_at": "2026-12-01T12:00:00Z",
            "duration": "PT10M5S",
            "views": 500,
            "likes": 50,
            "comments": 5,
        }
    ]

    save_channel(conn, test_channel)
    save_videos(conn, "UC_test_123", test_videos)

    print(conn.execute("SELECT * FROM videos").fetchall())
    conn.close()