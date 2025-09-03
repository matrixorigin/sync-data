#!/usr/bin/env python3
"""
Log Manager Module
Responsible for configuring, managing and formatting the logging system
"""

import os
import logging
import logging.handlers
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path


class ColoredFormatter(logging.Formatter):
    """Colored log formatter"""
    
    # Color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Purple
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        # Add color to log level
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.COLORS['RESET']}"
        
        return super().format(record)


class LogManager:
    """Log Manager"""
    
    def __init__(self, log_dir: str, log_name: str = "sync", 
                 max_file_size: int = 10 * 1024 * 1024,  # 10MB
                 backup_count: int = 10,
                 console_level: int = logging.INFO,
                 file_level: int = logging.DEBUG):
        self.log_dir = Path(log_dir)
        self.log_name = log_name
        self.max_file_size = max_file_size
        self.backup_count = backup_count
        self.console_level = console_level
        self.file_level = file_level
        
        # Ensure log directory exists
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup logger
        self.logger = self._setup_logger()
    
    def _setup_logger(self) -> logging.Logger:
        """Setup logging system"""
        logger = logging.getLogger('DatabaseSyncer')
        logger.setLevel(logging.DEBUG)
        
        # Prevent duplicate handlers
        if logger.handlers:
            logger.handlers.clear()
        
        # Create handlers
        self._add_console_handler(logger)
        self._add_file_handler(logger)
        
        return logger
    
    def _add_console_handler(self, logger: logging.Logger):
        """Add console handler"""
        console_handler = logging.StreamHandler()
        console_handler.setLevel(self.console_level)
        
        # Use colored formatter
        console_formatter = ColoredFormatter('%(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        
        logger.addHandler(console_handler)
    
    def _add_file_handler(self, logger: logging.Logger):
        """Add file handler"""
        # Generate log filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = self.log_dir / f"{self.log_name}_{timestamp}.log"
        
        # Create rotating file handler
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(self.file_level)
        
        # File formatter (without color codes)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        
        logger.addHandler(file_handler)
    
    def get_logger(self) -> logging.Logger:
        """Get logger instance"""
        return self.logger
    
    def set_console_level(self, level: int):
        """Set console log level"""
        for handler in self.logger.handlers:
            if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
                handler.setLevel(level)
                self.console_level = level
    
    def set_file_level(self, level: int):
        """Set file log level"""
        for handler in self.logger.handlers:
            if isinstance(handler, logging.FileHandler):
                handler.setLevel(level)
                self.file_level = level
    
    def add_custom_handler(self, handler: logging.Handler):
        """Add custom handler"""
        self.logger.addHandler(handler)
    
    def get_log_files(self) -> list[Path]:
        """Get all log files"""
        pattern = f"{self.log_name}_*.log"
        return list(self.log_dir.glob(pattern))
    
    def cleanup_old_logs(self, keep_days: int = 30):
        """Clean up old log files"""
        cutoff_date = datetime.now().timestamp() - (keep_days * 24 * 60 * 60)
        removed_count = 0
        
        for log_file in self.get_log_files():
            if log_file.stat().st_mtime < cutoff_date:
                try:
                    log_file.unlink()
                    removed_count += 1
                except Exception as e:
                    self.logger.warning(f"Cannot delete old log file {log_file}: {e}")
        
        if removed_count > 0:
            self.logger.info(f"Cleaned up {removed_count} old log files")
    
    def get_log_stats(self) -> Dict[str, Any]:
        """Get log statistics"""
        log_files = self.get_log_files()
        total_size = sum(f.stat().st_size for f in log_files)
        
        return {
            'total_files': len(log_files),
            'total_size_bytes': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'log_directory': str(self.log_dir),
            'oldest_log': min(log_files, key=lambda x: x.stat().st_mtime) if log_files else None,
            'newest_log': max(log_files, key=lambda x: x.stat().st_mtime) if log_files else None
        }


class ProgressLogger:
    """Progress Logger"""
    
    def __init__(self, logger: logging.Logger, total_items: int, description: str = "Processing Progress"):
        self.logger = logger
        self.total_items = total_items
        self.description = description
        self.current_item = 0
        self.start_time = datetime.now()
    
    def log_progress(self, item_name: str, success: bool = True):
        """Log progress"""
        self.current_item += 1
        status = "Success" if success else "Failed"
        
        # Calculate progress percentage
        progress = (self.current_item / self.total_items) * 100
        
        # Calculate estimated remaining time
        elapsed_time = (datetime.now() - self.start_time).total_seconds()
        if self.current_item > 0:
            avg_time_per_item = elapsed_time / self.current_item
            remaining_items = self.total_items - self.current_item
            estimated_remaining = avg_time_per_item * remaining_items
            eta_str = f"Estimated remaining time: {estimated_remaining:.1f} seconds"
        else:
            eta_str = "Calculating..."
        
        self.logger.info(
            f"{self.description}: {self.current_item}/{self.total_items} "
            f"({progress:.1f}%) - {item_name} - {status} - {eta_str}"
        )
    
    def log_summary(self):
        """Log summary"""
        total_time = (datetime.now() - self.start_time).total_seconds()
        self.logger.info(
            f"{self.description} completed! Total: {self.total_items} items, "
            f"Time taken: {total_time:.1f} seconds, Average: {total_time/self.total_items:.2f} seconds/item"
        )


class StructuredLogger:
    """Structured Logger"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
    
    def log_database_operation(self, operation: str, database: str, table: str, 
                              status: str, details: Optional[Dict] = None):
        """Log database operation"""
        log_data = {
            'operation': operation,
            'database': database,
            'table': table,
            'status': status,
            'timestamp': datetime.now().isoformat(),
            'details': details or {}
        }
        
        if status == 'success':
            self.logger.info(f"Database operation successful: {log_data}")
        elif status == 'warning':
            self.logger.warning(f"Database operation warning: {log_data}")
        else:
            self.logger.error(f"Database operation failed: {log_data}")
    
    def log_sync_progress(self, source_db: str, target_db: str, 
                         current_table: str, total_tables: int, 
                         success_count: int, failure_count: int):
        """Log synchronization progress"""
        progress_data = {
            'source_db': source_db,
            'target_db': target_db,
            'current_table': current_table,
            'progress': f"{current_table}/{total_tables}",
            'success_count': success_count,
            'failure_count': failure_count,
            'timestamp': datetime.now().isoformat()
        }
        
        self.logger.info(f"Synchronization progress: {progress_data}")
    
    def log_error_with_context(self, error: Exception, context: Dict):
        """Log error with context"""
        error_data = {
            'error_type': type(error).__name__,
            'error_message': str(error),
            'context': context,
            'timestamp': datetime.now().isoformat()
        }
        
        self.logger.error(f"Error details: {error_data}", exc_info=True)
