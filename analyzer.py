import os
import json
import re
import google.generativeai as genai
from config import config

# System prompt defining the AI reviewer persona and structured JSON output format
SYSTEM_PROMPT = """You are a senior principal security engineer and elite software architect.
Your task is to conduct an automated code review on the provided file or diff patch.
Analyze the code for:
1. Critical bugs and logic errors.
2. Security vulnerabilities (e.g. OWASP Top 10, SQL injection, hardcoded credentials, command injection, path traversal).
3. Performance bottlenecks, resource leaks, memory leaks, and blocking synchronous calls.
4. Code smells, readability, and stylistic consistency (e.g. PEP 8, JS conventions).

You MUST output a valid JSON list of issues. Do not include any explanations before or after the JSON block. Do not wrap the response in any markdown code block other than a single raw JSON array.

Each item in the JSON array must follow this exact schema:
{
  "file_path": "string (the path of the analyzed file)",
  "line_number": "integer (the specific 1-indexed line number where the issue starts or is most relevant)",
  "severity": "string ('critical' for severe security/bugs, 'warning' for medium risks/leaks, 'info' for style/optimizations)",
  "category": "string ('security', 'bug', 'performance', or 'style')",
  "title": "string (short, highly descriptive title of 4-8 words)",
  "description": "string (clear explanation of why this code is problematic, what the consequences are, and how the suggested fix addresses it)",
  "original_code": "string (the exact original line or block of code containing the issue)",
  "suggested_code": "string (the exact suggested replacement code block to fix the issue)"
}

Be fair, constructive, and highly technical. If the code has no issues, return an empty array `[]`.
"""

# High-fidelity mock reviews for our mock projects, used as offline fallback
MOCK_REVIEWS = {
    "securpay_express": [
        {
            "file_path": "app.py",
            "line_number": 8,
            "severity": "critical",
            "category": "security",
            "title": "Hardcoded AWS Access Credentials Leak",
            "description": "AWS access keys (Access Key ID and Secret Access Key) are hardcoded directly into the script. This poses an extreme security risk as these credentials can easily be leaked through public version control, leading to unauthorized access and potential cloud infrastructure compromise. Always load credentials from secure environment variables or utilize a secrets manager.",
            "original_code": "AWS_ACCESS_KEY_ID = \"AKIAIOSFODNN7EXAMPLE\"\nAWS_SECRET_ACCESS_KEY = \"wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\"",
            "suggested_code": "import os\n\nAWS_ACCESS_KEY_ID = os.getenv(\"AWS_ACCESS_KEY_ID\")\nAWS_SECRET_ACCESS_KEY = os.getenv(\"AWS_SECRET_ACCESS_KEY\")"
        },
        {
            "file_path": "app.py",
            "line_number": 28,
            "severity": "critical",
            "category": "security",
            "title": "SQL Injection Vulnerability in User Login",
            "description": "User inputs `username` and `password` are directly interpolated into the SQL query string without sanitization or parameter binding. This allows an attacker to bypass authentication entirely by injecting malicious SQL statements (e.g., `' OR '1'='1`). Use parameterized queries to guarantee input values are treated strictly as data and never executable code.",
            "original_code": "    query = f\"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'\"",
            "suggested_code": "    # Use parameterized SQL statement instead\n    query = \"SELECT * FROM users WHERE username = ? AND password = ?\"\n    \n    try:\n        cursor.execute(query, (username, password))\n        user = cursor.fetchone()"
        },
        {
            "file_path": "app.py",
            "line_number": 42,
            "severity": "critical",
            "category": "security",
            "title": "OS Command Injection via Unsanitized Shell Execution",
            "description": "The script uses `subprocess.check_output` with `shell=True` to execute a system command constructed via direct string interpolation of user input `ip`. A malicious actor could append a semicolon and inject arbitrary shell commands (e.g., `127.0.0.1; rm -rf /`), leading to complete host machine takeover. Sanitize inputs, split parameters into a list, and avoid `shell=True` entirely.",
            "original_code": "    # Insecure shell command construction\n    command = f\"ping -c 1 {ip_address}\"\n    \n    # SECURITY NOTE: os.system or shell=True in subprocess can execute arbitrary shell commands\n    try:\n        # Running using subprocess with shell=True is highly insecure when inputs aren't sanitized\n        output = subprocess.check_output(command, shell=True, stderr=subprocess.STDOUT, text=True)",
            "suggested_code": "    # Execute as a parameter list without shell=True to prevent command injection\n    import shlex\n    \n    # Validate and sanitize IP address before usage\n    # e.g., using socket.inet_aton or standard regex checks\n    \n    try:\n        # No shell=True. The command and parameters are passed as a list\n        output = subprocess.check_output([\"ping\", \"-c\", \"1\", ip_address], stderr=subprocess.STDOUT, text=True)"
        },
        {
            "file_path": "app.py",
            "line_number": 61,
            "severity": "warning",
            "category": "bug",
            "title": "Missing Transaction Amount Validation",
            "description": "The endpoint does not validate if `amount` is a positive value. A malicious user could input a negative amount, which would subtract the amount from the recipient and ADD it to the sender's own balance, effectively allowing them to steal funds. Always enforce strictly positive transfer limits.",
            "original_code": "    amount = float(data.get(\"amount\", 0))\n\n    # BUG: No validation if amount is negative, allowing users to steal money\n    # BUG: No concurrency control (race condition possible here)",
            "suggested_code": "    amount = float(data.get(\"amount\", 0))\n    if amount <= 0:\n        return jsonify({\"status\": \"fail\", \"message\": \"Transfer amount must be greater than zero\"}), 400"
        },
        {
            "file_path": "app.py",
            "line_number": 88,
            "severity": "warning",
            "category": "security",
            "title": "Insecure Production Execution Mode",
            "description": "Flask is started with `debug=True` and bound to `0.0.0.0` (all network interfaces). Enabling debug mode in production exposes a web-based debugger console that allows remote code execution (RCE) via custom payloads. Bound to `0.0.0.0` makes it publicly accessible. Disable debugging in production and use a robust WSGI server like Gunicorn.",
            "original_code": "    # Insecure debug=True in production, allows remote code execution via debugger pin\n    app.run(debug=True, host='0.0.0.0', port=5000)",
            "suggested_code": "    # Read from environment variables, defaults debug=False in production\n    debug_mode = os.getenv(\"FLASK_DEBUG\", \"False\").lower() == \"true\"\n    app.run(debug=debug_mode, host='127.0.0.1', port=5000)"
        }
    ],
    "dashboard_optimizer": [
        {
            "file_path": "Dashboard.js",
            "line_number": 13,
            "severity": "critical",
            "category": "performance",
            "title": "Infinite Component Rendering Loop",
            "description": "The `useEffect` hook triggers a network fetch which updates the `data` state. However, because the hook has **no dependency array**, it runs on *every single render*. Updating state triggers a re-render, which runs the hook again, establishing a rapid, infinite loop of API requests and CPU locking that crashes the tab and floods the server. Add a dependency array with `userId`.",
            "original_code": "  useEffect(() => {\n    fetch(`/api/dashboard-items?user=${userId}`)\n      .then(res => res.json())\n      .then(result => {\n        setData(result);\n        setLoading(false);\n      });\n  }); // <-- Missing dependency array [userId] causes infinite updates if state updates occur!",
            "suggested_code": "  useEffect(() => {\n    setLoading(true);\n    fetch(`/api/dashboard-items?user=${userId}`)\n      .then(res => res.json())\n      .then(result => {\n        setData(result);\n        setLoading(false);\n      });\n  }, [userId]); // Executed only when userId changes"
        },
        {
            "file_path": "Dashboard.js",
            "line_number": 23,
            "severity": "critical",
            "category": "performance",
            "title": "Severe Memory Leak due to Uncleaned Timer Interval",
            "description": "The `useEffect` registers a network polling loop via `setInterval` but fails to provide a **cleanup return function**. When the component updates or unmounts, the interval continues running in the background. Moreover, each time `userId` changes, a NEW interval is registered without destroying the old one, leading to memory accumulation, background thread leaks, and redundant API calls. Return `clearInterval`.",
            "original_code": "  useEffect(() => {\n    const intervalId = setInterval(() => {\n      fetch('/api/system-health')\n        .then(res => res.json())\n        .then(stats => {\n          setSystemStats(stats);\n        });\n    }, 1000);\n    \n    // Missing: return () => clearInterval(intervalId);\n  }, [userId]);",
            "suggested_code": "  useEffect(() => {\n    const intervalId = setInterval(() => {\n      fetch('/api/system-health')\n        .then(res => res.json())\n        .then(stats => {\n          setSystemStats(stats);\n        })\n        .catch(err => console.error(\"Polling error:\", err));\n    }, 2000);\n    \n    // Properly clear interval when component unmounts or userId changes\n    return () => clearInterval(intervalId);\n  }, [userId]);"
        },
        {
            "file_path": "Dashboard.js",
            "line_number": 34,
            "severity": "warning",
            "category": "performance",
            "title": "Un-memoized Costly Sorting Computation in Render Path",
            "description": "The `processLargeDataset` function performs an O(N log N) sorting operation nested inside an arbitrary outer loop. Because this function is invoked directly in the component's render path, it executes on *every single render*—including whenever the user types into the search box! This causes noticeable keypress lag and UI stuttering. Wrap the computation in `useMemo` so it recalculates only when `data` or `searchTerm` changes.",
            "original_code": "  // Executed on every render instead of useMemo\n  const filteredData = processLargeDataset(data);",
            "suggested_code": "  // Memoize heavy calculations to preserve rendering speed\n  const filteredData = useMemo(() => {\n    return processLargeDataset(data);\n  }, [data, searchTerm]);"
        }
    ],
    "order_api": [
        {
            "file_path": "main.py",
            "line_number": 9,
            "severity": "warning",
            "category": "bug",
            "title": "Unprotected Concurrent Shared State (Race Condition)",
            "description": "The `active_orders` global dictionary is mutated and read in an async environment without a lock (`asyncio.Lock`) or mutex. Since async handlers yield control during await operations, concurrent requests can read stale keys, modify active structures, or raise key errors, causing inconsistent states. Enforce an asyncio Lock or migrate state tracking to Redis or database transactions.",
            "original_code": "active_orders = {}\n\ndef get_db_connection():\n    # RESOURCE LEAK: Connections are opened on every request but never closed/returned to a pool!\n    # Over time, the SQLite database locks up or runs out of file descriptors.\n    conn = sqlite3.connect(\"orders.db\", check_same_thread=False)\n    conn.execute(\"CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, item TEXT, qty INTEGER)\")\n    return conn",
            "suggested_code": "import asyncio\n\nactive_orders = {}\n# Lock to synchronize concurrent dictionary access\nactive_orders_lock = asyncio.Lock()\n\n# Better: Use SQL database state rather than dynamic memory dictionaries for persistence"
        },
        {
            "file_path": "main.py",
            "line_number": 13,
            "severity": "critical",
            "category": "performance",
            "title": "Database Connection Leak Leading to Pool Exhaustion",
            "description": "SQLite database connections are initialized inside `get_db_connection` and retrieved in every API endpoint, but are **never closed** (no `conn.close()`). Each active web call spawns and leaks a file handle. Under high traffic, this will exhaust system file descriptors and database thread pools, crashing the application with 'database is locked' errors. Use a context manager, a robust pooler (like SQLAlchemy), or explicit `try...finally` blocks to close connections.",
            "original_code": "def get_db_connection():\n    # RESOURCE LEAK: Connections are opened on every request but never closed/returned to a pool!\n    # Over time, the SQLite database locks up or runs out of file descriptors.\n    conn = sqlite3.connect(\"orders.db\", check_same_thread=False)\n    conn.execute(\"CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, item TEXT, qty INTEGER)\")\n    return conn",
            "suggested_code": "from contextlib import contextmanager\n\n@contextmanager\ndef get_db_connection():\n    conn = sqlite3.connect(\"orders.db\", check_same_thread=False)\n    conn.execute(\"CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, item TEXT, qty INTEGER)\")\n    try:\n        yield conn\n    finally:\n        conn.close()"
        },
        {
            "file_path": "main.py",
            "line_number": 38,
            "severity": "critical",
            "category": "performance",
            "title": "Blocking Synchronous I/O Inside Async API Handler",
            "description": "Calling blocking synchronous operations like standard `open()` loops and `time.sleep()` inside an `async def` route halts the **entire event loop**. Since FastAPI relies on a single-threaded loop to schedule concurrent traffic, this blocks ALL other users from connecting or getting responses during this duration. Use `async with aiofiles.open()` for files, `await asyncio.sleep()` for timers, or define this route as a standard sync `def` which runs in a thread pool.",
            "original_code": "@app.get(\"/orders/report\")\nasync def generate_order_report():\n    # 2. CRITICAL PERFORMANCE BOTTLENECK: Blocking synchronous I/O in async context\n    # Placing synchronous time.sleep() or heavy file reading directly in async def blocks\n    # the entire single-threaded event loop, freezing the server for all other incoming users!\n    \n    start_time = time.time()\n    \n    # Inefficient synchronous file read (blocks the event loop!)\n    # Should use a threadpool or anyio to execute blocking operations in a worker thread.\n    with open(\"orders_log.txt\", \"w\") as f:\n        for i in range(100000):\n            f.write(f\"Order log line index {i}\\n\")\n            \n    # Blocking sleep - blocks the whole event loop\n    time.sleep(1.5)",
            "suggested_code": "# Define as a synchronous route (def) to let FastAPI automatically run it in a worker threadpool\n@app.get(\"/orders/report\")\ndef generate_order_report():\n    start_time = time.time()\n    \n    with open(\"orders_log.txt\", \"w\") as f:\n        for i in range(100000):\n            f.write(f\"Order log line index {i}\\n\")\n            \n    # Standard blocking sleep is fine when run in a threadpool\n    time.sleep(1.5)\n    \n    duration = time.time() - start_time\n    return {\n        \"status\": \"success\",\n        \"processed_lines\": 100000,\n        \"event_loop_blocked_seconds\": duration\n    }"
        }
    ]
}

def analyze_code_with_gemini(file_name: str, code_content: str, is_diff: bool = False) -> list:
    """
    Sends the code/diff to the Gemini API for analysis, returning a structured JSON list of issues.
    """
    api_key = config.gemini_api_key
    if not api_key:
        # Check if there is an environment variable or fallback to mock
        api_key = os.getenv("GEMINI_API_KEY", "")
        
    if not api_key:
        print("[WARNING] GEMINI_API_KEY is not configured. Falling back to mock review dataset.")
        return get_mock_review(file_name)
        
    try:
        # Configure GenAI SDK
        genai.configure(api_key=api_key)
        
        # Initialize Gemini 1.5 Flash (highly responsive, perfect for fast code reviews)
        model = genai.GenerativeModel(
            model_name=config.default_model,
            system_instruction=SYSTEM_PROMPT
        )
        
        # Assemble analysis prompt
        item_type = "unified diff patch" if is_diff else "source code file"
        prompt = f"Analyze the following {item_type} named '{file_name}':\n\n```\n{code_content}\n```"
        
        # Request generation
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        
        raw_text = response.text.strip()
        
        # Strip markdown tags if Gemini wrapped it despite config
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:-3].strip()
        elif raw_text.startswith("```"):
            raw_text = raw_text[3:-3].strip()
            
        # Parse JSON
        issues = json.loads(raw_text)
        
        # Sanitize output structures
        if not isinstance(issues, list):
            if isinstance(issues, dict) and "issues" in issues:
                issues = issues["issues"]
            else:
                issues = []
                
        return issues
        
    except Exception as e:
        print(f"[ERROR] Gemini API call failed: {str(e)}. Utilizing mock fallbacks if available.")
        return get_mock_review(file_name)

def get_mock_review(file_name: str) -> list:
    """
    Retrieves high-fidelity pre-compiled review cards based on the file name.
    """
    lower_name = file_name.lower()
    if "securpay" in lower_name or "securpay_express" in lower_name or "app.py" == lower_name:
        return MOCK_REVIEWS["securpay_express"]
    elif "dashboard" in lower_name or "dashboard.js" == lower_name:
        return MOCK_REVIEWS["dashboard_optimizer"]
    elif "order" in lower_name or "order_api" in lower_name or "order_api/main.py" in lower_name:
        return MOCK_REVIEWS["order_api"]
    return [
        {
            "file_path": file_name,
            "line_number": 1,
            "severity": "info",
            "category": "style",
            "title": "Welcome to AI Code Reviewer Sandbox",
            "description": "Your code was analyzed successfully! (This is a generic review card because the active file does not match a packaged sandbox project and no Gemini API Key is active). Configure your Gemini API Key in Settings to get real-time, bespoke reviews on any file or diff instantly!",
            "original_code": "No API Key configured.",
            "suggested_code": "# Configure your GEMINI_API_KEY in the Settings tab to run real AI analysis."
        }
    ]

def parse_unified_diff(diff_text: str) -> dict:
    """
    Parses a standard unified diff patch into structured file segments.
    Returns a dictionary mapping file path -> modified lines and contents.
    """
    files_diff = {}
    current_file = None
    
    lines = diff_text.splitlines()
    for line in lines:
        if line.startswith("+++ b/"):
            current_file = line[6:]
            files_diff[current_file] = []
        elif line.startswith("+++ "):
            current_file = line[4:]
            files_diff[current_file] = []
        elif current_file and (line.startswith("+") or line.startswith("-") or line.startswith(" ")):
            if not (line.startswith("+++") or line.startswith("---")):
                files_diff[current_file].append(line)
                
    return files_diff

def run_chat_with_context(file_name: str, file_content: str, conversation_history: list, user_message: str) -> str:
    """
    Executes a chat request with Gemini, injecting context about the scanned code file and review.
    """
    api_key = config.gemini_api_key or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return "I'm in offline Sandbox mode right now. To chat with me about your code, please configure your **Gemini API Key** in the **Settings** panel!"
        
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(config.default_model)
        
        chat_prompt = f"""You are a helpful senior developer assistant review agent.
The user is asking questions about a file named '{file_name}'.
Below is the full file content for context:
---
{file_content}
---

Review the previous chat context and user's prompt, then reply constructively with precise technical advice. Include code examples when helpful.

Chat History:
"""
        for msg in conversation_history:
            chat_prompt += f"{msg['role'].capitalize()}: {msg['content']}\n"
            
        chat_prompt += f"User: {user_message}\nAssistant:"
        
        response = model.generate_content(chat_prompt)
        return response.text
    except Exception as e:
        return f"Failed to call Gemini API chat: {str(e)}"
