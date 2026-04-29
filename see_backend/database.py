import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'results.db')

def init_db():
    """Initializes the SQLite database and creates the results table."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol_number TEXT NOT NULL,
            dob TEXT NOT NULL,
            name TEXT,
            school TEXT,
            subjects_json TEXT,
            gpa TEXT,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(symbol_number, dob)
        )
    ''')
    conn.commit()
    conn.close()

def get_cached_result(symbol_number, dob):
    """Checks if a result is already cached in the database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM results WHERE symbol_number = ? AND dob = ?",
        (symbol_number, dob)
    )
    row = cursor.fetchone()
    conn.close()

    if row:
        result_dict = dict(row)
        result_dict['subjects'] = json.loads(result_dict['subjects_json'])
        del result_dict['subjects_json']
        return result_dict
    return None

def save_result(data):
    """Saves a newly scraped result to the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT OR REPLACE INTO results 
            (symbol_number, dob, name, school, subjects_json, gpa, result)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['symbol_number'],
            data['dob'],
            data['name'],
            data['school'],
            json.dumps(data['subjects']),
            data['gpa'],
            data['result']
        ))
        conn.commit()
    except sqlite3.Error as e:
        print(f"Database error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
