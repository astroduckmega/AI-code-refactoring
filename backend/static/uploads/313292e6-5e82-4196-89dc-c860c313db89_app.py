def is_palindrome(s):
    # Remove non-alphanumeric characters and convert to lowercase for real-world checks
    cleaned = "".join(c.lower() for c in s if c.isalnum())
    return cleaned == cleaned[::-1]

# Example
print(is_palindrome("A man, a plan, a canal: Panama")) # Output: True   