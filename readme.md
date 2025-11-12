# Music Recommendation Backend

This is a Flask-based backend for a music recommendation system, designed to provide song recommendations, user authentication, playlist creation, and analytics. The application uses MongoDB (database: `song_db`) for data storage, Redis for caching, and integrates machine learning models (SVD and SentenceTransformer) for hybrid recommendations combining collaborative filtering, content-based filtering, and user feedback.

## Features

- **User Authentication**: Supports registration, login (email/password, OTP, Google OAuth), and profile updates.
- **Song Management**: Retrieve songs by category, search songs using semantic similarity (via SentenceTransformer), and serve audio files.
- **Recommendations**: Hybrid recommendation system using SVD for collaborative filtering, SentenceTransformer for content-based filtering, and user feedback (likes/dislikes).
- **Playlists**: Create and retrieve user playlists based on themes.
- **Analytics**: Provides play count statistics and song category distribution with real-time updates via SocketIO.
- **Rate Limiting**: Limits API requests to prevent abuse (e.g., 200/day, 50/hour by default).
- **Multilingual Support**: Supports translations (English and Hindi) for API responses.
- **Caching**: Uses Redis to cache frequently accessed data (e.g., songs, recommendations).
- **Logging**: Comprehensive logging to file (`app.log`) and console for debugging and monitoring.

## Prerequisites

- **Python 3.11**: Required for compatibility with dependencies.
- **Conda**: For managing the Python environment (Miniconda or Anaconda recommended).
- **MongoDB**: Running locally on `mongodb://localhost:27017/` with database `song_db`.
- **Redis**: Running locally on `localhost:6379`.
- **Node.js and npm**: For frontend development, if applicable.
- **Audio Files**: Stored in `backend/static/audio/` with filenames matching `audio_path` in `song_db.songs.json` or `songs.csv`.
- **Song Data**: Available in `static/songs.csv` or `song_db.songs.json` for MongoDB import.

---

## Installation

### 1. Set Up Conda Environment

#### Option 1: Create a New Conda Environment
```bash
conda create -n music_backend python=3.11
conda activate music_backend
```

#### Option 2: Use an Existing Conda Environment
```bash
conda activate <your_env_name>
python --version
```
Ensure it outputs `Python 3.11.x`.

### 2. Install Dependencies
```bash
pip install flask flask-cors flask-socketio flask-limiter pymongo pandas sentence-transformers scikit-surprise redis requests python-jwt
```

> **Note:** `scikit-surprise` is used instead of `surprise` for Conda compatibility.

### 3. Set Up MongoDB

Ensure MongoDB is running:
```bash
mongod
```

To import the provided `song_db.songs.json` (28 songs):
```bash
mongoimport --uri mongodb://localhost:27017/song_db --collection songs --file song_db.songs.json --jsonArray
```

### 4. Set Up Redis
```bash
redis-server
```

### 5. Set Up Environment Variables
Create a `.env` file in the root directory:
```plaintext
JWT_SECRET_KEY=your-secret-key
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
FLASK_APP=app.py
FLASK_ENV=development
```

### 6. Run the Application
```bash
flask run --debug
```
App will start at `http://127.0.0.1:5000`.

---

## Project Structure

```
├── app.py
├── services/
│   ├── auth_service.py
│   ├── song_service.py
│   ├── recommendation_service.py
│   ├── analytics_service.py
├── utils/
│   ├── translations.py
│   ├── auth_utils.py
├── models/
│   ├── user.py
│   ├── playlist.py
├── static/
│   ├── songs.csv
│   ├── audio/
├── song_db.songs.json
├── app.log
```

---

## API Endpoints

### **Authentication (/api/auth)**
- `POST /register`
- `POST /login`
- `POST /login/otp/request`
- `POST /login/otp/verify`
- `POST /login/google`
- `PUT /profile`

### **Songs (/api/songs)**
- `GET /`
- `GET /category/<category>`
- `GET /search?query=<query>`
- `POST /play`
- `POST /feedback`
- `GET /audio/<filename>`

### **Recommendations (/api/recommendations)**
- `GET /<user_id>`
- `POST /playlist`
- `GET /playlists/<user_id>`

### **Analytics (/api/analytics)**
- `GET /play_counts`
- `GET /category_distribution`

---

## Common Setup Issues and Fixes

### **Conda Issues**
- **Error:** `conda: command not found`
- **Fix:** Install Miniconda or Anaconda and add it to PATH.

### **MongoDB Issues**
- **Error:** `Connection refused`
- **Fix:** Ensure MongoDB service is running and correct URI is used.

### **Redis Issues**
- **Error:** `Connection refused`
- **Fix:** Start Redis with `redis-server`.

### **Flask Issues**
- **Error:** `flask: command not found`
- **Fix:** Install Flask and ensure `.env` file is loaded.

### **Model Issues**
- **Error:** `sentence-transformers` or `scikit-surprise` fails
- **Fix:** Install dependencies and ensure PyTorch is installed.

---

## Troubleshooting Checklist

✅ Conda environment active (Python 3.11)  
✅ MongoDB and Redis running  
✅ `.env` configured  
✅ Audio files in `static/audio/`  
✅ `app.log` checked for errors  

---

## License

MIT License © 2025