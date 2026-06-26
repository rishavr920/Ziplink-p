import time
from app.utils.snowflake import generate_id, extract_timestamp

def test_snowflake_uniqueness():
    # Generate 1000 IDs quickly and check for duplicates
    ids = [generate_id() for _ in range(1000)]
    assert len(ids) == 1000
    assert len(set(ids)) == 1000  # Set filters duplicates; should still be 1000

def test_snowflake_ordering():
    id1 = generate_id()
    time.sleep(0.005)  # Wait 5ms
    id2 = generate_id()
    assert id2 > id1

def test_snowflake_timestamp_extraction():
    now_ms = time.time()
    snowflake_id = generate_id()
    extracted_ts = extract_timestamp(snowflake_id)
    
    # Difference should be less than 1 second (1000ms)
    assert abs(now_ms - extracted_ts) < 1.0
