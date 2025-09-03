#!/usr/bin/env python3
"""
Configuration Manager Module
Responsible for loading, validating and managing configuration files
"""

import os
import yaml
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
import logging


@dataclass
class DatabaseConfig:
    """Database configuration"""
    host: str
    port: int
    user: str
    password: str
    database: str = ""

    def validate(self) -> bool:
        """Validate configuration validity"""
        if not self.host or not self.user or not self.password:
            return False
        if self.port <= 0 or self.port > 65535:
            return False
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class SyncConfig:
    """Synchronization configuration"""
    source_db: str
    target_db: str

    def validate(self) -> bool:
        """Validate configuration validity"""
        return bool(self.source_db and self.target_db)


@dataclass
class PathConfig:
    """Path configuration"""
    temp_dir: str
    log_dir: str

    def validate(self) -> bool:
        """Validate configuration validity"""
        return bool(self.temp_dir and self.log_dir)

    def ensure_directories(self):
        """Ensure directories exist"""
        os.makedirs(self.temp_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)

    def cleanup_directories(self):
        """Clean up temporary and log directories"""
        import shutil
        if os.path.exists(self.temp_dir):
            print(f"Cleaning up {self.temp_dir}")
            try:
                shutil.rmtree(self.temp_dir)
                print(f"Successfully cleaned up {self.temp_dir}")
            except Exception as e:
                print(f"Failed to clean up {self.temp_dir}: {e}")
        else:
            print(f"{self.temp_dir} does not exist, no cleanup needed.")
            
        if os.path.exists(self.log_dir):
            print(f"Cleaning up {self.log_dir}")
            try:
                shutil.rmtree(self.log_dir)
                print(f"Successfully cleaned up {self.log_dir}")
            except Exception as e:
                print(f"Failed to clean up {self.log_dir}: {e}")
        else:
            print(f"{self.log_dir} does not exist, no cleanup needed.")


@dataclass
class RetryConfig:
    """Retry configuration"""
    max_retries: int
    retry_delay: int

    def validate(self) -> bool:
        """Validate configuration validity"""
        return self.max_retries > 0 and self.retry_delay >= 0


class ConfigurationValidator:
    """Configuration Validator"""
    
    @staticmethod
    def validate_database_config(config: Dict[str, Any]) -> bool:
        """Validate database configuration"""
        required_keys = ['host', 'port', 'user', 'password']
        return all(key in config for key in required_keys)
    
    @staticmethod
    def validate_sync_config(config: Dict[str, Any]) -> bool:
        """Validate synchronization configuration"""
        # Support both 'databases' and 'tables' formats
        if 'databases' in config:
            return isinstance(config['databases'], list) and len(config['databases']) > 0
        elif 'tables' in config:
            return isinstance(config['tables'], list) and len(config['tables']) > 0
        return False
    
    @staticmethod
    def validate_path_config(config: Dict[str, Any]) -> bool:
        """Validate path configuration"""
        # Support both formats: temp_dir/log_dir and export_dir/log_dir
        if 'temp_dir' in config and 'log_dir' in config:
            return True
        elif 'export_dir' in config and 'log_dir' in config:
            return True
        return False
    
    @staticmethod
    def validate_retry_config(config: Dict[str, Any]) -> bool:
        """Validate retry configuration"""
        # Support both formats: max_retries/retry_delay and max_attempts/delay
        if 'max_retries' in config and 'retry_delay' in config:
            return True
        elif 'max_attempts' in config and 'delay' in config:
            return True
        return False


class ConfigurationManager:
    """Configuration Manager"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config()
        self._validate_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration file"""
        if self.config_path and os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    self.logger.info(f"Configuration file loaded: {self.config_path}")
                    return self._decrypt_passwords(config)
            except Exception as e:
                self.logger.error(f"Failed to load configuration file: {e}")
                self.logger.info("Using default configuration...")
        
        return self._get_default_config()
    
    def _decrypt_passwords(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Decrypt passwords in configuration file"""
        try:
            from .password_manager import PasswordManager
            # Check if we're in an automated test environment
            automated_testing = os.environ.get('AUTOMATED_TESTING') == 'true'
            manager = PasswordManager(automated_testing=automated_testing)
            
            # Decrypt source database password
            if 'database' in config and 'source' in config['database']:
                if 'password' in config['database']['source']:
                    decrypted = manager.decrypt_password(config['database']['source']['password'])
                    if decrypted:
                        config['database']['source']['password'] = decrypted
            
            # Decrypt target database password
            if 'database' in config and 'target' in config['database']:
                if 'password' in config['database']['target']:
                    decrypted = manager.decrypt_password(config['database']['target']['password'])
                    if decrypted:
                        config['database']['target']['password'] = decrypted
            
            self.logger.info("Password fields automatically decrypted")
            
        except ImportError:
            self.logger.warning("Password management tool not found, using plain text passwords")
        except Exception as e:
            self.logger.error(f"Password decryption failed: {e}")
        
        return config
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            'database': {
                'source': {
                    'host': '10.96.8.130',
                    'port': 6001,
                    'user': 'amway_dev:admin',
                    'password': 'amway123'
                },
                'target': {
                    'host': '10.96.8.115',
                    'port': 80,
                    'user': 'amway_mo1:admin',
                    'password': 'Amway123'
                }
            },
            'sync': {
                'databases': [
                    {'source_db': 'ca_ai', 'target_db': 'ca_ai'},
                    {'source_db': 'kf_aiportal', 'target_db': 'kf_aiportal'}
                ]
            },
            'paths': {
                'temp_dir': '/tmp/sync_temp',
                'log_dir': '/tmp/sync_logs'
            },
            'retry': {
                'max_retries': 3,
                'retry_delay': 5
            },
            'test_settings': {
                'cleanup_after_test': False
            }
        }
    
    def _validate_config(self):
        """Validate configuration validity"""
        validator = ConfigurationValidator()
        
        # Validate database configuration
        if not validator.validate_database_config(self.config.get('database', {}).get('source', {})):
            raise ValueError("Source database configuration invalid")
        if not validator.validate_database_config(self.config.get('database', {}).get('target', {})):
            raise ValueError("Target database configuration invalid")
        
        # Validate synchronization configuration
        if not validator.validate_sync_config(self.config.get('sync', {})):
            raise ValueError("Synchronization configuration invalid")
        
        # Validate path configuration
        if not validator.validate_path_config(self.config.get('paths', {})):
            raise ValueError("Path configuration invalid")
        
        # Validate retry configuration
        if not validator.validate_retry_config(self.config.get('retry', {})):
            raise ValueError("Retry configuration invalid")
        
        self.logger.info("Configuration validation passed")
    
    def get_database_configs(self) -> tuple[DatabaseConfig, DatabaseConfig]:
        """Get database configurations"""
        source_config = DatabaseConfig(**self.config['database']['source'])
        target_config = DatabaseConfig(**self.config['database']['target'])
        return source_config, target_config
    
    def get_sync_configs(self) -> list[SyncConfig]:
        """Get synchronization configuration list"""
        if 'databases' in self.config['sync']:
            return [SyncConfig(**db) for db in self.config['sync']['databases']]
        elif 'tables' in self.config['sync']:
            # For tables format, create sync configs using database names from config
            source_db = self.config['database']['source'].get('database', 'test')
            target_db = self.config['database']['target'].get('database', 'test')
            return [SyncConfig(source_db=source_db, target_db=target_db)]
        else:
            return []
    
    def get_path_config(self) -> PathConfig:
        """Get path configuration"""
        # Handle both temp_dir and export_dir formats
        paths = self.config['paths']
        if 'temp_dir' in paths:
            temp_dir = paths['temp_dir']
        elif 'export_dir' in paths:
            temp_dir = paths['export_dir']
        else:
            temp_dir = '/tmp/sync_temp'
            
        log_dir = paths.get('log_dir', '/tmp/sync_logs')
        
        path_config = PathConfig(temp_dir=temp_dir, log_dir=log_dir)
        path_config.ensure_directories()
        return path_config
    
    def get_retry_config(self) -> RetryConfig:
        """Get retry configuration"""
        # Handle both max_retries/retry_delay and max_attempts/delay formats
        retry = self.config['retry']
        if 'max_retries' in retry:
            max_retries = retry['max_retries']
            retry_delay = retry['retry_delay']
        elif 'max_attempts' in retry:
            max_retries = retry['max_attempts']
            retry_delay = retry['delay']
        else:
            max_retries = 3
            retry_delay = 5
            
        return RetryConfig(max_retries=max_retries, retry_delay=retry_delay)
    
    def get_config_summary(self) -> str:
        """Get configuration summary"""
        source_config, target_config = self.get_database_configs()
        sync_configs = self.get_sync_configs()
        path_config = self.get_path_config()
        retry_config = self.get_retry_config()
        
        summary = f"""
Configuration Summary:
Source Database: {source_config.host}:{source_config.port}/{source_config.user}
Target Database: {target_config.host}:{target_config.port}/{target_config.user}
Synchronization Database Count: {len(sync_configs)}
Temporary Directory: {path_config.temp_dir}
Log Directory: {path_config.log_dir}
Max Retry Count: {retry_config.max_retries}
Retry Delay: {retry_config.retry_delay} seconds
"""
        return summary
    
    def should_cleanup_after_test(self) -> bool:
        """Check if cleanup should be performed after test"""
        return self.config.get('test_settings', {}).get('cleanup_after_test', False)
    
    def cleanup_test_directories(self):
        """Clean up test directories if cleanup_after_test is enabled"""
        if self.should_cleanup_after_test():
            path_config = self.get_path_config()
            path_config.cleanup_directories()
            self.logger.info("Test directories cleaned up")
    
    def save_config(self, output_path: str):
        """Save configuration to file"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True)
            self.logger.info(f"Configuration saved to: {output_path}")
        except Exception as e:
            self.logger.error(f"Failed to save configuration: {e}")
    
    def update_config(self, key_path: str, value: Any):
        """Update configuration value"""
        keys = key_path.split('.')
        current = self.config
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        current[keys[-1]] = value
        self.logger.info(f"Configuration updated: {key_path} = {value}")
