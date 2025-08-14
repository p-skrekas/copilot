# models.py

import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Load environment variables from your .env file
load_dotenv()

# --- Encryption Setup ---
# This key is used to encrypt and decrypt the refresh tokens.
# IMPORTANT: Generate this key ONCE and store it securely in your .env file.
# To generate a key, run this in a Python shell:
# from cryptography.fernet import Fernet
# print(Fernet.generate_key().decode())
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")

# Make sure the encryption key is loaded
if not ENCRYPTION_KEY:
    raise ValueError("No ENCRYPTION_KEY set in the environment variables. Please generate one and add it to your .env file.")

# Initialize the cipher suite for encryption/decryption
cipher_suite = Fernet(ENCRYPTION_KEY.encode())


def encrypt_token(token: str) -> str:
    """
    Encrypts a token using the pre-configured cipher suite.
    
    Args:
        token: The plaintext token string.
        
    Returns:
        The encrypted token as a string.
    """
    encrypted_bytes = cipher_suite.encrypt(token.encode('utf-8'))
    return encrypted_bytes.decode('utf-8')


def decrypt_token(encrypted_token: str) -> str:
    """
    Decrypts an encrypted token string.
    
    Args:
        encrypted_token: The encrypted token string from the database.
        
    Returns:
        The decrypted, plaintext token string.
    """
    decrypted_bytes = cipher_suite.decrypt(encrypted_token.encode('utf-8'))
    return decrypted_bytes.decode('utf-8')

