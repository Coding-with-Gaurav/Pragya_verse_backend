from pymongo import MongoClient
import uuid
from datetime import datetime
import logging

class Playlist:
    def __init__(self):
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client['song_db']
        self.collection = self.db['playlists']

    def create(self, user_id, name, song_ids):
        try:
            playlist_id = str(uuid.uuid4())
            playlist = {
                'playlist_id': playlist_id,
                'user_id': user_id,
                'name': name,
                'song_ids': song_ids,
                'created_at': datetime.utcnow()
            }
            self.collection.insert_one(playlist)
            logging.info(f"Playlist created: {playlist_id}")
            return playlist_id
        except Exception as e:
            logging.error(f"Error creating playlist: {str(e)}")
            raise

    def get_by_user(self, user_id):
        return list(self.collection.find({'user_id': user_id}))