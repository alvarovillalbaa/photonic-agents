"""Session management for pipeline persistence."""

import os
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from agents import SQLiteSession


class SessionManager:
    """Manages session persistence for CyberAgents pipelines."""

    def __init__(self, storage_dir: str = "~/.cyberagents/sessions"):
        """Initialize session manager.

        Args:
            storage_dir: Directory for session storage
        """
        self.storage_dir = Path(storage_dir).expanduser()
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def create_session(self, session_id: str, persistent: bool = True) -> Optional[SQLiteSession]:
        """Create a new session.

        Args:
            session_id: Unique session identifier
            persistent: Whether to persist session to disk

        Returns:
            SQLiteSession if persistent, None for ephemeral sessions
        """
        if not persistent:
            return None

        db_path = self.storage_dir / f"{session_id}.db"
        return SQLiteSession(session_id=session_id, db_path=str(db_path))

    def get_session(self, session_id: str) -> Optional[SQLiteSession]:
        """Retrieve an existing session.

        Args:
            session_id: Session identifier

        Returns:
            SQLiteSession if exists, None otherwise
        """
        db_path = self.storage_dir / f"{session_id}.db"
        if db_path.exists():
            return SQLiteSession(session_id=session_id, db_path=str(db_path))
        return None

    def list_sessions(self) -> Dict[str, Dict[str, Any]]:
        """List all available sessions with metadata.

        Returns:
            Dictionary mapping session IDs to metadata
        """
        sessions = {}

        for db_file in self.storage_dir.glob("*.db"):
            session_id = db_file.stem
            try:
                stat = db_file.stat()
                sessions[session_id] = {
                    "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "size_bytes": stat.st_size
                }
            except OSError:
                continue

        return sessions

    def delete_session(self, session_id: str) -> bool:
        """Delete a session.

        Args:
            session_id: Session identifier to delete

        Returns:
            True if deleted successfully, False otherwise
        """
        db_path = self.storage_dir / f"{session_id}.db"
        try:
            db_path.unlink(missing_ok=True)
            return True
        except OSError:
            return False

    def cleanup_old_sessions(self, max_age_days: int = 30) -> int:
        """Clean up sessions older than specified age.

        Args:
            max_age_days: Maximum age in days

        Returns:
            Number of sessions cleaned up
        """
        cutoff_time = datetime.utcnow().timestamp() - (max_age_days * 24 * 60 * 60)
        cleaned_count = 0

        for db_file in self.storage_dir.glob("*.db"):
            try:
                if db_file.stat().st_mtime < cutoff_time:
                    db_file.unlink()
                    cleaned_count += 1
            except OSError:
                continue

        return cleaned_count

    def get_session_stats(self) -> Dict[str, Any]:
        """Get statistics about stored sessions.

        Returns:
            Dictionary with session statistics
        """
        sessions = self.list_sessions()
        total_size = sum(info["size_bytes"] for info in sessions.values())

        return {
            "total_sessions": len(sessions),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "storage_location": str(self.storage_dir)
        }