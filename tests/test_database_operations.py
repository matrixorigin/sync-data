#!/usr/bin/env python3
"""
Test cases for DatabaseOperations module
"""

import unittest
from unittest.mock import patch, MagicMock
from src.sync_data.database_operations import (
    ConnectionConfig,
    DatabaseConnection,
    DatabaseHealthChecker
)
from tests.conftest import get_test_connection_config, get_test_db_config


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

    def test_get_all_tables_not_connected(self):
        """Test getting tables when not connected"""
        self.connection.connection = None

        tables = self.connection.get_all_tables()

        self.assertEqual(tables, [])

    @patch('pymysql.connect')
    def test_get_all_tables_success(self, mock_connect):
        """Test successfully getting all tables"""
        # Mock connection and cursor
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        # Mock cursor results
        mock_cursor.fetchall.return_value = [('table1',), ('table2',), ('table3',)]

        self.connection.connection = mock_connection

        tables = self.connection.get_all_tables()

        self.assertEqual(tables, ['table1', 'table2', 'table3'])
        mock_cursor.execute.assert_called_once_with("SHOW TABLES")

    @patch('pymysql.connect')
    def test_get_all_tables_exception(self, mock_connect):
        """Test getting tables when exception occurs"""
        # Mock connection and cursor
        mock_connection = MagicMock()
        mock_connection.open = True
        mock_connection.cursor.side_effect = Exception("Database error")

        self.connection.connection = mock_connection

        tables = self.connection.get_all_tables()

        self.assertEqual(tables, [])


class TestDatabaseHealthChecker(unittest.TestCase):
    """Test DatabaseHealthChecker class - Simplified Version"""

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


if __name__ == '__main__':
    unittest.main()
