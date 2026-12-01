class Student:

    def __init__(self, n, m1, m2, m3):
        self.n = n
        self.m1 = m1
        self.m2 = m2
        self.m3 = m3

    def display(self):

        total = self.m1 + self.m2 + self.m3
        avg = total / 3

        print("Student:", self.n)
        print("Total:", total)
        print("Average:", avg)

        if avg >= 90:
            print("Grade: A")
        elif avg >= 75:
            print("Grade: B")
        elif avg >= 60:
            print("Grade: C")
        else:
            print("Grade: D")

        if avg >= 40:
            print("Status: Pass")
        else:
            print("Status: Fail")

        print("---------------------")


students = []

students.append(Student("Alice", 95, 90, 88))
students.append(Student("Bob", 60, 55, 70))
students.append(Student("Charlie", 35, 40, 30))

for s in students:

    total = s.m1 + s.m2 + s.m3
    avg = total / 3

    print("Student:", s.n)
    print("Total:", total)
    print("Average:", avg)

    if avg >= 90:
        print("Grade: A")
    elif avg >= 75:
        print("Grade: B")
    elif avg >= 60:
        print("Grade: C")
    else:
        print("Grade: D")

    if avg >= 40:
        print("Status: Pass")
    else:
        print("Status: Fail")

    print("---------------------")