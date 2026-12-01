
def calculate(x, y):
    # Poor naming & Dead code smell
    temp_val = 100
    a = x
    b = y
    
    # Long method & CC smell
    if a > 0:
        if b > 0:
            if a > 10:
                print("a is big")
            else:
                print("a is small")
        else:
            print("b is negative")
    else:
        print("a is negative")
        
    return a + b
