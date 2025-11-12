# from flask import Flask, jsonify, request
# from flask_cors import CORS
# from extension import socketio, limiter  # Import extensions
# from services.auth_service import auth_bp
# from services.song_service import song_bp
# from services.recommendation_service import recommendation_bp
# from services.analytics_service import analytics_bp
# from pymongo import MongoClient
# import pandas as pd
# import os
# import jwt
# import logging
# from models.user import User

# # ---------------------------
# # Flask App Configuration
# # ---------------------------
# app = Flask(__name__)


# # Flask configuration for rate limiting
# app.config['RATELIMIT_ENABLED'] = True
# app.config['RATELIMIT_DEFAULT'] = "200 per day;50 per hour"

# # ---------------------------
# # Logging Configuration
# # ---------------------------
# # Create handlers
# file_handler = logging.FileHandler('app.log')
# console_handler = logging.StreamHandler()

# # Set levels
# file_handler.setLevel(logging.INFO)
# console_handler.setLevel(logging.INFO)

# # Set formatter
# formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
# file_handler.setFormatter(formatter)
# console_handler.setFormatter(formatter)

# # Add handlers to root logger
# root_logger = logging.getLogger()
# root_logger.setLevel(logging.INFO)
# root_logger.addHandler(file_handler)
# root_logger.addHandler(console_handler)

# # ---------------------------
# # Initialize Extensions
# # ---------------------------
# limiter.init_app(app)  # Use config for default limits
# socketio.init_app(
#     app,
#     cors_allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
#     async_mode='threading'  # Safe for local development
# )

# # ---------------------------
# # Database Setup
# # ---------------------------
# client = MongoClient('mongodb://localhost:27017/')
# db = client['song_db']
# SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
# user_model = User()

# # ---------------------------
# # Initialize Songs from CSV (if empty)
# # ---------------------------
# def init_songs():
#     if db.songs.count_documents({}) == 0:
#         try:
#             songs_df = pd.read_csv("static/songs.csv", encoding="utf-8", quoting=1)
#             songs = songs_df.to_dict('records')
#             db.songs.insert_many(songs)
#             logging.info("Songs initialized from CSV")
#         except Exception as e:
#             logging.error(f"Error loading songs.csv: {str(e)}")

# # ---------------------------
# # Register Blueprints
# # ---------------------------
# app.register_blueprint(auth_bp, url_prefix='/api/auth')
# app.register_blueprint(song_bp, url_prefix='/api/songs')
# app.register_blueprint(recommendation_bp, url_prefix='/api/recommendations')
# app.register_blueprint(analytics_bp, url_prefix='/api/analytics')


# CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"], supports_credentials=True)

# @app.route('/<path:path>')
# def catch_all(path):
#     if path.startswith('api/'):
#         return jsonify({'error': 'API endpoint not found'}), 404
#     # Optional: serve frontend build if you want SPA
#     # return send_from_directory('../frontend/build', 'index.html')
#     return jsonify({'error': 'Route not found'}), 404


# # ---------------------------
# # Root Route (for testing)
# # ---------------------------
# @app.route('/')
# def home():
#     return jsonify({'message': 'Backend running ✅', 'status': 'OK'}), 200

# # ---------------------------
# # Error Handlers
# # ---------------------------
# @app.errorhandler(404)
# def not_found(error):
#     logging.error(f"404 error: {str(error)}")
#     return jsonify({'error': 'Resource not found'}), 404

# @app.errorhandler(500)
# def server_error(error):
#     logging.error(f"500 error: {str(error)}")
#     return jsonify({'error': 'Internal server error'}), 500

# # ---------------------------
# # Main Entry Point
# # ---------------------------
# if __name__ == '__main__':
#     init_songs()
#     logging.info("🚀 Starting Flask backend server...")
#     socketio.run(app, debug=True, host='0.0.0.0', port=5000)



from flask import Flask, jsonify, request
from flask_cors import CORS
from extension import socketio, limiter
from services.auth_service import auth_bp
from services.song_service import song_bp
from services.recommendation_service import recommendation_bp
from services.analytics_service import analytics_bp
from pymongo import MongoClient
import pandas as pd
import os
import jwt
import logging
from models.user import User

app = Flask(__name__)

# ====================== CORS FIRST! ======================
CORS(
    app,
    origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    supports_credentials=True,
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"]
)
# =======================================================

app.config['RATELIMIT_ENABLED'] = True
app.config['RATELIMIT_DEFAULT'] = "200 per day;50 per hour"

# Logging
file_handler = logging.FileHandler('app.log')
console_handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Extensions
limiter.init_app(app)
socketio.init_app(
    app,
    cors_allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    async_mode='threading'
)

# DB
client = MongoClient('mongodb://localhost:27017/')
db = client['song_db']
SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
user_model = User()

def init_songs():
    if db.songs.count_documents({}) == 0:
        try:
            songs_df = pd.read_csv("static/songs.csv", encoding="utf-8", quoting=1)
            songs = songs_df.to_dict('records')
            db.songs.insert_many(songs)
            logging.info("Songs initialized from CSV")
        except Exception as e:
            logging.error(f"Error loading songs.csv: {str(e)}")

# ====================== REGISTER BLUEPRINTS AFTER CORS ======================
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(song_bp, url_prefix='/api/songs')
app.register_blueprint(recommendation_bp, url_prefix='/api/recommendations')
app.register_blueprint(analytics_bp, url_prefix='/api/analytics')
# ==========================================================================

@app.route('/<path:path>')
def catch_all(path):
    if path.startswith('api/'):
        return jsonify({'error': 'API endpoint not found'}), 404
    return jsonify({'error': 'Route not found'}), 404

@app.route('/')
def home():
    return jsonify({'message': 'Backend running', 'status': 'OK'}), 200

@app.errorhandler(404)
def not_found(error):
    logging.error(f"404 error: {str(error)}")
    return jsonify({'error': 'Resource not found'}), 404

@app.errorhandler(500)
def server_error(error):
    logging.error(f"500 error: {str(error)}")
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    init_songs()
    logging.info("Starting Flask backend server...")
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)