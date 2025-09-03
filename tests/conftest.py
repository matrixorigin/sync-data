#!/usr/bin/env python3
"""
Test configuration and fixtures
"""

import os
import yaml
import shutil
from unittest.mock import MagicMock


def load_test_config():
    """Load test configuration from test_config.yaml"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'test_config.yaml')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Test configuration file not found: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def get_test_db_config(role='source'):
    """Get test database configuration for specified role (source or target)"""
    config = load_test_config()
    db_config = config['database'][role]
    
    return {
        'host': db_config['host'],
        'port': db_config['port'],
        'user': db_config['user'],
        'password': db_config['password'],
        'database': db_config['database']
    }


def get_test_connection_config(role='source'):
    """Get test ConnectionConfig for specified role"""
    from src.sync_data.database_operations import ConnectionConfig
    
    db_config = get_test_db_config(role)
    return ConnectionConfig(**db_config)


def get_mock_logger():
    """Get a mock logger for testing"""
    return MagicMock()


def cleanup_test_directories():
    """Clean up test directories after tests"""
    config = load_test_config()
    
    # Check if cleanup is enabled
    if not config.get('test_settings', {}).get('cleanup_after_test', False):
        return
    
    paths = config.get('paths', {})
    
    # Clean up temp/export directory
    temp_dir = paths.get('temp_dir') or paths.get('export_dir')
    if temp_dir and os.path.exists(temp_dir):
        try:
            shutil.rmtree(temp_dir)
            print(f"🧹 Cleaned up test temp directory: {temp_dir}")
        except Exception as e:
            print(f"⚠️  Failed to clean up {temp_dir}: {e}")
    
    # Clean up log directory
    log_dir = paths.get('log_dir')
    if log_dir and os.path.exists(log_dir):
        try:
            shutil.rmtree(log_dir)
            print(f"🧹 Cleaned up test log directory: {log_dir}")
        except Exception as e:
            print(f"⚠️  Failed to clean up {log_dir}: {e}")
    
    # Also clean up project root directories that might have been created during tests
    project_root = os.path.dirname(os.path.dirname(__file__))
    
    # Clean up project root logs directory
    project_logs_dir = os.path.join(project_root, 'logs')
    if os.path.exists(project_logs_dir):
        try:
            shutil.rmtree(project_logs_dir)
            print(f"🧹 Cleaned up project root logs directory: {project_logs_dir}")
        except Exception as e:
            print(f"⚠️  Failed to clean up {project_logs_dir}: {e}")
    
    # Clean up project root temp directory
    project_temp_dir = os.path.join(project_root, 'temp')
    if os.path.exists(project_temp_dir):
        try:
            shutil.rmtree(project_temp_dir)
            print(f"🧹 Cleaned up project root temp directory: {project_temp_dir}")
        except Exception as e:
            print(f"⚠️  Failed to clean up {project_temp_dir}: {e}")


# Pytest fixture for automatic cleanup
def pytest_sessionfinish(session, exitstatus):
    """Pytest hook for cleanup after all tests finish"""
    cleanup_test_directories()


# Unittest helper for manual cleanup
class TestCleanupMixin:
    """Mixin class for unittest classes to enable automatic cleanup"""
    
    def tearDown(self):
        """Clean up after each test method"""
        super().tearDown()
        cleanup_test_directories()
    
    @classmethod
    def tearDownClass(cls):
        """Clean up after all test methods in the class"""
        super().tearDownClass()
        cleanup_test_directories()
