"""Centralized logging configuration for CyberAgents."""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    log_to_file: bool = True,
    results_dir: Optional[Path] = None,
    log_filename: Optional[str] = None,
    create_run_folder: bool = True
) -> tuple[logging.Logger, Optional[Path]]:
    """Set up centralized logging for CyberAgents.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Whether to log to file in addition to console
        results_dir: Directory to store log files (defaults to 'results/')
        log_filename: Specific log filename (auto-generated if not provided)
        create_run_folder: Whether to create a timestamped subfolder for this run

    Returns:
        Tuple of (configured logger instance, run folder path if created)
    """
    # Create logger
    logger = logging.getLogger("cyberagents")
    logger.setLevel(getattr(logging, log_level.upper()))

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))

    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(formatter)

    # Add console handler
    logger.addHandler(console_handler)

    # File handler (if requested)
    run_folder = None
    if log_to_file:
        if results_dir is None:
            results_dir = Path("results")
        results_dir.mkdir(exist_ok=True)

        # Create run folder if requested
        if create_run_folder:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            run_folder = results_dir / f"run_{timestamp}"
            run_folder.mkdir(exist_ok=True)
            results_dir = run_folder

        if log_filename is None:
            if create_run_folder:
                log_filename = "cyberagents.log"
            else:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                log_filename = f"cyberagents_{timestamp}.log"

        log_file = results_dir / log_filename
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(getattr(logging, log_level.upper()))
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Log the log file location
        print(f"📝 Logging to: {log_file}")

    return logger, run_folder


def get_logger(name: str = "cyberagents") -> logging.Logger:
    """Get a logger instance for the given name."""
    return logging.getLogger(f"cyberagents.{name}")


# Global logger instance
logger, _ = setup_logging()