from flask import Blueprint, request, jsonify, send_from_directory
from pymongo import MongoClient
from sentence_transformers import SentenceTransformer, util
import pandas as pd
import numpy as np
import redis
import json
import logging
from utils.translations import get_translation
from datetime import datetime, timezone
from utils.auth_utils import require_auth
import os
import redis
redis_client = redis.Redis(host='localhost', port=6379, db=0)

song_bp = Blueprint('songs', __name__)

client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
songs_collection = db['songs']
interactions_collection = db['interactions']
redis_client = redis.Redis(host='localhost', port=6379, db=0)
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

@song_bp.route('', methods=['GET'])
@require_auth
def get_songs():
    try:
        language = request.args.get('language', 'English')
        cached_songs = redis_client.get('all_songs')
        if cached_songs:
            songs = json.loads(cached_songs)
        else:
            songs = list(songs_collection.find(
                {},
                {
                    '_id': 1,
                    'song_id': 1,
                    'title': 1,
                    'category': 1,
                    'audio_path': 1,
                    'lyrics_snippet': 1,
                    'lyrics': 1
                }
            ))
            songs = [{**song, '_id': str(song['_id'])} for song in songs]
            redis_client.setex('all_songs', 3600, json.dumps(songs))
        return jsonify({'songs': songs}), 200
    except Exception as e:
        logging.error(f"Error in /songs: {str(e)}")
        return jsonify({'error': str(e)}), 500

# @song_bp.route('/category/<category>', methods=['GET'])
# @require_auth
# def get_songs_by_category(category):
#     try:
#         language = request.args.get('language', 'English')
#         cache_key = f"songs_category_{category}"
#         cached_songs = redis_client.get(cache_key)
#         if cached_songs:
#             songs = json.loads(cached_songs)
#         else:
#             songs = list(songs_collection.find({'category': category}))
#             songs = [{**song, '_id': str(song['_id'])} for song in songs]
#             redis_client.setex(cache_key, 3600, json.dumps(songs))
#         return jsonify({'songs': songs}), 200
#     except Exception as e:
#         logging.error(f"Error in /songs/category/{category}: {str(e)}")
#         return jsonify({'error': str(e)}), 500

# ADD THESE TWO ENDPOINTS TO song_service.py

@song_bp.route('/categories', methods=['GET'])
@require_auth
def get_categories():
    try:
        language = request.args.get('language', 'English')
        cache_key = f"categories_{language}"
        cached = redis_client.get(cache_key)
        if cached:
            return jsonify({'categories': json.loads(cached)}), 200

        # EXACT SAME LOGIC AS STREAMLIT
        categories = songs_collection.distinct('category')
        categories = sorted([c for c in categories if c and isinstance(c, str)])

        redis_client.setex(cache_key, 3600, json.dumps(categories))
        return jsonify({'categories': categories}), 200
    except Exception as e:
        logging.error(f"Error in /categories: {str(e)}")
        return jsonify({'error': str(e)}), 500


@song_bp.route('/category/<category>', methods=['GET'])
@require_auth
def get_songs_by_category(category):
    try:
        language = request.args.get('language', 'English')
        cache_key = f"category_songs_{category}_{language}"

        cached = redis_client.get(cache_key)
        if cached:
            songs = json.loads(cached)
        else:
            # EXACT SAME FILTER AS STREAMLIT: songs[songs["category"] == selected_category]
            songs = list(songs_collection.find(
                {'category': category},
                {
                    '_id': 1,
                    'song_id': 1,
                    'title': 1,
                    'category': 1,
                    'audio_path': 1,
                    'lyrics_snippet': 1
                }
            ))
            songs = [{**s, '_id': str(s['_id'])} for s in songs]
            redis_client.setex(cache_key, 1800, json.dumps(songs))  # 30 min cache

        return jsonify({'songs': songs}), 200
    except Exception as e:
        logging.error(f"Error in /category/{category}: {str(e)}")
        return jsonify({'error': str(e)}), 500

# song_service.py (partial update)
# @song_bp.route('/search', methods=['GET'])
# @require_auth
# def search_songs():
#     try:
#         query = request.args.get('query')
#         language = request.args.get('language', 'English')
#         if not query:
#             return jsonify({'songs': [], 'message': get_translation('no_query', language)}), 200
#         songs = list(songs_collection.find({}, {'lyrics': 1, 'lyrics_snippet': 1, 'title': 1, 'category': 1, 'audio_path': 1, 'song_id': 1}))
#         songs_df = pd.DataFrame(songs)
#         if songs_df.empty:
#             return jsonify({'songs': [], 'message': get_translation('no_songs', language)}), 200
#         query_embedding = model.encode(query, convert_to_tensor=True)
#         song_embeddings = model.encode(songs_df['title'].tolist(), convert_to_tensor=True)  # Only titles, per Streamlit
#         cos_scores = util.cos_sim(query_embedding, song_embeddings)[0].cpu().numpy()
#         songs_df['score'] = cos_scores
#         results = songs_df[songs_df['score'] > 0.5][['song_id', 'title', 'category', 'audio_path', 'lyrics_snippet', 'score']]
#         results = results.sort_values(by='score', ascending=False).to_dict('records')
#         results = [{**song, '_id': str(song.get('_id', ''))} for song in results]
#         return jsonify({'songs': results}), 200
#     except Exception as e:
#         logging.error(f"Error in /songs/search: {str(e)}")
#         return jsonify({'error': str(e)}), 500

@song_bp.route('/search', methods=['GET'])
@require_auth
def search_songs():
    try:
        query = request.args.get('query', '').strip()
        language = request.args.get('language', 'English')
        
        if not query:
            return jsonify({'songs': [], 'message': 'No query provided'}), 200

        cache_key = f"search:{language}:{query}"
        cached = redis_client.get(cache_key)
        if cached:
            logging.info(f"Cache hit for search: {query}")
            return jsonify({'songs': json.loads(cached)}), 200

        songs = list(songs_collection.find(
            {}, 
            {
                'title': 1, 'category': 1, 'audio_path': 1,
                'lyrics_snippet': 1, 'lyrics': 1, 'song_id': 1, '_id': 1
            }
        ))

        if not songs:
            return jsonify({'songs': []}), 200

        df = pd.DataFrame(songs)
        texts = (df['title'].fillna('') + " " + 
                 df['lyrics_snippet'].fillna('') + " " + 
                 df['lyrics'].fillna('')).tolist()

        query_emb = model.encode(query, convert_to_tensor=True)
        text_embs = model.encode(texts, convert_to_tensor=True)
        scores = util.cos_sim(query_emb, text_embs)[0].cpu().numpy()
        df['score'] = scores

        # TOP 30 RESULTS (no hard threshold)
        results = df.sort_values('score', ascending=False).head(30)

        results = results[[
            'song_id', 'title', 'category', 'audio_path', 
            'lyrics_snippet', '_id'
        ]].fillna('').to_dict('records')

        results = [{**r, '_id': str(r['_id'])} for r in results]

        redis_client.setex(cache_key, 600, json.dumps(results))
        logging.info(f"Search '{query}' → {len(results)} results")
        return jsonify({'songs': results}), 200

    except Exception as e:
        logging.error(f"Error in /songs/search: {str(e)}")
        return jsonify({'error': str(e)}), 500

@song_bp.route('/play', methods=['POST'])
@require_auth
def log_play():
    try:
        data = request.get_json()
        language = request.args.get('language', 'English')
        user_id = data['user_id']
        song_id = data['song_id']
        feedback = data.get('feedback')

        # Log play
        update = {
            '$set': {'timestamp': datetime.now(timezone.utc)},
            '$inc': {'play_count': 1}
        }
        if feedback:
            update['$set']['feedback'] = feedback

        result = interactions_collection.update_one(
            {'user_id': user_id, 'song_id': song_id},
            update,
            upsert=True
        )

        # CLEAR CACHES → FORCE FRESH RECOMMENDATIONS
        redis_client.delete(f"recs:v2:{user_id}:English")
        redis_client.delete(f"recs:v2:{user_id}:Hindi")
        redis_client.delete("svd_model_v1")  # Retrain SVD++

        logging.info(f"Play logged + cache cleared: user={user_id}, song={song_id}")
        return jsonify({'message': get_translation('play_logged', language)}), 200

    except Exception as e:
        logging.error(f"Error in /songs/play: {str(e)}")
        return jsonify({'error': str(e)}), 500

@song_bp.route('/feedback', methods=['POST'])
@require_auth
def log_feedback():
    try:
        data = request.get_json()
        language = request.args.get('language', 'English')
        user_id = data['user_id']
        song_id = data['song_id']
        feedback = data['feedback']  # 'like' or 'dislike'
        interactions_collection.update_one(
            {'user_id': user_id, 'song_id': song_id},
            {"$set": {"feedback": data['feedback'], "timestamp": datetime.now(timezone.utc)}},
            upsert=True
        )
        logging.info(f"Feedback logged for user {user_id}, song {song_id}: {feedback}")
        return jsonify({'message': get_translation('feedback_logged', language)}), 200
    except Exception as e:
        logging.error(f"Error in /songs/feedback: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
    
@song_bp.route('/audio/<path:filename>', methods=['GET'])
def serve_audio(filename):
    """
    Serves audio files stored in backend/static/audio/
    Example: http://localhost:5000/api/songs/audio/he_jagdamba_hanswahini.mp3
    """
    try:
        audio_dir = os.path.join(os.getcwd(), 'static', 'audio')
        file_path = os.path.join(audio_dir, filename)

        if not os.path.exists(file_path):
            logging.error(f"Audio file not found: {file_path}")
            return jsonify({'error': 'Audio file not found'}), 404

        logging.info(f"Serving audio file: {filename}")
        return send_from_directory(audio_dir, filename, mimetype='audio/mpeg')
    except Exception as e:
        logging.error(f"Error serving audio file {filename}: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
@song_bp.route('/likes', methods=['GET'])
@require_auth
def get_user_likes():
    try:
        user_id = request.args.get('user_id')
        language = request.args.get('language', 'English')
        likes = list(interactions_collection.find(
            {'user_id': user_id, 'feedback': 'like'},
            {'song_id': 1}
        ))
        liked_song_ids = [str(l['song_id']) for l in likes]
        return jsonify({'likedSongIds': liked_song_ids}), 200
    except Exception as e:
        logging.error(f"Error in /songs/likes: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
    
    # ------------------------- Tested and working -------------------------
@song_bp.route('/<sid>', methods=['GET'])
@require_auth
def get_song(sid):
    try:
        # Handle both string and int song_id
        song = songs_collection.find_one(
            {'song_id': {'$in': [int(sid), sid]}},
            {
                '_id': 1,
                'song_id': 1,
                'title': 1,
                'category': 1,
                'audio_path': 1,
                'lyrics_snippet': 1,
                'lyrics': 1
            }
        )
        if not song:
            logging.error(f"Song not found: {sid}")
            return jsonify({'error': 'Song not found'}), 404
        
        song['_id'] = str(song['_id'])
        logging.info(f"Fetched song {sid}: {song['title']}")
        return jsonify(song), 200
    except ValueError:
        logging.error(f"Invalid song ID: {sid}")
        return jsonify({'error': 'Invalid song ID'}), 400
    except Exception as e:
        logging.error(f"Error in /songs/{sid}: {str(e)}")
        return jsonify({'error': str(e)}), 500