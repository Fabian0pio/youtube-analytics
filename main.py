from src.extract import get_channel_info, get_video_ids, get_video_details
from src.load import init_db, save_channel, save_videos

DEFAULT_CHANNELS = ["@NatanZgorzykLive", "@Graf", "@lequlol"]


def run_pipeline(handles: list[str] | None = None, limit: int = 50) -> list[str]:
    target_handles = handles if handles else DEFAULT_CHANNELS
    conn = init_db()
    processed_ids = []

    for handle in target_handles:
        clean_handle = handle.strip()
        if not clean_handle:
            continue

        channel = get_channel_info(clean_handle)
        if channel is None:
            print(f"Nie znaleziono kanału: {clean_handle}")
            continue

        save_channel(conn, channel)
        processed_ids.append(channel["channel_id"])

        video_ids = get_video_ids(channel["uploads_playlist_id"], limit=limit)
        videos = get_video_details(video_ids)
        if videos:
            save_videos(conn, channel["channel_id"], videos)
            print(f"Zapisano {len(videos)} filmów dla {channel['title']}")

    conn.close()
    return processed_ids


if __name__ == "__main__":
    run_pipeline()