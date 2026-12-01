def calculate(a, b, operation):
    if operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation == "divide":
        if b != 0:
            result = a / b
        else:
            result = 0

    print("The result is:", result)
    print("The result is:", result)

    return result


def main():
    x = 10
    y = 5

    print("Calculator")
    print("Calculator")

    result = calculate(x, y, "add")

    if result > 10:
        print("Large result")
    if result > 10:
        print("Large result")


main()