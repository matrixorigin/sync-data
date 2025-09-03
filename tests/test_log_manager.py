#!/usr/bin/env python3
"""
Test cases for LogManager module
"""

import unittest
import tempfile
import os
import logging
import time
from pathlib import Path
from unittest.mock import patch, MagicMock
from src.sync_data.log_manager import (
    LogManager, 
    ProgressLogger, 
    StructuredLogger, 
    ColoredFormatter
)


class TestColoredFormatter(unittest.TestCase):
    """Test ColoredFormatter class"""
    
    def test_colored_formatter_creation(self):
        """Test creating ColoredFormatter instance"""
        formatter = ColoredFormatter('%(levelname)s - %(message)s')
        self.assertIsInstance(formatter, ColoredFormatter)
    
    def test_colored_formatter_format(self):
        """Test formatting with colors"""
        formatter = ColoredFormatter('%(levelname)s - %(message)s')
        
        # Create a log record
        record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='test.py',
            lineno=1,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        formatted = formatter.format(record)
        
        # Should contain color codes
        self.assertIn('\033[', formatted)
        self.assertIn('INFO', formatted)
        self.assertIn('Test message', formatted)


class TestLogManager(unittest.TestCase):
    """Test LogManager class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.log_dir = os.path.join(self.temp_dir, "logs")
    
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_log_manager_creation(self):
        """Test creating LogManager instance"""
        manager = LogManager(self.log_dir)
        
        self.assertIsInstance(manager, LogManager)
        self.assertEqual(manager.log_dir, Path(self.log_dir))
        self.assertIsInstance(manager.logger, logging.Logger)
    
    def test_log_directory_creation(self):
        """Test automatic log directory creation"""
        # Directory should not exist initially
        self.assertFalse(os.path.exists(self.log_dir))
        
        # Create LogManager - should create directory
        manager = LogManager(self.log_dir)
        
        # Directory should now exist
        self.assertTrue(os.path.exists(self.log_dir))
    
    def test_logger_handlers(self):
        """Test logger has both file and console handlers"""
        manager = LogManager(self.log_dir)
        logger = manager.get_logger()
        
        handlers = logger.handlers
        
        # Should have at least 2 handlers (file and console)
        self.assertGreaterEqual(len(handlers), 2)
        
        # Check for file handler
        file_handlers = [h for h in handlers if isinstance(h, logging.FileHandler)]
        self.assertGreaterEqual(len(file_handlers), 1)
        
        # Check for console handler
        console_handlers = [h for h in handlers if isinstance(h, logging.StreamHandler) 
                           and not isinstance(h, logging.FileHandler)]
        self.assertGreaterEqual(len(console_handlers), 1)
    
    def test_log_file_creation(self):
        """Test log file creation with timestamp"""
        manager = LogManager(self.log_dir)
        
        # Log a message
        logger = manager.get_logger()
        logger.info("Test message")
        
        # Check if log file was created
        log_files = list(Path(self.log_dir).glob("*.log"))
        self.assertGreaterEqual(len(log_files), 1)
        
        # Check log file content
        log_file = log_files[0]
        with open(log_file, 'r') as f:
            content = f.read()
            self.assertIn("Test message", content)
    
    def test_set_console_level(self):
        """Test setting console log level"""
        manager = LogManager(self.log_dir)
        logger = manager.get_logger()
        
        # Set console level to DEBUG
        manager.set_console_level(logging.DEBUG)
        
        # Verify console handler level was changed
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
                self.assertEqual(handler.level, logging.DEBUG)
    
    def test_set_file_level(self):
        """Test setting file log level"""
        manager = LogManager(self.log_dir)
        logger = manager.get_logger()
        
        # Set file level to WARNING
        manager.set_file_level(logging.WARNING)
        
        # Verify file handler level was changed
        for handler in logger.handlers:
            if isinstance(handler, logging.FileHandler):
                self.assertEqual(handler.level, logging.WARNING)
    
    def test_add_custom_handler(self):
        """Test adding custom handler"""
        manager = LogManager(self.log_dir)
        logger = manager.get_logger()
        
        initial_handler_count = len(logger.handlers)
        
        # Add custom handler
        custom_handler = logging.NullHandler()
        manager.add_custom_handler(custom_handler)
        
        # Verify handler was added
        self.assertEqual(len(logger.handlers), initial_handler_count + 1)
        self.assertIn(custom_handler, logger.handlers)
    
    def test_get_log_files(self):
        """Test getting log files"""
        manager = LogManager(self.log_dir)
        
        # Get initial log files (created by LogManager)
        initial_log_files = manager.get_log_files()
        initial_count = len(initial_log_files)
        
        # Create an additional log file with the correct pattern
        log_file = Path(self.log_dir) / "sync_test.log"
        log_file.touch()
        
        # Now should have initial_count + 1 log files
        log_files = manager.get_log_files()
        self.assertEqual(len(log_files), initial_count + 1)
        # Check that one of them is our test file
        log_file_names = [f.name for f in log_files]
        self.assertIn("sync_test.log", log_file_names)
    
    def test_cleanup_old_logs(self):
        """Test cleaning up old log files"""
        manager = LogManager(self.log_dir)
        
        # Create old log file (modify time to be old) with correct pattern
        old_log = Path(self.log_dir) / "sync_old.log"
        old_log.touch()
        
        # Set modification time to 40 days ago
        old_time = time.time() - (40 * 24 * 60 * 60)
        os.utime(old_log, (old_time, old_time))
        
        # Create recent log file with correct pattern
        recent_log = Path(self.log_dir) / "sync_recent.log"
        recent_log.touch()
        
        # Clean up logs older than 30 days
        manager.cleanup_old_logs(keep_days=30)
        
        # Old log should be deleted, recent log should remain
        # Note: The auto-created log file by LogManager will still exist
        # Check if old log was deleted (it should be)
        if old_log.exists():
            # If it still exists, it might be because it's not old enough
            # Let's check the modification time
            current_time = time.time()
            file_time = old_log.stat().st_mtime
            days_old = (current_time - file_time) / (24 * 60 * 60)
            if days_old >= 30:
                self.fail(f"Old log file {old_log} still exists after cleanup (age: {days_old:.1f} days)")
        
        self.assertTrue(recent_log.exists())
    
    def test_get_log_stats(self):
        """Test getting log statistics"""
        manager = LogManager(self.log_dir)
        
        # Create some log files with the correct pattern
        log1 = Path(self.log_dir) / "sync_log1.log"
        log1.touch()
        log1.write_text("Some content")
        
        log2 = Path(self.log_dir) / "sync_log2.log"
        log2.touch()
        log2.write_text("More content")
        
        stats = manager.get_log_stats()
        
        # Should have initial files + 2 created files
        expected_count = len(manager.get_log_files())
        self.assertEqual(stats['total_files'], expected_count)
        self.assertGreater(stats['total_size_bytes'], 0)
        self.assertIsInstance(stats['total_size_mb'], float)
        self.assertEqual(stats['log_directory'], self.log_dir)
        self.assertIsNotNone(stats['oldest_log'])
        self.assertIsNotNone(stats['newest_log'])


class TestProgressLogger(unittest.TestCase):
    """Test ProgressLogger class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.logger = MagicMock()
    
    def test_progress_logger_creation(self):
        """Test creating ProgressLogger instance"""
        progress_logger = ProgressLogger(self.logger, 10, "Test Progress")
        
        self.assertEqual(progress_logger.total_items, 10)
        self.assertEqual(progress_logger.description, "Test Progress")
        self.assertEqual(progress_logger.current_item, 0)
        self.assertIsNotNone(progress_logger.start_time)
    
    def test_log_progress_success(self):
        """Test logging successful progress"""
        progress_logger = ProgressLogger(self.logger, 5, "Test Progress")
        
        # Log first item
        progress_logger.log_progress("Item 1", success=True)
        
        self.assertEqual(progress_logger.current_item, 1)
        self.logger.info.assert_called_once()
        
        # Verify log message contains progress info
        call_args = self.logger.info.call_args[0][0]
        self.assertIn("1/5", call_args)
        self.assertIn("20.0%", call_args)
        self.assertIn("Success", call_args)
    
    def test_log_progress_failure(self):
        """Test logging failed progress"""
        progress_logger = ProgressLogger(self.logger, 3, "Test Progress")
        
        # Log failed item
        progress_logger.log_progress("Item 1", success=False)
        
        self.assertEqual(progress_logger.current_item, 1)
        
        # Verify log message contains failure info
        call_args = self.logger.info.call_args[0][0]
        self.assertIn("Failed", call_args)
    
    def test_log_summary(self):
        """Test logging progress summary"""
        progress_logger = ProgressLogger(self.logger, 3, "Test Progress")
        
        # Log some progress
        progress_logger.log_progress("Item 1", success=True)
        progress_logger.log_progress("Item 2", success=True)
        progress_logger.log_progress("Item 3", success=True)
        
        # Log summary
        progress_logger.log_summary()
        
        # Verify summary was logged
        self.logger.info.assert_called()
        
        # Get last call (summary)
        summary_call = self.logger.info.call_args_list[-1][0][0]
        self.assertIn("completed", summary_call)
        self.assertIn("3 items", summary_call)
        self.assertIn("seconds", summary_call)


class TestStructuredLogger(unittest.TestCase):
    """Test StructuredLogger class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.logger = MagicMock()
        self.structured_logger = StructuredLogger(self.logger)
    
    def test_structured_logger_creation(self):
        """Test creating StructuredLogger instance"""
        self.assertIsInstance(self.structured_logger, StructuredLogger)
        self.assertEqual(self.structured_logger.logger, self.logger)
    
    def test_log_database_operation_success(self):
        """Test logging successful database operation"""
        self.structured_logger.log_database_operation(
            operation="SELECT",
            database="test_db",
            table="users",
            status="success",
            details={"rows": 100}
        )
        
        # Verify info was logged
        self.logger.info.assert_called_once()
        
        # Verify log contains operation details
        call_args = self.logger.info.call_args[0][0]
        self.assertIn("Database operation successful", call_args)
        self.assertIn("SELECT", call_args)
        self.assertIn("test_db", call_args)
        self.assertIn("users", call_args)
    
    def test_log_database_operation_warning(self):
        """Test logging database operation warning"""
        self.structured_logger.log_database_operation(
            operation="UPDATE",
            database="test_db",
            table="users",
            status="warning",
            details={"affected_rows": 0}
        )
        
        # Verify warning was logged
        self.logger.warning.assert_called_once()
        
        # Verify log contains warning details
        call_args = self.logger.warning.call_args[0][0]
        self.assertIn("Database operation warning", call_args)
    
    def test_log_database_operation_failure(self):
        """Test logging failed database operation"""
        self.structured_logger.log_database_operation(
            operation="DELETE",
            database="test_db",
            table="users",
            status="failure",
            details={"error": "Permission denied"}
        )
        
        # Verify error was logged
        self.logger.error.assert_called_once()
        
        # Verify log contains error details
        call_args = self.logger.error.call_args[0][0]
        self.assertIn("Database operation failed", call_args)
    
    def test_log_sync_progress(self):
        """Test logging synchronization progress"""
        self.structured_logger.log_sync_progress(
            source_db="source_db",
            target_db="target_db",
            current_table="users",
            total_tables=5,
            success_count=3,
            failure_count=1
        )
        
        # Verify info was logged
        self.logger.info.assert_called_once()
        
        # Verify log contains progress details
        call_args = self.logger.info.call_args[0][0]
        self.assertIn("Synchronization progress", call_args)
        self.assertIn("source_db", call_args)
        self.assertIn("target_db", call_args)
        self.assertIn("users", call_args)
        self.assertIn("3", call_args)  # success_count
        self.assertIn("1", call_args)  # failure_count
    
    def test_log_error_with_context(self):
        """Test logging error with context"""
        error = ValueError("Invalid input")
        context = {"operation": "test", "user_id": 123}
        
        self.structured_logger.log_error_with_context(error, context)
        
        # Verify error was logged
        self.logger.error.assert_called_once()
        
        # Verify log contains error and context details
        call_args = self.logger.error.call_args[0][0]
        self.assertIn("Error details", call_args)
        
        # Check that exc_info was passed
        self.logger.error.assert_called_with(
            unittest.mock.ANY,  # message
            exc_info=True        # exc_info parameter
        )


if __name__ == '__main__':
    unittest.main()
