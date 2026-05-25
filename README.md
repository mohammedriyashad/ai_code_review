# 🤖 AI-Powered Code Review Assistant (Antigravity Code Reviewer)

An advanced, high-fidelity AI-powered code review assistant and developer operations intelligence dashboard. It automates pull request checking, directory scanning, and patch auditing—detecting logical bugs, security vulnerabilities (OWASP Top 10), performance bottlenecks (memory leaks/blocking IO), and code smells in real-time.

Built as a sleek, unified, ultra-premium Single Page Application served natively by a Python FastAPI backend, utilizing **Google Gemini 1.5 Flash** for lighting-fast principal-level engineering reviews.

##Production Hosting (Google Cloud Run): Live, secure, and accessible at https://code-review-assistant-ao2vgn3yna-uc.a.run.app.
---

## 🚀 Key Features

1. **Multi-Source Reviews**:
   - **GitHub Pull Request Audits**: Connect a repository and Pull Request number. Fetch, analyze, and (optionally) post AI reviews directly back to the pull request as inline line-by-line comments.
   - **Local Workspace Directory Scanner**: Type in a local workspace path, select file extension filters (Python, Go, JS, TS), and review the entire codebase immediately.
   - **Paste Unified Diff Patch**: Directly input a git diff patch block to verify a hotfix or feature branch before committing.
2. **Instant "Zero-Setup" Demo Sandbox**:
   - A bulletproof hackathon feature. Contains **three pre-packaged mock repositories** with deliberate programming defects (Flask SQL injection, React interval memory leaks, FastAPI async blocks).
   - Click "Start Live AI Review" to view an animated, real-time terminal scanner trace that runs analysis and instantly loads findings into the dashboard.
   - **No API key is required initially** for the mock repositories; the system features high-fidelity pre-compiled review fallbacks!
3. **Interactive Code & Diff Viewer**:
   - High-fidelity visual viewer displaying code line-by-line.
   - Beautiful **Expandable AI Annotation Cards** interleaved directly between code lines at the exact site of the violation.
   - Cards display category, severity level, technical breakdown explanation, and a before/after code replacement widget.
4. **"One-Click" Code Repair (Local Mutations)**:
   - *A major wow factor!* When running local directory scans or Sandbox reviews, clicking the **"Apply Fix"** button on an AI card will automatically edit the physical file on disk, patching the code instantly! The visual diff in the workspace immediately updates to represent the clean code.
5. **Interactive File Chat Assistant**:
   - A slide-out right panel housing a dedicated AI Developer Conversation thread.
   - Automatically maintains context of the active file and all found issues, allowing developers to ask follow-up questions like: *"Why does this interval cause a leak?"* or *"Rewrite this using parameterized queries."*
6. **Operations Intelligence Dashboard**:
   - Real-time gauge metrics representing overall workspace health scores.
   - Detailed classification breakdowns of issues (Security, Bugs, Performance, Style) and severity aggregations.

---

## 🛠️ Technology Stack

- **Backend**:
  - **FastAPI**: Asynchronous high-performance web controller serving static SPA client files and REST endpoints.
  - **Uvicorn**: Lightweight ASGI web server.
  - **Google Generative AI SDK**: Communicates with the state-of-the-art **Gemini 1.5 Flash** LLM.
- **Frontend (No-Build SPA)**:
  - **Vanilla HTML5**: Semantic structural layouts.
  - **Bespoke CSS3**: Custom dark glassmorphic UI, curated HSL tailored variables, keyframe animations, and glowing neon backdrops. No bulky packages or Tailwind dependencies.
  - **Vanilla JS**: Native reactive state management, streamed server logs integration (SSE), dynamic HTML diff compilers, and floating notification modules.

---

## 📂 Project Directory Structure

```
code_review_assistant/
│
├── main.py                    # FastAPI web server and API controllers
├── config.py                  # Environment loader (.env and runtime memory settings)
├── analyzer.py                # Gemini AI prompt orchestrator and unified diff parser
├── github_client.py           # GitHub REST API connection (fetches diffs, posts review comments)
│
├── requirements.txt           # Python library dependencies
├── run.bat                    # One-click Windows startup script
├── README.md                  # This documentation
│
├── mock_projects/             # Demo Sandbox mock codebases
│   ├── securpay_express/
│   │   └── app.py             # Flask payment app with SQLi, command injection, and exposed AWS keys
│   ├── dashboard_optimizer/
│   │   └── Dashboard.js       # React component with uncleaned timers and heavy unmemoized sorting loops
│   └── order_api/
│       └── main.py            # FastAPI route blocking the event loop and leaking DB pools
│
└── static/                    # Glassmorphic client dashboard files
    ├── index.html             # Main dashboard structure
    ├── css/
    │   └── style.css          # Premium neon glow glassmorphism design system
    └── js/
        ├── app.js             # Core frontend reactive state, SSE listeners, and actions coordinator
        └── diff-viewer.js     # Diff table generator and interactive inline review cards builder
```

---

## ⚡ Setup & Installation

The application is completely self-contained. You can boot the backend server and frontend client in **a single command** using the automated Windows launcher.

1. Ensure **Python 3.9+** is installed on your system.
2. Clone or extract this project folder to your machine.
3. Open a terminal in the folder and simply run:
   ```cmd
   run.bat
   ```
   *The launcher will automatically create a virtual environment (`.venv`), install all required dependencies from `requirements.txt`, and boot the server at [http://localhost:8000](http://localhost:8000).*
4. Open your browser and navigate to: **`http://localhost:8000`**

---

## 🎯 Step-by-Step Hackathon Evaluation Guide

### 1. Zero-Setup Demo (Recommended First Step)
- Open the application.
- Navigate to the **Mock Sandbox** tab in the sidebar.
- Choose any mock repository (e.g. **SecurPay Express (Flask/Python)**).
- Click **"Start Live AI Review"**.
- Watch the simulated terminal logs trace the scanning process.
- Upon completion, you will be taken to the **Dashboard**, loaded with real-time health score calculations and vulnerability counts.
- Click **"Open Reviews in Editor"** or the **Active Review** tab.
- Click on `app.py` in the File Tree.
- Inspect the interleaved **AI Annotation Cards**:
  - Read the technical breakdown of the SQL Injection on Line 28.
  - Review the "Before" vs "After Suggested Fix" code boxes.
  - Click **"Apply Fix"**—watch the file physically patch on disk and visually update inside your browser instantly!
- Click **"Ask AI Assistant"** in the top-right. Ask the slide-out drawer: *"Can you rewrite the command injection fix using parameter lists?"* and watch the model reply instantly with context.

### 2. Live Directory Scans
- Go to the **Settings** tab.
- Input your **Google Gemini API Key** (from [Google AI Studio](https://aistudio.google.com/)) and click **Save**.
- Go to the **Code Reviewer** tab.
- Select the **Local Workspace Folder** tab.
- Type in the path of any local project folder on your system and click **Scan Workspace**.
- The system will read, analyze, and map custom AI reviews on your active codebase immediately.

### 3. Real GitHub PR Integration
- Go to the **Settings** tab.
- Input your **GitHub Personal Access Token (PAT)** and click **Save**.
- Go to the **Code Reviewer** tab.
- Select the **GitHub Pull Request** tab.
- Input any public or private pull request URL (e.g., `https://github.com/owner/repository/pull/12`).
- Check the box to *"Automatically post findings back to the GitHub PR as inline comments"*.
- Click **Fetch & Run Review**.
- The assistant will pull the patch, review it, and automatically post individual line comments directly on the GitHub PR dashboard in real-time!
