#!/usr/bin/env python3
"""
Database Synchronization Script - Refactored Version
Using Object-Oriented and Modular Architecture
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .config_manager import ConfigurationManager, SyncConfig
from .log_manager import LogManager, ProgressLogger, StructuredLogger
from .database_operations import DatabaseConnection, ConnectionConfig, DatabaseHealthChecker
from .sync_engine import SyncEngine


class DatabaseSyncer:
    """Database Synchronizer Main Class - Refactored Version"""

    def __init__(self, config, config_manager=None, logger=None):
        # Handle case where config is a file path (for backward compatibility)
        if isinstance(config, str):
            # Load configuration from file
            try:
                from .config_manager import ConfigurationManager
                config_manager = ConfigurationManager(config)
                config = config_manager.config
                if logger is None:
                    logger = config_manager.logger
            except Exception as e:
                raise ValueError(f"Failed to load configuration from {config}: {e}")

        # Store configuration and logger
        self.config = config
        if logger is None:
            raise ValueError("Logger cannot be None")
        self.logger = logger

        # Validate configuration
        self._validate_config()

        # Initialize configuration manager
        if config_manager is None:
            # For testing purposes, create a mock config manager
            self.config_manager = type('MockConfigManager', (), {
                'get_sync_configs': lambda self: [
                    type('SyncConfig', (), {
                        'source_db': config.get('database', {}).get('source', {}).get('database', 'test'),
                        'target_db': config.get('database', {}).get('target', {}).get('database', 'test')
                    })()
                ],
                'get_database_configs': lambda self: (
                    type('DatabaseConfig', (), {
                        'host': config.get('database', {}).get('source', {}).get('host', 'localhost'),
                        'port': config.get('database', {}).get('source', {}).get('port', 3306),
                        'user': config.get('database', {}).get('source', {}).get('user', 'root'),
                        'password': config.get('database', {}).get('source', {}).get('password', '')
                    })(),
                    type('DatabaseConfig', (), {
                        'host': config.get('database', {}).get('target', {}).get('host', 'localhost'),
                        'port': config.get('database', {}).get('target', {}).get('port', 3306),
                        'user': config.get('database', {}).get('target', {}).get('user', 'root'),
                        'password': config.get('database', {}).get('target', {}).get('password', '')
                    })()
                )
            })()
        else:
            self.config_manager = config_manager

        # Initialize log manager and structured logger
        self.log_manager = LogManager(config.get('paths', {}).get('log_dir', '/tmp/sync_logs'))
        self.structured_logger = StructuredLogger(self.logger)

        # Initialize path config
        self.path_config = type('PathConfig', (), {
            'temp_dir': Path(config.get('paths', {}).get('temp_dir', '/tmp/sync_temp')),
            'log_dir': Path(config.get('paths', {}).get('log_dir', '/tmp/sync_logs'))
        })()

        # Initialize retry config
        self.retry_config = type('RetryConfig', (), {
            'max_retries': config.get('retry', {}).get('max_retries', 3),
            'retry_delay': config.get('retry', {}).get('retry_delay', 5)
        })()

        # Initialize sync engine
        self.sync_engine = SyncEngine(config, self.logger)

    def _validate_config(self):
        """Validate configuration"""
        if not self.config:
            raise ValueError("Configuration cannot be empty")

        # Check required sections
        required_sections = ['database', 'sync', 'paths', 'retry']
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Missing required configuration section: {section}")

        # Check database configuration
        if 'source' not in self.config['database'] or 'target' not in self.config['database']:
            raise ValueError("Database configuration must include source and target")

        # Check sync configuration
        if 'tables' not in self.config['sync'] and 'databases' not in self.config['sync']:
            raise ValueError("Sync configuration must include either 'tables' or 'databases'")

        if 'tables' in self.config['sync'] and not self.config['sync']['tables']:
            raise ValueError("Tables list cannot be empty")

        if 'databases' in self.config['sync'] and not self.config['sync']['databases']:
            raise ValueError("Databases list cannot be empty")

        # Check paths configuration
        if 'temp_dir' not in self.config['paths']:
            raise ValueError("Paths configuration must include temp_dir")

        # Check retry configuration
        if ('max_attempts' not in self.config['retry'] and 'max_retries' not in self.config['retry']) or \
           ('delay' not in self.config['retry'] and 'retry_delay' not in self.config['retry']):
            raise ValueError("Retry configuration must include either 'max_attempts' and 'delay' or 'max_retries' and 'retry_delay'")

        # Validate specific values
        max_attempts = self.config['retry'].get('max_attempts') or self.config['retry'].get('max_retries')
        delay = self.config['retry'].get('delay') or self.config['retry'].get('retry_delay')

        if max_attempts is None or max_attempts <= 0:
            raise ValueError("max_attempts/max_retries must be greater than 0")

        if delay is None or delay < 0:
            raise ValueError("delay/retry_delay must be non-negative")

        if 'timeout' in self.config['sync'] and self.config['sync']['timeout'] < 0:
            raise ValueError("timeout must be non-negative")

    def _check_disk_space(self) -> bool:
        """Check disk space"""
        import shutil

        total, used, free = shutil.disk_usage(self.path_config.temp_dir)
        free_gb = free / (1024**3)

        self.logger.info(f"Available disk space: {free_gb:.2f} GB")

        if free_gb < 1.0:
            self.logger.warning("Insufficient disk space! Synchronization may fail.")
            return False

        return True

    def _create_connections(self, source_db: str, target_db: str):
        """Create database connections"""
        source_base_config, target_base_config = self.config_manager.get_database_configs()

        # Create source database connection configuration
        source_conn_config = ConnectionConfig(
            host=source_base_config.host,
            port=source_base_config.port,
            user=source_base_config.user,
            password=source_base_config.password,
            database=source_db,  # Set the source database name
        )

        # Create target database connection configuration
        target_conn_config = ConnectionConfig(
            host=target_base_config.host,
            port=target_base_config.port,
            user=target_base_config.user,
            password=target_base_config.password,
            database=target_db,  # Set the target database name
        )

        return source_conn_config, target_conn_config

    def _health_check_databases(self, source_conn: DatabaseConnection,
                                target_conn: DatabaseConnection) -> bool:
        """Health check databases using DatabaseHealthChecker"""
        self.logger.info("Starting database health check...")

        # Use DatabaseHealthChecker for health checks
        source_checker = DatabaseHealthChecker(source_conn)
        target_checker = DatabaseHealthChecker(target_conn)

        # Check source database
        source_result = source_checker.check_connection()
        if not source_result['connected']:
            self.logger.error(f"Source database not connected: {source_result.get('error', 'Unknown error')}")
            return False

        if not source_result['ping_success']:
            self.logger.error("Source database ping failed")
            return False

        # Check target database
        target_result = target_checker.check_connection()
        if not target_result['connected']:
            self.logger.error(f"Target database not connected: {target_result.get('error', 'Unknown error')}")
            return False

        if not target_result['ping_success']:
            self.logger.error("Target database ping failed")
            return False

        self.logger.info("Database health check passed")
        return True

    def _sync_database(self, sync_config: SyncConfig) -> bool:
        """Synchronize single database"""
        source_db = sync_config.source_db
        target_db = sync_config.target_db

        self.logger.info(f"\n{'='*60}")
        self.logger.info(f"Starting database synchronization: {source_db} -> {target_db}")
        self.logger.info(f"{'='*60}")

        try:
            # Create database connections
            source_conn_config, target_conn_config = self._create_connections(source_db, target_db)

            with DatabaseConnection(source_conn_config) as source_conn, \
                 DatabaseConnection(target_conn_config) as target_conn:

                # Health check
                if not self._health_check_databases(source_conn, target_conn):
                    return False

                # Get table list from sync config
                tables = sync_config.tables
                if not tables:  # None or empty list means sync all tables
                    self.logger.info(f"Syncing all tables for database {source_db}")
                    # Get all tables from database
                    tables = source_conn.get_all_tables()
                    if not tables:
                        self.logger.warning(f"No tables found in database {source_db}, skipping...")
                        return True
                    self.logger.info(f"Found {len(tables)} tables to sync: {', '.join(tables)}")
                else:
                    self.logger.info(f"Syncing {len(tables)} specified tables for database {source_db}")

                self.logger.info(f"Found {len(tables)} tables to sync for {source_db}, starting synchronization...")

                # Create progress logger
                progress_logger = ProgressLogger(self.logger, len(tables), f"Synchronizing database {source_db}")

                # Create synchronization engine
                sync_config = {
                    'database': {
                        'source': source_conn_config.to_dict(),
                        'target': target_conn_config.to_dict()
                    },
                    'paths': self.path_config.__dict__,
                    'retry': {
                        'max_retries': self.retry_config.max_retries,
                        'retry_delay': self.retry_config.retry_delay
                    }
                }

                sync_engine = SyncEngine(sync_config, self.logger)

                # Add synchronization tasks
                for table in tables:
                    sync_engine.add_sync_task(source_db, target_db, table)

                # Execute synchronization (sequential execution for stability)
                success = sync_engine.run_sync_sequential()

                # Log progress summary
                progress_logger.log_summary()

                # Get synchronization statistics
                stats = sync_engine.get_sync_stats()
                self.logger.info(f"Synchronization statistics: {stats}")

                # If there are failed tasks, try to retry
                if stats['failed_tasks'] > 0:
                    self.logger.warning(f"Found {stats['failed_tasks']} failed tasks, attempting retry...")

                    # Keep retrying until all tasks succeed or max retries exceeded
                    max_retry_attempts = self.retry_config.max_retries
                    retry_attempt = 0

                    while stats['failed_tasks'] > 0 and retry_attempt < max_retry_attempts:
                        retry_attempt += 1
                        self.logger.info(f"Retry attempt {retry_attempt}/{max_retry_attempts}")

                        retry_success = sync_engine.retry_failed_tasks()
                        if retry_success:
                            # Get updated stats after retry
                            stats = sync_engine.get_sync_stats()
                            if stats['failed_tasks'] == 0:
                                self.logger.info("All tasks completed successfully after retry")
                                success = True
                                break
                            else:
                                self.logger.warning(f"Still have {stats['failed_tasks']} failed tasks after retry")
                        else:
                            self.logger.error("Retry failed")
                            break

                    if stats['failed_tasks'] > 0:
                        self.logger.error(f"Failed to complete all tasks after {max_retry_attempts} retry attempts")
                        success = False

                # Check final synchronization result
                if not success:
                    self.logger.error("Synchronization failed")
                    return False

                self.logger.info(f"\nDatabase {source_db} synchronization process completed")
                return True

        except Exception as e:
            self.structured_logger.log_error_with_context(e, {
                'source_db': source_db,
                'target_db': target_db,
                'operation': 'database_sync'
            })
            return False

    def run_sync(self) -> bool:
        """Run synchronization process"""
        try:
            self.logger.info("Starting MySQL multi-database synchronization script (Refactored Version)")
            self.logger.info(f"Export files will be stored in: {self.path_config.temp_dir}")

            # Get synchronization configurations
            sync_configs = self.config_manager.get_sync_configs()

            # Track overall success status
            global_success = True

            # Process each database
            for sync_config in sync_configs:
                db_success = self._sync_database(sync_config)
                if not db_success:
                    global_success = False

            self.logger.info(f"\n{'='*60}")
            self.logger.info("All database synchronization completed")
            self.logger.info(f"{'='*60}")

            return global_success

        except Exception as e:
            self.structured_logger.log_error_with_context(e, {
                'operation': 'main_sync_process'
            })
            return False

    def cleanup(self):
        """Clean up resources"""
        try:
            # Clean up temporary files
            if self.path_config.temp_dir.exists():
                import shutil

                for item in self.path_config.temp_dir.iterdir():
                    try:
                        if item.is_file():
                            item.unlink()
                        elif item.is_dir():
                            shutil.rmtree(item)
                    except Exception as e:
                        self.logger.warning(f"Error cleaning up {item}: {e}")

                self.logger.info("Temporary files cleanup completed")

            # Clean up old log files
            self.log_manager.cleanup_old_logs(keep_days=30)

        except Exception as e:
            self.logger.error(f"Error during cleanup process: {e}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='MySQL Database Synchronization Script (Refactored Version)')
    parser.add_argument('-c', '--config', help='Configuration file path (YAML)')
    parser.add_argument('--parallel', action='store_true', help='Enable parallel synchronization')
    parser.add_argument('--max-workers', type=int, default=1, help='Maximum worker threads (default: 3)')
    parser.add_argument('--health-check', action='store_true', help='Enable database health check')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose logging')

    args = parser.parse_args()

    # Load configuration
    if not args.config:
        print("Error: Configuration file is required!")
        print("Usage: python main.py --config <config_file>")
        print("Example: python main.py --config config.yaml")
        sys.exit(1)

    try:
        config_manager = ConfigurationManager(args.config)
        config = config_manager.config
        logger = config_manager.logger
    except Exception as e:
        print(f"Error loading configuration: {e}")
        sys.exit(1)

    # Create synchronizer
    syncer = DatabaseSyncer(config, config_manager, logger)

    # Set log level
    if args.verbose:
        syncer.log_manager.set_console_level(logging.DEBUG)

    try:
        # Run synchronization
        success = syncer.run_sync()

        if success:
            syncer.logger.info("🎉 Migration completed successfully!")
        else:
            syncer.logger.error("❌ Migration completed with errors!")
            sys.exit(1)

    except KeyboardInterrupt:
        syncer.logger.warning("User interrupted synchronization process")
        sys.exit(130)
    except Exception as e:
        syncer.logger.error(f"Fatal error during synchronization: {e}")
        sys.exit(1)
    finally:
        # Clean up resources
        syncer.cleanup()


if __name__ == "__main__":
    main()
