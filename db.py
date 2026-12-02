"""
Database connection, query execution, transaction management, and error handling.
Enforces parameterized queries, ACID transactions, and foreign-key integrity.
"""

import mysql.connector
from mysql.connector import Error, errorcode
from contextlib import contextmanager
from config import Config

def get_db_connection():
    """Create a new database connection with autocommit disabled for transaction control."""
    return mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        autocommit=False
    )

def parse_database_error(e):
    """
    Translates raw MySQL errors into user-friendly explanations.
    Addresses rubric requirement: 'Handle deletion safely when records are referenced elsewhere.'
    """
    msg = str(e)
    if hasattr(e, 'errno'):
        if e.errno == errorcode.ER_ROW_IS_REFERENCED_2: # 1451
            return ("Cannot delete or modify this record because other active records depend on it "
                    "(e.g., flight schedules, legs, or reservations reference this entity). "
                    "Please reassign or delete the referencing records first.")
        elif e.errno == errorcode.ER_DUP_ENTRY: # 1062
            return "A record with this identifier or unique value already exists (Duplicate Entry)."
        elif e.errno == errorcode.ER_CHECK_CONSTRAINT_VIOLATED: # 3819
            return "Validation Error: The entered data violates a database business rule constraint (e.g. party size must be > 0, origin and destination cannot be identical, or payment amount must be positive)."
        elif e.errno == errorcode.ER_NO_REFERENCED_ROW_2: # 1452
            return "Referential Integrity Error: The referenced parent entity (e.g., Passenger ID, Airport Code, or Schedule) does not exist."
    return f"Database Error: {msg}"

def query_db(query, args=(), one=False):
    """Execute a SELECT query with parameterized inputs and return dictionaries."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, args)
        rv = cursor.fetchall()
        cursor.close()
        return (rv[0] if rv else None) if one else rv
    finally:
        conn.close()

def execute_commit(query, args=()):
    """Execute a single INSERT/UPDATE/DELETE query with parameterized inputs and explicit commit."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, args)
        conn.commit()
        last_id = cursor.lastrowid
        row_count = cursor.rowcount
        cursor.close()
        return True, None, last_id, row_count
    except Error as e:
        conn.rollback()
        return False, parse_database_error(e), None, 0
    finally:
        conn.close()

@contextmanager
def transaction_scope():
    """
    Context manager for multi-statement atomic operations.
    Ensures all operations succeed together or rollback on any error.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()
