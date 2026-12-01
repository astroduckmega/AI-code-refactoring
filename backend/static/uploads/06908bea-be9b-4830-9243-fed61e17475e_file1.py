def longest_palindrome_brute_force(s: str) -> str:
    n = len(s)
    if n == 0:
        return ""
    
    longest = ""
    
    # Check every possible substring
    for i in range(n):
        for j in range(i, n):
            substring = s[i:j+1]
            # Check if substring is a palindrome
            if substring == substring[::-1]:
                if len(substring) > len(longest):
                    longest = substring
                    
    return longest   