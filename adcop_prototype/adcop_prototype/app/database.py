import sqlite3

from .config import settings


def initialize_database():
    connection = sqlite3.connect(settings.database_path, check_same_thread=False)
    connection.execute("CREATE TABLE IF NOT EXISTS state(phone TEXT PRIMARY KEY, js TEXT)")
    connection.execute("CREATE TABLE IF NOT EXISTS log(ts REAL, phone TEXT, item TEXT, answer INT, correct INT)")
    connection.commit()
    return connection


DB = initialize_database()
