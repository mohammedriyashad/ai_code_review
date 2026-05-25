/* ==========================================================================
   AI-POWERED CODE REVIEW ASSISTANT - STATE & CONTROL ENGINE
   ========================================================================== */

class AppState {
    constructor() {
        this.activeTab = 'dashboard';
        
        // App settings context
        this.config = {
            gemini_api_key_configured: false,
            github_pat_configured: false,
            gemini_api_key_masked: '',
            github_pat_masked: '',
            default_model: 'gemini-1.5-flash'
        };

        // Code review contexts
        this.activeRepoName = '';
        this.scannedFiles = {}; // filename -> file content
        this.activeIssues = []; // array of issue JSON objects
        this.activeMetrics = {}; // review results calculated metrics
        this.selectedFile = '';
        
        // Chat Drawer history (filePath -> list of messages)
        this.chatHistories = {};

        // Sandbox definitions
        this.sandboxProjects = [];
    }

    setActiveTab(tabName) {
        this.activeTab = tabName;
        
        // Update Sidebar items
        document.querySelectorAll('.nav-item').forEach(btn => {
            btn.classList.remove('active');
        });
        
        const activeBtn = document.getElementById(`btn-tab-${tabName}`);
        if (activeBtn) activeBtn.classList.add('active');

        // Update View Panels
        document.querySelectorAll('.tab-content').forEach(panel => {
            panel.classList.remove('active');
        });
        
        const activePanel = document.getElementById(`tab-${tabName}`);
        if (activePanel) {
            activePanel.classList.add('active');
        }

        // Action when switching to active review workspace
        if (tabName === 'workspace') {
            this.renderWorkspace();
        }
    }

    // Connect config inputs
    async fetchConfig() {
        try {
            const res = await fetch('/api/config');
            if (res.ok) {
                this.config = await res.json();
                this.syncSettingsUI();
            }
        } catch (err) {
            console.error("Failed to load settings:", err);
        }
    }

    syncSettingsUI() {
        // Settings page inputs
        const geminiInput = document.getElementById('settings-gemini-key');
        const patInput = document.getElementById('settings-github-pat');
        const modelSelect = document.getElementById('settings-gemini-model');

        if (geminiInput) {
            geminiInput.value = this.config.gemini_api_key_masked || '';
            geminiInput.placeholder = this.config.gemini_api_key_configured ? "Key active (starts with AIzaSy...)" : "Enter Google AI Studio Key";
        }
        if (patInput) {
            patInput.value = this.config.github_pat_masked || '';
            patInput.placeholder = this.config.github_pat_configured ? "Token active (starts with ghp_...)" : "Enter GitHub Personal Access Token";
        }
        if (modelSelect) {
            modelSelect.value = this.config.default_model || 'gemini-1.5-flash';
        }

        // Sidebar Badges
        const sidebarKeyBadge = document.getElementById('sidebar-key-badge');
        if (sidebarKeyBadge) {
            const dot = sidebarKeyBadge.querySelector('.status-dot');
            const txt = sidebarKeyBadge.querySelector('.status-text');
            if (this.config.gemini_api_key_configured) {
                dot.className = 'status-dot online';
                txt.textContent = 'Gemini: Active';
            } else {
                dot.className = 'status-dot offline';
                txt.textContent = 'Gemini: Offline';
            }
        }
    }

    async saveSettings() {
        const geminiKey = document.getElementById('settings-gemini-key').value;
        const pat = document.getElementById('settings-github-pat').value;
        const model = document.getElementById('settings-gemini-model').value;

        // Skip saving if masked fields were unchanged
        const payload = { default_model: model };
        if (geminiKey && !geminiKey.includes('...')) payload.gemini_api_key = geminiKey;
        if (pat && !pat.includes('...')) payload.github_pat = pat;

        try {
            const res = await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (res.ok) {
                showToast("Configuration saved successfully!");
                await this.fetchConfig();
            } else {
                showToast("Failed to save settings.", "error");
            }
        } catch (err) {
            showToast("Failed to save settings: " + err, "error");
        }
    }

    // Load available sandbox mock environments
    async loadSandboxProjects() {
        try {
            const res = await fetch('/api/mock-projects');
            if (res.ok) {
                this.sandboxProjects = await res.json();
                this.renderSandboxProjects();
            }
        } catch (err) {
            console.error("Failed to load mock sandboxes:", err);
        }
    }

    renderSandboxProjects() {
        const container = document.getElementById('sandbox-projects-container');
        if (!container) return;

        container.innerHTML = '';
        this.sandboxProjects.forEach(p => {
            const card = document.createElement('div');
            card.className = 'sandbox-card';
            card.innerHTML = `
                <div class="sandbox-card-header">
                    <h3>${p.name}</h3>
                    <span class="sandbox-tech-tag">${p.tech}</span>
                </div>
                <p>${p.description}</p>
                <div class="sandbox-card-footer">
                    <span class="sandbox-file-info">📄 Scan File: ${p.files.join(', ')}</span>
                    <button class="btn btn-secondary btn-sm" onclick="appState.runMockSandboxAnalysis('${p.id}', '${p.name}')">Start Live AI Review</button>
                </div>
            `;
            container.appendChild(card);
        });
    }

    // Simulated real-time terminal log runner
    runMockSandboxAnalysis(projectId, projectName) {
        const overlay = document.getElementById('sandbox-terminal-overlay');
        const terminalBody = document.getElementById('sandbox-terminal-logs');
        if (!overlay || !terminalBody) return;

        overlay.style.display = 'flex';
        terminalBody.innerHTML = '';

        // Open SSE log stream connection
        const eventSource = new EventSource(`/api/mock-stream/${projectId}`);
        
        eventSource.onmessage = (event) => {
            const line = document.createElement('div');
            line.className = 'terminal-log-line';
            
            // Format log colors
            let formattedMsg = event.data;
            if (formattedMsg.startsWith('[SYSTEM]')) {
                formattedMsg = `<span class="log-prefix-system">[SYSTEM]</span> ` + formattedMsg.substring(8);
            } else if (formattedMsg.startsWith('[INFO]')) {
                formattedMsg = `<span class="log-prefix-info">[INFO]</span> ` + formattedMsg.substring(6);
            } else if (formattedMsg.startsWith('[AI]')) {
                formattedMsg = `<span class="log-prefix-ai">[AI AGENT]</span> ` + formattedMsg.substring(4);
            } else if (formattedMsg.startsWith('[SUCCESS]')) {
                formattedMsg = `<span class="log-prefix-success">[SUCCESS]</span> ` + formattedMsg.substring(9);
            }

            line.innerHTML = formattedMsg;
            terminalBody.appendChild(line);
            terminalBody.scrollTop = terminalBody.scrollHeight;
        };

        eventSource.onerror = async (err) => {
            eventSource.close();
            
            // Perform actual backend analysis of target mock files
            try {
                const res = await fetch(`/api/mock-analyze/${projectId}`, { method: 'POST' });
                if (res.ok) {
                    const data = await res.json();
                    
                    // Save context state
                    this.activeRepoName = projectName;
                    this.scannedFiles = data.scanned_files;
                    this.activeIssues = data.issues;
                    this.activeMetrics = data.metrics;
                    
                    // Reset selected file to load the first file automatically
                    const fileKeys = Object.keys(this.scannedFiles);
                    this.selectedFile = fileKeys.length > 0 ? fileKeys[0] : '';
                    
                    // Close overlay & update Dashboard metrics UI
                    overlay.style.display = 'none';
                    showToast(`Scan complete for '${projectName}'!`);
                    
                    // Reveal the workspace navigation link
                    const workspaceTabBtn = document.getElementById('btn-tab-workspace');
                    if (workspaceTabBtn) workspaceTabBtn.style.display = 'flex';

                    this.updateDashboardMetrics();
                    this.setActiveTab('dashboard'); // Direct to dashboard overview first
                } else {
                    overlay.style.display = 'none';
                    showToast("Failed to run sandbox review.", "error");
                }
            } catch (err) {
                overlay.style.display = 'none';
                showToast("Sandbox scan crashed: " + err, "error");
            }
        };
    }

    // UI Updates
    updateDashboardMetrics() {
        const activeDash = document.getElementById('dashboard-active-state');
        const emptyDash = document.getElementById('dashboard-empty-state');
        if (!activeDash || !emptyDash) return;

        if (!this.activeIssues || Object.keys(this.scannedFiles).length === 0) {
            activeDash.style.display = 'none';
            emptyDash.style.display = 'flex';
            return;
        }

        emptyDash.style.display = 'none';
        activeDash.style.display = 'block';

        const metrics = this.activeMetrics;

        // Circular health meter gauge math
        const score = metrics.health_score || 0;
        const fill = document.getElementById('health-gauge-fill');
        const scoreTxt = document.getElementById('txt-health-score');
        const ratingTxt = document.getElementById('txt-health-rating');

        if (fill) {
            // Circle circumference is ~100
            fill.setAttribute('stroke-dasharray', `${score}, 100`);
            // Dynamic color shift based on grade
            if (score >= 80) fill.style.stroke = 'var(--emerald)';
            else if (score >= 50) fill.style.stroke = 'var(--severity-warning)';
            else fill.style.stroke = 'var(--rose)';
        }
        
        if (scoreTxt) scoreTxt.textContent = score;
        if (ratingTxt) {
            ratingTxt.textContent = score >= 90 ? "Excellent" : score >= 75 ? "Very Good" : score >= 50 ? "Weak Risk" : "Critical Vulnerability";
            ratingTxt.className = `card-status-badge ${score >= 75 ? 'info' : score >= 50 ? 'warning' : 'danger'}`;
        }

        // Severities counters
        const critEl = document.getElementById('txt-critical-count');
        const warnEl = document.getElementById('txt-warning-count');
        const infoEl = document.getElementById('txt-info-count');

        if (critEl) critEl.textContent = metrics.critical_count;
        if (warnEl) warnEl.textContent = metrics.warning_count;
        if (infoEl) infoEl.textContent = metrics.info_count;

        // Category Classification list items
        document.getElementById('badge-cat-security').textContent = metrics.security_count;
        document.getElementById('badge-cat-bug').textContent = metrics.bug_count;
        document.getElementById('badge-cat-performance').textContent = metrics.performance_count;
        document.getElementById('badge-cat-style').textContent = metrics.style_count;

        const maxDefects = Math.max(metrics.security_count, metrics.bug_count, metrics.performance_count, metrics.style_count, 1);
        document.getElementById('bar-cat-security').style.width = `${(metrics.security_count / maxDefects) * 100}%`;
        document.getElementById('bar-cat-bug').style.width = `${(metrics.bug_count / maxDefects) * 100}%`;
        document.getElementById('bar-cat-performance').style.width = `${(metrics.performance_count / maxDefects) * 100}%`;
        document.getElementById('bar-cat-style').style.width = `${(metrics.style_count / maxDefects) * 100}%`;

        // Meta Info Card
        document.getElementById('txt-active-repo-name').textContent = this.activeRepoName;
        document.getElementById('txt-active-repo-files').textContent = Object.keys(this.scannedFiles).length;
        
        const densityEl = document.getElementById('txt-active-repo-density');
        if (metrics.critical_count > 0) {
            densityEl.textContent = 'Critical Risk';
            densityEl.className = 'meta-value txt-danger';
        } else if (metrics.warning_count > 0) {
            densityEl.textContent = 'Warning Flag';
            densityEl.className = 'meta-value txt-warning';
        } else {
            densityEl.textContent = 'Healthy Standard';
            densityEl.className = 'meta-value text-glow';
        }
    }

    // Custom reviews submission methods
    async runGitHubPRScan() {
        const prUrl = document.getElementById('input-github-url').value.trim();
        const postPr = document.getElementById('check-post-comments').checked;
        const btn = document.getElementById('btn-run-github-scan');

        if (!prUrl) {
            showToast("Please enter a valid GitHub PR URL.", "error");
            return;
        }

        btn.disabled = true;
        btn.textContent = "Processing Pull Request...";

        try {
            const res = await fetch('/api/analyze-github', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ pr_url: prUrl, post_comments: postPr })
            });

            if (res.ok) {
                const data = await res.json();
                this.activeRepoName = `${data.owner}/${data.repo} (PR #${data.pr_number})`;
                this.scannedFiles = data.scanned_files;
                this.activeIssues = data.issues;
                this.activeMetrics = data.metrics;
                
                const fileKeys = Object.keys(this.scannedFiles);
                this.selectedFile = fileKeys.length > 0 ? fileKeys[0] : '';

                showToast(`Pull Request scanned successfully! ${data.posted_to_github ? `Inline comments posted: ${data.posted_count}` : ''}`);
                
                const workspaceTabBtn = document.getElementById('btn-tab-workspace');
                if (workspaceTabBtn) workspaceTabBtn.style.display = 'flex';

                this.updateDashboardMetrics();
                this.setActiveTab('dashboard');
            } else {
                const err = await res.json();
                showToast(err.detail || "Failed to scan GitHub PR.", "error");
            }
        } catch (err) {
            showToast("HTTP Error: " + err, "error");
        } finally {
            btn.disabled = false;
            btn.textContent = "Fetch & Run Review";
        }
    }

    async runLocalPathScan() {
        const folderPath = document.getElementById('input-local-path').value.trim();
        const checkedExts = Array.from(document.querySelectorAll('#scan-panel-local input[type="checkbox"]:checked')).map(el => el.value);
        const btn = document.getElementById('btn-run-local-scan');

        if (!folderPath) {
            showToast("Please enter a directory path.", "error");
            return;
        }

        btn.disabled = true;
        btn.textContent = "Scanning Local Project...";

        try {
            const res = await fetch('/api/analyze-local', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ folder_path: folderPath, file_extensions: checkedExts })
            });

            if (res.ok) {
                const data = await res.json();
                
                // Get directory base name
                const baseName = folderPath.replace(/\\/g, '/').split('/').pop() || folderPath;
                this.activeRepoName = `Local: ${baseName}`;
                this.scannedFiles = data.scanned_files;
                this.activeIssues = data.issues;
                this.activeMetrics = data.metrics;
                
                const fileKeys = Object.keys(this.scannedFiles);
                this.selectedFile = fileKeys.length > 0 ? fileKeys[0] : '';

                showToast(`Workspace folder directory scanned successfully!`);
                
                const workspaceTabBtn = document.getElementById('btn-tab-workspace');
                if (workspaceTabBtn) workspaceTabBtn.style.display = 'flex';

                this.updateDashboardMetrics();
                this.setActiveTab('dashboard');
            } else {
                const err = await res.json();
                showToast(err.detail || "Failed to scan local folder.", "error");
            }
        } catch (err) {
            showToast("HTTP Error: " + err, "error");
        } finally {
            btn.disabled = false;
            btn.textContent = "Scan Workspace";
        }
    }

    async runPasteDiffScan() {
        const diffName = document.getElementById('input-diff-name').value.trim();
        const diffContent = document.getElementById('input-diff-content').value.trim();
        const btn = document.getElementById('btn-run-diff-scan');

        if (!diffContent) {
            showToast("Please paste unified diff block content.", "error");
            return;
        }

        btn.disabled = true;
        btn.textContent = "Analyzing Diff Patch...";

        try {
            const res = await fetch('/api/analyze-diff', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ diff_name: diffName, diff_content: diffContent })
            });

            if (res.ok) {
                const data = await res.json();
                this.activeRepoName = `Paste Patch: ${diffName}`;
                this.scannedFiles = data.scanned_files;
                this.activeIssues = data.issues;
                this.activeMetrics = data.metrics;
                
                const fileKeys = Object.keys(this.scannedFiles);
                this.selectedFile = fileKeys.length > 0 ? fileKeys[0] : '';

                showToast(`Unified diff segment analyzed!`);
                
                const workspaceTabBtn = document.getElementById('btn-tab-workspace');
                if (workspaceTabBtn) workspaceTabBtn.style.display = 'flex';

                this.updateDashboardMetrics();
                this.setActiveTab('dashboard');
            } else {
                const err = await res.json();
                showToast(err.detail || "Failed to scan raw diff.", "error");
            }
        } catch (err) {
            showToast("HTTP Error: " + err, "error");
        } finally {
            btn.disabled = false;
            btn.textContent = "Analyze Unified Diff";
        }
    }

    // Workspace Renderers
    renderWorkspace() {
        const treeContainer = document.getElementById('file-list-tree-container');
        const badgeCount = document.getElementById('txt-file-count-badge');
        if (!treeContainer || !badgeCount) return;

        treeContainer.innerHTML = '';
        const files = Object.keys(this.scannedFiles);
        badgeCount.textContent = `${files.length} Files`;

        if (files.length === 0) {
            treeContainer.innerHTML = `<li style="padding: 10px; color: var(--text-dim); font-size: 0.82rem;">No files loaded</li>`;
            this.renderEmptyWorkspaceViewport();
            return;
        }

        // Populate tree nodes
        files.forEach(f => {
            const li = document.createElement('li');
            li.className = `file-tree-item ${this.selectedFile === f ? 'active' : ''}`;
            
            // Count issues of this file
            const fileIssues = this.activeIssues.filter(issue => issue.file_path === f);
            const badgeHTML = fileIssues.length > 0 ? `<span class="badge ${fileIssues.some(i => i.severity === 'critical') ? 'count-danger' : 'count-warning'}" style="margin-left:auto;">${fileIssues.length}</span>` : '';
            
            li.innerHTML = `
                <svg viewBox="0 0 24 24" class="file-icon" stroke="currentColor" fill="none"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>
                <span style="overflow:hidden; text-overflow:ellipsis;">${f}</span>
                ${badgeHTML}
            `;

            li.addEventListener('click', () => {
                this.selectedFile = f;
                this.renderWorkspace();
            });

            treeContainer.appendChild(li);
        });

        // Load active file code viewer
        if (this.selectedFile) {
            this.loadFileInViewer();
        } else {
            this.renderEmptyWorkspaceViewport();
        }
    }

    renderEmptyWorkspaceViewport() {
        const viewport = document.getElementById('code-viewer-viewport-container');
        if (viewport) {
            viewport.innerHTML = `
                <div class="viewer-empty-placeholder">
                    <svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="1.5" fill="none">
                        <polyline points="16 18 22 12 16 6"></polyline>
                        <polyline points="8 6 2 12 8 18"></polyline>
                    </svg>
                    <h4>No File Loaded</h4>
                    <p>Select an item in the file list sidebar to inspect code lines and AI-suggested patches.</p>
                </div>
            `;
        }
        document.getElementById('txt-active-file-title').textContent = "select_a_file_from_the_tree.js";
    }

    loadFileInViewer() {
        const viewport = document.getElementById('code-viewer-viewport-container');
        const titleEl = document.getElementById('txt-active-file-title');
        if (!viewport || !titleEl) return;

        titleEl.textContent = this.selectedFile;
        const codeContent = this.scannedFiles[this.selectedFile] || '';
        const fileIssues = this.activeIssues.filter(i => i.file_path === this.selectedFile);

        // Call the external helper to construct the interleaved elements
        renderCodeDiffViewport(viewport, codeContent, fileIssues);
        this.resetChatDrawer();
    }

    // Dynamic Apply Code Patch back to files
    async applySuggestedFix(btn, originalCode, suggestedCode, absolutePath) {
        const rowCell = btn.closest('.inline-review-cell');
        const card = btn.closest('.ai-annotation-card');

        if (!absolutePath) {
            showToast("Cannot write fix. This scan source doesn't support writing local files (e.g. Paste Diff/PR).", "warning");
            return;
        }

        btn.disabled = true;
        btn.textContent = "Applying Fix...";
        rowCell.classList.add('applying-fix-glow');

        try {
            const res = await fetch('/api/apply-fix', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    file_path: absolutePath,
                    original_code: originalCode,
                    suggested_code: suggestedCode
                })
            });

            if (res.ok) {
                const data = await res.json();
                
                // Update in-memory file cache
                this.scannedFiles[this.selectedFile] = data.updated_content;
                
                // Remove issue from list
                this.activeIssues = this.activeIssues.filter(issue => 
                    !(issue.file_path === this.selectedFile && issue.original_code === originalCode)
                );

                // Re-calculate metrics
                await this.refreshStateMetrics();

                showToast("Code patch successfully written to disk!");
                this.renderWorkspace(); // Full redraw to render updated file content
            } else {
                const err = await res.json();
                showToast(err.detail || "Failed to write patch.", "error");
            }
        } catch (err) {
            showToast("Error writing file: " + err, "error");
        } finally {
            rowCell.classList.remove('applying-fix-glow');
        }
    }

    async refreshStateMetrics() {
        try {
            // Re-execute calculations on front-end directly to preserve health stats immediately
            const critical = this.activeIssues.filter(i => i.severity === 'critical').length;
            const warning = this.activeIssues.filter(i => i.severity === 'warning').length;
            const info = this.activeIssues.filter(i => i.severity === 'info').length;
            
            const security = this.activeIssues.filter(i => i.category === 'security').length;
            const bug = this.activeIssues.filter(i => i.category === 'bug').length;
            const performance = this.activeIssues.filter(i => i.category === 'performance').length;
            const style = this.activeIssues.filter(i => i.category === 'style').length;

            let score = 100 - (critical * 20) - (warning * 8) - (info * 2);
            score = Math.max(0, Math.min(100, score));

            this.activeMetrics = {
                health_score: score,
                critical_count: critical,
                warning_count: warning,
                info_count: info,
                security_count: security,
                bug_count: bug,
                performance_count: performance,
                style_count: style
            };

            this.updateDashboardMetrics();
        } catch (err) {
            console.error("Metric refresh failed:", err);
        }
    }

    // AI Assistant Chat Panel Controllers
    resetChatDrawer() {
        const container = document.getElementById('chat-messages-container-box');
        if (!container) return;

        container.innerHTML = '';
        const history = this.chatHistories[this.selectedFile] || [];

        if (history.length === 0) {
            container.innerHTML = `
                <div class="chat-welcome-prompt">
                    <p>🤖 Hello! I am your AI review assistant. You can ask me custom questions about <strong>${this.selectedFile.split('/').pop()}</strong>.</p>
                    <small>E.g. "Can you explain this vulnerability?" or "Write a clean version of this."</small>
                </div>
            `;
            return;
        }

        history.forEach(m => {
            this.appendChatMessageUI(m.role, m.content);
        });
    }

    appendChatMessageUI(role, content) {
        const container = document.getElementById('chat-messages-container-box');
        if (!container) return;

        // Clean default welcome prompt on first message
        const welcome = container.querySelector('.chat-welcome-prompt');
        if (welcome) welcome.remove();

        const messageRow = document.createElement('div');
        messageRow.className = `chat-message-row ${role}`;
        
        // Simple markdown code block parser
        let parsedText = content
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/`([^`]+)`/g, "<code>$1</code>");
            
        // Fenced code blocks
        const codeBlockPattern = /```(?:[a-z]+)?\n([\s\S]*?)```/g;
        parsedText = parsedText.replace(codeBlockPattern, "<pre><code>$1</code></pre>");

        messageRow.innerHTML = `
            <div class="chat-bubble">
                ${parsedText}
            </div>
        `;
        
        container.appendChild(messageRow);
        container.scrollTop = container.scrollHeight;
    }

    async sendChatMessage() {
        const input = document.getElementById('chat-user-prompt');
        if (!input) return;

        const msg = input.value.trim();
        if (!msg) return;

        input.value = '';
        
        // Save user message in history
        if (!this.chatHistories[this.selectedFile]) this.chatHistories[this.selectedFile] = [];
        this.chatHistories[this.selectedFile].push({ role: 'user', content: msg });
        this.appendChatMessageUI('user', msg);

        // loading message spinner placeholder
        const container = document.getElementById('chat-messages-container-box');
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'chat-message-row assistant loading-bubble-row';
        loadingDiv.innerHTML = `<div class="chat-bubble" style="font-style:italic;color:var(--text-dim)">AI is writing...</div>`;
        container.appendChild(loadingDiv);
        container.scrollTop = container.scrollHeight;

        try {
            const fileContent = this.scannedFiles[this.selectedFile] || '';
            const historyWithoutLast = this.chatHistories[this.selectedFile].slice(0, -1);

            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    file_name: this.selectedFile,
                    file_content: fileContent,
                    chat_history: historyWithoutLast,
                    user_message: msg
                })
            });

            loadingDiv.remove(); // clear loading block

            if (res.ok) {
                const data = await res.json();
                this.chatHistories[this.selectedFile].push({ role: 'assistant', content: data.reply });
                this.appendChatMessageUI('assistant', data.reply);
            } else {
                showToast("Chat model failed to reply.", "error");
            }
        } catch (err) {
            loadingDiv.remove();
            showToast("Chat connection failed: " + err, "error");
        }
    }

    triggerInlineExplain(originalCode, problemDesc) {
        // Open the drawer
        const drawer = document.getElementById('workspace-chat-drawer-container');
        if (drawer) drawer.classList.add('open');

        // Prime the textarea with a question context
        const input = document.getElementById('chat-user-prompt');
        if (input) {
            input.value = `Explain why this code block is a risk:\n\`\`\`\n${originalCode}\n\`\`\``;
            input.focus();
        }
    }
}

// Global Toast Alert Helper
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <div class="toast-text">${message}</div>
    `;

    container.appendChild(toast);

    // Auto-destruct toast after 4s
    setTimeout(() => {
        toast.style.animation = 'toast-slide-in 0.3s cubic-bezier(0.16, 1, 0.3, 1) reverse';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Bind standard application listeners
const appState = new AppState();

document.addEventListener('DOMContentLoaded', () => {
    // 1. Initial configuration and sandboxes load
    appState.fetchConfig();
    appState.loadSandboxProjects();

    // 2. Main Sidebar Tab Buttons
    document.getElementById('btn-tab-dashboard').addEventListener('click', () => appState.setActiveTab('dashboard'));
    document.getElementById('btn-tab-scanner').addEventListener('click', () => appState.setActiveTab('scanner'));
    document.getElementById('btn-tab-sandbox').addEventListener('click', () => appState.setActiveTab('sandbox'));
    document.getElementById('btn-tab-workspace').addEventListener('click', () => appState.setActiveTab('workspace'));
    document.getElementById('btn-tab-settings').addEventListener('click', () => appState.setActiveTab('settings'));

    // 3. Settings Save Button
    document.getElementById('btn-save-settings').addEventListener('click', () => appState.saveSettings());

    // 4. Scanner View Sub-Tab Buttons
    document.querySelectorAll('.scanner-tab-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.scanner-tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.scanner-panel').forEach(p => p.classList.remove('active'));
            
            btn.classList.add('active');
            const targetId = `scan-panel-${btn.dataset.scanMode}`;
            const targetPanel = document.getElementById(targetId);
            if (targetPanel) targetPanel.classList.add('active');
        });
    });

    // 5. Code reviews execute clicks
    document.getElementById('btn-run-github-scan').addEventListener('click', () => appState.runGitHubPRScan());
    document.getElementById('btn-run-local-scan').addEventListener('click', () => appState.runLocalPathScan());
    document.getElementById('btn-run-diff-scan').addEventListener('click', () => appState.runPasteDiffScan());

    // 6. Right Chat drawer collapsible events
    const chatDrawer = document.getElementById('workspace-chat-drawer-container');
    document.getElementById('btn-toggle-chat-drawer').addEventListener('click', () => {
        chatDrawer.classList.toggle('open');
    });
    document.getElementById('btn-close-chat-drawer').addEventListener('click', () => {
        chatDrawer.classList.remove('open');
    });

    // 7. Chat Send
    document.getElementById('btn-send-chat').addEventListener('click', () => appState.sendChatMessage());
    document.getElementById('chat-user-prompt').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            appState.sendChatMessage();
        }
    });
});
