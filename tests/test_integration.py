#!/usr/bin/env python3
"""
Real integration tests for database synchronization
Tests the complete export-import workflow with real MySQL service
"""

import unittest
import tempfile
import os
import shutil
import time
from pathlib import Path
import pymysql

from src.sync_data.sync_engine import DataExporter, DataImporter, SyncEngine
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conftest import get_test_db_config, get_test_tools_config, get_test_retry_config


class TestIntegration(unittest.TestCase):
    """Real integration tests with actual MySQL service"""

    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp(prefix='test_real_integration_')
        
        # Get real database configurations
        self.source_config = get_test_db_config('source')
        self.target_config = get_test_db_config('target')
        self.tools_config = get_test_tools_config()
        self.retry_config = get_test_retry_config()
        
        # Fix retry config key name for compatibility
        if 'max_attempts' in self.retry_config and 'max_retries' not in self.retry_config:
            self.retry_config['max_retries'] = self.retry_config['max_attempts']
        
        # Create test configuration
        self.test_config = {
            'database': {
                'source': self.source_config,
                'target': self.target_config
            },
            'paths': {
                'temp_dir': self.temp_dir,
                'log_dir': os.path.join(self.temp_dir, 'logs')
            },
            'retry': self.retry_config,
            'tools': self.tools_config
        }
        
        # Create test data in source database
        self._setup_test_data()

    def tearDown(self):
        """Clean up test fixtures"""
        # Clean up test data
        self._cleanup_test_data()
        
        # Clean up temp directory
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def _setup_test_data(self):
        """Set up test data in source database"""
        try:
            # First, create the databases if they don't exist
            self._create_test_databases()
            
            # Connect to source database
            conn = pymysql.connect(**self.source_config)
            cursor = conn.cursor()
            
            # Create test table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS test_sync_table (
                    id INT PRIMARY KEY AUTO_INCREMENT,
                    name VARCHAR(100) NOT NULL,
                    value INT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Insert test data
            test_data = [
                ('Alice', 100),
                ('Bob', 200),
                ('Charlie', 300),
                ('David', 400),
                ('Eve', 500)
            ]
            
            cursor.execute("DELETE FROM test_sync_table")  # Clear existing data
            cursor.executemany(
                "INSERT INTO test_sync_table (name, value) VALUES (%s, %s)",
                test_data
            )
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"Test data setup completed: {len(test_data)} rows inserted")
            
        except Exception as e:
            self.fail(f"Failed to setup test data: {e}")

    def _create_test_databases(self):
        """Create test databases if they don't exist"""
        try:
            # Connect without specifying database
            source_config_no_db = {k: v for k, v in self.source_config.items() if k != 'database'}
            target_config_no_db = {k: v for k, v in self.target_config.items() if k != 'database'}
            
            # Create source database
            conn = pymysql.connect(**source_config_no_db)
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.source_config['database']}")
            conn.commit()
            cursor.close()
            conn.close()
            
            # Create target database
            conn = pymysql.connect(**target_config_no_db)
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.target_config['database']}")
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"Test databases created: {self.source_config['database']}, {self.target_config['database']}")
            
        except Exception as e:
            self.fail(f"Failed to create test databases: {e}")

    def _cleanup_test_data(self):
        """Clean up test data from both databases"""
        try:
            # Clean up source database
            conn = pymysql.connect(**self.source_config)
            cursor = conn.cursor()
            cursor.execute("DROP TABLE IF EXISTS test_sync_table")
            cursor.execute("DROP TABLE IF EXISTS test_sync_table2")
            conn.commit()
            cursor.close()
            conn.close()
            
            # Clean up target database
            conn = pymysql.connect(**self.target_config)
            cursor = conn.cursor()
            cursor.execute("DROP TABLE IF EXISTS test_sync_table")
            cursor.execute("DROP TABLE IF EXISTS test_sync_table2")
            conn.commit()
            cursor.close()
            conn.close()
            
            # Drop test databases
            source_config_no_db = {k: v for k, v in self.source_config.items() if k != 'database'}
            target_config_no_db = {k: v for k, v in self.target_config.items() if k != 'database'}
            
            # Drop source database
            conn = pymysql.connect(**source_config_no_db)
            cursor = conn.cursor()
            cursor.execute(f"DROP DATABASE IF EXISTS {self.source_config['database']}")
            conn.commit()
            cursor.close()
            conn.close()
            
            # Drop target database
            conn = pymysql.connect(**target_config_no_db)
            cursor = conn.cursor()
            cursor.execute(f"DROP DATABASE IF EXISTS {self.target_config['database']}")
            conn.commit()
            cursor.close()
            conn.close()
            
            print("Test data cleanup completed")
            
        except Exception as e:
            print(f"Warning: Failed to cleanup test data: {e}")

    def _get_row_count(self, config, table_name):
        """Get row count from database"""
        try:
            conn = pymysql.connect(**config)
            cursor = conn.cursor()
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            cursor.close()
            conn.close()
            return count
        except Exception as e:
            print(f"Error getting row count: {e}")
            return -1

    def test_real_data_export_and_import(self):
        """Test real data export and import with row count verification"""
        print("\nTesting real data export and import...")
        
        # Get initial row count from source
        source_row_count = self._get_row_count(self.source_config, 'test_sync_table')
        print(f"Source database row count: {source_row_count}")
        self.assertGreater(source_row_count, 0, "Source database should have test data")
        
        # Test DataExporter
        exporter = DataExporter(self.temp_dir, self.tools_config.get('mo_dump_path'))
        
        # Export table
        print("Exporting table...")
        import logging
        logger = logging.getLogger('test_export')
        logger.setLevel(logging.INFO)
        
        export_file = exporter.export_table(
            self.source_config,
            'test_sync_table',
            self.retry_config,
            logger,
            self.source_config['database']
        )
        
        # Verify export was successful
        self.assertIsNotNone(export_file, "Export should return file path")
        self.assertTrue(os.path.exists(export_file), "Export file should exist")
        
        # Check file size
        file_size = os.path.getsize(export_file)
        self.assertGreater(file_size, 0, "Export file should not be empty")
        print(f"Export file created: {export_file} ({file_size} bytes)")
        
        # Verify SQL file content
        with open(export_file, 'r') as f:
            sql_content = f.read()
            self.assertIn('CREATE TABLE `test_sync_table`', sql_content)
            self.assertIn('LOAD DATA LOCAL INFILE', sql_content)
            print("SQL file contains expected content")
        
        # Test DataImporter
        importer = DataImporter()
        
        # Import table
        print("Importing table...")
        import_success = importer.import_table(
            self.target_config,
            export_file,
            'test_sync_table',
            self.retry_config,
            logger
        )
        
        # Verify import was successful
        self.assertTrue(import_success, "Import should succeed")
        print("Table imported successfully")
        
        # Verify row count in target database
        target_row_count = self._get_row_count(self.target_config, 'test_sync_table')
        print(f"Target database row count: {target_row_count}")
        
        # Verify row counts match
        self.assertEqual(
            source_row_count, 
            target_row_count, 
            f"Row counts should match: source={source_row_count}, target={target_row_count}"
        )
        print("Row count verification passed")
        
        # Verify data integrity by checking specific records
        self._verify_data_integrity()

    def _verify_data_integrity(self):
        """Verify data integrity between source and target"""
        print("Verifying data integrity...")
        
        try:
            # Get data from source
            source_conn = pymysql.connect(**self.source_config)
            source_cursor = source_conn.cursor()
            source_cursor.execute("SELECT * FROM test_sync_table ORDER BY id")
            source_data = source_cursor.fetchall()
            source_cursor.close()
            source_conn.close()
            
            # Get data from target
            target_conn = pymysql.connect(**self.target_config)
            target_cursor = target_conn.cursor()
            target_cursor.execute("SELECT * FROM test_sync_table ORDER BY id")
            target_data = target_cursor.fetchall()
            target_cursor.close()
            target_conn.close()
            
            # Compare data
            self.assertEqual(len(source_data), len(target_data), "Data length should match")
            
            for i, (source_row, target_row) in enumerate(zip(source_data, target_data)):
                self.assertEqual(source_row, target_row, f"Row {i} should match: {source_row} != {target_row}")
            
            print(f"Data integrity verified: {len(source_data)} rows match perfectly")
            
        except Exception as e:
            self.fail(f"Data integrity verification failed: {e}")

    def test_sync_engine_complete_workflow(self):
        """Test complete SyncEngine workflow with real database"""
        print("\nTesting complete SyncEngine workflow...")
        
        # Create SyncEngine
        import logging
        logger = logging.getLogger('test_sync_engine')
        logger.setLevel(logging.INFO)
        sync_engine = SyncEngine(self.test_config, logger)
        
        # Add sync task
        task = sync_engine.add_sync_task(
            self.source_config['database'],
            self.target_config['database'],
            'test_sync_table'
        )
        
        self.assertIsNotNone(task)
        self.assertEqual(len(sync_engine.task_queue), 1)
        
        # Get initial row counts
        source_count = self._get_row_count(self.source_config, 'test_sync_table')
        target_count = self._get_row_count(self.target_config, 'test_sync_table')
        
        print(f"Before sync - Source: {source_count}, Target: {target_count}")
        
        # Run synchronization
        print("Running synchronization...")
        success = sync_engine.run_sync_sequential()
        
        # Verify results
        self.assertTrue(success, "Synchronization should succeed")
        
        # Check completed tasks
        self.assertEqual(len(sync_engine.completed_tasks), 1)
        result = sync_engine.completed_tasks[0]
        self.assertTrue(result.success, f"Sync should succeed: {result.error_message}")
        
        # Verify final row counts
        final_source_count = self._get_row_count(self.source_config, 'test_sync_table')
        final_target_count = self._get_row_count(self.target_config, 'test_sync_table')
        
        print(f"After sync - Source: {final_source_count}, Target: {final_target_count}")
        
        # Verify row counts match
        self.assertEqual(
            final_source_count,
            final_target_count,
            f"Row counts should match after sync: source={final_source_count}, target={final_target_count}"
        )
        
        # Verify sync statistics
        stats = sync_engine.get_sync_stats()
        self.assertEqual(stats['total_tasks'], 1)
        self.assertEqual(stats['completed_tasks'], 1)
        self.assertEqual(stats['successful_tasks'], 1)
        self.assertEqual(stats['failed_tasks'], 0)
        
        print("Complete workflow test passed")

    def test_sync_with_multiple_tables(self):
        """Test synchronization with multiple tables"""
        print("\nTesting synchronization with multiple tables...")
        
        # Create additional test table
        self._create_additional_test_table()
        
        # Create SyncEngine
        import logging
        logger = logging.getLogger('test_sync_engine_multi')
        logger.setLevel(logging.INFO)
        sync_engine = SyncEngine(self.test_config, logger)
        
        # Add multiple sync tasks
        tables = ['test_sync_table', 'test_sync_table2']
        for table in tables:
            sync_engine.add_sync_task(
                self.source_config['database'],
                self.target_config['database'],
                table
            )
        
        self.assertEqual(len(sync_engine.task_queue), 2)
        
        # Run synchronization
        print("Running multi-table synchronization...")
        success = sync_engine.run_sync_sequential()
        
        # Verify all tasks succeeded
        self.assertTrue(success, "Multi-table synchronization should succeed")
        self.assertEqual(len(sync_engine.completed_tasks), 2)
        for result in sync_engine.completed_tasks:
            self.assertTrue(result.success, f"All syncs should succeed: {result.error_message}")
        
        # Verify row counts for both tables
        for table in tables:
            source_count = self._get_row_count(self.source_config, table)
            target_count = self._get_row_count(self.target_config, table)
            
            self.assertEqual(
                source_count,
                target_count,
                f"Row counts should match for {table}: source={source_count}, target={target_count}"
            )
        
        print("Multi-table synchronization test passed")

    def _create_additional_test_table(self):
        """Create additional test table with different data"""
        try:
            conn = pymysql.connect(**self.source_config)
            cursor = conn.cursor()
            
            # Create second test table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS test_sync_table2 (
                    id INT PRIMARY KEY AUTO_INCREMENT,
                    category VARCHAR(50) NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    description TEXT
                )
            """)
            
            # Insert different test data
            test_data = [
                ('Electronics', 299.99, 'Laptop computer'),
                ('Books', 19.99, 'Programming guide'),
                ('Clothing', 49.99, 'T-shirt'),
                ('Food', 12.50, 'Organic vegetables')
            ]
            
            cursor.execute("DELETE FROM test_sync_table2")
            cursor.executemany(
                "INSERT INTO test_sync_table2 (category, amount, description) VALUES (%s, %s, %s)",
                test_data
            )
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"Additional test table created: {len(test_data)} rows")
            
        except Exception as e:
            self.fail(f"Failed to create additional test table: {e}")


if __name__ == '__main__':
    # Run the tests
    unittest.main(verbosity=2)
