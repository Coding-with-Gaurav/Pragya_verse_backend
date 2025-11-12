# analytics_service.py
from flask import Blueprint, request, jsonify
from pymongo import MongoClient
from datetime import datetime
import pandas as pd
import logging
from utils.auth_utils import require_auth
from utils.translations import get_translation
from extension import socketio

analytics_bp = Blueprint('analytics', __name__)

client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
songs_collection = db['songs']
interactions_collection = db['interactions']

@analytics_bp.route('/play_counts', methods=['GET'])
@require_auth
def get_play_counts():
    try:
        language = request.args.get('language', 'English')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        query = {}
        if start_date and end_date:
            query['timestamp'] = {'$gte': datetime.fromisoformat(start_date), '$lte': datetime.fromisoformat(end_date)}
        interactions = list(interactions_collection.find(query))
        songs = list(songs_collection.find())
        if not interactions or not songs:
            return jsonify({'data': {'labels': [], 'values': []}, 'message': get_translation('no_data', language)}), 200
        interactions_df = pd.DataFrame(interactions)
        songs_df = pd.DataFrame(songs)
        merged = interactions_df.merge(songs_df, on='song_id')
        play_counts = merged.groupby('title')['play_count'].sum().reset_index()
        chart_data = {
            'labels': play_counts['title'].tolist(),
            'values': play_counts['play_count'].tolist()
        }
        socketio.emit('analytics_update', {'play_counts': chart_data})
        return jsonify({'data': chart_data, 'title': get_translation('play_count_chart', language)}), 200
    except Exception as e:
        logging.error(f"Error in /analytics/play_counts: {str(e)}")
        return jsonify({'error': str(e)}), 500

@analytics_bp.route('/category_distribution', methods=['GET'])
@require_auth
def get_category_distribution():
    try:
        language = request.args.get('language', 'English')
        songs = list(songs_collection.find())
        if not songs:
            return jsonify({'data': {'labels': [], 'values': []}, 'message': get_translation('no_data', language)}), 200
        songs_df = pd.DataFrame(songs)
        category_counts = songs_df['category'].value_counts().reset_index()
        category_counts.columns = ['category', 'count']
        chart_data = {
            'labels': category_counts['category'].tolist(),
            'values': category_counts['count'].tolist()
        }
        socketio.emit('analytics_update', {'category_distribution': chart_data})
        return jsonify({'data': chart_data, 'title': get_translation('category_dist_chart', language)}), 200
    except Exception as e:
        logging.error(f"Error in /analytics/category_distribution: {str(e)}")
        return jsonify({'error': str(e)}), 500