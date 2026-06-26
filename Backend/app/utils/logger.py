import sys
import os
from loguru import logger

# Ensure logs directory exists
LOGS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../logs"))
os.makedirs(LOGS_DIR, exist_ok=True)

# Remove the default Loguru sink
logger.remove()

# Config parameters from environment
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
IS_PRODUCTION = os.environ.get("NODE_ENV") == "production"

# 1. Configure stdout logging
if IS_PRODUCTION:
    # Structured JSON log serialization for production
    logger.add(
        sys.stdout,
        level=LOG_LEVEL,
        serialize=True,
        backtrace=False,
        diagnose=False,
    )
else:
    # Aesthetic colored logs for development
    logger.add(
        sys.stdout,
        level=LOG_LEVEL,
        format="<green>{time:HH:mm:ss}</green> [<level>{level}</level>]: {message} <dim>{extra}</dim>",
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

# 2. File Logging (Error logs and Combined logs)
logger.add(
    os.path.join(LOGS_DIR, "error.log"),
    level="ERROR",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} - {message}",
    rotation="5 MB",
    retention=5,
    compression="zip"
)

logger.add(
    os.path.join(LOGS_DIR, "combined.log"),
    level=LOG_LEVEL,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} - {message}",
    rotation="5 MB",
    retention=5,
    compression="zip"
)

logger.info("Structured logging initialized via Loguru.")
