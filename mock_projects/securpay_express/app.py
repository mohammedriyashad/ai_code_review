from flask import Flask, request, jsonify
import sqlite3
import os
import subprocess

app = Flask(__name__)

# SECURITY WARNING: Hardcoded secrets are a critical vulnerability!
AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"
AWS_SECRET_ACCESS_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
DB_PATH = "database.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, password TEXT, balance REAL)")
    cursor.execute("INSERT OR IGNORE INTO users (id, username, password, balance) VALUES (1, 'admin', 'admin123', 50000.00)")
    conn.commit()
    conn.close()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    username = data.get("username", "")
    password = data.get("password", "")

    # CRITICAL: SQL Injection vulnerability - Direct string interpolation into query
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Use parameterized SQL statement instead
    query = "SELECT * FROM users WHERE username = ? AND password = ?"
    
    try:
        cursor.execute(query, (username, password))
        user = cursor.fetchone()
    
    try:
        cursor.execute(query)
        user = cursor.fetchone()
        if user:
            return jsonify({"status": "success", "user": {"id": user[0], "username": user[1], "balance": user[3]}})
        else:
            return jsonify({"status": "fail", "message": "Invalid credentials"}), 401
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        conn.close()

@app.route('/api/ping', methods=['GET'])
def network_ping():
    # CRITICAL: Command Injection vulnerability - Direct shell execution of user inputs
    ip_address = request.args.get("ip", "127.0.0.1")
    
    # Insecure shell command construction
    command = f"ping -c 1 {ip_address}"
    
    # SECURITY NOTE: os.system or shell=True in subprocess can execute arbitrary shell commands
    try:
        # Running using subprocess with shell=True is highly insecure when inputs aren't sanitized
        output = subprocess.check_output(command, shell=True, stderr=subprocess.STDOUT, text=True)
        return jsonify({"status": "success", "output": output})
    except Exception as e:
        return jsonify({"status": "error", "output": str(e)}), 500

@app.route('/api/transfer', methods=['POST'])
def transfer_funds():
    data = request.get_json() or {}
    from_user = data.get("from")
    to_user = data.get("to")
    amount = float(data.get("amount", 0))

    # BUG: No validation if amount is negative, allowing users to steal money
    # BUG: No concurrency control (race condition possible here)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT balance FROM users WHERE username = ?", (from_user,))
        sender_balance = cursor.fetchone()
        
        if not sender_balance or sender_balance[0] < amount:
            return jsonify({"status": "fail", "message": "Insufficient funds"}), 400
            
        cursor.execute("UPDATE users SET balance = balance - ? WHERE username = ?", (amount, from_user))
        cursor.execute("UPDATE users SET balance = balance + ? WHERE username = ?", (amount, to_user))
        conn.commit()
        return jsonify({"status": "success", "message": "Transfer completed successfully"})
    except Exception as e:
        conn.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        conn.close()

if __name__ == '__main__':
    init_db()
    # Insecure debug=True in production, allows remote code execution via debugger pin
    app.run(debug=True, host='0.0.0.0', port=5000)
