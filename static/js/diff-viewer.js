/* ==========================================================================
   AI-POWERED CODE REVIEW ASSISTANT - BESPOKE CODE DIFF & CARD RENDERER
   ========================================================================== */

function renderCodeDiffViewport(container, codeContent, fileIssues) {
    if (!container) return;
    
    container.innerHTML = '';
    
    if (!codeContent.trim() && fileIssues.length === 0) {
        container.innerHTML = `
            <div class="viewer-empty-placeholder">
                <h4>File is empty</h4>
                <p>No content has been loaded for the active workspace item.</p>
            </div>
        `;
        return;
    }

    const lines = codeContent.split(/\r?\n/);
    
    // Create base table element
    const table = document.createElement('table');
    table.className = 'diff-table';
    
    const tbody = document.createElement('tbody');
    
    // Track if files were unified diff inputs instead of raw code files
    const isUnifiedDiffPatch = lines.some(l => l.startsWith('@@') || l.startsWith('diff --git'));

    for (let i = 0; i < lines.length; i++) {
        const lineText = lines[i];
        const lineNumber = i + 1;
        
        const tr = document.createElement('tr');
        tr.className = 'diff-line-row';
        
        // Handle line classification if analyzing raw unified diff patches
        if (isUnifiedDiffPatch) {
            if (lineText.startsWith('+') && !lineText.startsWith('+++')) {
                tr.classList.add('line-added');
            } else if (lineText.startsWith('-') && !lineText.startsWith('---')) {
                tr.classList.add('line-removed');
            }
        }
        
        // 1. Line Number Gutter
        const tdNum = document.createElement('td');
        tdNum.className = 'line-num';
        tdNum.textContent = isUnifiedDiffPatch ? (lineText.startsWith('+') ? '+' : lineText.startsWith('-') ? '-' : lineNumber) : lineNumber;
        
        // 2. Code Text Column
        const tdCode = document.createElement('td');
        tdCode.className = 'code-text';
        
        // Escaping HTML characters safely
        tdCode.textContent = lineText;
        
        tr.appendChild(tdNum);
        tr.appendChild(tdCode);
        tbody.appendChild(tr);
        
        // 3. Inline AI Review Injections
        // Match line numbers (1-indexed)
        const matchingIssues = fileIssues.filter(issue => parseInt(issue.line_number) === lineNumber);
        
        matchingIssues.forEach(issue => {
            const trReview = document.createElement('tr');
            trReview.className = 'inline-review-row';
            
            const tdReviewCell = document.createElement('td');
            tdReviewCell.className = 'inline-review-cell';
            tdReviewCell.colSpan = 2;
            
            // Build the AI Annotation Card
            const card = document.createElement('div');
            const severity = (issue.severity || 'info').toLowerCase();
            card.className = `ai-annotation-card ${severity}`;
            
            // Category formatting icon or text
            const category = (issue.category || 'style').toUpperCase();
            
            let suggestionHTML = '';
            if (issue.suggested_code && issue.suggested_code.trim()) {
                const originalCodeEscaped = escapeHtml(issue.original_code || '');
                const suggestedCodeEscaped = escapeHtml(issue.suggested_code);
                
                suggestionHTML = `
                    <div class="suggestion-box">
                        <div class="suggestion-header-row">
                            <span>CURRENT CODE</span>
                        </div>
                        <div class="suggestion-code original">${originalCodeEscaped || '/* No original block provided */'}</div>
                        
                        <div class="suggestion-header-row">
                            <span>SUGGESTED REFACTOR</span>
                        </div>
                        <div class="suggestion-code refactored">${suggestedCodeEscaped}</div>
                    </div>
                `;
            }
            
            // Check if absolute path is available for applying fixes
            const absolutePath = issue.absolute_path || '';
            const actionButtons = `
                <div class="annotation-actions">
                    ${absolutePath ? `<button class="btn btn-primary btn-sm btn-apply-fix">Apply Fix</button>` : ''}
                    <button class="btn btn-secondary btn-sm btn-explain-chat">Explain More</button>
                </div>
            `;
            
            card.innerHTML = `
                <div class="annotation-header">
                    <span class="annotation-badge ${severity}">${severity}</span>
                    <span class="annotation-category">${category}</span>
                </div>
                <div class="annotation-title">${escapeHtml(issue.title)}</div>
                <div class="annotation-body">${escapeHtml(issue.description)}</div>
                ${suggestionHTML}
                ${actionButtons}
            `;
            
            // Attach event listeners inside the cards dynamically
            const applyBtn = card.querySelector('.btn-apply-fix');
            if (applyBtn) {
                applyBtn.addEventListener('click', () => {
                    appState.applySuggestedFix(applyBtn, issue.original_code, issue.suggested_code, absolutePath);
                });
            }
            
            const explainBtn = card.querySelector('.btn-explain-chat');
            if (explainBtn) {
                explainBtn.addEventListener('click', () => {
                    appState.triggerInlineExplain(issue.original_code, issue.description);
                });
            }
            
            tdReviewCell.appendChild(card);
            trReview.appendChild(tdReviewCell);
            tbody.appendChild(trReview);
        });
    }
    
    table.appendChild(tbody);
    container.appendChild(table);
}

// Escaping utility helper
function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
