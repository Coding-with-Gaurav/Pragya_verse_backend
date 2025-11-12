from pymongo import MongoClient
import pandas as pd
import logging

class Song:
    def __init__(self):
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client['song_db']
        self.collection = self.db['songs']

    def initialize_from_csv(self, csv_path="static/songs.csv"):
        try:
            if self.collection.count_documents({}) == 0:
                songs_df = pd.read_csv(csv_path, encoding="utf-8", quoting=1)
                songs = songs_df.to_dict('records')
                self.collection.insert_many(songs)
                logging.info("Songs initialized from CSV")
        except Exception as e:
            logging.error(f"Error loading songs.csv: {str(e)}")
            raise

    def get_all(self):
        return list(self.collection.find())

    def get_by_category(self, category):
        return list(self.collection.find({'category': category}))

    def get_by_id(self, song_id):
        return self.collection.find_one({'song_id': song_id})

    def search(self, query, model):
        try:
            songs = pd.DataFrame(self.get_all())
            if songs.empty or not query:
                return []
            query_embedding = model.encode(query, convert_to_tensor=True)
            song_embeddings = model.encode(songs['title'].tolist() + songs['lyrics_snippet'].tolist(), convert_to_tensor=True)
            cos_scores = util.cos_sim(query_embedding, song_embeddings).mean(dim=0).cpu().numpy()
            songs['score'] = cos_scores
            results = songs[songs['score'] > 0.5][['song_id', 'title', 'category', 'audio_path', 'lyrics_snippet', 'score']]
            return results.sort_values(by='score', ascending=False).to_dict('records')
        except Exception as e:
            logging.error(f"Error in song search: {str(e)}")
            raise