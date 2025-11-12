# extract_songs.py
from pymongo import MongoClient
import json
import logging

# SETUP
client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
songs_collection = db['songs']

# LOGGING
logging.basicConfig(level=logging.INFO)

def extract_important_fields():
    print("Extracting important song fields from DB...\n")
    
    # IMPORTANT FIELDS ONLY
    projection = {
        '_id': 0,
        'song_id': 1,
        'title': 1,
        'category': 1,
        'audio_path': 1,
        'lyrics_snippet': 1,
        'lyrics': 1,
        'duration': 1  # agar hai to
    }
    
    songs = list(songs_collection.find({}, projection))
    
    if not songs:
        print("No songs found in DB!")
        return
    
    # PRETTY PRINT
    print(f"Total Songs Found: {len(songs)}\n")
    print("="*80)
    
    for i, song in enumerate(songs, 1):
        print(f"{i}. [{song.get('song_id', 'N/A')}] {song.get('title', 'No Title')}")
        print(f"   Category: {song.get('category', 'N/A')}")
        print(f"   Audio: {song.get('audio_path', 'N/A')}")
        print(f"   Snippet: {song.get('lyrics_snippet', 'N/A')[:60]}...")
        print("-" * 50)
    
    # SAVE TO FILE
    filename = "song_db_dump.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(songs, f, indent=2, ensure_ascii=False)
    
    print(f"\nAll data saved to: {filename}")
    print(f"Send this file to me for full analysis!")

if __name__ == "__main__":
    extract_important_fields()