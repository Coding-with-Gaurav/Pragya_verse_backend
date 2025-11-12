# from functools import wraps
# from flask import request, jsonify
# import jwt, os, logging
# from models.user import User

# SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
# user_model = User()

# def require_auth(f):
#     @wraps(f)
#     def decorated(*args, **kwargs):
#         if request.method == "OPTIONS":
#             response = jsonify({"message": "CORS preflight OK"})
#             response.headers.add("Access-Control-Allow-Origin", request.headers.get("Origin", "*"))
#             response.headers.add("Access-Control-Allow-Headers", "Authorization, Content-Type")
#             response.headers.add("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
#             return response, 200

#         token = request.headers.get('Authorization', '').replace('Bearer ', '')
#         if not token:
#             logging.warning("Missing Authorization token")
#             return jsonify({'error': 'Token missing'}), 403

#         try:
#             data = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
#             user = user_model.find_by_id(data['user_id'])
#             if not user:
#                 return jsonify({'error': 'Invalid token'}), 403
#         except jwt.ExpiredSignatureError:
#             return jsonify({'error': 'Token expired'}), 403
#         except jwt.InvalidTokenError:
#             return jsonify({'error': 'Invalid token'}), 403
#         except Exception as e:
#             logging.error(f"Auth error: {str(e)}")
#             return jsonify({'error': 'Authentication failed'}), 403

#         return f(*args, **kwargs)
#     return decorated



from functools import wraps
from flask import request, jsonify, current_app
import jwt
import os
import logging
from models.user import User

SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
user_model = User()

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method == "OPTIONS":
            resp = current_app.make_response('')
            resp.headers['Access-Control-Allow-Origin'] = request.headers.get('Origin', 'http://localhost:5173')
            resp.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
            resp.headers['Access-Control-Allow-Headers'] = 'Authorization,Content-Type'
            resp.headers['Access-Control-Allow-Credentials'] = 'true'
            return resp, 200

        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Token missing'}), 403

        token = auth_header.split(' ')[1]

        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            user = user_model.find_by_id(payload['user_id'])
            if not user:
                return jsonify({'error': 'Invalid token'}), 403
            request.user = user  # optional: attach user
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 403
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 403
        except Exception as e:
            logging.error(f"Auth error: {e}")
            return jsonify({'error': 'Authentication failed'}), 403

        return f(*args, **kwargs)
    return decorated