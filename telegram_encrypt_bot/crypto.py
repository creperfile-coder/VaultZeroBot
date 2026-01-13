from cryptography.fernet import Fernet
import hashlib
import base64

# مفتاح ثابت للتشفير العادي (لو عايز تخليه ثابت غير generate_key)
NORMAL_KEY = Fernet.generate_key()
normal_cipher = Fernet(NORMAL_KEY)

def encrypt_normal(text):
    return normal_cipher.encrypt(text.encode()).decode()

def decrypt_normal(text):
    return normal_cipher.decrypt(text.encode()).decode()

def pass_to_key(password):
    h = hashlib.sha256(password.encode()).digest()
    return base64.urlsafe_b64encode(h)

def encrypt_password(text, password):
    cipher = Fernet(pass_to_key(password))
    return cipher.encrypt(text.encode()).decode()

def decrypt_password(text, password):
    cipher = Fernet(pass_to_key(password))
    return cipher.decrypt(text.encode()).decode()
