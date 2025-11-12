from flask import Blueprint, jsonify, request
from pymongo import MongoClient
import pandas as pd
from surprise import SVDpp, Dataset, Reader
from surprise.model_selection import train_test_split
from sentence_transformers import SentenceTransformer, util
import redis
import json
import logging
from utils.auth_utils import require_auth
from utils.translations import get_translation
import numpy as np
from models.playlist import Playlist
import pickle
import pandas as pd

svd_model = None
svd_last_trained = None
SVD_RETRAIN_INTERVAL = 3600 # 1 hours

# ---------------------------------------------------------------------------
# 🔹 SETUP
# ---------------------------------------------------------------------------
recommendation_bp = Blueprint('recommendations', __name__)

client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
songs_collection = db['songs']
interactions_collection = db['interactions']
users_collection = db['users']
redis_client = redis.Redis(host='localhost', port=6379, db=0)

# model_nlp = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
model_nlp = SentenceTransformer('l3cube-pune/hindi-sentence-similarity-sbert')

logging.basicConfig(level=logging.INFO)


# ---------------------------------------------------------------------------
# SVD MODEL TRAINING (CACHED + PER-USER READY)
# ---------------------------------------------------------------------------
def train_svd_model():
    cache_key = "svd_model_v1"
    cached_model = redis_client.get(cache_key)
    if cached_model:
        logging.info("SVD++: Loaded from Redis cache")
        return pickle.loads(cached_model)

    interactions = list(interactions_collection.find())
    logging.info(f"SVD++: Found {len(interactions)} interactions")

    if len(interactions) < 3:
        logging.warning("SVD++: Not enough data (<3). Skipping.")
        return None

    try:
        df = pd.DataFrame(interactions)
        logging.info(f"SVD++: DataFrame shape: {df.shape}")

        # === SMART RATING: Time + Feedback + Play Count ===
        now = pd.Timestamp.now(tz='UTC')

        def compute_smart_rating(row):
            play_count = row.get('play_count', 0)
            feedback = row.get('feedback')
            timestamp = pd.to_datetime(row.get('timestamp', now), utc=True)
            days_ago = (now - timestamp).days

            # Base from plays
            score = max(play_count, 1)  # at least 1

            # Feedback boost
            if feedback == 'like':
                score *= 3.0
            elif feedback == 'dislike':
                score *= 0.2
            elif feedback == 'skip':
                score *= 0.1

            # Time decay: recent > old
            score *= (0.95 ** (days_ago / 7))  # half-life ~2 weeks

            return round(score, 3)

        df['rating'] = df.apply(compute_smart_rating, axis=1)
        df['rating'] = df['rating'].clip(lower=0.1)  # min signal

        logging.info(f"SVD++: Rating range: {df['rating'].min()} - {df['rating'].max()}")

        reader = Reader(rating_scale=(0.1, df['rating'].max() + 1))
        data = Dataset.load_from_df(df[['user_id', 'song_id', 'rating']], reader)
        trainset = data.build_full_trainset()

        logging.info(f"SVD++: Trainset - Users: {trainset.n_users}, Items: {trainset.n_items}, Ratings: {trainset.n_ratings}")

        # === SVD++ MODEL ===
        model = SVDpp(
            n_factors=64,
            n_epochs=30,
            lr_all=0.007,
            reg_all=0.08,
            random_state=42
        )
        model.fit(trainset)

        # Cache
        pickled = pickle.dumps(model)
        logging.info(f"SVD++: Model pickled. Size: {len(pickled)} bytes")
        redis_client.setex(cache_key, 21600, pickled)  # 6h
        logging.info("SVD++: Model trained and cached in Redis (6h)")

        return model

    except Exception as e:
        logging.error(f"SVD++ TRAINING FAILED: {str(e)}", exc_info=True)
        return None


# ---------------------------------------------------------------------------
# 🔹 HYBRID (SVD + SEMANTIC + FEEDBACK)
# ---------------------------------------------------------------------------
def hybrid_recommendations(user_id, songs_df, n=10):
    try:
        model = train_svd_model()
        user = users_collection.find_one({'user_id': user_id})
        user_songs = list(interactions_collection.find({'user_id': user_id}))
        played_song_ids = {inter['song_id'] for inter in user_songs}

        # <<< LOG 4 – PLAYED SONGS & MODEL >>>
        logging.info(f"Hybrid rec_list for {user_id}: played_song_ids={played_song_ids}, Model={'trained' if model else 'None'}")


        # --- Content-based similarity using SentenceTransformer ---
        content_scores = np.zeros(len(songs_df))
        if played_song_ids:
            valid_ids = [sid for sid in played_song_ids if sid in songs_df['song_id'].values]
            if valid_ids:
                # Build user profile from played songs (full lyrics)
                user_lyrics = []
                for sid in valid_ids:
                    row = songs_df[songs_df['song_id'] == sid].iloc[0]
                    text = f"{row['title']} {row['category']} {row['lyrics']}"
                    user_lyrics.append(text)

                # Encode all songs
                song_texts = [
                    f"{row['title']} {row['category']} {row['lyrics']}"
                    for _, row in songs_df.iterrows()
                ]

                song_embs = model_nlp.encode(song_texts, convert_to_tensor=True, batch_size=8)
                user_emb = model_nlp.encode(user_lyrics, convert_to_tensor=True)

                # Mean similarity
                content_scores = util.cos_sim(user_emb, song_embs).mean(dim=0).cpu().numpy()

        # --- Collaborative (SVD) ---
        svd_scores = {}
        if model:
            for _, row in songs_df.iterrows():
                pred = model.predict(user_id, row['song_id'])
                svd_scores[row['song_id']] = pred.est
        else:
            logging.info("Using only rule-based fallback (no trained SVD model).")

        # --- Feedback boost ---
        # --- Advanced Feedback ---
        feedback_scores = {}
        now = pd.Timestamp.now()

        for inter in user_songs:
            sid = inter['song_id']
            play_count = inter.get('play_count', 0)
            feedback = inter.get('feedback')
            timestamp = pd.to_datetime(inter.get('timestamp', now))
            days_ago = (now - timestamp).days

            # Base score
            score = 1.0

            # Like/Dislike
            if feedback == 'like':
                score = 2.0
            elif feedback == 'dislike':
                score = 0.3
            elif feedback == 'skip':
                score = 0.1

            # Decay over time
            score *= (0.95 ** days_ago)

            # Boost frequent plays
            score *= (1 + 0.1 * min(play_count, 10))

            feedback_scores[sid] = score

        # --- Combine all sources ---
        combined = []
        for idx, row in songs_df.iterrows():
            svd = svd_scores.get(row['song_id'], 0)
            content = content_scores[idx]
            feedback = feedback_scores.get(row['song_id'], 1.0)
            score = (0.6 * svd + 0.4 * content) * feedback
            combined.append((row['song_id'], score))
        if not combined:                     # <-- NEW
                logging.info("Hybrid empty – injecting fallback scores")
                fallback = rule_based_fallback(user, songs_df)
                for s in fallback:
                    combined.append((s['song_id'], 3.0))
            
        combined.sort(key=lambda x: x[1], reverse=True)
        top_ids = [sid for sid, _ in combined[:n]]

        result = songs_df[songs_df['song_id'].isin(top_ids)]

        # <<< LOG 5 – FINAL HYBRID LIST >>>
        logging.info(f"Hybrid rec_list for {user_id}: {result[['song_id', 'title']].to_dict('records')}")

        return result[['song_id', 'title', 'category', 'audio_path', 'lyrics_snippet', 'lyrics']].to_dict('records')

    except Exception as e:
        logging.error(f"Error in hybrid_recommendations: {str(e)}")
        return []


# ---------------------------------------------------------------------------
# 🔹 RULE-BASED FALLBACK
# ---------------------------------------------------------------------------
def rule_based_fallback(user, songs_df):
    age = user.get('age', 25)
    gender = user.get('gender', 'M')
    preferences = user.get('preferences', [])

    if not preferences:
        if gender == 'F' and 17 <= age <= 35:
            preferences = ["Nari Jagran", "Vichar Kranti"]
        elif gender == 'M' and 17 <= age <= 35:
            preferences = ["Yuva Jagriti abhiyan", "Vichar Kranti", "Nasha Mukti"]
        elif age > 40:
            preferences = ["Gayatri Mata Bhajan", "Gurudev Bhajan"]
        else:
            preferences = songs_df["category"].unique().tolist()

    # <<< LOG 6 – FALLBACK PREFERENCES >>>
    logging.info(f"Fallback prefs for {user.get('user_id')}: age={age}, gender={gender}, preferences={preferences}")

    recs = songs_df[songs_df["category"].isin(preferences)]

    # <<< LOG 7 – FILTERED SONGS COUNT >>>
    logging.info(f"Fallback filtered {len(recs)} songs")

    return recs[['song_id', 'title', 'category', 'audio_path', 'lyrics_snippet', 'lyrics']].to_dict('records')

def content_based_fallback(user_id, songs_df, n=5):
    user_songs = list(interactions_collection.find({'user_id': user_id}))
    if not user_songs:
        return []

    played_ids = [inter['song_id'] for inter in user_songs]
    valid = songs_df[songs_df['song_id'].isin(played_ids)]
    if valid.empty:
        return []

    user_lyrics = " ".join(valid['lyrics'].fillna('').tolist())
    all_lyrics = songs_df['lyrics'].fillna('').tolist()
    emb_user = model_nlp.encode(user_lyrics, convert_to_tensor=True)
    emb_songs = model_nlp.encode(all_lyrics, convert_to_tensor=True)
    scores = util.cos_sim(emb_user, emb_songs).cpu().numpy()[0]

    top_idx = scores.argsort()[-n:][::-1]
    return songs_df.iloc[top_idx][['song_id', 'title', 'category', 'audio_path', 'lyrics_snippet', 'lyrics']].to_dict('records')

# ---------------------------------------------------------------------------
# 🔹 ROUTE: GET RECOMMENDATIONS
# ---------------------------------------------------------------------------
@recommendation_bp.route('/<user_id>', methods=['GET'])
@require_auth
def get_recommendations(user_id):
    try:
        logging.info(f"-------------------------API HIT: {request.method} {request.url}")

        language = request.args.get('language', 'English')
        user = users_collection.find_one({'user_id': user_id})
        if not user:
            return jsonify({'error': get_translation('user_not_found', language)}), 404
        logging.info(f"User data: {user}")
        
        # cache_key = f"recommendations_{user_id}_{language}"
        cache_key = f"recs:v2:{user_id}:{language}"
        cached = redis_client.get(cache_key)
        if cached:
            logging.info(f"🔁 Returning cached recommendations for {user_id}")
            logging.warning("CACHE HIT – flushing for test")
            redis_client.delete(cache_key)
            cached_data = json.loads(cached)
            # logging.info("################### Cached Response Data:")
            # logging.info(json.dumps({"songs": cached_data}, indent=2))
            
            return jsonify({"songs": cached_data}), 200


        songs = list(songs_collection.find())
        if not songs:
            return jsonify({'songs': [], 'message': get_translation('no_songs', language)}), 200

        songs_df = pd.DataFrame(songs)

        # --- Try Hybrid Recommendations ---
        rec_list = hybrid_recommendations(user_id, songs_df)

        # user_interactions = list(interactions_collection.find({'user_id': user_id}))
        # if len(user_interactions) < 2:          # cold‑start
        #     rec_list = rule_based_fallback(user, songs_df)
        # else:
        #     rec_list = hybrid_recommendations(user_id, songs_df)
        #     if not rec_list:
        #         rec_list = rule_based_fallback(user, songs_df)
        
        
        # --- SMART COLD-START ---
        user_interactions = list(interactions_collection.find({'user_id': user_id}))
        if len(user_interactions) < 3:
            logging.info("Cold-start: using rule-based + content blend")
            rule_recs = rule_based_fallback(user, songs_df)
            content_recs = content_based_fallback(user_id, songs_df, n=10)
            # Merge & dedupe
            seen = set()
            rec_list = []
            for r in rule_recs + content_recs:
                sid = r['song_id']
                if sid not in seen:
                    seen.add(sid)
                    rec_list.append(r)
                if len(rec_list) >= 10:
                    break
        else:
            rec_list = hybrid_recommendations(user_id, songs_df, n=10)
            if not rec_list:
                rec_list = rule_based_fallback(user, songs_df)

        # --- Fallback Rule-based ---
        if not rec_list:
            rec_list = rule_based_fallback(user, songs_df)

        # --- Clean IDs for frontend ---
        
        final_songs = [
            {**song, "_id": str(song.get("_id", song.get("song_id", "")))}
            for song in rec_list
        ]


        # --- Cache for 1 hour ---
        # redis_client.setex(cache_key, 3600, json.dumps(final_songs))

        logging.info(f"✅ Recommendations generated successfully for user {user_id}")
        # logging.info(f"###################Response Data: {json.dumps({'songs': final_songs}, indent=2)}")
# --- Cache for 1 hour ---
        redis_client.setex(cache_key, 3600, json.dumps(final_songs))

        # <<< ADD THIS BLOCK >>>
        model_status = "trained" if redis_client.get("svd_model_v1") else "not_trained"
        logging.info(f"SVD Model Status: {model_status.upper()}")

        return jsonify({
            'songs': final_songs,
            'debug': {                    # ← Remove in production
                'model_status': model_status,
                'total_interactions': interactions_collection.count_documents({}),
                'user_interactions': len(user_interactions),
                'recommendation_mode': 'hybrid' if len(user_interactions) >= 3 else 'cold_start'
            }
        }), 200
        # return jsonify({'songs': final_songs}), 200

    except Exception as e:
        logging.error(f"Error in /recommendations/{user_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ---------------------------------------------------------------------------
# 🔹 ROUTE: CREATE PLAYLIST
# ---------------------------------------------------------------------------
@recommendation_bp.route('/playlist', methods=['POST'])
@require_auth
def create_playlist():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        user_id = data['user_id']
        theme = data.get('theme')
        name = data.get('name', 'My Playlist')

        logging.info(f"🎵 Playlist request received: user={user_id}, theme={theme}, name={name}")

        query = {'$or': [
            {'theme_tags': {'$regex': theme, '$options': 'i'}},
            {'category': {'$regex': theme, '$options': 'i'}},
            {'title': {'$regex': theme, '$options': 'i'}}
        ]} if theme else {}

        songs = list(songs_collection.find(query))
        if not songs:
            logging.warning(f"No songs found matching theme '{theme}'")
            return jsonify({'message': get_translation('no_songs_for_theme', language)}), 200

        songs_df = pd.DataFrame(songs)
        rec_list = hybrid_recommendations(user_id, songs_df, n=10)
        song_ids = [song['song_id'] for song in rec_list]

        playlist_model = Playlist()
        playlist_id = playlist_model.create(user_id, name, song_ids)

        logging.info(f"✅ Playlist created: {playlist_id} for user {user_id}")
        return jsonify({
            'message': get_translation('playlist_created', language),
            'playlist_id': playlist_id
        }), 201

    except Exception as e:
        logging.error(f"Error in /recommendations/playlist: {str(e)}")
        return jsonify({'error': str(e)}), 500

@recommendation_bp.route('/playlists/<user_id>', methods=['GET'])
@require_auth
def get_user_playlists(user_id):
    try:
        language = request.args.get('language', 'English')
        playlists = list(db['playlists'].find({'user_id': user_id}))
        full_playlists = []

        for p in playlists:
            # Convert ObjectId to string
            p['_id'] = str(p['_id'])

            # Fetch song details for each song_id
            song_details = list(songs_collection.find(
                {'song_id': {'$in': p.get('song_ids', [])}},
                {'_id': 0, 'song_id': 1, 'title': 1, 'category': 1, 'audio_path': 1, 'lyrics_snippet': 1, 'lyrics': 1}
            ))

            # Attach full song data to playlist
            p['songs'] = song_details
            p['song_count'] = len(song_details)

            full_playlists.append(p)

        return jsonify({'playlists': full_playlists}), 200

    except Exception as e:
        logging.error(f"Error in /playlists/{user_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500


# -----------------Demo Setup Routes -----------------


# recommendation_bp.py → Add these 3 routes
@recommendation_bp.route('/debug/clear-test-data', methods=['POST'])
def clear_test_data():
    interactions_collection.delete_many({"user_id": {"$regex": "^DEMO"}})
    users_collection.delete_many({"user_id": {"$regex": "^DEMO"}})
    redis_client.delete("svd_model_v1")
    return jsonify({"message": "Cleared"}), 200

@recommendation_bp.route('/debug/create-user', methods=['POST'])
def create_test_user():
    data = request.json
    users_collection.insert_one({**data, "preferences": [], "inferred_interests": []})
    return jsonify({"message": "Created"}), 200

@recommendation_bp.route('/debug/train-svd', methods=['POST'])
def force_train():
    train_svd_model()
    return jsonify({"message": "SVD Trained"}), 200