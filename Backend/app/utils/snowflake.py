import time
import os
import threading
from loguru import logger

# Snowflake configuration
EPOCH = 1609459200000  # 2021-01-01 00:00:00 UTC (custom epoch)
WORKER_ID_BITS = 10    # 10 bits = 1024 workers max
SEQUENCE_BITS = 12     # 12 bits = 4096 IDs per millisecond per worker

MAX_WORKER_ID = (1 << WORKER_ID_BITS) - 1  # 1023
MAX_SEQUENCE = (1 << SEQUENCE_BITS) - 1    # 4095

TIMESTAMP_SHIFT = WORKER_ID_BITS + SEQUENCE_BITS  # 22
WORKER_ID_SHIFT = SEQUENCE_BITS                   # 12

# Get worker ID from environment (default to process ID based fallback)
try:
    env_worker_id = int(os.environ.get("WORKER_ID", -1))
    if env_worker_id >= 0:
        WORKER_ID = env_worker_id
    else:
        WORKER_ID = os.getpid() % (MAX_WORKER_ID + 1)
except ValueError:
    WORKER_ID = os.getpid() % (MAX_WORKER_ID + 1)

# Validate worker ID
if WORKER_ID < 0 or WORKER_ID > MAX_WORKER_ID:
    raise ValueError(f"Worker ID must be between 0 and {MAX_WORKER_ID}")

# Generator state variables
sequence = 0
last_timestamp = -1
lock = threading.Lock()

def get_current_timestamp() -> int:
    """Get current timestamp in milliseconds (relative to custom epoch)."""
    return int(time.time() * 1000) - EPOCH

def wait_next_millisecond(last_ts: int) -> int:
    """Wait until the next millisecond."""
    timestamp = get_current_timestamp()
    while timestamp <= last_ts:
        time.sleep(0.0001)  # Sleep briefly to avoid busy waiting
        timestamp = get_current_timestamp()
    return timestamp

def generate_id() -> int:
    """
    Generate the next unique 64-bit Snowflake ID.
    Thread-safe and process-safe implementation.
    """
    global sequence, last_timestamp
    
    with lock:
        timestamp = get_current_timestamp()
        
        # Check if clock moved backwards
        if timestamp < last_timestamp:
            offset = last_timestamp - timestamp
            logger.error(f"Clock moved backwards. Refusing to generate ID for {offset}ms")
            raise RuntimeError(f"Clock moved backwards. Refusing to generate ID for {offset}ms")
            
        if timestamp == last_timestamp:
            # Same millisecond - increment sequence
            sequence = (sequence + 1) & MAX_SEQUENCE
            if sequence == 0:
                # Sequence overflow, wait for next millisecond
                timestamp = wait_next_millisecond(last_timestamp)
        else:
            # New millisecond - reset sequence
            sequence = 0
            
        last_timestamp = timestamp
        
        # Shift and OR parts to get the 64-bit ID
        generated_id = (
            (timestamp << TIMESTAMP_SHIFT) |
            (WORKER_ID << WORKER_ID_SHIFT) |
            sequence
        )
        
        logger.debug(
            f"Snowflake ID generated: {generated_id} "
            f"(ts: {timestamp}, worker: {WORKER_ID}, seq: {sequence})"
        )
        
        return generated_id

def extract_timestamp(snowflake_id: int) -> float:
    """Extract creation timestamp (epoch milliseconds) from a Snowflake ID."""
    timestamp_offset = snowflake_id >> TIMESTAMP_SHIFT
    return (timestamp_offset + EPOCH) / 1000.0

def init_snowflake():
    """Initialize and log the Snowflake configuration."""
    logger.info(
        f"Snowflake ID generator initialized (Worker ID: {WORKER_ID}, "
        f"Max Workers: {MAX_WORKER_ID + 1}, Max IDs/ms: {MAX_SEQUENCE + 1})"
    )

# Automatically initialize on import
init_snowflake()
