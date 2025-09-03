#!/usr/bin/env python3
"""
Test cases for DatabaseOperations module
"""

import unittest
import tempfile
import os
import time
from unittest.mock import patch, MagicMock, Mock
from src.sync_data.database_operations import (
    ConnectionConfig,
    DatabaseConnection,
    DatabaseHealthChecker,
    DatabaseBackup
)
from conftest import get_test_connection_config, get_test_db_config


class TestConnectionConfig(unittest.TestCase):
    """Test ConnectionConfig dataclass"""
    
    def test_connection_config_creation(self):
        """Test creating ConnectionConfig instance"""
        db_config = get_test_db_config('source')
        config = ConnectionConfig(**db_config)
        
        self.assertEqual(config.host, db_config['host'])
        self.assertEqual(config.port, db_config['port'])
        self.assertEqual(config.user, db_config['user'])
        self.assertEqual(config.password, db_config['password'])
        self.assertEqual(config.database, db_config['database'])
    
    def test_connection_config_defaults(self):
        """Test ConnectionConfig default values"""
        db_config = get_test_db_config('source')
        config = ConnectionConfig(
            host=db_config['host'],
            port=db_config['port'],
            user=db_config['user'],
            password=db_config['password']
        )
        
        self.assertEqual(config.database, "")
        self.assertEqual(config.charset, 'utf8mb4')
        self.assertTrue(config.autocommit)
        self.assertEqual(config.connect_timeout, 10)
        self.assertEqual(config.read_timeout, 30)
        self.assertEqual(config.write_timeout, 30)
    
    def test_to_dict_conversion(self):
        """Test converting ConnectionConfig to dictionary"""
        db_config = get_test_db_config('source')
        config = ConnectionConfig(**db_config)
        
        config_dict = config.to_dict()
        
        self.assertEqual(config_dict['host'], db_config['host'])
        self.assertEqual(config_dict['port'], db_config['port'])
        self.assertEqual(config_dict['user'], db_config['user'])
        self.assertEqual(config_dict['password'], db_config['password'])
        self.assertEqual(config_dict['database'], db_config['database'])
        self.assertEqual(config_dict['charset'], 'utf8mb4')
        self.assertTrue(config_dict['autocommit'])


class TestDatabaseConnection(unittest.TestCase):
    """Test DatabaseConnection class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.config = get_test_connection_config('source')
        self.connection = DatabaseConnection(self.config)
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_connect_success(self, mock_connect):
        """Test successful database connection"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_connect.return_value = mock_connection
        
        result = self.connection.connect()
        
        self.assertTrue(result)
        self.assertEqual(self.connection.connection, mock_connection)
        mock_connect.assert_called_once_with(**self.config.to_dict())
    
    def test_connect_failure(self):
        """Test failed database connection"""
        # Test with invalid configuration that would cause connection failure
        invalid_config = ConnectionConfig(
            host="invalid_host",
            port=9999,
            user="invalid_user",
            password="invalid_pass",
            database="invalid_db"
        )
        
        # Create a new connection with invalid config
        invalid_connection = DatabaseConnection(invalid_config)
        
        # The connection should fail due to invalid host
        result = invalid_connection.connect()
        
        self.assertFalse(result)
        self.assertIsNone(invalid_connection.connection)
    
    def test_disconnect(self):
        """Test disconnecting from database"""
        # Mock connection
        mock_connection = MagicMock()
        mock_connection.open = True
        self.connection.connection = mock_connection
        
        self.connection.disconnect()
        
        mock_connection.close.assert_called_once()
    
    def test_disconnect_no_connection(self):
        """Test disconnecting when no connection exists"""
        self.connection.connection = None
        
        # Should not raise exception
        self.connection.disconnect()
    
    def test_is_connected_true(self):
        """Test connection status when connected"""
        mock_connection = MagicMock()
        mock_connection.open = True
        self.connection.connection = mock_connection
        
        self.assertTrue(self.connection.is_connected())
    
    def test_is_connected_false(self):
        """Test connection status when not connected"""
        self.connection.connection = None
        self.assertFalse(self.connection.is_connected())
        
        mock_connection = MagicMock()
        mock_connection.open = False
        self.connection.connection = mock_connection
        self.assertFalse(self.connection.is_connected())
    
    @patch('pymysql.connect')
    def test_ping_success(self, mock_connect):
        """Test successful ping"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_connection.ping.return_value = None
        self.connection.connection = mock_connection
        
        result = self.connection.ping()
        
        self.assertTrue(result)
        mock_connection.ping.assert_called_once_with(reconnect=False)
    
    def test_ping_no_connection(self):
        """Test ping when not connected"""
        self.connection.connection = None
        
        result = self.connection.ping()
        
        self.assertFalse(result)
    
    def test_ping_exception(self):
        """Test ping when exception occurs"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_connection.ping.side_effect = Exception("Ping failed")
        self.connection.connection = mock_connection
        
        result = self.connection.ping()
        
        self.assertFalse(result)
    
    @patch('pymysql.connect')
    def test_reconnect(self, mock_connect):
        """Test reconnecting to database"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_connect.return_value = mock_connection
        
        # Set up initial connection with proper close method
        initial_connection = MagicMock()
        initial_connection.open = True
        initial_connection.close = MagicMock()
        self.connection.connection = initial_connection
        
        result = self.connection.reconnect()
        
        self.assertTrue(result)
        # Should call disconnect first
        initial_connection.close.assert_called_once()
        # Should create new connection
        mock_connect.assert_called_once_with(**self.config.to_dict())
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_get_cursor_context_manager(self, mock_connect):
        """Test cursor context manager"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        with self.connection.get_cursor() as cursor:
            self.assertEqual(cursor, mock_cursor)
        
        # Should commit and close cursor
        mock_connection.commit.assert_called_once()
        mock_cursor.close.assert_called_once()
    
    def test_get_cursor_no_connection(self):
        """Test getting cursor when not connected"""
        self.connection.connection = None
        
        with self.assertRaises(RuntimeError):
            with self.connection.get_cursor():
                pass
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_get_cursor_exception(self, mock_connect):
        """Test cursor context manager with exception"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        with self.assertRaises(ValueError):
            with self.connection.get_cursor():
                raise ValueError("Test exception")
        
        # Should rollback and close cursor
        mock_connection.rollback.assert_called_once()
        mock_cursor.close.assert_called_once()
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_execute_query(self, mock_connect):
        """Test executing query"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',), ('row2',)]
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        result = self.connection.execute_query("SELECT * FROM test")
        
        self.assertEqual(result, [('row1',), ('row2',)])
        mock_cursor.execute.assert_called_once_with("SELECT * FROM test", None)
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_execute_query_with_params(self, mock_connect):
        """Test executing query with parameters"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('row1',)]
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        params = ('param1', 'param2')
        result = self.connection.execute_query("SELECT * FROM test WHERE id = %s", params)
        
        self.assertEqual(result, [('row1',)])
        mock_cursor.execute.assert_called_once_with("SELECT * FROM test WHERE id = %s", params)
    
    @patch('src.sync_data.database_operations.pymysql.connect')
    def test_execute_update(self, mock_connect):
        """Test executing update statement"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.execute.return_value = 5  # 5 rows affected
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        result = self.connection.execute_update("UPDATE test SET col = %s", ('value',))
        
        self.assertEqual(result, 5)
        mock_cursor.execute.assert_called_once_with("UPDATE test SET col = %s", ('value',))
    
    @patch('pymysql.connect')
    def test_get_tables(self, mock_connect):
        """Test getting table list"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [('table1',), ('table2',)]
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        tables = self.connection.get_tables()
        
        self.assertEqual(tables, ['table1', 'table2'])
        mock_cursor.execute.assert_called_once_with("SHOW TABLES")
    
    @patch('pymysql.connect')
    def test_get_tables_exception(self, mock_connect):
        """Test getting tables when exception occurs"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Query failed")
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        tables = self.connection.get_tables()
        
        self.assertEqual(tables, [])
    
    @patch('pymysql.connect')
    def test_get_table_info(self, mock_connect):
        """Test getting table information"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        
        # Mock DESCRIBE result (fetchall)
        mock_cursor.fetchall.return_value = [('id', 'int', 'NO', 'PRI'), ('name', 'varchar(255)', 'YES', '')]
        
        # Mock COUNT result (fetchone)
        mock_cursor.fetchone.side_effect = [
            (100,),  # COUNT result
            (10.5,)  # Size result
        ]
        
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        table_info = self.connection.get_table_info('test_table')
        
        self.assertEqual(table_info['name'], 'test_table')
        self.assertEqual(len(table_info['columns']), 2)
        self.assertEqual(table_info['row_count'], 100)
        self.assertEqual(table_info['size_mb'], 10.5)
    
    @patch('pymysql.connect')
    def test_get_table_info_exception(self, mock_connect):
        """Test getting table info when exception occurs"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Query failed")
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        table_info = self.connection.get_table_info('test_table')
        
        self.assertEqual(table_info, {})
    
    @patch('pymysql.connect')
    def test_check_table_exists(self, mock_connect):
        """Test checking if table exists"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ('test_table',)
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        exists = self.connection.check_table_exists('test_table')
        
        self.assertTrue(exists)
        mock_cursor.execute.assert_called_once_with("SHOW TABLES LIKE 'test_table'")
    
    @patch('pymysql.connect')
    def test_check_table_not_exists(self, mock_connect):
        """Test checking if table doesn't exist"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        exists = self.connection.check_table_exists('test_table')
        
        self.assertFalse(exists)
    
    @patch('pymysql.connect')
    def test_check_table_exists_exception(self, mock_connect):
        """Test checking table existence when exception occurs"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Query failed")
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        exists = self.connection.check_table_exists('test_table')
        
        self.assertFalse(exists)
    
    @patch('pymysql.connect')
    def test_get_database_size(self, mock_connect):
        """Test getting database size"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (25.75,)
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        size = self.connection.get_database_size()
        
        self.assertEqual(size, 25.75)
    
    @patch('pymysql.connect')
    def test_get_database_size_exception(self, mock_connect):
        """Test getting database size when exception occurs"""
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Query failed")
        mock_connection.cursor.return_value = mock_cursor
        
        self.connection.connection = mock_connection
        
        size = self.connection.get_database_size()
        
        self.assertEqual(size, 0.0)


class TestDatabaseHealthChecker(unittest.TestCase):
    """Test DatabaseHealthChecker class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_connection = MagicMock()
        self.health_checker = DatabaseHealthChecker(self.mock_connection)
    
    def test_check_connection_success(self):
        """Test successful connection health check"""
        self.mock_connection.is_connected.return_value = True
        self.mock_connection.ping.return_value = True
        
        result = self.health_checker.check_connection()
        
        self.assertTrue(result['connected'])
        self.assertTrue(result['ping_success'])
        self.assertIsNotNone(result['response_time'])
        self.assertIsNone(result['error'])
    
    def test_check_connection_not_connected(self):
        """Test connection health check when not connected"""
        self.mock_connection.is_connected.return_value = False
        
        result = self.health_checker.check_connection()
        
        self.assertFalse(result['connected'])
        self.assertFalse(result['ping_success'])
        self.assertIsNone(result['response_time'])
        self.assertIsNone(result['error'])
    
    def test_check_connection_ping_failure(self):
        """Test connection health check when ping fails"""
        self.mock_connection.is_connected.return_value = True
        self.mock_connection.ping.return_value = False
        
        result = self.health_checker.check_connection()
        
        self.assertTrue(result['connected'])
        self.assertFalse(result['ping_success'])
        self.assertIsNone(result['response_time'])
        self.assertIsNone(result['error'])
    
    def test_check_connection_exception(self):
        """Test connection health check when exception occurs"""
        self.mock_connection.is_connected.side_effect = Exception("Connection error")
        
        result = self.health_checker.check_connection()
        
        self.assertFalse(result['connected'])
        self.assertFalse(result['ping_success'])
        self.assertIsNone(result['response_time'])
        self.assertIsNotNone(result['error'])
    
    def test_check_database_status_success(self):
        """Test successful database status check"""
        self.mock_connection.is_connected.return_value = True
        
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            ('8.0.26',),  # Version
            ('Threads_connected', '5'),  # Current connections
            ('max_connections', '100'),  # Max connections
        ]
        
        self.mock_connection.get_cursor.return_value.__enter__.return_value = mock_cursor
        self.mock_connection.get_database_size.return_value = 50.25
        
        result = self.health_checker.check_database_status()
        
        self.assertEqual(result['version'], '8.0.26')
        self.assertEqual(result['current_connections'], 5)
        self.assertEqual(result['max_connections'], 100)
        self.assertEqual(result['database_size_mb'], 50.25)
        self.assertEqual(result['connection_usage_percent'], 5.0)
    
    def test_check_database_status_not_connected(self):
        """Test database status check when not connected"""
        self.mock_connection.is_connected.return_value = False
        
        result = self.health_checker.check_database_status()
        
        self.assertEqual(result['error'], 'Database not connected')
    
    def test_check_database_status_exception(self):
        """Test database status check when exception occurs"""
        self.mock_connection.is_connected.return_value = True
        self.mock_connection.get_cursor.side_effect = Exception("Query failed")
        
        result = self.health_checker.check_database_status()
        
        self.assertIn('error', result)
        self.assertIsNotNone(result['error'])
    
    def test_run_full_health_check_healthy(self):
        """Test full health check when database is healthy"""
        # Mock connection check
        with patch.object(self.health_checker, 'check_connection') as mock_conn_check:
            mock_conn_check.return_value = {
                'connected': True,
                'ping_success': True,
                'response_time': 10.5,
                'error': None
            }
        
        # Mock database status check
        with patch.object(self.health_checker, 'check_database_status') as mock_status_check:
            mock_status_check.return_value = {
                'version': '8.0.26',
                'current_connections': 5,
                'max_connections': 100,
                'database_size_mb': 50.25,
                'connection_usage_percent': 5.0
            }
        
        result = self.health_checker.run_full_health_check()
        
        self.assertEqual(result['overall_health'], 'healthy')
        self.assertIn('timestamp', result)
        self.assertIn('connection', result)
        self.assertIn('database_status', result)
    
    def test_run_full_health_check_warning(self):
        """Test full health check when database has warnings"""
        # Mock connection methods to simulate warning state
        self.mock_connection.is_connected.return_value = True
        self.mock_connection.ping.return_value = False
        
        # Mock database status check to return success
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            ('8.0.26',),  # Version
            ('Threads_connected', '5'),  # Current connections
            ('max_connections', '100'),  # Max connections
        ]
        
        self.mock_connection.get_cursor.return_value.__enter__.return_value = mock_cursor
        self.mock_connection.get_database_size.return_value = 50.25
        
        result = self.health_checker.run_full_health_check()
        
        self.assertEqual(result['overall_health'], 'warning')
    
    def test_run_full_health_check_unhealthy(self):
        """Test full health check when database is unhealthy"""
        # Mock connection methods to simulate unhealthy state
        self.mock_connection.is_connected.return_value = False
        self.mock_connection.ping.return_value = False
        
        result = self.health_checker.run_full_health_check()
        
        self.assertEqual(result['overall_health'], 'unhealthy')


class TestDatabaseBackup(unittest.TestCase):
    """Test DatabaseBackup class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.mock_connection = MagicMock()
        self.backup = DatabaseBackup(self.mock_connection, self.temp_dir)
    
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_backup_table_structure_success(self):
        """Test successful table structure backup"""
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (None, "CREATE TABLE test_table...")
        
        # Fix the mock setup to properly handle the context manager
        mock_context = MagicMock()
        mock_context.__enter__.return_value = mock_cursor
        mock_context.__exit__.return_value = None
        self.mock_connection.get_cursor.return_value = mock_context
        
        result = self.backup.backup_table_structure('test_table')
        
        self.assertIsNotNone(result)
        self.assertTrue(os.path.exists(result))
        
        # Check file content
        with open(result, 'r') as f:
            content = f.read()
            self.assertIn("Table structure backup: test_table", content)
            self.assertIn("CREATE TABLE test_table...", content)
    
    def test_backup_table_structure_exception(self):
        """Test table structure backup when exception occurs"""
        self.mock_connection.get_cursor.side_effect = Exception("Backup failed")
        
        result = self.backup.backup_table_structure('test_table')
        
        self.assertIsNone(result)
    
    def test_backup_table_data_success(self):
        """Test successful table data backup"""
        mock_cursor = MagicMock()
        
        # Set up the mock to handle multiple execute calls
        # First call: SELECT * FROM table (get data)
        # Second call: DESCRIBE table (get columns)
        mock_cursor.fetchall.side_effect = [
            [(1, 'John', 'john@example.com'), (2, 'Jane', 'jane@example.com')],  # Data from SELECT
            [('id', 'name', 'email')]  # Column names from DESCRIBE
        ]
        
        # Fix the mock setup to properly handle the context manager
        mock_context = MagicMock()
        mock_context.__enter__.return_value = mock_cursor
        mock_context.__exit__.return_value = None
        self.mock_connection.get_cursor.return_value = mock_context
        
        result = self.backup.backup_table_data('test_table')
        
        self.assertIsNotNone(result)
        self.assertTrue(os.path.exists(result))
        
        # Check file content
        with open(result, 'r') as f:
            content = f.read()
            self.assertIn("Table data backup: test_table", content)
            self.assertIn("Data row count: 2", content)
            self.assertIn("INSERT INTO test_table", content)
    
    def test_backup_table_data_with_limit(self):
        """Test table data backup with row limit"""
        mock_cursor = MagicMock()
        # Set up the mock to handle multiple execute calls
        mock_cursor.fetchall.side_effect = [
            [('id', 'name')],  # Column names from DESCRIBE
            [(1, 'John')]  # Limited data from SELECT
        ]
        
        # Fix the mock setup to properly handle the context manager
        mock_context = MagicMock()
        mock_context.__enter__.return_value = mock_cursor
        mock_context.__exit__.return_value = None
        self.mock_connection.get_cursor.return_value = mock_context
        
        result = self.backup.backup_table_data('test_table', limit=1)
        
        self.assertIsNotNone(result)
        self.assertTrue(os.path.exists(result))
        
        # Check file content
        with open(result, 'r') as f:
            content = f.read()
            self.assertIn("Data row count: 1", content)
    
    def test_backup_table_data_exception(self):
        """Test table data backup when exception occurs"""
        self.mock_connection.get_cursor.side_effect = Exception("Backup failed")
        
        result = self.backup.backup_table_data('test_table')
        
        self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()
