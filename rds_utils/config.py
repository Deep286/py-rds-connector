"""
Configuration classes for RDS connections.
"""

import base64
import os
import logging
from typing import Optional, Union
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

import paramiko

logger = logging.getLogger(__name__)

@dataclass
class DBConfig:
    """Database configuration container"""
    host: str
    port: int
    name: str
    user: str
    password: str

    @classmethod
    def from_env(cls) -> 'DBConfig':
        """Create DBConfig from environment variables"""
        return cls(
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', '3306')),
            name=os.getenv('DB_NAME', ''),
            user=os.getenv('DB_USER', ''),
            password=os.getenv('DB_PASSWORD', '')
        )

@dataclass
class SSHConfig:
    """SSH configuration container"""
    host: str
    user: str
    private_key: Union[paramiko.RSAKey, paramiko.Ed25519Key]
    port: int = 22

    @classmethod
    def from_env(cls) -> 'SSHConfig':
        """Create SSHConfig from environment variables"""
        ssh_host = os.getenv('SSH_HOST', 'localhost')
        ssh_user = os.getenv('SSH_USER', 'ec2-user')
        ssh_port = int(os.getenv('SSH_PORT', '22'))
        
        # Try to get private key from various sources
        private_key = _get_private_key_from_env()
        
        return cls(
            host=ssh_host,
            user=ssh_user,
            private_key=private_key,
            port=ssh_port
        )

    @classmethod
    def from_key_path(cls, host: str, user: str, private_key_path: str, port: int = 22) -> 'SSHConfig':
        """Create SSHConfig from private key file path"""
        private_key = _load_private_key_from_file(private_key_path)
        
        return cls(
            host=host,
            user=user,
            private_key=private_key,
            port=port
        )

def _get_private_key_from_env() -> Union[paramiko.RSAKey, paramiko.Ed25519Key]:
    """Retrieve private key from environment variables"""
    logger.info("Retrieving private key from environment...")
    
    # First try base64 encoded key
    encoded_private_key = os.getenv('PRIVATE_KEY_ENCODED')
    if encoded_private_key:
        logger.info("Found base64 encoded private key")
        try:
            decoded_private_key = base64.b64decode(encoded_private_key).decode('utf-8')
            return _parse_private_key_string(decoded_private_key)
        except Exception as e:
            logger.error("Failed to decode base64 private key: %s", str(e))
            raise ValueError("Failed to decode base64 private key") from e
    
    # Try direct private key content
    private_key_content = os.getenv('SSH_PRIVATE_KEY')
    if private_key_content:
        logger.info("Found direct private key content")
        return _parse_private_key_string(private_key_content)
    
    # Try private key file path
    private_key_path = os.getenv('SSH_PRIVATE_KEY_PATH')
    if private_key_path:
        logger.info("Found private key path: %s", private_key_path)
        return _load_private_key_from_file(private_key_path)
    
    raise ValueError("No private key found in environment variables. "
                     "Set one of: PRIVATE_KEY_ENCODED, SSH_PRIVATE_KEY, SSH_PRIVATE_KEY_PATH")

def _parse_private_key_string(private_key_content: str) -> Union[paramiko.RSAKey, paramiko.Ed25519Key]:
    """Parse private key from string content"""
    if not private_key_content.strip():
        raise ValueError("Private key content is empty")
    
    try:
        pem_content = StringIO(private_key_content)
        
        # Try RSA key first
        try:
            return paramiko.RSAKey.from_private_key(pem_content)
        except paramiko.SSHException:
            pass
        
        # Try Ed25519 key
        pem_content.seek(0)
        try:
            return paramiko.Ed25519Key.from_private_key(pem_content)
        except paramiko.SSHException:
            pass
        
        # Try other key types if needed
        pem_content.seek(0)
        return paramiko.DSSKey.from_private_key(pem_content)
        
    except paramiko.SSHException as ssh_err:
        logger.error("SSH error occurred while parsing private key: %s", str(ssh_err))
        raise ValueError("Invalid private key format") from ssh_err
    except Exception as e:
        logger.error("Error parsing private key: %s", str(e))
        raise ValueError("Failed to parse private key") from e

def _load_private_key_from_file(private_key_path: str) -> Union[paramiko.RSAKey, paramiko.Ed25519Key]:
    """Load private key from file path"""
    try:
        key_path = Path(private_key_path).expanduser()
        
        if not key_path.exists():
            raise FileNotFoundError(f"Private key file not found: {key_path}")
        
        # Try different key types
        try:
            return paramiko.RSAKey.from_private_key_file(str(key_path))
        except paramiko.SSHException:
            pass
        
        try:
            return paramiko.Ed25519Key.from_private_key_file(str(key_path))
        except paramiko.SSHException:
            pass
        
        try:
            return paramiko.DSSKey.from_private_key_file(str(key_path))
        except paramiko.SSHException:
            pass
        
        raise ValueError("Unsupported private key format")
        
    except Exception as e:
        logger.error("Error loading private key from file %s: %s", private_key_path, str(e))
        raise

def validate_config(db_config: DBConfig, ssh_config: Optional[SSHConfig] = None) -> None:
    """Validate configuration objects"""
    if not db_config.host:
        raise ValueError("Database host is required")
    if not db_config.name:
        raise ValueError("Database name is required") 
    if not db_config.user:
        raise ValueError("Database user is required")
    if not db_config.password:
        raise ValueError("Database password is required")
    
    if ssh_config:
        if not ssh_config.host:
            raise ValueError("SSH host is required")
        if not ssh_config.user:
            raise ValueError("SSH user is required")
        if not ssh_config.private_key:
            raise ValueError("SSH private key is required")
