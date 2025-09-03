#!/usr/bin/env python3
"""
Test runner script for the database synchronization project
"""

import unittest
import sys
import os

# Set global test environment variables before importing any modules
os.environ['AUTOMATED_TESTING'] = 'true'
os.environ['PYTHONUNBUFFERED'] = '1'

# Add the project root directory to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

def cleanup_after_tests():
    """Clean up test directories after tests complete"""
    try:
        from tests.conftest import cleanup_test_directories
        print("\n🧹 Cleaning up test directories...")
        cleanup_test_directories()
        print("✅ Test directories cleaned up")
    except Exception as e:
        print(f"⚠️  Warning: Failed to cleanup test directories: {e}")

def run_all_tests():
    """Run all test cases"""
    # Discover and run all tests from the tests directory
    loader = unittest.TestLoader()
    tests_dir = os.path.join(project_root, 'tests')
    suite = loader.discover(tests_dir, pattern='test_*.py')
    
    # Create test runner
    runner = unittest.TextTestRunner(verbosity=2)
    
    # Run tests
    result = runner.run(suite)
    
    # Clean up after tests
    cleanup_after_tests()
    
    # Return exit code
    return 0 if result.wasSuccessful() else 1

def run_specific_test(test_file):
    """Run tests from a specific test file"""
    if not test_file.endswith('.py'):
        test_file += '.py'
    
    tests_dir = os.path.join(project_root, 'tests')
    test_file_path = os.path.join(tests_dir, test_file)
    
    if not os.path.exists(test_file_path):
        print(f"Error: Test file {test_file_path} not found")
        return 1
    
    # Import and run specific test file
    loader = unittest.TestLoader()
    suite = loader.discover(tests_dir, pattern=test_file)
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Clean up after tests
    cleanup_after_tests()
    
    return 0 if result.wasSuccessful() else 1

def main():
    """Main function"""
    if len(sys.argv) > 1:
        test_file = sys.argv[1]
        print(f"Running tests from: {test_file}")
        exit_code = run_specific_test(test_file)
    else:
        print("Running all tests...")
        exit_code = run_all_tests()
    
    if exit_code == 0:
        print("\n🎉 All tests passed successfully!")
    else:
        print("\n❌ Some tests failed!")
    
    sys.exit(exit_code)

if __name__ == '__main__':
    main()
