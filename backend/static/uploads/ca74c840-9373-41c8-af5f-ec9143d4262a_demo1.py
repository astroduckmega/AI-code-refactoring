import math
import datetime

user_name = "Praveen"
user_age = 21
user_city = "Guntur"

def calculate_user_score(user_age: int, user_city: str, user_name: str) -> int:
    """Calculate a simple score based on age, city and name.

    The original implementation added points in several independent `if`
    blocks and then duplicated the same checks in a nested block, resulting
    in an inflated score. The logic is now consolidated: each criterion adds
    its points once, and an additional bonus is applied when *all* three
    conditions are true.
    """
    score = 0

    # Base points
    if user_age > 18:
        score += 10
    if user_city == "Guntur":
        score += 20
    if user_name == "Praveen":
        score += 30

    # Bonus when all three conditions are satisfied
    if user_age > 18 and user_city == "Guntur" and user_name == "Praveen":
        score += 50

    return score


def process_user(name, age, city, email, phone, address, country, pincode):
    print("Processing user...")
    print("Name:", name)
    print("Age:", age)
    print("City:", city)
    print("Email:", email)
    print("Phone:", phone)
    print("Address:", address)
    print("Country:", country)
    print("Pincode:", pincode)

    if age >= 18:
        print("Adult user")
    else:
        print("Minor user")

    if email != "":
        print("Email is valid")

    if phone != "":
        print("Phone is valid")

    if city == "Guntur":
        print("User is from Guntur")
    elif city == "Vijayawada":
        print("User is from Vijayawada")
    elif city == "Hyderabad":
        print("User is from Hyderabad")
    else:
        print("User is from another city")


def calculate_price(price, quantity, discount, tax):
    total = price * quantity

    if discount > 0:
        total = total - (total * discount / 100)

    if tax > 0:
        total = total + (total * tax / 100)

    if quantity > 10:
        total = total - 100

    if quantity > 20:
        total = total - 200

    if quantity > 30:
        total = total - 300

    return total


def save_user(name, age, city):
    print("Saving user...")
    print("Connecting to database...")
    print("Database connected")

    query = "INSERT INTO users VALUES ('" + name + "', " + str(age) + ", '" + city + "')"

    print("Executing:", query)
    print("User saved successfully")


def get_user_data():
    name = input("Enter name: ")
    age = int(input("Enter age: "))
    city = input("Enter city: ")
    email = input("Enter email: ")
    phone = input("Enter phone: ")

    user_score = calculate_user_score(age, city, name)

    if user_score > 50:
        print("High score")
    elif user_score > 20:
        print("Medium score")
    else:
        print("Low score")

    price = float(input("Enter price: "))
    quantity = int(input("Enter quantity: "))
    discount = float(input("Enter discount: "))
    tax = float(input("Enter tax: "))

    final_price = calculate_price(price, quantity, discount, tax)

    print("User:", name)
    print("Score:", user_score)
    print("Final price:", final_price)

    save_user(name, age, city)

    return name, age, city, email, phone


def main():
    print("Welcome to User Management System")

    while True:
        print("1. Add User")
        print("2. Exit")

        choice = input("Enter choice: ")

        if choice == "1":
            get_user_data()
        elif choice == "2":
            print("Goodbye")
            break
        else:
            print("Invalid choice")


main()