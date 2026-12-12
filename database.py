import sqlite3

DB_NAME = "bot.db"


def get_connection():
    return sqlite3.connect(DB_NAME)


def init_db():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL DEFAULT 100
        )
    """)

    connection.commit()
    connection.close()


def create_user(user_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, balance) VALUES (?, 100)",
        (user_id,)
    )

    connection.commit()
    connection.close()


def get_balance(user_id):
    create_user(user_id)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT balance FROM users WHERE user_id = ?",
        (user_id,)
    )

    result = cursor.fetchone()
    connection.close()

    return result[0]


def change_balance(user_id, amount):
    create_user(user_id)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "UPDATE users SET balance = balance + ? WHERE user_id = ?",
        (amount, user_id)
    )

    connection.commit()
    connection.close()
