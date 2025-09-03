#!/usr/bin/env python3
"""
Database Operations Module
Responsible for database connection, query and operation management
"""

import pymysql
from pymysql import Error, Connection
import logging
from typing import List, Optional, Dict, Any, Tuple
from contextlib import contextmanager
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
    charset: str = 'utf8mb4'
    autocommit: bool = True
    connect_timeout: int = 10
    read_timeout: int = 30
    write_timeout: int = 30
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to connection parameter dictionary"""
        return {
            'host': self.host,
            'port': self.port,
            'user': self.user,
            'password': self.password,
            'database': self.database,
            'charset': self.charset,
            'autocommit': self.autocommit,
            'connect_timeout': self.connect_timeout,
            'read_timeout': self.read_timeout,
            'write_timeout': self.write_timeout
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
            self.logger.info(f"Successfully connected to database: {self.config.host}:{self.config.port}/{self.config.database}")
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
    
    @contextmanager
    def get_cursor(self):
        """Get database cursor context manager"""
        if not self.is_connected():
            raise RuntimeError("Database not connected")
        
        cursor = None
        try:
            cursor = self.connection.cursor()
            yield cursor
            self.connection.commit()
        except Exception as e:
            if self.connection:
                self.connection.rollback()
            raise e
        finally:
            if cursor:
                cursor.close()
    
    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Tuple]:
        """Execute query statement"""
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    
    def execute_update(self, query: str, params: Optional[Tuple] = None) -> int:
        """Execute update statement"""
        with self.get_cursor() as cursor:
            return cursor.execute(query, params)
    
    def get_tables(self) -> List[str]:
        """Get database table list"""
        try:
            with self.get_cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()
                return [table[0] for table in tables]
        except Exception as e:
            self.logger.error(f"Failed to get table list: {e}")
            return []
    
    def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get table information"""
        try:
            with self.get_cursor() as cursor:
                # Get table structure
                cursor.execute(f"DESCRIBE {table_name}")
                columns = cursor.fetchall()
                
                # Get table row count
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                row_count = cursor.fetchone()[0]
                
                # Get table size
                cursor.execute(f"""
                    SELECT 
                        ROUND(((data_length + index_length) / 1024 / 1024), 2) AS 'Size_MB'
                    FROM information_schema.tables 
                    WHERE table_schema = '{self.config.database}' 
                    AND table_name = '{table_name}'
                """)
                size_result = cursor.fetchone()
                table_size = size_result[0] if size_result else 0
                
                return {
                    'name': table_name,
                    'columns': [{'field': col[0], 'type': col[1], 'null': col[2], 'key': col[3]} for col in columns],
                    'row_count': row_count,
                    'size_mb': table_size
                }
        except Exception as e:
            self.logger.error(f"Failed to get table {table_name} information: {e}")
            return {}
    
    def check_table_exists(self, table_name: str) -> bool:
        """Check if table exists"""
        try:
            with self.get_cursor() as cursor:
                cursor.execute(f"SHOW TABLES LIKE '{table_name}'")
                return cursor.fetchone() is not None
        except Exception:
            return False
    
    def get_database_size(self) -> float:
        """Get database size (MB)"""
        try:
            with self.get_cursor() as cursor:
                cursor.execute(f"""
                    SELECT 
                        ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS 'Size_MB'
                    FROM information_schema.tables 
                    WHERE table_schema = '{self.config.database}'
                """)
                result = cursor.fetchone()
                return result[0] if result else 0.0
        except Exception as e:
            self.logger.error(f"Failed to get database size: {e}")
            return 0.0
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()


class DatabaseHealthChecker:
    """Database Health Checker"""
    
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
    
    def check_database_status(self) -> Dict[str, Any]:
        """Check database status"""
        if not self.connection.is_connected():
            return {'error': 'Database not connected'}
        
        try:
            with self.connection.get_cursor() as cursor:
                # Check version
                cursor.execute("SELECT VERSION()")
                version = cursor.fetchone()[0]
                
                # Check current connection count
                cursor.execute("SHOW STATUS LIKE 'Threads_connected'")
                connections = cursor.fetchone()[1]
                
                # Check max connection count
                cursor.execute("SHOW VARIABLES LIKE 'max_connections'")
                max_connections = cursor.fetchone()[1]
                
                # Check database size
                db_size = self.connection.get_database_size()
                
                return {
                    'version': version,
                    'current_connections': int(connections),
                    'max_connections': int(max_connections),
                    'database_size_mb': db_size,
                    'connection_usage_percent': round((int(connections) / int(max_connections)) * 100, 2)
                }
                
        except Exception as e:
            self.logger.error(f"Failed to check database status: {e}")
            return {'error': str(e)}
    
    def run_full_health_check(self) -> Dict[str, Any]:
        """Run complete health check"""
        self.logger.info("Starting database health check...")
        
        health_report = {
            'timestamp': time.time(),
            'connection': self.check_connection(),
            'database_status': self.check_database_status(),
            'overall_health': 'unknown'
        }
        
        # Evaluate overall health status
        if (health_report['connection']['connected'] and 
            health_report['connection']['ping_success'] and
            'error' not in health_report['database_status']):
            health_report['overall_health'] = 'healthy'
        elif health_report['connection']['connected']:
            health_report['overall_health'] = 'warning'
        else:
            health_report['overall_health'] = 'unhealthy'
        
        self.logger.info(f"Health check completed, status: {health_report['overall_health']}")
        return health_report


class DatabaseBackup:
    """Database Backup Tool"""
    
    def __init__(self, connection: DatabaseConnection, backup_dir: str):
        self.connection = connection
        self.backup_dir = backup_dir
        self.logger = logging.getLogger(__name__)
    
    def backup_table_structure(self, table_name: str) -> Optional[str]:
        """Backup table structure"""
        try:
            backup_file = f"{self.backup_dir}/{table_name}_structure.sql"
            
            with self.connection.get_cursor() as cursor:
                cursor.execute(f"SHOW CREATE TABLE {table_name}")
                create_statement = cursor.fetchone()[1]
                
                with open(backup_file, 'w', encoding='utf-8') as f:
                    f.write(f"-- Table structure backup: {table_name}\n")
                    f.write(f"-- Backup time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                    f.write(create_statement + ";\n")
                
                self.logger.info(f"Table structure backup completed: {backup_file}")
                return backup_file
                
        except Exception as e:
            self.logger.error(f"Failed to backup table {table_name} structure: {e}")
            return None
    
    def backup_table_data(self, table_name: str, limit: Optional[int] = None) -> Optional[str]:
        """Backup table data"""
        try:
            backup_file = f"{self.backup_dir}/{table_name}_data.sql"
            
            with self.connection.get_cursor() as cursor:
                # Get table data
                if limit:
                    cursor.execute(f"SELECT * FROM {table_name} LIMIT {limit}")
                else:
                    cursor.execute(f"SELECT * FROM {table_name}")
                
                rows = cursor.fetchall()
                
                # Get column names
                cursor.execute(f"DESCRIBE {table_name}")
                columns = [str(col[0]) for col in cursor.fetchall()]
                
                with open(backup_file, 'w', encoding='utf-8') as f:
                    f.write(f"-- Table data backup: {table_name}\n")
                    f.write(f"-- Backup time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"-- Data row count: {len(rows)}\n\n")
                    
                    for row in rows:
                        values = []
                        for value in row:
                            if value is None:
                                values.append('NULL')
                            elif isinstance(value, str):
                                values.append(f"'{value.replace(chr(39), chr(39)+chr(39))}'")
                            else:
                                values.append(str(value))
                        
                        f.write(f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(values)});\n")
                
                self.logger.info(f"Table data backup completed: {backup_file}, total {len(rows)} rows")
                return backup_file
                
        except Exception as e:
            self.logger.error(f"Failed to backup table {table_name} data: {e}")
            return None
