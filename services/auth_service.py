# auth_service.py
from flask import Blueprint, request, jsonify, send_from_directory
from models.user import User
import jwt
from datetime import datetime, timezone, timedelta
import requests
import os
from utils.translations import get_translation
import logging
from extension import limiter
import os
from werkzeug.utils import secure_filename
from flask_bcrypt import bcrypt
from utils.email_service import send_otp_email


auth_bp = Blueprint('auth', __name__)

SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID', 'your-google-client-id')
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET', 'your-google-client-secret')

user_model = User()
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '..', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------------------------------------------------------------
#  REGISTER – SAME FIELDS AS THE STREAMLIT APP
# ----------------------------------------------------------------------
@auth_bp.route('/register', methods=['POST'])
@limiter.limit("10 per hour")
def register():
    """
    Expected JSON body (exactly the same as Streamlit):
    {
        "username":  "...",
        "email":     "...",
        "password":  "...",
        "age":       25,
        "gender":    "M",               # M | F | O
        "language":  "Hindi"           # optional, default English
    }
    """
    try:
        data = request.get_json()
        language = data.get('language', 'English')

        # ---- validation -------------------------------------------------
        required = ['username', 'email', 'password', 'age', 'gender']
        if not all(k in data for k in required):
            logging.warning("Missing required fields in /register")
            return jsonify({'error': get_translation('missing_fields', language)}), 400

        username = data['username'].strip()
        email    = data['email'].strip().lower()
        password = data['password']
        age      = int(data['age'])
        gender   = data['gender'].upper()
        language = data.get('language', 'English')

        if gender not in {'M', 'F', 'O'}:
            return jsonify({'error': get_translation('invalid_gender', language)}), 400

        # ---- create user ------------------------------------------------
        user_id = user_model.create(
            email=email,
            username=username,
            password=password,
            age=age,
            gender=gender,
            language=language,
            preferences=[]                     # empty list – can be filled later
        )
        if not user_id:
            logging.warning(f"Email already exists: {email}")
            return jsonify({'error': get_translation('email_exists', language)}), 400

        logging.info(f"User registered: {user_id}")
        return jsonify({
            'message': get_translation('signup_success', language),
            'user_id': user_id
        }), 201

    except Exception as e:
        logging.error(f"Error in /register: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ----------------------------------------------------------------------
#  LOGIN (unchanged)
# ----------------------------------------------------------------------
@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per hour")
def login():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        email = data.get('email')
        password = data.get('password')

        user = user_model.find_by_email(email)
        if not user:
            logging.warning(f"User not found: {email}")
            return jsonify({'error': get_translation('user_not_found', language)}), 404

        if password and user_model.verify_password(user, password):
            token = jwt.encode({
                'user_id': user['user_id'],
                'exp': datetime.now(timezone.utc) + timedelta(hours=24)
            }, SECRET_KEY, algorithm='HS256')
            logging.info(f"User logged in: {user['user_id']}")
            return jsonify({
                'token': token,
                'user': {
                    'user_id': user['user_id'],
                    'email': user['email'],
                    'username': user['username'],
                    'age': user['age'],
                    'gender': user['gender'],
                    'language': user.get('language', 'English'),
                    'preferences': user.get('preferences', [])
                },
                'message': get_translation('login_success', language)
            }), 200
        logging.warning(f"Invalid credentials for: {email}")
        return jsonify({'error': get_translation('invalid_credentials', language)}), 401
    except Exception as e:
        logging.error(f"Error in /login: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ----------------------------------------------------------------------
#  OTP, GOOGLE, PROFILE – unchanged (copy-paste from your original file)
# ----------------------------------------------------------------------
@auth_bp.route('/login/otp/request', methods=['POST'])
@limiter.limit("5 per hour")
def request_otp():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        email = data.get('email')

        user = user_model.find_by_email(email)
        if not user:
            logging.warning(f"User not found for OTP: {email}")
            print(f"[❌] OTP request failed — user not found: {email}")
            return jsonify({'error': get_translation('user_not_found', language)}), 404

        # Generate OTP and send via email
        otp_code = user_model.generate_otp(user['user_id'])
        subject = "Your OTP Code"
        body = f"Dear {user['username']},\n\nYour OTP code is: {otp_code}\n\nValid for 5 minutes."

        send_otp_email(email, otp_code)

        # 🟢 Terminal + Log message
        print(f"[✅] OTP sent successfully to: {email}")
        print(f"[🔢] OTP (for debug): {otp_code}")
        logging.info(f"OTP sent to {email}")

        return jsonify({'message': get_translation('otp_sent', language), 'user_id': user['user_id']}), 200

    except Exception as e:
        logging.error(f"Error in /login/otp/request: {str(e)}")
        print(f"[⚠️] Error sending OTP to {email if 'email' in locals() else 'unknown'} → {str(e)}")
        return jsonify({'error': str(e)}), 500



@auth_bp.route('/login/otp/verify', methods=['POST'])
@limiter.limit("10 per hour")
def verify_otp():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        user_id = data.get('user_id')
        otp_code = data.get('otp_code')

        if user_model.verify_otp(user_id, otp_code):
            user = user_model.find_by_id(user_id)
            token = jwt.encode({
                'user_id': user['user_id'],
                'exp': datetime.now(timezone.utc) + timedelta(hours=24)
            }, SECRET_KEY, algorithm='HS256')

            # 🟢 Terminal + Log message
            print(f"[✅] OTP verified successfully for: {user['email']} (User ID: {user_id})")
            logging.info(f"OTP verified for user: {user_id}")

            return jsonify({
                'token': token,
                'user': {
                    'user_id': user['user_id'],
                    'email': user['email'],
                    'username': user['username'],
                    'age': user['age'],
                    'gender': user['gender'],
                    'language': user.get('language', 'English'),
                    'preferences': user.get('preferences', [])
                },
                'message': get_translation('login_success', language)
            }), 200

        # ❌ Invalid OTP case
        print(f"[❌] Invalid OTP attempt for User ID: {user_id}")
        logging.warning(f"Invalid OTP for user: {user_id}")
        return jsonify({'error': get_translation('invalid_otp', language)}), 401

    except Exception as e:
        logging.error(f"Error in /login/otp/verify: {str(e)}")
        print(f"[⚠️] Error verifying OTP for user: {user_id if 'user_id' in locals() else 'unknown'} → {str(e)}")
        return jsonify({'error': str(e)}), 500



@auth_bp.route('/login/google', methods=['POST'])
@limiter.limit("10 per hour")
def google_login():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        id_token = data.get('id_token')

        response = requests.get(f'https://www.googleapis.com/oauth2/v3/tokeninfo?id_token={id_token}')
        if response.status_code != 200:
            logging.warning("Invalid Google token")
            return jsonify({'error': get_translation('invalid_google_token', language)}), 401

        google_data = response.json()
        if google_data['aud'] != GOOGLE_CLIENT_ID:
            logging.warning("Invalid Google client ID")
            return jsonify({'error': get_translation('invalid_google_client_id', language)}), 401

        google_id = google_data['sub']
        email = google_data['email']
        name = google_data.get('name', email.split('@')[0])

        user = user_model.find_by_google_id(google_id)
        if not user:
            user_id = user_model.create(
                email=email, username=name, google_id=google_id,
                age=25, gender='O', language=language
            )
            user = user_model.find_by_id(user_id)

        token = jwt.encode({
            'user_id': user['user_id'],
            'exp': datetime.now(timezone.utc) + timedelta(hours=24)
        }, SECRET_KEY, algorithm='HS256')
        logging.info(f"Google login for user: {user['user_id']}")
        return jsonify({
            'token': token,
            'user': {
                'user_id': user['user_id'],
                'email': user['email'],
                'username': user['username'],
                'age': user['age'],
                'gender': user['gender'],
                'language': user.get('language', 'English'),
                'preferences': user.get('preferences', [])
            },
            'message': get_translation('login_success', language)
        }), 200
    except Exception as e:
        logging.error(f"Error in /login/google: {str(e)}")
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/profile', methods=['PUT'])
@limiter.limit("10 per hour")
def update_profile():
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        user_id = data['user_id']
        update_data = {}
        if 'username' in data:
            update_data['username'] = data['username']
        if 'language' in data:
            update_data['language'] = data['language']
        if 'preferences' in data:
            update_data['preferences'] = data['preferences']
        user_model.update_profile(user_id, update_data)
        logging.info(f"Profile updated for user: {user_id}")
        return jsonify({'message': get_translation('profile_updated', language)}), 200
    except Exception as e:
        logging.error(f"Error in /profile: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
    


@auth_bp.route('/profile/image', methods=['POST'])
@limiter.limit("5 per minute")
def upload_profile_image():
    """
    Expected: multipart/form-data
        - file: <image>
        - user_id: <string>
        - language: <optional>
    """
    try:
        language = request.form.get('language', 'English')
        user_id  = request.form.get('user_id')

        if 'file' not in request.files:
            return jsonify({'error': get_translation('no_file_part', language)}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': get_translation('no_selected_file', language)}), 400
        if not allowed_file(file.filename):
            return jsonify({'error': get_translation('invalid_file_type', language)}), 400

        filename = secure_filename(f"{user_id}_{file.filename}")
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        # store relative URL
        profile_image_url = f"/api/auth/profile/image/{filename}"
        user_model.update_profile(user_id, {'profileImage': profile_image_url})

        logging.info(f"Profile image uploaded for user {user_id}")
        return jsonify({
            'message': get_translation('image_upload_success', language),
            'profileImage': profile_image_url
        }), 200
    except Exception as e:
        logging.error(f"Error uploading image: {str(e)}")
        return jsonify({'error': str(e)}), 500


# Serve uploaded images
@auth_bp.route('/profile/image/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


# ----------------------------------------------------------------------
#  PASSWORD RESET – request token
# ----------------------------------------------------------------------
@auth_bp.route('/reset-password/request', methods=['POST'])
@limiter.limit("5 per hour")
def request_password_reset():
    """
    {
        "email": "...",
        "language": "English"
    }
    """
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        email    = data.get('email')

        user = user_model.find_by_email(email)
        if not user:
            # do NOT reveal existence
            return jsonify({'message': get_translation('reset_link_sent', language)}), 200

        # generate a short-lived token (10 min)
        token = jwt.encode({
            'user_id': user['user_id'],
            'exp': datetime.now(timezone.utc)+ timedelta(minutes=10)
        }, SECRET_KEY, algorithm='HS256')

        # In a real app you would email the link:
        #   https://your-frontend.com/reset-password?token=...
        # Here we just return it for demo:
        reset_link = f"https://your-frontend.com/reset-password?token={token}"
        logging.info(f"Password reset requested for {email}")

        return jsonify({
            'message': get_translation('reset_link_sent', language),
            'reset_link': reset_link   # <-- remove in production
        }), 200
    except Exception as e:
        logging.error(f"Error in reset request: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ----------------------------------------------------------------------
#  PASSWORD RESET – set new password
# ----------------------------------------------------------------------
@auth_bp.route('/reset-password/verify', methods=['POST'])
@limiter.limit("5 per minute")
def verify_password_reset():
    """
    {
        "token": "...",
        "new_password": "...",
        "language": "English"
    }
    """
    try:
        data = request.get_json()
        language = data.get('language', 'English')
        token    = data.get('token')
        new_pwd  = data.get('new_password')

        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        user_id = payload['user_id']

        user = user_model.find_by_id(user_id)
        if not user:
            return jsonify({'error': get_translation('invalid_token', language)}), 400

        hashed = bcrypt.hashpw(new_pwd.encode('utf-8'), bcrypt.gensalt())
        user_model.update_profile(user_id, {'password': hashed})

        logging.info(f"Password reset successful for user {user_id}")
        return jsonify({'message': get_translation('password_reset_success', language)}), 200
    except jwt.ExpiredSignatureError:
        return jsonify({'error': get_translation('token_expired', language)}), 400
    except jwt.InvalidTokenError:
        return jsonify({'error': get_translation('invalid_token', language)}), 400
    except Exception as e:
        logging.error(f"Error resetting password: {str(e)}")
        return jsonify({'error': str(e)}), 500