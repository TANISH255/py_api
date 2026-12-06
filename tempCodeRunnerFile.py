import random
from datetime import datetime

print("=" * 40)
print("🚀 Python Test Program")
print("=" * 40)

name = input("Enter your name: ")

lucky_number = random.randint(1, 100)

print(f"\nHello, {name}!")
print(f"Your lucky number is: {lucky_number}")
print(f"Current time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if lucky_number % 2 == 0:
    print("🎉 Your lucky number is even!")
else:
    print("🔥 Your lucky number is odd!")

print("\nHave a great day! 😄")
