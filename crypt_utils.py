# requirements:
#   pip install cryptography
#
# 提供兩個主要函式：
#   encrypt_with_salt(plaintext: str) -> str
#   decrypt_with_salt(token_b64: str) -> str
#
# 作法：key = SHA256(salt) 作為 AES-256-GCM 的金鑰
# 封包：| nonce(12 bytes) | ciphertext||tag | → base64 字串

import os
import base64
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_LEN = 12  # AES-GCM 建議的 96-bit nonce
_SALT = "your secret key"

def _key_from_salt() -> bytes:
    """
    從使用者提供的 salt（其實就是密語）產生 32-byte 金鑰。
    這裡為了簡單，直接用 SHA-256(salt)；若需更強，可換 PBKDF2/HKDF。
    """
    if not isinstance(_SALT, str) or _SALT == "":
        raise ValueError("salt 必須是非空字串")
    return hashlib.sha256(_SALT.encode("utf-8")).digest()  # 32 bytes

def encrypt_with_salt(plaintext: str) -> str:
    """
    使用 AES-256-GCM 依據 salt 加密，回傳 base64 字串（含 nonce）。
    """
    key = _key_from_salt()
    aesgcm = AESGCM(key)
    nonce = os.urandom(_NONCE_LEN)  # 每次加密都不同
    ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)  # AAD=None
    blob = nonce + ct
    return base64.urlsafe_b64encode(blob).decode("utf-8")

def decrypt_with_salt(token_b64: str) -> str:
    """
    用相同的 salt 解密 base64 字串。若 salt 錯、資料被竄改，會丟出例外。
    """
    key = _key_from_salt()
    aesgcm = AESGCM(key)
    blob = base64.urlsafe_b64decode(token_b64.encode("utf-8"))
    if len(blob) <= _NONCE_LEN:
        raise ValueError("密文格式錯誤")
    nonce = blob[:_NONCE_LEN]
    ct = blob[_NONCE_LEN:]
    plaintext = aesgcm.decrypt(nonce, ct, None)
    return plaintext.decode("utf-8")

if __name__ == "__main__":
    # 簡單測試
    msg = "這是一段敏感字串 ABC-123"

    enc = encrypt_with_salt(msg)
    print("ciphertext:", enc)

    dec = decrypt_with_salt(enc)
    print("decrypted:", dec)
