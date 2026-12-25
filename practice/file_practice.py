
# Create and write information into a file

with open("my_first_file.txt", "w", encoding="utf-8") as file:
    file.write("Hello! This is my first saved file.")
    file.write("\nI am learning Python file handling.")

print("File saved successfully!")

# Read information from the file

with open("my_first_file.txt", "r", encoding="utf-8") as file:
    content = file.read()

print("\n===== FILE CONTENT =====")
print(content)
with open("my_first_file.txt","a",encoding="utf_8") as file:
    file.write("\n that is the third line ASAP")
print("new info added")
with open("my_first_file.txt", "r", encoding="utf-8") as file:
    content = file.read()

print("\n===== UPDATED FILE =====")
print(content)