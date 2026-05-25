import os
import shutil
from fastapi import FastAPI, HTTPException, Body, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import asyncio
import json

from config import config
from analyzer import analyze_code_with_gemini, run_chat_with_context
from github_client import github_client

app = FastAPI(
    title="AI-Powered Code Review Assistant",
    description="Futuristic AI code reviewer dashboard and PR integration",
    version="1.0.0"
)

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request schemas
class ConfigUpdateRequest(BaseModel):
    gemini_api_key: str | None = None
    github_pat: str | None = None
    default_model: str | None = None

class LocalScanRequest(BaseModel):
    folder_path: str
    file_extensions: list[str] = [".py", ".js", ".jsx", ".go", ".ts", ".tsx"]

class DiffScanRequest(BaseModel):
    diff_name: str
    diff_content: str

class GitHubScanRequest(BaseModel):
    pr_url: str
    post_comments: bool = False

class ChatRequest(BaseModel):
    file_name: str
    file_content: str
    chat_history: list[dict]
    user_message: str

class ApplyFixRequest(BaseModel):
    file_path: str
    original_code: str
    suggested_code: str

# Config Endpoints
@app.get("/api/config")
def get_current_config():
    # Mask secrets for API safety
    mask_secret = lambda s: f"{s[:4]}...{s[-4:]}" if len(s) > 8 else "********" if s else ""
    return {
        "gemini_api_key_configured": bool(config.gemini_api_key),
        "github_pat_configured": bool(config.github_pat),
        "gemini_api_key_masked": mask_secret(config.gemini_api_key),
        "github_pat_masked": mask_secret(config.github_pat),
        "default_model": config.default_model
    }

@app.post("/api/config")
def update_current_config(req: ConfigUpdateRequest):
    if req.gemini_api_key is not None:
        config.gemini_api_key = req.gemini_api_key
    if req.github_pat is not None:
        config.github_pat = req.github_pat
    if req.default_model is not None:
        config.default_model = req.default_model
    return {"status": "success", "message": "Configuration updated successfully"}

# Local Scan Endpoint
@app.post("/api/analyze-local")
def scan_local_directory(req: LocalScanRequest):
    path = req.folder_path
    if not os.path.exists(path):
        raise HTTPException(status_code=400, detail="The specified path does not exist.")
        
    if not os.path.isdir(path):
        raise HTTPException(status_code=400, detail="The specified path is not a directory.")
        
    all_issues = []
    scanned_files = {}
    
    # Recursive folder traversals
    ignore_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".gemini", "artifacts", "brain"}
    
    for root, dirs, files in os.walk(path):
        # Prune directories to skip scanning large libraries
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in req.file_extensions:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, path)
                
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                        
                    scanned_files[rel_path] = content
                    
                    # Run AI analysis
                    file_issues = analyze_code_with_gemini(rel_path, content, is_diff=False)
                    
                    # Overwrite absolute path for applying fixes easily
                    for issue in file_issues:
                        issue["absolute_path"] = full_path
                        
                    all_issues.extend(file_issues)
                except Exception as e:
                    print(f"Failed to scan file {full_path}: {str(e)}")
                    
    # Generate mock summaries if no issues were compiled
    return {
        "status": "success",
        "scanned_files": scanned_files,
        "issues": all_issues,
        "metrics": calculate_review_metrics(all_issues)
    }

# Paste Diff Scan Endpoint
@app.post("/api/analyze-diff")
def scan_raw_diff(req: DiffScanRequest):
    if not req.diff_content.strip():
        raise HTTPException(status_code=400, detail="Diff content cannot be empty.")
        
    issues = analyze_code_with_gemini(req.diff_name, req.diff_content, is_diff=True)
    
    return {
        "status": "success",
        "scanned_files": {req.diff_name: req.diff_content},
        "issues": issues,
        "metrics": calculate_review_metrics(issues)
    }

# GitHub Scan Endpoint
@app.post("/api/analyze-github")
def scan_github_pull_request(req: GitHubScanRequest):
    parsed = github_client.parse_pr_url(req.pr_url)
    if not parsed:
        raise HTTPException(status_code=400, detail="Invalid GitHub Pull Request URL. Format: https://github.com/owner/repo/pull/num")
        
    owner, repo, pr_number = parsed
    
    try:
        # Fetch PR diff
        diff_content = github_client.fetch_pr_diff(owner, repo, pr_number)
        
        # Analyze PR diff using AI
        issues = analyze_code_with_gemini(f"PR #{pr_number} - {owner}/{repo}", diff_content, is_diff=True)
        
        # Optionally post review comments back to GitHub
        posted_count = 0
        if req.post_comments and config.github_pat:
            gh_comments = []
            for issue in issues:
                gh_comments.append({
                    "path": issue.get("file_path", "unknown"),
                    "line": issue.get("line_number", 1),
                    "side": "RIGHT",
                    "body": f"### 🤖 AI Reviewer: {issue.get('title')}\n\n**Severity:** `{issue.get('severity').upper()}` | **Category:** `{issue.get('category').upper()}`\n\n{issue.get('description')}\n\n#### Suggested Fix:\n```\n{issue.get('suggested_code')}\n```"
                })
            
            if gh_comments:
                github_client.post_pr_review(owner, repo, pr_number, gh_comments)
                posted_count = len(gh_comments)
                
        return {
            "status": "success",
            "owner": owner,
            "repo": repo,
            "pr_number": pr_number,
            "scanned_files": {f"PR #{pr_number} Diff": diff_content},
            "issues": issues,
            "metrics": calculate_review_metrics(issues),
            "posted_to_github": req.post_comments and bool(config.github_pat),
            "posted_count": posted_count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"GitHub PR review execution failed: {str(e)}")

# Mock Sandbox API Endpoints
@app.get("/api/mock-projects")
def list_mock_projects():
    return [
        {
            "id": "securpay_express",
            "name": "SecurPay Express (Flask/Python)",
            "description": "An e-commerce payment gateway backend. Known to host serious OWASP security vulnerabilities like SQL injections, unsanitized OS execution, and exposed keys.",
            "tech": "Python / Flask",
            "files": ["app.py"]
        },
        {
            "id": "dashboard_optimizer",
            "name": "Team Dashboard (React/JS)",
            "description": "A high-performance workspace operations dashboard. Known to have browser tab crash loops, interval leakage, and heavy unmemoized sorting lags.",
            "tech": "React / JavaScript",
            "files": ["Dashboard.js"]
        },
        {
            "id": "order_api",
            "name": "Supercharged Order API (FastAPI)",
            "description": "An asynchronous order processing server. Contains database thread leaks, blocking synchronous IO functions on the main loop, and race conditions.",
            "tech": "Python / FastAPI",
            "files": ["main.py"]
        }
    ]

# Simulated terminal streaming log for sandbox live analysis
@app.get("/api/mock-stream/{project_id}")
async def stream_mock_logs(project_id: str):
    log_messages = [
        f"[SYSTEM] Initializing analyzer sandbox context for '{project_id}'...",
        "[SYSTEM] Fetching changed files in workspace...",
        f"[INFO] Scanned target file: {get_target_mock_filename(project_id)}",
        "[INFO] Synthesizing AST structures...",
        "[AI] Parsing source file dependencies...",
        "[AI] Requesting analysis from Google Gemini 1.5 Flash agent...",
        "[AI] Evaluating code for logical flaws, performance bottlenecks, and security exploits...",
        "[AI] Running deep vulnerability assessments...",
        "[SUCCESS] Gemini analysis concluded successfully!",
        f"[SUCCESS] Synthesized custom review issues! Opening dashboard..."
    ]
    
    async def log_generator():
        for msg in log_messages:
            yield f"data: {msg}\n\n"
            await asyncio.sleep(0.5)  # Simulate computing delay
            
    return StreamingResponse(log_generator(), media_type="text/event-stream")

@app.post("/api/mock-analyze/{project_id}")
def analyze_mock_sandbox(project_id: str):
    # Retrieve mock target files
    mock_base = "mock_projects"
    project_map = {
        "securpay_express": ("securpay_express", "app.py"),
        "dashboard_optimizer": ("dashboard_optimizer", "Dashboard.js"),
        "order_api": ("order_api", "main.py")
    }
    
    if project_id not in project_map:
        raise HTTPException(status_code=400, detail="Unknown sandbox project ID")
        
    folder, filename = project_map[project_id]
    filepath = os.path.join(mock_base, folder, filename)
    
    if not os.path.exists(filepath):
        # Fallback to local sandbox folders if files weren't written
        filepath = os.path.join(os.path.dirname(__file__), mock_base, folder, filename)
        
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        issues = analyze_code_with_gemini(filename, content, is_diff=False)
        
        # Inject physical path to apply fixes locally in our mock workspace!
        for issue in issues:
            issue["absolute_path"] = filepath
            
        return {
            "status": "success",
            "project_id": project_id,
            "scanned_files": {filename: content},
            "issues": issues,
            "metrics": calculate_review_metrics(issues)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to analyze mock sandbox: {str(e)}")

# Apply Code Fix back to Local File
@app.post("/api/apply-fix")
def apply_fix_locally(req: ApplyFixRequest):
    filepath = req.file_path
    if not os.path.exists(filepath):
        # Check relative mapping
        filepath = os.path.join(os.getcwd(), filepath)
        
    if not os.path.exists(filepath):
        raise HTTPException(status_code=400, detail=f"File path '{req.file_path}' does not exist on disk.")
        
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        # Standardize newlines for accurate replacement
        target = req.original_code.replace("\r\n", "\n").strip()
        replacement = req.suggested_code.replace("\r\n", "\n").strip()
        standardized_content = content.replace("\r\n", "\n")
        
        if target not in standardized_content:
            # Fallback block matching: sometimes line breaks or leading spaces can slightly differ.
            # Try a fuzzy strip matching on lines.
            target_lines = [l.strip() for l in target.splitlines() if l.strip()]
            if not target_lines:
                raise HTTPException(status_code=400, detail="Original code target block is empty.")
                
            # If target can't be matched directly, try simple replacing of the whole file if provided
            # Or report exact error. Let's do standard exact match first.
            raise HTTPException(
                status_code=400, 
                detail="Original code segment not found in target file. It may have already been modified!"
            )
            
        new_content = standardized_content.replace(target, replacement)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
            
        return {
            "status": "success",
            "message": "Fix applied successfully! Code has been updated on disk.",
            "updated_content": new_content
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to apply fix on disk: {str(e)}")

# AI Assistant File Chat Drawer API
@app.post("/api/chat")
def handle_assistant_chat(req: ChatRequest):
    response = run_chat_with_context(
        file_name=req.file_name,
        file_content=req.file_content,
        conversation_history=req.chat_history,
        user_message=req.user_message
    )
    return {"status": "success", "reply": response}

# Internal Helper Functions
def get_target_mock_filename(project_id: str) -> str:
    mapping = {"securpay_express": "app.py", "dashboard_optimizer": "Dashboard.js", "order_api": "main.py"}
    return mapping.get(project_id, "file.py")

def calculate_review_metrics(issues: list) -> dict:
    """
    Computes visual dashboard indicators based on review array.
    """
    if not issues:
        return {
            "health_score": 100,
            "critical_count": 0,
            "warning_count": 0,
            "info_count": 0,
            "security_count": 0,
            "bug_count": 0,
            "performance_count": 0,
            "style_count": 0
        }
        
    critical = sum(1 for i in issues if i.get("severity") == "critical")
    warning = sum(1 for i in issues if i.get("severity") == "warning")
    info = sum(1 for i in issues if i.get("severity") == "info")
    
    security = sum(1 for i in issues if i.get("category") == "security")
    bug = sum(1 for i in issues if i.get("category") == "bug")
    performance = sum(1 for i in issues if i.get("category") == "performance")
    style = sum(1 for i in issues if i.get("category") == "style")
    
    # Calculate a score out of 100
    # Deductions: Critical: -20, Warning: -8, Info: -2
    score = 100 - (critical * 20) - (warning * 8) - (info * 2)
    score = max(0, min(100, score))
    
    return {
        "health_score": int(score),
        "critical_count": critical,
        "warning_count": warning,
        "info_count": info,
        "security_count": security,
        "bug_count": bug,
        "performance_count": performance,
        "style_count": style
    }

# Serving the static SPA HTML
@app.get("/")
def serve_index():
    static_index = os.path.join("static", "index.html")
    if os.path.exists(static_index):
        return FileResponse(static_index)
    # Check absolute fallback
    fallback_index = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(fallback_index):
        return FileResponse(fallback_index)
    raise HTTPException(status_code=404, detail="Frontend assets index.html was not found.")

# Mount the static resources (/css, /js)
# Verify existence of the folder first
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/css", StaticFiles(directory="static/css"), name="css")
app.mount("/js", StaticFiles(directory="static/js"), name="js")
