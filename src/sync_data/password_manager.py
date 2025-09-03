#!/usr/bin/env python3
"""
Password Management Tool
Used for encrypting and decrypting sensitive information in configuration files
"""

import base64
import os
import sys
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class PasswordManager:
    def __init__(self, key_file=".key", automated_testing=False):
        self.key_file = key_file
        self.automated_testing = automated_testing
        self.key = self._load_or_generate_key()
        self.cipher = Fernet(self.key)

    def _load_or_generate_key(self):
        """Load or generate encryption key"""
        if os.path.exists(self.key_file):
            with open(self.key_file, 'rb') as f:
                return f.read()
        else:
            # Generate new key using random password and salt
            import secrets
            password = secrets.token_urlsafe(32)
            salt = secrets.token_bytes(16)

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(password.encode()))

            # Save the key for future use
            with open(self.key_file, 'wb') as f:
                f.write(key)

            return key

    def encrypt_password(self, password):
        """Encrypt password"""
        return f"ENCRYPTED:{self.cipher.encrypt(password.encode()).decode()}"

    def decrypt_password(self, encrypted_password):
        """Decrypt password"""
        if encrypted_password.startswith("ENCRYPTED:"):
            encrypted = encrypted_password[10:]  # Remove "ENCRYPTED:" prefix
            try:
                return self.cipher.decrypt(encrypted.encode()).decode()
            except Exception as e:
                print(f"Decryption failed: {e}")
                return None
        return encrypted_password

    def encrypt_config_file(self, input_file, output_file):
        """Encrypt configuration file"""
        import yaml

        with open(input_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # Encrypt password fields
        if 'database' in config:
            if 'source' in config['database'] and 'password' in config['database']['source']:
                config['database']['source']['password'] = self.encrypt_password(
                    config['database']['source']['password']
                )
            if 'target' in config['database'] and 'password' in config['database']['target']:
                config['database']['target']['password'] = self.encrypt_password(
                    config['database']['target']['password']
                )

        with open(output_file, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

        print(f"Configuration file encrypted and saved to: {output_file}")

    def decrypt_config_file(self, input_file, output_file):
        """Decrypt configuration file"""
        import yaml

        with open(input_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # Decrypt password fields
        if 'database' in config:
            if 'source' in config['database'] and 'password' in config['database']['source']:
                decrypted = self.decrypt_password(config['database']['source']['password'])
                if decrypted:
                    config['database']['source']['password'] = decrypted
            if 'target' in config['database'] and 'password' in config['database']['target']:
                decrypted = self.decrypt_password(config['database']['target']['password'])
                if decrypted:
                    config['database']['target']['password'] = decrypted

        with open(output_file, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

        print(f"Configuration file decrypted and saved to: {output_file}")

def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python password_manager.py encrypt <input_file> <output_file>")
        print("  python password_manager.py decrypt <input_file> <output_file>")
        sys.exit(1)

    action = sys.argv[1]
    if len(sys.argv) < 4:
        print("Error: Input and output files must be specified")
        sys.exit(1)

    input_file = sys.argv[2]
    output_file = sys.argv[3]

    if not os.path.exists(input_file):
        print(f"Error: Input file does not exist: {input_file}")
        sys.exit(1)

    # Try to load configuration for key file path
    key_file = ".key"
    try:
        import yaml
        if os.path.exists("config_enc.yaml"):
            with open("config_enc.yaml", 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                if 'security' in config and 'key_file' in config['security']:
                    key_file = config['security']['key_file']
    except Exception:
        pass  # Use default key file if config loading fails

    manager = PasswordManager(key_file=key_file)

    if action == "encrypt":
        manager.encrypt_config_file(input_file, output_file)
    elif action == "decrypt":
        manager.decrypt_config_file(input_file, output_file)
    else:
        print("Error: Invalid action, please use 'encrypt' or 'decrypt'")
        sys.exit(1)

if __name__ == "__main__":
    main()
