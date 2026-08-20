import pandas as pd

INPUT_FILE = "data/ind_nifty500list.csv"
OUTPUT_FILE = "data/nifty500.csv"

df = pd.read_csv(INPUT_FILE)

output_df = pd.DataFrame()

output_df["symbol"] = df["Symbol"]
output_df["sector"] = df["Industry"]

output_df.to_csv(
    OUTPUT_FILE,
    index=False
)

print("\nConversion Complete\n")

print(output_df.head())

print(
    f"\nTotal Symbols: {len(output_df)}"
)