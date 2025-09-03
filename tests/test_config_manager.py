#!/usr/bin/env python3
"""
Test cases for ConfigurationManager module
"""

import unittest
import tempfile
import os
import yaml
from unittest.mock import patch
from src.sync_data.config_manager import (
    ConfigurationManager, 
    DatabaseConfig, 
    SyncConfig, 
    PathConfig, 
    RetryConfig,
    ConfigurationValidator
)
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from conftest import get_test_db_config


class TestDatabaseConfig(unittest.TestCase):
    """Test DatabaseConfig dataclass"""
    
    def test_database_config_creation(self):
        """Test creating DatabaseConfig instance"""
        db_config = get_test_db_config('source')
        config = DatabaseConfig(**db_config)
        
        self.assertEqual(config.host, db_config['host'])
        self.assertEqual(config.port, db_config['port'])
        self.assertEqual(config.user, db_config['user'])
        self.assertEqual(config.password, db_config['password'])
        self.assertEqual(config.database, db_config['database'])
    
    def test_database_config_validation(self):
        """Test DatabaseConfig validation"""
        # Valid config
        db_config = get_test_db_config('source')
        valid_config = DatabaseConfig(
            host=db_config['host'],
            port=db_config['port'],
            user=db_config['user'],
            password=db_config['password']
        )
        self.assertTrue(valid_config.validate())
        
        # Invalid config - missing host
        invalid_config = DatabaseConfig(
            host="",
            port=db_config['port'],
            user=db_config['user'],
            password=db_config['password']
        )
        self.assertFalse(invalid_config.validate())
        
        # Invalid config - invalid port
        invalid_config = DatabaseConfig(
            host=db_config['host'],
            port=0,
            user=db_config['user'],
            password=db_config['password']
        )
        self.assertFalse(invalid_config.validate())
    
    def test_to_dict_conversion(self):
        """Test converting DatabaseConfig to dictionary"""
        db_config = get_test_db_config('source')
        config = DatabaseConfig(
            host=db_config['host'],
            port=db_config['port'],
            user=db_config['user'],
            password=db_config['password']
        )
        
        config_dict = config.to_dict()
        self.assertEqual(config_dict['host'], db_config['host'])
        self.assertEqual(config_dict['port'], db_config['port'])
        self.assertEqual(config_dict['user'], db_config['user'])
        self.assertEqual(config_dict['password'], db_config['password'])


class TestSyncConfig(unittest.TestCase):
    """Test SyncConfig dataclass"""
    
    def test_sync_config_creation(self):
        """Test creating SyncConfig instance"""
        config = SyncConfig(
            source_db="source_db",
            target_db="target_db"
        )
        
        self.assertEqual(config.source_db, "source_db")
        self.assertEqual(config.target_db, "target_db")
    
    def test_sync_config_validation(self):
        """Test SyncConfig validation"""
        # Valid config
        valid_config = SyncConfig(
            source_db="source_db",
            target_db="target_db"
        )
        self.assertTrue(valid_config.validate())
        
        # Invalid config - empty source_db
        invalid_config = SyncConfig(
            source_db="",
            target_db="target_db"
        )
        self.assertFalse(invalid_config.validate())


class TestPathConfig(unittest.TestCase):
    """Test PathConfig dataclass"""
    
    def test_path_config_creation(self):
        """Test creating PathConfig instance"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config = PathConfig(
                temp_dir=temp_dir,
                log_dir=os.path.join(temp_dir, "logs")
            )
            
            self.assertEqual(config.temp_dir, temp_dir)
            self.assertEqual(config.log_dir, os.path.join(temp_dir, "logs"))
    
    def test_path_config_validation(self):
        """Test PathConfig validation"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Valid config
            valid_config = PathConfig(
                temp_dir=temp_dir,
                log_dir=os.path.join(temp_dir, "logs")
            )
            self.assertTrue(valid_config.validate())
            
            # Invalid config - empty temp_dir
            invalid_config = PathConfig(
                temp_dir="",
                log_dir=os.path.join(temp_dir, "logs")
            )
            self.assertFalse(invalid_config.validate())
    
    def test_ensure_directories(self):
        """Test directory creation"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config = PathConfig(
                temp_dir=temp_dir,
                log_dir=os.path.join(temp_dir, "logs")
            )
            
            config.ensure_directories()
            
            self.assertTrue(os.path.exists(config.temp_dir))
            self.assertTrue(os.path.exists(config.log_dir))


class TestRetryConfig(unittest.TestCase):
    """Test RetryConfig dataclass"""
    
    def test_retry_config_creation(self):
        """Test creating RetryConfig instance"""
        config = RetryConfig(
            max_retries=3,
            retry_delay=5
        )
        
        self.assertEqual(config.max_retries, 3)
        self.assertEqual(config.retry_delay, 5)
    
    def test_retry_config_validation(self):
        """Test RetryConfig validation"""
        # Valid config
        valid_config = RetryConfig(
            max_retries=3,
            retry_delay=5
        )
        self.assertTrue(valid_config.validate())
        
        # Invalid config - max_retries <= 0
        invalid_config = RetryConfig(
            max_retries=0,
            retry_delay=5
        )
        self.assertFalse(invalid_config.validate())
        
        # Invalid config - retry_delay < 0
        invalid_config = RetryConfig(
            max_retries=3,
            retry_delay=-1
        )
        self.assertFalse(invalid_config.validate())


class TestConfigurationValidator(unittest.TestCase):
    """Test ConfigurationValidator class"""
    
    def test_validate_database_config(self):
        """Test database configuration validation"""
        validator = ConfigurationValidator()
        
        # Valid config
        valid_config = {
            'host': 'localhost',
            'port': 3306,
            'user': 'test_user',
            'password': 'test_pass'
        }
        self.assertTrue(validator.validate_database_config(valid_config))
        
        # Invalid config - missing required keys
        invalid_config = {
            'host': 'localhost',
            'port': 3306
            # Missing user and password
        }
        self.assertFalse(validator.validate_database_config(invalid_config))
    
    def test_validate_sync_config(self):
        """Test synchronization configuration validation"""
        validator = ConfigurationValidator()
        
        # Valid config
        valid_config = {
            'databases': [
                {'source_db': 'db1', 'target_db': 'db1'},
                {'source_db': 'db2', 'target_db': 'db2'}
            ]
        }
        self.assertTrue(validator.validate_sync_config(valid_config))
        
        # Invalid config - missing databases
        invalid_config = {}
        self.assertFalse(validator.validate_sync_config(invalid_config))
        
        # Invalid config - empty databases list
        invalid_config = {'databases': []}
        self.assertFalse(validator.validate_sync_config(invalid_config))
    
    def test_validate_path_config(self):
        """Test path configuration validation"""
        validator = ConfigurationValidator()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Valid config
            valid_config = {
                'temp_dir': temp_dir,
                'log_dir': os.path.join(temp_dir, "logs")
            }
            self.assertTrue(validator.validate_path_config(valid_config))
            
            # Invalid config - missing required keys
            invalid_config = {
                'temp_dir': temp_dir
                # Missing log_dir
            }
            self.assertFalse(validator.validate_path_config(invalid_config))
    
    def test_validate_retry_config(self):
        """Test retry configuration validation"""
        validator = ConfigurationValidator()
        
        # Valid config
        valid_config = {
            'max_retries': 3,
            'retry_delay': 5
        }
        self.assertTrue(validator.validate_retry_config(valid_config))
        
        # Invalid config - missing required keys
        invalid_config = {
            'max_retries': 3
            # Missing retry_delay
        }
        self.assertFalse(validator.validate_retry_config(invalid_config))


class TestConfigurationManager(unittest.TestCase):
    """Test ConfigurationManager class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, "test_config.yaml")
        
        # Create test configuration
        self.test_config = {
            'database': {
                'source': {
                    'host': 'localhost',
                    'port': 3306,
                    'user': 'test_user',
                    'password': 'test_pass'
                },
                'target': {
                    'host': 'remote_host',
                    'port': 3306,
                    'user': 'remote_user',
                    'password': 'remote_pass'
                }
            },
            'sync': {
                'databases': [
                    {'source_db': 'db1', 'target_db': 'db1'},
                    {'source_db': 'db2', 'target_db': 'db2'}
                ]
            },
            'paths': {
                'temp_dir': os.path.join(self.temp_dir, 'test'),
                'log_dir': os.path.join(self.temp_dir, 'logs', 'test')
            },
            'retry': {
                'max_retries': 3,
                'retry_delay': 5
            }
        }
        
        # Write test configuration to file
        with open(self.config_file, 'w') as f:
            yaml.dump(self.test_config, f)
    
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_load_config_from_file(self):
        """Test loading configuration from file"""
        manager = ConfigurationManager(self.config_file)
        
        # Check if configuration was loaded correctly
        self.assertEqual(manager.config['database']['source']['host'], 'localhost')
        self.assertEqual(manager.config['database']['target']['host'], 'remote_host')
        self.assertEqual(len(manager.config['sync']['databases']), 2)
    
    def test_get_database_configs(self):
        """Test getting database configurations"""
        manager = ConfigurationManager(self.config_file)
        source_config, target_config = manager.get_database_configs()
        
        self.assertIsInstance(source_config, DatabaseConfig)
        self.assertIsInstance(target_config, DatabaseConfig)
        self.assertEqual(source_config.host, 'localhost')
        self.assertEqual(target_config.host, 'remote_host')
    
    def test_get_sync_configs(self):
        """Test getting synchronization configurations"""
        manager = ConfigurationManager(self.config_file)
        sync_configs = manager.get_sync_configs()
        
        self.assertEqual(len(sync_configs), 2)
        self.assertIsInstance(sync_configs[0], SyncConfig)
        self.assertEqual(sync_configs[0].source_db, 'db1')
        self.assertEqual(sync_configs[1].source_db, 'db2')
    
    def test_get_path_config(self):
        """Test getting path configuration"""
        manager = ConfigurationManager(self.config_file)
        path_config = manager.get_path_config()
        
        self.assertIsInstance(path_config, PathConfig)
        # Use the actual paths from the test configuration
        expected_temp_dir = os.path.join(self.temp_dir, 'test')
        expected_log_dir = os.path.join(self.temp_dir, 'logs', 'test')
        self.assertEqual(path_config.temp_dir, expected_temp_dir)
        self.assertEqual(path_config.log_dir, expected_log_dir)
    
    def test_get_retry_config(self):
        """Test getting retry configuration"""
        manager = ConfigurationManager(self.config_file)
        retry_config = manager.get_retry_config()
        
        self.assertIsInstance(retry_config, RetryConfig)
        self.assertEqual(retry_config.max_retries, 3)
        self.assertEqual(retry_config.retry_delay, 5)
    
    def test_get_config_summary(self):
        """Test getting configuration summary"""
        manager = ConfigurationManager(self.config_file)
        summary = manager.get_config_summary()
        
        self.assertIn("Configuration Summary", summary)
        self.assertIn("localhost:3306/test_user", summary)
        self.assertIn("remote_host:3306/remote_user", summary)
        self.assertIn("2", summary)  # Number of databases
    
    def test_save_config(self):
        """Test saving configuration to file"""
        manager = ConfigurationManager(self.config_file)
        output_file = os.path.join(self.temp_dir, "output_config.yaml")
        
        manager.save_config(output_file)
        
        self.assertTrue(os.path.exists(output_file))
        
        # Verify saved configuration
        with open(output_file, 'r') as f:
            saved_config = yaml.safe_load(f)
        
        self.assertEqual(saved_config['database']['source']['host'], 'localhost')
    
    def test_update_config(self):
        """Test updating configuration values"""
        manager = ConfigurationManager(self.config_file)
        
        # Update a configuration value
        manager.update_config('database.source.host', 'new_host')
        
        self.assertEqual(manager.config['database']['source']['host'], 'new_host')
    
    @patch('src.sync_data.config_manager.ConfigurationManager._decrypt_passwords')
    def test_password_decryption(self, mock_decrypt):
        """Test password decryption functionality"""
        mock_decrypt.return_value = self.test_config
        
        manager = ConfigurationManager(self.config_file)
        
        # Verify that _decrypt_passwords was called
        mock_decrypt.assert_called_once()
    
    def test_default_config_fallback(self):
        """Test fallback to default configuration when file doesn't exist"""
        non_existent_file = "/non/existent/file.yaml"
        manager = ConfigurationManager(non_existent_file)
        
        # Should have default configuration
        self.assertIn('database', manager.config)
        self.assertIn('sync', manager.config)
        self.assertIn('paths', manager.config)
        self.assertIn('retry', manager.config)


if __name__ == '__main__':
    unittest.main()
