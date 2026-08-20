import pandas as pd

df = pd.read_csv("data/nifty500.csv")

print(f"Total Symbols: {len(df)}")

print(df.head())