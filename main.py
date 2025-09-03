#!/usr/bin/env python3
"""
MySQL Database Synchronization Tool - Main Entry Point

This is the main entry point for the MySQL database synchronization tool.
It provides a command-line interface for synchronizing data between MySQL databases.
"""

import sys
import os

# Add src directory to Python path
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, 'src'))

from src.sync_data.main import main

if __name__ == "__main__":
    main()
