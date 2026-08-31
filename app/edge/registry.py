"""Profile and workspace registry for Reflex Edge Runtime."""
from pathlib import Path
from typing import Dict, List, Optional
from app.edge.models import WorkspaceConfig, JobProfile
from app.edge.config import load_reflex_config


class ProfileRegistry:
    """Manages registered workspace job profiles and runtime status."""

    def __init__(self, config_file: Optional[Path | str] = None, base_dir: Optional[Path] = None):
        self.config_file = Path(config_file or "reflex.yaml").resolve()
        self.base_dir = base_dir or self.config_file.parent
        self.workspace_config: Optional[WorkspaceConfig] = None
        self._disabled_profiles: set[str] = set()
        self.reload()

    def reload(self):
        if self.config_file.exists():
            self.workspace_config = load_reflex_config(self.config_file, base_dir=self.base_dir)
        else:
            self.workspace_config = None

    def get_workspace_root(self) -> Path:
        if not self.workspace_config:
            raise RuntimeError(f"Reflex configuration not loaded from {self.config_file}")
        return Path(self.workspace_config.root)

    def list_profiles(self) -> List[JobProfile]:
        if not self.workspace_config:
            return []
        profiles = []
        for p in self.workspace_config.profiles.values():
            p_copy = p.model_copy()
            if p.id in self._disabled_profiles:
                p_copy.enabled = False
            profiles.append(p_copy)
        return profiles

    def get_profile(self, profile_id: str) -> Optional[JobProfile]:
        if not self.workspace_config or profile_id not in self.workspace_config.profiles:
            return None
        profile = self.workspace_config.profiles[profile_id].model_copy()
        if profile_id in self._disabled_profiles:
            profile.enabled = False
        return profile

    def enable_profile(self, profile_id: str) -> bool:
        if not self.workspace_config or profile_id not in self.workspace_config.profiles:
            return False
        self._disabled_profiles.discard(profile_id)
        return True

    def disable_profile(self, profile_id: str) -> bool:
        if not self.workspace_config or profile_id not in self.workspace_config.profiles:
            return False
        self._disabled_profiles.add(profile_id)
        return True
