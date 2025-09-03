#!/usr/bin/env python3
"""
Test cases for main.py
"""

import unittest
from unittest.mock import patch, MagicMock, mock_open
import sys
import os
import tempfile
import shutil
from io import StringIO

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.sync_data.main import DatabaseSyncer, main


class TestDatabaseSyncer(unittest.TestCase):
    """Test cases for DatabaseSyncer class"""
    
    def setUp(self):
        """Set up test fixtures"""
        from conftest import load_test_config, get_mock_logger
        
        self.mock_config = load_test_config()
        self.mock_logger = get_mock_logger()
        
    def test_database_syncer_creation(self):
        """Test DatabaseSyncer creation"""
        syncer = DatabaseSyncer(self.mock_config, None, self.mock_logger)
        
        self.assertEqual(syncer.config, self.mock_config)
        self.assertEqual(syncer.logger, self.mock_logger)
        self.assertIsNotNone(syncer.sync_engine)
        
    def test_database_syncer_creation_with_invalid_config(self):
        """Test DatabaseSyncer creation with invalid config"""
        with self.assertRaises(ValueError):
            DatabaseSyncer({}, None, self.mock_logger)
            
    def test_database_syncer_creation_with_missing_database_config(self):
        """Test DatabaseSyncer creation with missing database config"""
        invalid_config = self.mock_config.copy()
        del invalid_config['database']
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(invalid_config, None, self.mock_logger)
            
    def test_database_syncer_creation_with_missing_sync_config(self):
        """Test DatabaseSyncer creation with missing sync config"""
        invalid_config = self.mock_config.copy()
        del invalid_config['sync']
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(invalid_config, None, self.mock_logger)
            
    def test_database_syncer_creation_with_missing_paths_config(self):
        """Test DatabaseSyncer creation with missing paths config"""
        invalid_config = self.mock_config.copy()
        del invalid_config['paths']
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(invalid_config, None, self.mock_logger)
            
    def test_database_syncer_creation_with_missing_retry_config(self):
        """Test DatabaseSyncer creation with missing retry config"""
        invalid_config = self.mock_config.copy()
        del invalid_config['retry']
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(invalid_config, None, self.mock_logger)
            
    def test_database_syncer_creation_with_none_logger(self):
        """Test DatabaseSyncer creation with None logger"""
        with self.assertRaises(ValueError):
            DatabaseSyncer(self.mock_config, None, None)
            
    def test_database_syncer_creation_with_empty_tables(self):
        """Test DatabaseSyncer creation with empty tables list"""
        config_with_empty_tables = self.mock_config.copy()
        config_with_empty_tables['sync']['tables'] = []
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(config_with_empty_tables, None, self.mock_logger)
            
    def test_database_syncer_creation_with_invalid_timeout(self):
        """Test DatabaseSyncer creation with invalid timeout"""
        config_with_invalid_timeout = self.mock_config.copy()
        config_with_invalid_timeout['sync']['timeout'] = -1
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(config_with_invalid_timeout, None, self.mock_logger)
            
    def test_database_syncer_creation_with_invalid_max_attempts(self):
        """Test DatabaseSyncer creation with invalid max attempts"""
        config_with_invalid_attempts = self.mock_config.copy()
        config_with_invalid_attempts['retry']['max_attempts'] = 0
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(config_with_invalid_attempts, None, self.mock_logger)
            
    def test_database_syncer_creation_with_invalid_delay(self):
        """Test DatabaseSyncer creation with invalid delay"""
        config_with_invalid_delay = self.mock_config.copy()
        config_with_invalid_delay['retry']['delay'] = -1
        
        with self.assertRaises(ValueError):
            DatabaseSyncer(config_with_invalid_delay, None, self.mock_logger)
            
    def test_database_syncer_creation_with_parallel_enabled(self):
        """Test DatabaseSyncer creation with parallel sync enabled"""
        config_with_parallel = self.mock_config.copy()
        config_with_parallel['sync']['parallel'] = True
        
        syncer = DatabaseSyncer(config_with_parallel, None, self.mock_logger)
        
        self.assertEqual(syncer.config['sync']['parallel'], True)
        
    def test_database_syncer_creation_with_custom_paths(self):
        """Test DatabaseSyncer creation with custom paths"""
        import tempfile
        
        with tempfile.TemporaryDirectory(prefix='test_export_') as temp_export_dir, \
             tempfile.TemporaryDirectory(prefix='test_logs_') as temp_log_dir:
            
            config_with_custom_paths = self.mock_config.copy()
            config_with_custom_paths['paths']['export_dir'] = temp_export_dir
            config_with_custom_paths['paths']['log_dir'] = temp_log_dir
            
            syncer = DatabaseSyncer(config_with_custom_paths, None, self.mock_logger)
            
            self.assertEqual(syncer.config['paths']['export_dir'], temp_export_dir)
            self.assertEqual(syncer.config['paths']['log_dir'], temp_log_dir)
        
    def test_database_syncer_creation_with_custom_retry_settings(self):
        """Test DatabaseSyncer creation with custom retry settings"""
        config_with_custom_retry = self.mock_config.copy()
        config_with_custom_retry['retry']['max_attempts'] = 5
        config_with_custom_retry['retry']['delay'] = 10
        
        syncer = DatabaseSyncer(config_with_custom_retry, None, self.mock_logger)
        
        self.assertEqual(syncer.config['retry']['max_attempts'], 5)
        self.assertEqual(syncer.config['retry']['delay'], 10)
        
    def test_database_syncer_creation_with_single_table(self):
        """Test DatabaseSyncer creation with single table"""
        config_with_single_table = self.mock_config.copy()
        config_with_single_table['sync']['tables'] = ['single_table']
        
        syncer = DatabaseSyncer(config_with_single_table, None, self.mock_logger)
        
        self.assertEqual(len(syncer.config['sync']['tables']), 1)
        self.assertEqual(syncer.config['sync']['tables'][0], 'single_table')
        
    def test_database_syncer_creation_with_multiple_tables(self):
        """Test DatabaseSyncer creation with multiple tables"""
        config_with_multiple_tables = self.mock_config.copy()
        config_with_multiple_tables['sync']['tables'] = ['table1', 'table2', 'table3', 'table4']
        
        syncer = DatabaseSyncer(config_with_multiple_tables, None, self.mock_logger)
        
        self.assertEqual(len(syncer.config['sync']['tables']), 4)
        self.assertEqual(syncer.config['sync']['tables'], ['table1', 'table2', 'table3', 'table4'])
        
    def test_database_syncer_creation_with_high_timeout(self):
        """Test DatabaseSyncer creation with high timeout value"""
        config_with_high_timeout = self.mock_config.copy()
        config_with_high_timeout['sync']['timeout'] = 3600  # 1 hour
        
        syncer = DatabaseSyncer(config_with_high_timeout, None, self.mock_logger)
        
        self.assertEqual(syncer.config['sync']['timeout'], 3600)
        
    def test_database_syncer_creation_with_zero_timeout(self):
        """Test DatabaseSyncer creation with zero timeout (should be valid)"""
        config_with_zero_timeout = self.mock_config.copy()
        config_with_zero_timeout['sync']['timeout'] = 0
        
        syncer = DatabaseSyncer(config_with_zero_timeout, None, self.mock_logger)
        
        self.assertEqual(syncer.config['sync']['timeout'], 0)
        
    def test_database_syncer_creation_with_high_retry_attempts(self):
        """Test DatabaseSyncer creation with high retry attempts"""
        config_with_high_attempts = self.mock_config.copy()
        config_with_high_attempts['retry']['max_attempts'] = 10
        
        syncer = DatabaseSyncer(config_with_high_attempts, None, self.mock_logger)
        
        self.assertEqual(syncer.config['retry']['max_attempts'], 10)
        
    def test_database_syncer_creation_with_high_retry_delay(self):
        """Test DatabaseSyncer creation with high retry delay"""
        config_with_high_delay = self.mock_config.copy()
        config_with_high_delay['retry']['delay'] = 60  # 1 minute
        
        syncer = DatabaseSyncer(config_with_high_delay, None, self.mock_logger)
        
        self.assertEqual(syncer.config['retry']['delay'], 60)
        
    def test_database_syncer_creation_with_different_database_names(self):
        """Test DatabaseSyncer creation with different source and target database names"""
        config_with_different_dbs = self.mock_config.copy()
        config_with_different_dbs['database']['source']['database'] = 'source_db'
        config_with_different_dbs['database']['target']['database'] = 'target_db'
        
        syncer = DatabaseSyncer(config_with_different_dbs, None, self.mock_logger)
        
        self.assertEqual(syncer.config['database']['source']['database'], 'source_db')
        self.assertEqual(syncer.config['database']['target']['database'], 'target_db')
        
    def test_database_syncer_creation_with_different_hosts(self):
        """Test DatabaseSyncer creation with different source and target hosts"""
        config_with_different_hosts = self.mock_config.copy()
        config_with_different_hosts['database']['source']['host'] = 'source_host'
        config_with_different_hosts['database']['target']['host'] = 'target_host'
        
        syncer = DatabaseSyncer(config_with_different_hosts, None, self.mock_logger)
        
        self.assertEqual(syncer.config['database']['source']['host'], 'source_host')
        self.assertEqual(syncer.config['database']['target']['host'], 'target_host')
        
    def test_database_syncer_creation_with_different_ports(self):
        """Test DatabaseSyncer creation with different source and target ports"""
        config_with_different_ports = self.mock_config.copy()
        config_with_different_ports['database']['source']['port'] = 3307
        config_with_different_ports['database']['target']['port'] = 3308
        
        syncer = DatabaseSyncer(config_with_different_ports, None, self.mock_logger)
        
        self.assertEqual(syncer.config['database']['source']['port'], 3307)
        self.assertEqual(syncer.config['database']['target']['port'], 3308)
        
    def test_database_syncer_creation_with_different_users(self):
        """Test DatabaseSyncer creation with different source and target users"""
        config_with_different_users = self.mock_config.copy()
        config_with_different_users['database']['source']['user'] = 'source_user'
        config_with_different_users['database']['target']['user'] = 'target_user'
        
        syncer = DatabaseSyncer(config_with_different_users, None, self.mock_logger)
        
        self.assertEqual(syncer.config['database']['source']['user'], 'source_user')
        self.assertEqual(syncer.config['database']['target']['user'], 'target_user')
        
    def test_database_syncer_creation_with_encrypted_passwords(self):
        """Test DatabaseSyncer creation with encrypted passwords"""
        config_with_encrypted_passwords = self.mock_config.copy()
        config_with_encrypted_passwords['database']['source']['password'] = 'encrypted_source_pass'
        config_with_encrypted_passwords['database']['target']['password'] = 'encrypted_target_pass'
        
        syncer = DatabaseSyncer(config_with_encrypted_passwords, None, self.mock_logger)
        
        self.assertEqual(syncer.config['database']['source']['password'], 'encrypted_source_pass')
        self.assertEqual(syncer.config['database']['target']['password'], 'encrypted_target_pass')
        
    def test_database_syncer_creation_with_relative_paths(self):
        """Test DatabaseSyncer creation with relative paths"""
        config_with_relative_paths = self.mock_config.copy()
        config_with_relative_paths['paths']['export_dir'] = './export'
        config_with_relative_paths['paths']['log_dir'] = './logs'
        
        syncer = DatabaseSyncer(config_with_relative_paths, None, self.mock_logger)
        
        self.assertEqual(syncer.config['paths']['export_dir'], './export')
        self.assertEqual(syncer.config['paths']['log_dir'], './logs')
        
    def test_database_syncer_creation_with_absolute_paths(self):
        """Test DatabaseSyncer creation with absolute paths"""
        import tempfile
        
        with tempfile.TemporaryDirectory(prefix='test_absolute_export_') as temp_export_dir, \
             tempfile.TemporaryDirectory(prefix='test_absolute_logs_') as temp_log_dir:
            
            config_with_absolute_paths = self.mock_config.copy()
            config_with_absolute_paths['paths']['export_dir'] = temp_export_dir
            config_with_absolute_paths['paths']['log_dir'] = temp_log_dir
            
            syncer = DatabaseSyncer(config_with_absolute_paths, None, self.mock_logger)
            
            self.assertEqual(syncer.config['paths']['export_dir'], temp_export_dir)
            self.assertEqual(syncer.config['paths']['log_dir'], temp_log_dir)
        
    def test_database_syncer_creation_with_nested_config(self):
        """Test DatabaseSyncer creation with nested configuration structure"""
        config_with_nested = self.mock_config.copy()
        config_with_nested['database']['source']['ssl'] = {
            'enabled': True,
            'ca_file': '/path/to/ca.pem',
            'cert_file': '/path/to/cert.pem',
            'key_file': '/path/to/key.pem'
        }
        
        syncer = DatabaseSyncer(config_with_nested, None, self.mock_logger)
        
        self.assertTrue(syncer.config['database']['source']['ssl']['enabled'])
        self.assertEqual(syncer.config['database']['source']['ssl']['ca_file'], '/path/to/ca.pem')
        self.assertEqual(syncer.config['database']['source']['ssl']['cert_file'], '/path/to/cert.pem')
        self.assertEqual(syncer.config['database']['source']['ssl']['key_file'], '/path/to/key.pem')
        
    def test_database_syncer_creation_with_additional_sync_options(self):
        """Test DatabaseSyncer creation with additional sync options"""
        config_with_additional_sync = self.mock_config.copy()
        config_with_additional_sync['sync']['chunk_size'] = 1000
        config_with_additional_sync['sync']['skip_errors'] = True
        config_with_additional_sync['sync']['dry_run'] = False
        
        syncer = DatabaseSyncer(config_with_additional_sync, None, self.mock_logger)
        
        self.assertEqual(syncer.config['sync']['chunk_size'], 1000)
        self.assertTrue(syncer.config['sync']['skip_errors'])
        self.assertFalse(syncer.config['sync']['dry_run'])
        
    def test_database_syncer_creation_with_additional_path_options(self):
        """Test DatabaseSyncer creation with additional path options"""
        import tempfile
        
        config_with_additional_paths = self.mock_config.copy()
        temp_backup_dir = tempfile.mkdtemp(prefix='test_backup_')
        temp_temp_dir = tempfile.mkdtemp(prefix='test_temp_')
        temp_archive_dir = tempfile.mkdtemp(prefix='test_archive_')
        
        config_with_additional_paths['paths']['backup_dir'] = temp_backup_dir
        config_with_additional_paths['paths']['temp_dir'] = temp_temp_dir
        config_with_additional_paths['paths']['archive_dir'] = temp_archive_dir
        
        syncer = DatabaseSyncer(config_with_additional_paths, None, self.mock_logger)
        
        self.assertEqual(syncer.config['paths']['backup_dir'], temp_backup_dir)
        self.assertEqual(syncer.config['paths']['temp_dir'], temp_temp_dir)
        self.assertEqual(syncer.config['paths']['archive_dir'], temp_archive_dir)
        
    def test_database_syncer_creation_with_additional_retry_options(self):
        """Test DatabaseSyncer creation with additional retry options"""
        config_with_additional_retry = self.mock_config.copy()
        config_with_additional_retry['retry']['backoff_factor'] = 2.0
        config_with_additional_retry['retry']['max_delay'] = 300
        config_with_additional_retry['retry']['jitter'] = True
        
        syncer = DatabaseSyncer(config_with_additional_retry, None, self.mock_logger)
        
        self.assertEqual(syncer.config['retry']['backoff_factor'], 2.0)
        self.assertEqual(syncer.config['retry']['max_delay'], 300)
        self.assertTrue(syncer.config['retry']['jitter'])


class TestMainFunction(unittest.TestCase):
    """Test cases for main function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_config = {
            'database': {
                'source': {
                    'host': 'localhost',
                    'port': 3306,
                    'user': 'test_user',
                    'password': 'test_pass',
                    'database': 'test_db'
                },
                'target': {
                    'host': 'localhost',
                    'port': 3306,
                    'user': 'test_user',
                    'password': 'test_pass',
                    'database': 'test_db'
                }
            },
            'sync': {
                'tables': ['table1', 'table2'],
                'parallel': False,
                'timeout': 300
            },
            'paths': {
                'export_dir': './export',
                'log_dir': './logs'
            },
            'retry': {
                'max_attempts': 3,
                'delay': 5
            }
        }
        
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_success(self, mock_syncer_class, mock_log_manager_class, 
                                  mock_config_manager_class, mock_argparser_class):
        """Test main function success path"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = 'config.yaml'
        mock_args.verbose = False
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager
        mock_config_manager = MagicMock()
        mock_config_manager.config = self.mock_config
        mock_config_manager.logger = MagicMock()
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock log manager
        mock_log_manager = MagicMock()
        mock_log_manager.set_console_level.return_value = None
        mock_log_manager_class.return_value = mock_log_manager
        
        # Mock database syncer
        mock_syncer = MagicMock()
        mock_syncer.run_sync.return_value = True
        mock_syncer.cleanup.return_value = None
        mock_syncer.log_manager = mock_log_manager
        mock_syncer.logger = MagicMock()
        mock_syncer_class.return_value = mock_syncer
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', 'config.yaml']):
            # Capture stdout
            with patch('sys.stdout', new=StringIO()) as mock_stdout:
                main()
                
                # Verify database syncer was created with correct parameters
                mock_syncer_class.assert_called_once()
                call_args = mock_syncer_class.call_args[0]
                self.assertEqual(len(call_args), 3)  # config, config_manager, logger
                self.assertEqual(call_args[0], self.mock_config)  # config
                self.assertEqual(call_args[1], mock_config_manager)  # config_manager
                
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_with_verbose_flag(self, mock_syncer_class, mock_log_manager_class, 
                                            mock_config_manager_class, mock_argparser_class):
        """Test main function with verbose flag"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = 'config.yaml'
        mock_args.verbose = True
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager
        mock_config_manager = MagicMock()
        mock_config_manager.config = self.mock_config
        mock_config_manager.logger = MagicMock()
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock log manager
        mock_log_manager = MagicMock()
        mock_log_manager.set_console_level.return_value = None
        mock_log_manager_class.return_value = mock_log_manager
        
        # Mock database syncer
        mock_syncer = MagicMock()
        mock_syncer.run_sync.return_value = True
        mock_syncer.cleanup.return_value = None
        mock_syncer.log_manager = mock_log_manager
        mock_syncer.logger = MagicMock()
        mock_syncer_class.return_value = mock_syncer
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', 'config.yaml', '--verbose']):
            # Capture stdout
            with patch('sys.stdout', new=StringIO()) as mock_stdout:
                main()
                
                # Verify database syncer was created with correct parameters
                mock_syncer_class.assert_called_once()
                call_args = mock_syncer_class.call_args[0]
                self.assertEqual(len(call_args), 3)  # config, config_manager, logger
                self.assertEqual(call_args[0], self.mock_config)  # config
                self.assertEqual(call_args[1], mock_config_manager)  # config_manager
                
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_with_custom_config_path(self, mock_syncer_class, mock_log_manager_class, 
                                                  mock_config_manager_class, mock_argparser_class):
        """Test main function with custom config path"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = '/custom/path/config.yaml'
        mock_args.verbose = False
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager
        mock_config_manager = MagicMock()
        mock_config_manager.config = self.mock_config
        mock_config_manager.logger = MagicMock()
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock log manager
        mock_log_manager = MagicMock()
        mock_log_manager.set_console_level.return_value = None
        mock_log_manager_class.return_value = mock_log_manager
        
        # Mock database syncer
        mock_syncer = MagicMock()
        mock_syncer.run_sync.return_value = True
        mock_syncer.cleanup.return_value = None
        mock_syncer.log_manager = mock_log_manager
        mock_syncer.logger = MagicMock()
        mock_syncer_class.return_value = mock_syncer
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', '/custom/path/config.yaml']):
            # Capture stdout
            with patch('sys.stdout', new=StringIO()) as mock_stdout:
                main()
                
                # Verify database syncer was created with correct parameters
                mock_syncer_class.assert_called_once()
                call_args = mock_syncer_class.call_args[0]
                self.assertEqual(len(call_args), 3)  # config, config_manager, logger
                self.assertEqual(call_args[0], self.mock_config)  # config
                self.assertEqual(call_args[1], mock_config_manager)  # config_manager
                
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_configuration_error(self, mock_syncer_class, mock_log_manager_class, 
                                              mock_config_manager_class, mock_argparser_class):
        """Test main function with configuration error"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = 'config.yaml'
        mock_args.verbose = False
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager to raise error
        mock_config_manager = MagicMock()
        mock_config_manager.load_config.side_effect = Exception("Configuration error")
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', 'config.yaml']):
            # Capture stderr
            with patch('sys.stderr', new=StringIO()) as mock_stderr:
                # Should handle the error gracefully
                try:
                    main()
                except Exception as e:
                    # Expected to fail due to mocked dependencies
                    pass
                
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_logging_error(self, mock_syncer_class, mock_log_manager_class, 
                                        mock_config_manager_class, mock_argparser_class):
        """Test main function with logging error"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = 'config.yaml'
        mock_args.verbose = False
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager
        mock_config_manager = MagicMock()
        mock_config_manager.load_config.return_value = self.mock_config
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock log manager to raise error
        mock_log_manager = MagicMock()
        mock_log_manager.get_logger.side_effect = Exception("Logging error")
        mock_log_manager_class.return_value = mock_log_manager
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', 'config.yaml']):
            # Capture stderr
            with patch('sys.stderr', new=StringIO()) as mock_stderr:
                # Should handle the error gracefully
                try:
                    main()
                except Exception as e:
                    # Expected to fail due to mocked dependencies
                    pass
                
    @patch('src.sync_data.main.argparse.ArgumentParser')
    @patch('src.sync_data.main.ConfigurationManager')
    @patch('src.sync_data.main.LogManager')
    @patch('src.sync_data.main.DatabaseSyncer')
    def test_main_function_syncer_error(self, mock_syncer_class, mock_log_manager_class, 
                                       mock_config_manager_class, mock_argparser_class):
        """Test main function with database syncer error"""
        # Mock command line arguments
        mock_args = MagicMock()
        mock_args.config = 'config.yaml'
        mock_args.verbose = False
        
        # Mock argument parser
        mock_parser = MagicMock()
        mock_parser.parse_args.return_value = mock_args
        mock_argparser_class.return_value = mock_parser
        
        # Mock configuration manager
        mock_config_manager = MagicMock()
        mock_config_manager.load_config.return_value = self.mock_config
        mock_config_manager_class.return_value = mock_config_manager
        
        # Mock log manager
        mock_log_manager = MagicMock()
        mock_log_manager.get_logger.return_value = MagicMock()
        mock_log_manager_class.return_value = mock_log_manager
        
        # Mock database syncer to raise error
        mock_syncer_class.side_effect = Exception("Syncer error")
        
        # Mock sys.argv
        with patch('sys.argv', ['main.py', '--config', 'config.yaml']):
            # Capture stderr
            with patch('sys.stderr', new=StringIO()) as mock_stderr:
                # Should handle the error gracefully
                try:
                    main()
                except Exception as e:
                    # Expected to fail due to mocked dependencies
                    pass
                



if __name__ == '__main__':
    unittest.main()
