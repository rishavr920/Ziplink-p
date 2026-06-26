CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

def encode(num: int) -> str:
    """
    Encode an integer to a Base62 string.
    """
    if num == 0:
        return "0"
        
    encoded = []
    while num > 0:
        num, remainder = divmod(num, 62)
        encoded.append(CHARS[remainder])
        
    return "".join(reversed(encoded))

def decode(s: str) -> int:
    """
    Decode a Base62 string back to an integer.
    """
    num = 0
    for char in s:
        num = num * 62 + CHARS.index(char)
    return num
