import os
import requests
from dotenv import load_dotenv
import sqlite3

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")


def get_channel_info(handle: str):
    url = "https://www.googleapis.com/youtube/v3/channels"
    params = {
        "part": "snippet,statistics,contentDetails", 
        "forHandle": handle, 
        "key": API_KEY 
    }
    
    response = requests.get(url, params=params)
    if response.status_code != 200:
        return None
    data = response.json()
    if not data.get("items"):
        return None
    item = data["items"][0]
    return {
        "channel_id": item["id"],
        "title": item["snippet"]["title"],
        "subscribers": int(item["statistics"].get("subscriberCount", 0)),
        "views": int(item["statistics"].get("viewCount", 0)),
        "video_count": int(item["statistics"].get("videoCount", 0)),
        "uploads_playlist_id": item["contentDetails"]["relatedPlaylists"]["uploads"],
    }
def get_video_ids(playlist_id: str, limit: int = 100) -> list[str]:
    video_ids = []
    next_page_token = None
    url = "https://www.googleapis.com/youtube/v3/playlistItems"
#paginacja
    while len(video_ids) < limit:
        params = {
            "part": "contentDetails",
            "playlistId": playlist_id,
            "maxResults": 50,
            "key": API_KEY,
        }
        if next_page_token:
            params["pageToken"] = next_page_token

        response = requests.get(url, params=params)
        if response.status_code != 200:
            print(f"Błąd API: {response.status_code}")
            break

        data = response.json()
        for item in data.get("items", []):
            video_ids.append(item["contentDetails"]["videoId"])

        next_page_token = data.get("nextPageToken")
        if not next_page_token:
            break

    return video_ids[:limit]
#batching
def get_video_details(video_ids: list[str]) -> list[dict]:
    videos = []
    url = "https://www.googleapis.com/youtube/v3/videos"
    
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        params = {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(batch),
            "key": API_KEY
        }
        response = requests.get(url, params=params)
        if response.status_code != 200:
            print("error")
            continue
        for item in response.json().get("items", []):
            videos.append({
                "video_id": item["id"],
                "title": item["snippet"]["title"],
                "published_at": item["snippet"]["publishedAt"],
                "duration": item["contentDetails"]["duration"],
                "views": int(item["statistics"].get("viewCount", 0)),
                "likes": int(item["statistics"].get("likeCount", 0)),
                "comments": int(item["statistics"].get("commentCount", 0)),
            })
    return videos
#database

    
if __name__ == "__main__":
    channel = get_channel_info("@NatanZgorzykLive")
    if channel:
        ids = get_video_ids(channel["uploads_playlist_id"], limit=100)
        videos = get_video_details(ids)
        print(f"Pobrano szczegóły {len(videos)} filmów")
        if videos:
            print(videos[0])
            
    


