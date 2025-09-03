#!/usr/bin/env python3
"""
Data Synchronization Engine Module
Responsible for data export, import and synchronization process management
"""

import os
import subprocess
import time
import shutil
import logging
import pymysql
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from pathlib import Path
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib


@dataclass
class SyncTask:
    """Synchronization Task"""
    source_db: str
    target_db: str
    table_name: str
    priority: int = 0
    retry_count: int = 0
    max_retries: int = 3
    
    def __post_init__(self):
        if self.priority < 0:
            self.priority = 0
        if self.priority > 10:
            self.priority = 10


@dataclass
class SyncResult:
    """Synchronization Result"""
    task: SyncTask
    success: bool
    start_time: float
    end_time: float
    error_message: Optional[str] = None
    exported_file: Optional[str] = None
    file_size: Optional[int] = None
    
    @property
    def duration(self) -> float:
        """Task execution duration"""
        return self.end_time - self.start_time
    
    @property
    def status(self) -> str:
        """Task status"""
        return "Success" if self.success else "Failed"


class DataExporter:
    """Data Exporter"""
    
    def __init__(self, temp_dir: str, mo_dump_path: str = "/usr/bin/mo-dump"):
        self.temp_dir = Path(temp_dir)
        self.mo_dump_path = mo_dump_path
        self.logger = logging.getLogger(__name__)
        
        # Ensure temporary directory exists (only if it's a writable path)
        try:
            if not self.temp_dir.exists():
                self.temp_dir.mkdir(parents=True, exist_ok=True)
        except (OSError, PermissionError):
            # Fallback to system temp directory
            import tempfile
            self.temp_dir = Path(tempfile.gettempdir()) / "sync_temp"
            self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def export_table(self, source_config: Dict[str, Any], table_name: str, 
                    retry_config: Dict[str, Any], logger: logging.Logger) -> Optional[str]:
        """Export single table"""
        export_file = self.temp_dir / f"{table_name}_{int(time.time())}.sql"
        
        for attempt in range(retry_config['max_retries']):
            try:
                cmd = [
                    self.mo_dump_path,
                    "-h", source_config['host'],
                    "-P", str(source_config['port']),
                    "-u", source_config['user'],
                    "-p", source_config['password'],
                    "-db", source_config['database'],
                    "-tbl", table_name,
                    "-csv",
                ]
                
                # Check if mo-dump tool exists
                if not os.path.exists(self.mo_dump_path):
                    logger.error(f"mo-dump tool not found: {self.mo_dump_path}")
                    return None
                
                with open(export_file, 'w') as f:
                    result = subprocess.run(
                        cmd,
                        stdout=f,
                        stderr=subprocess.PIPE,
                        text=True,
                        timeout=300  # 5 minutes timeout
                    )
                
                if result.returncode == 0:
                    # Validate export file
                    if export_file.exists() and export_file.stat().st_size > 0:
                        logger.info(f"Table exported successfully: {table_name} -> {export_file}")
                        return str(export_file)
                    else:
                        logger.warning(f"Export file invalid: {export_file}")
                
                logger.warning(f"Export table {table_name} attempt {attempt + 1} failed: {result.stderr}")
                
            except subprocess.TimeoutExpired:
                logger.error(f"Export table {table_name} timeout")
            except Exception as e:
                logger.error(f"Export table {table_name} attempt {attempt + 1} error: {str(e)}")
            
            if attempt < retry_config['max_retries'] - 1:
                logger.info(f"Retrying export of {table_name} in {retry_config['retry_delay']} seconds...")
                time.sleep(retry_config['retry_delay'])
                # Clean up potentially partial files
                if export_file.exists():
                    export_file.unlink()
        
        logger.error(f"All {retry_config['max_retries']} attempts to export table {table_name} failed")
        return None
    
    def get_export_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get export file information"""
        file_path = Path(file_path)
        if not file_path.exists():
            return {}
        
        stat = file_path.stat()
        return {
            'path': str(file_path),
            'size_bytes': stat.st_size,
            'size_mb': round(stat.st_size / (1024 * 1024), 2),
            'created_time': stat.st_ctime,
            'modified_time': stat.st_mtime,
            'exists': True
        }
    
    def cleanup_export_file(self, file_path: str) -> bool:
        """Clean up export file"""
        try:
            file_path = Path(file_path)
            if file_path.exists():
                file_path.unlink()
                self.logger.debug(f"Deleted export file: {file_path}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to delete export file {file_path}: {e}")
        
        return False


class DataImporter:
    """Data Importer"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def import_table(self, target_config: Dict[str, Any], import_file: str, 
                    table_name: str, retry_config: Dict[str, Any], 
                    logger: logging.Logger) -> bool:
        """Import table"""
        for attempt in range(retry_config['max_retries']):
            try:
                # Check if mysql client exists
                mysql_path = shutil.which("mysql")
                if not mysql_path:
                    logger.error("mysql client not found")
                    return False
                
                # Check if import file exists
                if not os.path.exists(import_file):
                    logger.error(f"Import file not found: {import_file}")
                    return False
                
                cmd = [
                    mysql_path,
                    "--local-infile",
                    f"--host={target_config['host']}",
                    f"--port={target_config['port']}",
                    f"--user={target_config['user']}",
                    f"--password={target_config['password']}",
                    target_config['database'],
                    "-e", f"source {import_file}"
                ]
                
                result = subprocess.run(
                    cmd, 
                    capture_output=True, 
                    text=True,
                    timeout=600  # 10 minutes timeout
                )
                
                if result.returncode == 0:
                    logger.info(f"Table imported successfully: {table_name}")
                    return True
                
                logger.warning(f"Import table {table_name} attempt {attempt + 1} failed: {result.stderr}")
                
            except subprocess.TimeoutExpired:
                logger.error(f"Import table {table_name} timeout")
            except Exception as e:
                logger.error(f"Import table {table_name} attempt {attempt + 1} error: {str(e)}")
            
            if attempt < retry_config['max_retries'] - 1:
                logger.info(f"Retrying import of {table_name} in {retry_config['retry_delay']} seconds...")
                time.sleep(retry_config['retry_delay'])
        
        logger.error(f"All {retry_config['max_retries']} attempts to import table {table_name} failed")
        return False
    
    def validate_import(self, target_config: Dict[str, Any], table_name: str, 
                       logger: logging.Logger) -> bool:
        """Validate import result"""
        try:
            # Here you can add validation logic, such as checking if table exists, data row count, etc.
            # For now, return True
            return True
        except Exception as e:
            try:
                logger.error(f"Failed to validate import result: {e}")
            except Exception:
                # If logger itself fails, we can't log the error
                pass
            return False


class SyncEngine:
    """Synchronization Engine Main Class"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        self.config = config
        self.logger = logger
        
        # Get temp directory with fallback
        temp_dir = config.get('paths', {}).get('temp_dir', '/tmp/sync_temp')
        self.exporter = DataExporter(temp_dir)
        self.importer = DataImporter()
        
        # Synchronization statistics
        self.stats = {
            'total_tasks': 0,
            'completed_tasks': 0,
            'successful_tasks': 0,
            'failed_tasks': 0,
            'start_time': None,
            'end_time': None
        }
        
        # Task queue
        self.task_queue: List[SyncTask] = []
        self.completed_tasks: List[SyncResult] = []
        
        # Thread lock
        self.lock = threading.Lock()
    
    def add_sync_task(self, source_db: str, target_db: str, table_name: str, 
                      priority: int = 0) -> SyncTask:
        """Add synchronization task"""
        task = SyncTask(
            source_db=source_db,
            target_db=target_db,
            table_name=table_name,
            priority=priority
        )
        
        with self.lock:
            self.task_queue.append(task)
            self.task_queue.sort(key=lambda x: x.priority, reverse=True)
            self.stats['total_tasks'] += 1
        
        self.logger.debug(f"Added synchronization task: {table_name} (priority: {priority})")
        return task
    
    def _execute_sync_task(self, task: SyncTask) -> SyncResult:
        """Execute single synchronization task"""
        start_time = time.time()
        result = SyncResult(
            task=task,
            success=False,
            start_time=start_time,
            end_time=0,
            error_message=None
        )
        
        try:
            self.logger.info(f"Starting table synchronization: {task.table_name}")
            
            # Export table
            export_file = self.exporter.export_table(
                self.config['database']['source'],
                task.table_name,
                self.config['retry'],
                self.logger
            )
            
            if not export_file:
                result.error_message = "Export failed"
                return result
            
            # Record export file information
            result.exported_file = export_file
            file_info = self.exporter.get_export_file_info(export_file)
            result.file_size = file_info.get('size_bytes', 0)
            
            # Import table
            import_success = self.importer.import_table(
                self.config['database']['target'],
                export_file,
                task.table_name,
                self.config['retry'],
                self.logger
            )
            
            if not import_success:
                result.error_message = "Import failed"
                return result
            
            # Verify synchronization by checking row counts
            if not self._verify_sync_success(task):
                result.error_message = "Row count verification failed"
                return result
            
            # Task successful
            result.success = True
            self.logger.info(f"Table {task.table_name} synchronized successfully")
            
        except Exception as e:
            result.error_message = str(e)
            self.logger.error(f"Exception occurred while synchronizing table {task.table_name}: {e}")
        
        finally:
            result.end_time = time.time()
            
            # Clean up export file
            if result.exported_file:
                self.exporter.cleanup_export_file(result.exported_file)
            
            # Update statistics
            with self.lock:
                self.stats['completed_tasks'] += 1
                if result.success:
                    self.stats['successful_tasks'] += 1
                else:
                    self.stats['failed_tasks'] += 1
        
        return result
    
    def run_sync_sequential(self) -> bool:
        """Execute synchronization tasks sequentially"""
        self.logger.info("Starting sequential synchronization execution...")
        self.stats['start_time'] = time.time()
        
        try:
            while self.task_queue:
                task = self.task_queue.pop(0)
                result = self._execute_sync_task(task)
                self.completed_tasks.append(result)
                
                if not result.success:
                    self.logger.warning(f"Task failed: {task.table_name} - {result.error_message}")
        
        except Exception as e:
            self.logger.error(f"Exception occurred during synchronization execution: {e}")
            return False
        
        finally:
            self.stats['end_time'] = time.time()
            self._log_sync_summary()
        
        return self.stats['failed_tasks'] == 0
    
    def run_sync_parallel(self, max_workers: int = 3) -> bool:
        """Execute synchronization tasks in parallel"""
        self.logger.info(f"Starting parallel synchronization execution (max workers: {max_workers})...")
        self.stats['start_time'] = time.time()
        
        try:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit all tasks
                future_to_task = {
                    executor.submit(self._execute_sync_task, task): task 
                    for task in self.task_queue
                }
                
                # Collect results
                for future in as_completed(future_to_task):
                    result = future.result()
                    self.completed_tasks.append(result)
                    
                    if not result.success:
                        self.logger.warning(f"Task failed: {result.task.table_name} - {result.error_message}")
            
            # Clear task queue
            self.task_queue.clear()
            
        except Exception as e:
            self.logger.error(f"Exception occurred during parallel synchronization execution: {e}")
            return False
        
        finally:
            self.stats['end_time'] = time.time()
            self._log_sync_summary()
        
        return self.stats['failed_tasks'] == 0
    
    def _log_sync_summary(self):
        """Log synchronization summary"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        summary = f"""
Synchronization execution completed!
Total tasks: {self.stats['total_tasks']}
Successful tasks: {self.stats['successful_tasks']}
Failed tasks: {self.stats['failed_tasks']}
Execution time: {duration:.2f} seconds
Average per task: {duration/self.stats['total_tasks']:.2f} seconds
"""
        self.logger.info(summary)
    
    def get_sync_stats(self) -> Dict[str, Any]:
        """Get synchronization statistics"""
        current_time = time.time()
        duration = 0
        
        if self.stats['start_time']:
            if self.stats['end_time']:
                duration = self.stats['end_time'] - self.stats['start_time']
            else:
                duration = current_time - self.stats['start_time']
        
        return {
            **self.stats,
            'current_duration': duration,
            'remaining_tasks': len(self.task_queue),
            'success_rate': (self.stats['successful_tasks'] / max(self.stats['total_tasks'], 1)) * 100
        }
    
    def get_failed_tasks(self) -> List[SyncResult]:
        """Get failed tasks"""
        return [task for task in self.completed_tasks if not task.success]
    
    def retry_failed_tasks(self) -> bool:
        """Retry failed tasks"""
        failed_tasks = self.get_failed_tasks()
        if not failed_tasks:
            self.logger.info("No failed tasks to retry")
            return True
        
        self.logger.info(f"Starting retry of {len(failed_tasks)} failed tasks...")
        
        # Re-add failed tasks to queue
        for result in failed_tasks:
            task = result.task
            task.retry_count += 1
            if task.retry_count <= task.max_retries:
                self.add_sync_task(task.source_db, task.target_db, task.table_name, task.priority)
        
        # Clear completed tasks list
        self.completed_tasks.clear()
        
        # Re-execute synchronization
        return self.run_sync_sequential()
    
    def _verify_sync_success(self, task: SyncTask) -> bool:
        """Verify synchronization success by checking row counts"""
        try:
            # Get source database connection
            source_config = self.config['database']['source']
            target_config = self.config['database']['target']
            
            # Connect to source database to get row count
            source_conn = pymysql.connect(**source_config)
            target_conn = pymysql.connect(**target_config)
            
            try:
                with source_conn.cursor() as source_cursor:
                    source_cursor.execute(f"SELECT COUNT(*) FROM {task.table_name}")
                    source_count = source_cursor.fetchone()[0]
                
                with target_conn.cursor() as target_cursor:
                    target_cursor.execute(f"SELECT COUNT(*) FROM {task.table_name}")
                    target_count = target_cursor.fetchone()[0]
                
                # Compare row counts
                if source_count == target_count:
                    self.logger.info(f"Row count verification passed for {task.table_name}: {source_count} rows")
                    return True
                else:
                    self.logger.error(f"Row count mismatch for {task.table_name}: source={source_count}, target={target_count}")
                    return False
                    
            finally:
                source_conn.close()
                target_conn.close()
                
        except Exception as e:
            self.logger.error(f"Failed to verify synchronization for {task.table_name}: {e}")
            return False
