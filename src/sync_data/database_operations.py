#!/usr/bin/env python3
"""
Database Operations Module
Responsible for database connection, query and operation management
"""

import pymysql
from pymysql import Error, Connection
import logging
from typing import Optional, Dict, Any, List

from dataclasses import dataclass
import time


@dataclass
class ConnectionConfig:
    """Database connection configuration"""
    host: str
    port: int
    user: str
    password: str
    database: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to connection parameter dictionary"""
        return {
            'host': self.host,
            'port': self.port,
            'user': self.user,
            'password': self.password,
            'database': self.database,
        }


class DatabaseConnection:
    """Database Connection Management"""

    def __init__(self, config: ConnectionConfig):
        self.config = config
        self.connection: Optional[Connection] = None
        self.logger = logging.getLogger(__name__)

    def connect(self) -> bool:
        """Establish database connection"""
        try:
            self.connection = pymysql.connect(**self.config.to_dict())
            self.logger.info(f"Successfully connected to db: {self.config.host}:{self.config.port}")
            return True
        except Error as e:
            self.logger.error(f"Database connection failed: {e}")
            return False

    def disconnect(self):
        """Close database connection"""
        if self.connection and self.connection.open:
            try:
                self.connection.close()
                self.logger.debug("Database connection closed")
            except Exception as e:
                self.logger.warning(f"Error closing database connection: {e}")

    def is_connected(self) -> bool:
        """Check connection status"""
        return self.connection is not None and self.connection.open

    def ping(self) -> bool:
        """Test if connection is valid"""
        if not self.is_connected():
            return False

        try:
            self.connection.ping(reconnect=False)
            return True
        except Exception:
            return False

    def reconnect(self) -> bool:
        """Reconnect"""
        self.disconnect()
        return self.connect()

    def get_all_tables(self) -> List[str]:
        """Get all table names from the database"""
        if not self.is_connected():
            self.logger.error("Cannot get tables: not connected to database")
            return []

        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
                self.logger.info(f"Found {len(tables)} tables in database")
                return tables
        except Exception as e:
            self.logger.error(f"Failed to get tables: {e}")
            return []

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()


class DatabaseHealthChecker:
    """Database Health Checker - Simplified Version"""

    def __init__(self, connection: DatabaseConnection):
        self.connection = connection
        self.logger = logging.getLogger(__name__)

    def check_connection(self) -> Dict[str, Any]:
        """Check connection health status"""
        result = {
            'connected': False,
            'ping_success': False,
            'response_time': None,
            'error': None
        }

        try:
            # Check connection status
            result['connected'] = self.connection.is_connected()

            if result['connected']:
                # Test response time
                start_time = time.time()
                result['ping_success'] = self.connection.ping()
                end_time = time.time()

                if result['ping_success']:
                    result['response_time'] = round((end_time - start_time) * 1000, 2)  # milliseconds

        except Exception as e:
            result['error'] = str(e)
            self.logger.error(f"Health check failed: {e}")

        return result
