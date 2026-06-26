from app.utils.base62 import encode, decode

def test_base62_zero():
    assert encode(0) == "0"

def test_base62_single_chars():
    # Test boundary characters
    assert encode(9) == "9"
    assert encode(10) == "a"
    assert encode(35) == "z"
    assert encode(36) == "A"
    assert encode(61) == "Z"

def test_base62_roundtrip():
    # Large numbers (like Snowflake IDs)
    test_number = 180374189345091840
    encoded = encode(test_number)
    decoded = decode(encoded)
    assert decoded == test_number
    assert isinstance(encoded, str)
