from pymongo import MongoClient
import bcrypt
import uuid
from datetime import datetime, timedelta
import random
import string
import logging

class User:
    def __init__(self):
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client['song_db']
        self.collection = self.db['users']

    def create(self, email, username=None, password=None, google_id=None, age=None, gender=None, language='English', preferences=None):
        try:
            if self.collection.find_one({'email': email}):
                return None
            user_id = str(uuid.uuid4())
            user = {
                'user_id': user_id,
                'email': email,
                'username': username or email.split('@')[0],
                'password': bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()) if password else None,
                'google_id': google_id,
                'age': age,
                'gender': gender,
                'language': language,
                'preferences': preferences or [],
                'otp': {},
                'created_at': datetime.utcnow()
            }
            self.collection.insert_one(user)
            return user_id
        except Exception as e:
            logging.error(f"Error creating user: {str(e)}")
            raise

    def find_by_email(self, email):
        return self.collection.find_one({'email': email})

    def find_by_id(self, user_id):
        return self.collection.find_one({'user_id': user_id})

    def find_by_google_id(self, google_id):
        return self.collection.find_one({'google_id': google_id})

    def verify_password(self, user, password):
        if not user or not user.get('password'):
            return False
        return bcrypt.checkpw(password.encode('utf-8'), user['password'])

    def generate_otp(self, user_id):
        otp_code = ''.join(random.choices(string.digits, k=6))
        expires_at = datetime.utcnow() + timedelta(minutes=5)
        self.collection.update_one(
            {'user_id': user_id},
            {'$set': {'otp': {'code': otp_code, 'expires_at': expires_at}}}
        )
        return otp_code

    def verify_otp(self, user_id, otp_code):
        user = self.find_by_id(user_id)
        if not user or not user.get('otp', {}).get('code'):
            return False
        if user['otp']['expires_at'] < datetime.utcnow():
            return False
        if user['otp']['code'] != otp_code:
            return False
        self.collection.update_one(
            {'user_id': user_id},
            {'$set': {'otp': {}}}
        )
        return True

    def update_profile(self, user_id, update_data):
        try:
            self.collection.update_one(
                {'user_id': user_id},
                {'$set': update_data}
            )
        except Exception as e:
            logging.error(f"Error updating profile for user {user_id}: {str(e)}")
            raise