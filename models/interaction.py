from pymongo import MongoClient
import logging
from datetime import datetime, timezone
datetime.now(timezone.utc)


class Interaction:
    def __init__(self):
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client['song_db']
        self.collection = self.db['interactions']

    def log_play(self, user_id, song_id):
        try:
            result = self.collection.update_one(
                {'user_id': user_id, 'song_id': song_id},
                {
                    '$set': {'timestamp': datetime.now(timezone.utc)},
                    '$inc': {'play_count': 1}
                },
                upsert=True
            )
            logging.info(f"Play logged: user={user_id}, song={song_id}, upserted={result.upserted_id is not None}")
        except Exception as e:
            logging.error(f"Error logging play: {str(e)}")
            raise
    

    def log_feedback(self, user_id, song_id, feedback):
        try:
            self.collection.update_one(
                {'user_id': user_id, 'song_id': song_id},
                {'$set': {'feedback': feedback, 'timestamp': datetime.now(timezone.utc)}},
                upsert=True
            )
            logging.info(f"Feedback {feedback} logged for user {user_id}, song {song_id}")
        except Exception as e:
            logging.error(f"Error logging feedback: {str(e)}")
            raise

    def get_user_interactions(self, user_id):
        return list(self.collection.find({'user_id': user_id}))

    def get_all_interactions(self):
        return list(self.collection.find())