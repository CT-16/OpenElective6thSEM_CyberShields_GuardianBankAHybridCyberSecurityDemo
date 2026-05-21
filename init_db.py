import sqlite3

conn = sqlite3.connect('bank.db')
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    name TEXT,
    branch TEXT,
    account_holder TEXT,
    location TEXT,
    ifsc TEXT,
    balance REAL DEFAULT 5000.0
)''')

c.execute('''CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_user TEXT,
    to_user TEXT,
    amount REAL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
)''')

# Sample users (plaintext for vulnerability demo)
sample_users = [
    ('alice', 'alice123', 'Alice Johnson', 'Main Branch', 'Alice Johnson', 'New York', 'SBIN0001234', 5000),
    ('bob', 'bob123', 'Bob Smith', 'Downtown Branch', 'Bob Smith', 'Los Angeles', 'SBIN0005678', 7500),
    ('charlie', 'charlie123', 'Charlie Brown', 'Uptown Branch', 'Charlie Brown', 'Chicago', 'SBIN0009012', 3200)
]

for u in sample_users:
    try:
        c.execute('''INSERT INTO users 
                     (username, password, name, branch, account_holder, location, ifsc, balance)
                     VALUES (?,?,?,?,?,?,?,?)''', u)
    except sqlite3.IntegrityError:
        pass

conn.commit()
conn.close()
print("Database created with sample users.")