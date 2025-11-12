translations = {
    "Hindi": {
        "signup_success": "साइनअप सफल! कृपया लॉगिन करें।",
        "email_exists": "ईमेल पहले से मौजूद है",
        "user_not_found": "उपयोगकर्ता नहीं मिला",
        "invalid_credentials": "गलत क्रेडेंशियल",
        "otp_sent": "OTP आपके ईमेल पर भेजा गया",
        "invalid_otp": "अमान्य या समाप्त OTP",
        "invalid_google_token": "अमान्य Google टोकन",
        "invalid_google_client_id": "अमान्य Google क्लाइंट ID",
        "login_success": "लॉगिन सफल!",
        "no_query": "कोई खोज क्वेरी प्रदान नहीं की गई",
        "play_logged": "प्ले लॉग किया गया",
        "feedback_logged": "फीडबैक लॉग किया गया",
        "profile_updated": "प्रोफाइल अपडेट की गई",
        "no_songs": "कोई गीत उपलब्ध नहीं",
        "no_songs_for_theme": "इस थीम के लिए कोई गीत नहीं मिला",
        "playlist_created": "प्लेलिस्ट बनाई गई",
        "no_data": "कोई डेटा उपलब्ध नहीं",
        "missing_fields": "आवश्यक फ़ील्ड गायब हैं"
    },
    "English": {
        "signup_success": "Signup successful! Please login.",
        "email_exists": "Email already exists",
        "user_not_found": "User not found",
        "invalid_credentials": "Invalid credentials",
        "otp_sent": "OTP sent to email",
        "invalid_otp": "Invalid or expired OTP",
        "invalid_google_token": "Invalid Google token",
        "invalid_google_client_id": "Invalid Google client ID",
        "login_success": "Login successful!",
        "no_query": "No search query provided",
        "play_logged": "Play logged",
        "feedback_logged": "Feedback logged",
        "profile_updated": "Profile updated",
        "no_songs": "No songs available",
        "no_songs_for_theme": "No songs found for this theme",
        "playlist_created": "Playlist created",
        "no_data": "No data available",
        "missing_fields": "Missing required fields"
    }
}

def get_translation(key, language="English"):
    return translations.get(language, translations["English"]).get(key, key)