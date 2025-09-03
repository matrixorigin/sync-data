#!/usr/bin/env python3
"""
MySQL Database Synchronization Tool - Main Entry Point

This is the main entry point for the MySQL database synchronization tool.
It provides a command-line interface for synchronizing data between MySQL databases.
"""

import sys
import os

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from sync_data.main import main

if __name__ == "__main__":
    main()
