"""Controlled GitHub issue adapter with stable mission markers and idempotency."""
import os
import json
import hashlib
import time
from typing import Dict, Any, Optional
from app.config import GITHUB_TOKEN, GITHUB_REPOSITORY, ENABLE_GITHUB_WRITE
from app.domain.models import Action, ActionStatus

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False


class GitHubIssueAdapter:
    """Restricted GitHub issue adapter for mission recovery status."""

    def __init__(self, token: str = GITHUB_TOKEN, repo: str = GITHUB_REPOSITORY, enabled: bool = ENABLE_GITHUB_WRITE):
        self.token = token
        self.repo = repo
        self.enabled = enabled and bool(self.token) and bool(self.repo) and self.repo != "owner/repo"
        self._mock_issues: Dict[str, Dict[str, Any]] = {}
        self.receipts: Dict[str, Dict[str, Any]] = {}

    def _get_marker(self, mission_id: str) -> str:
        return f"<!-- fallback-assembly-mission:{mission_id} -->"

    def create_or_update_recovery_issue(
        self,
        mission_id: str,
        award_id: str,
        actor_agent_id: str,
        title: str,
        body: str,
        idempotency_key: str,
    ) -> Action:
        """
        Creates or updates a single restricted issue in the configured repo.
        Idempotent by mission marker and idempotency key.
        """
        if idempotency_key in self.receipts:
            receipt = self.receipts[idempotency_key]
            return Action(
                award_id=award_id,
                actor_agent_id=actor_agent_id,
                tool="create_or_update_recovery_issue",
                args_hash=hashlib.sha256(f"{mission_id}:{title}".encode()).hexdigest(),
                idempotency_key=idempotency_key,
                status=ActionStatus.COMPLETED,
                receipt=receipt,
            )

        marker = self._get_marker(mission_id)
        marked_body = f"{body}\n\n{marker}"

        if not self.enabled:
            # Controlled sandbox simulation / disabled mode
            issue_number = self._mock_issues.get(mission_id, {}).get("number", 101)
            mock_url = f"https://github.com/{self.repo}/issues/{issue_number} (simulated)"
            
            receipt = {
                "receipt_id": f"gh_rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:10]}",
                "mode": "controlled_sandbox_disabled",
                "status": "Controlled sandbox — GitHub write disabled",
                "issue_number": issue_number,
                "url": mock_url,
                "mission_marker": marker,
                "timestamp": time.time(),
                "idempotency_key": idempotency_key,
            }
            self._mock_issues[mission_id] = {
                "number": issue_number,
                "title": title,
                "body": marked_body,
                "url": mock_url,
            }
            self.receipts[idempotency_key] = receipt

            return Action(
                award_id=award_id,
                actor_agent_id=actor_agent_id,
                tool="create_or_update_recovery_issue",
                args_hash=hashlib.sha256(f"{mission_id}:{title}".encode()).hexdigest(),
                idempotency_key=idempotency_key,
                status=ActionStatus.COMPLETED,
                before={"github_sync": "disabled"},
                after={"issue_state": "recorded_in_sandbox"},
                receipt=receipt,
            )

        # Real GitHub API Path
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        
        # 1. Search for existing issue with the mission marker
        try:
            with httpx.Client(timeout=10.0) as client:
                search_url = f"https://api.github.com/repos/{self.repo}/issues?state=all"
                resp = client.get(search_url, headers=headers)
                existing_issue = None
                if resp.status_code == 200:
                    for iss in resp.json():
                        if marker in (iss.get("body") or ""):
                            existing_issue = iss
                            break

                if existing_issue:
                    # Update existing issue
                    issue_number = existing_issue["number"]
                    patch_url = f"https://api.github.com/repos/{self.repo}/issues/{issue_number}"
                    patch_resp = client.patch(
                        patch_url,
                        headers=headers,
                        json={"title": title, "body": marked_body},
                    )
                    issue_data = patch_resp.json()
                    status_text = "UPDATED"
                else:
                    # Create new issue
                    post_url = f"https://api.github.com/repos/{self.repo}/issues"
                    post_resp = client.post(
                        post_url,
                        headers=headers,
                        json={"title": title, "body": marked_body, "labels": ["fallback-assembly", "automated-recovery"]},
                    )
                    issue_data = post_resp.json()
                    status_text = "CREATED"

                receipt = {
                    "receipt_id": f"gh_rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:10]}",
                    "mode": "live_github",
                    "status": status_text,
                    "issue_number": issue_data.get("number"),
                    "url": issue_data.get("html_url"),
                    "mission_marker": marker,
                    "timestamp": time.time(),
                    "idempotency_key": idempotency_key,
                }
                self.receipts[idempotency_key] = receipt

                return Action(
                    award_id=award_id,
                    actor_agent_id=actor_agent_id,
                    tool="create_or_update_recovery_issue",
                    args_hash=hashlib.sha256(f"{mission_id}:{title}".encode()).hexdigest(),
                    idempotency_key=idempotency_key,
                    status=ActionStatus.COMPLETED,
                    before={"live_github": "query_completed"},
                    after={"issue_data": {"id": issue_data.get("id"), "url": issue_data.get("html_url")}},
                    receipt=receipt,
                )
        except Exception as e:
            # Fall back gracefully to recording error receipt without crashing mission
            receipt = {
                "receipt_id": f"gh_rec_err_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:8]}",
                "mode": "live_github_failed",
                "error": str(e),
                "status": "Controlled sandbox — GitHub API error",
                "timestamp": time.time(),
                "idempotency_key": idempotency_key,
            }
            self.receipts[idempotency_key] = receipt
            return Action(
                award_id=award_id,
                actor_agent_id=actor_agent_id,
                tool="create_or_update_recovery_issue",
                args_hash=hashlib.sha256(f"{mission_id}:{title}".encode()).hexdigest(),
                idempotency_key=idempotency_key,
                status=ActionStatus.FAILED,
                receipt=receipt,
            )
