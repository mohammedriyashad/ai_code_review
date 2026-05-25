import requests
import re
from config import config

class GitHubClient:
    def __init__(self):
        pass

    @property
    def headers(self):
        token = config.github_pat
        headers = {
            "Accept": "application/vnd.github.v3+json",
        }
        if token:
            headers["Authorization"] = f"token {token}"
        return headers

    def parse_pr_url(self, url: str):
        """
        Parses owner, repo, and pull request number from a standard GitHub URL.
        Example: https://github.com/octocat/Hello-World/pull/1347 -> octocat, Hello-World, 1347
        """
        pattern = r"github\.com/([^/]+)/([^/]+)/pull/(\d+)"
        match = re.search(pattern, url)
        if match:
            return match.group(1), match.group(2), int(match.group(3))
        return None

    def fetch_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        """
        Fetches the raw diff of a pull request using the custom accept header.
        """
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}"
        diff_headers = self.headers.copy()
        diff_headers["Accept"] = "application/vnd.github.v3.diff"
        
        response = requests.get(url, headers=diff_headers)
        if response.status_code == 200:
            return response.text
        else:
            raise Exception(f"Failed to fetch PR diff (HTTP {response.status_code}): {response.text}")

    def fetch_pr_files(self, owner: str, repo: str, pr_number: int) -> list:
        """
        Lists files changed in a pull request.
        """
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}/files"
        response = requests.get(url, headers=self.headers)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to fetch PR files (HTTP {response.status_code}): {response.text}")

    def fetch_file_content(self, owner: str, repo: str, path: str, ref: str) -> str:
        """
        Fetches the raw content of a file at a specific git ref/commit.
        """
        url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={ref}"
        response = requests.get(url, headers=self.headers)
        if response.status_code == 200:
            # Decode the base64 content
            import base64
            content_json = response.json()
            if "content" in content_json:
                decoded = base64.b64decode(content_json["content"]).decode("utf-8", errors="ignore")
                return decoded
        raise Exception(f"Failed to fetch file content for {path}")

    def post_pr_review(self, owner: str, repo: str, pr_number: int, comments: list, summary: str = "") -> dict:
        """
        Posts a complete pull request review with inline comments at exact lines.
        Each comment in the list should follow:
        {
          "path": "file_path.py",
          "line": 42,
          "side": "RIGHT",
          "body": "Comment text"
        }
        """
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}/reviews"
        
        # Format inline comments to GitHub review format
        github_comments = []
        for c in comments:
            github_comments.append({
                "path": c["path"],
                "line": int(c["line"]),
                "side": c.get("side", "RIGHT"),
                "body": c["body"]
            })

        payload = {
            "body": summary or "🤖 **AI Code Review Assistant Analysis**\n\nI have reviewed the changes in this Pull Request and found potential issues. Please see the inline comments below.",
            "event": "COMMENT" if github_comments else "APPROVE",
        }
        
        if github_comments:
            payload["comments"] = github_comments
            
        response = requests.post(url, headers=self.headers, json=payload)
        if response.status_code == 200 or response.status_code == 201:
            return response.json()
        else:
            raise Exception(f"Failed to post PR review (HTTP {response.status_code}): {response.text}")

github_client = GitHubClient()
