import os
import pandas as pd

from load_raw import load_nobel


def get_english(value):
    """Extract English text from an API dictionary."""
    if isinstance(value, dict):
        return value.get("en")

    return value


def flatten_nobel_for_profile(laureates):

    rows = []

    for laureate in laureates:

        birth = laureate.get("birth") or {}
        place = birth.get("place") or {}

        prizes = laureate.get("nobelPrizes") or [{}]

        for prize in prizes:

            rows.append({

                "laureate_id": laureate.get("id"),

                "name": (
                    get_english(laureate.get("knownName"))
                    or get_english(laureate.get("orgName"))
                ),

                "is_org": "orgName" in laureate,

                "gender": laureate.get("gender"),

                "birth_date": birth.get("date"),

                "birth_country": get_english(
                    place.get("country")
                ),

                "birth_country_now": get_english(
                    place.get("countryNow")
                ),

                "award_year": prize.get("awardYear"),

                "category": get_english(
                    prize.get("category")
                ),

                "date_awarded": prize.get("dateAwarded"),

                "portion": prize.get("portion"),

                "motivation": get_english(
                    prize.get("motivation")
                )

            })

    return pd.DataFrame(rows).replace({"": pd.NA})


# 1. Load API records
laureates = load_nobel()

print("Loaded laureates:", len(laureates))


# 2. Flatten the nested records
nobel_prizes = flatten_nobel_for_profile(laureates)


# 3. Inspect the result
print("\nDATASET SHAPE")
print(nobel_prizes.shape)

print("\nDATASET COLUMNS")
print(nobel_prizes.columns.tolist())

print("\nFIRST FIVE ROWS")
print(nobel_prizes.head())


# 4. Save an exploratory preview
os.makedirs("data/interim", exist_ok=True)

output_path = "data/interim/nobel_prize_preview.csv"

nobel_prizes.to_csv(output_path, index=False)

print("\nSaved:", output_path)

print("\nBASIC CHECKS")

print(
    "Duplicate laureate-prize rows:",
    nobel_prizes.duplicated(
        ["laureate_id", "award_year", "category"]
    ).sum()
)

print(
    "Number of different prize years:",
    nobel_prizes["award_year"].nunique()
)

print(
    "Prize categories:",
    nobel_prizes["category"].dropna().unique()
)

print(
    "Number of organizations:",
    nobel_prizes["is_org"].sum()
)

print(
    "Laureates with multiple prize rows:",
    (nobel_prizes.groupby("laureate_id").size() > 1).sum()
)