# import json
# from pymongo import MongoClient

# def update_full_lyrics(json_path="data.json"):
#     # Connect to MongoDB
#     client = MongoClient("mongodb://localhost:27017/")
#     db = client["song_db"]
#     collection = db["songs"]

#     # Load JSON data
#     with open(json_path, "r", encoding="utf-8") as f:
#         songs_data = json.load(f)

#     updated_count = 0

#     for song in songs_data:
#         song_id = song.get("song_id")
#         title = song.get("title")
#         full_lyrics = song.get("full_lyrics", "").strip()

#         if not full_lyrics:
#             continue  # Skip empty ones

#         # Try matching by song_id first, fallback to title if not found
#         result = collection.update_one(
#             {"$or": [{"song_id": song_id}, {"title": title}]},
#             {"$set": {"full_lyrics": full_lyrics}}
#         )

#         if result.modified_count > 0:
#             print(f"✅ Updated: {title}")
#             updated_count += 1
#         else:
#             print(f"⚠️ Not found or already up-to-date: {title}")

#     print(f"\n🎵 Update complete — {updated_count} songs updated.")

# if __name__ == "__main__":
#     update_full_lyrics("data.json")



# from pymongo import MongoClient

# client = MongoClient('mongodb://localhost:27017/')
# db = client['song_db']
# songs = db['songs']

# # Rename field 'full_lyrics' → 'lyrics' across all documents
# songs.update_many({}, {'$rename': {'full_lyrics': 'lyrics'}})

# print("✅ All songs updated: full_lyrics → lyrics")



# from pymongo import MongoClient

# client = MongoClient('mongodb://localhost:27017/')
# db = client['song_db']

# db.users.update_one(
#     { "user_id": "561d623a-db46-42fd-8788-595c0b80a0e7" },
#     { 
#         "$set": { 
#             "age": 25, 
#             "gender": "M", 
#             "preferences": ["Yuva Jagriti", "Nari Jagran", "Vichar Kranti", "Nasha Mukti", "Gayatri Mata Bhajan"] 
#         } 
#     },
#     upsert=True
# )

# print("USER PROFILE FIXED! NOW HARD REFRESH BROWSER!")




from pymongo import MongoClient
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
collection = db['interactions']

# Add play_count = 1 to all interactions missing it
result = collection.update_many(
    { "play_count": { "$exists": False } },
    { "$set": { "play_count": 1 } }
)

# Print result
print(f"Updated {result.modified_count} interactions with play_count = 1")
print(f"Matched {result.matched_count} documents")

if result.modified_count > 0:
    print("PLAY_COUNT FIXED! NOW RUN: redis-cli flushall && python test_recs.py")
else:
    print("No changes needed. All interactions already have play_count.")