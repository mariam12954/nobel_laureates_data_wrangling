from load_raw import load_nobel

laureates = load_nobel()

print("Total laureates:", len(laureates))

# Inspect the first laureate
first = laureates[0]

print("\n1. AVAILABLE FIELDS")
print(first.keys())

print("\n2. LAUREATE ID")
print(first.get("id"))

print("\n3. NAME")
print(first.get("knownName") or first.get("orgName"))

print("\n4. GENDER")
print(first.get("gender"))

print("\n5. BIRTH INFORMATION")
print(first.get("birth"))

print("\n6. NOBEL PRIZES")
print(first.get("nobelPrizes"))