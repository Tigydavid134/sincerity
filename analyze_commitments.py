import pandas as pd
df = pd.read_csv("parsed_commitments.csv")
print("Loaded rows:", len(df))
print(df.head())
# Convert confidence to a float 0–1
if 'stated_confidence_pct' in df.columns:
    df['confidence_float'] = df['stated_confidence_pct'].astype(float) / 100
df['outcome_binary'] = df['outcome'].map({
    'Achieved': 1,
    'Failed': 0
})

df['deadline_raw'] = df['deadline_raw'].str.replace(r"[^0-9apm :/.-]", "", regex=True)
df['completion_raw'] = df['completion_raw'].str.replace(r"[^0-9apm :/.-]", "", regex=True)

df['deadline'] = pd.to_datetime(df['deadline_raw'], errors='coerce')
df['completion'] = pd.to_datetime(df['completion_raw'], errors='coerce')

df['delta_minutes'] = (df['completion'] - df['deadline']).dt.total_seconds() / 60

from sklearn.linear_model import LogisticRegression

# Only keep rows with confidence + outcome
model_df = df.dropna(subset=['confidence_float', 'outcome_binary'])

X = model_df[['confidence_float']]
y = model_df['outcome_binary']

model = LogisticRegression()
model.fit(X, y)

print("Model trained.")


for c in [0.5, 0.6, 0.7, 0.8, 0.9]:
    prob = model.predict_proba([[c]])[0][1]
    print(f"Stated confidence {int(c*100)}% → calibrated {prob*100:.1f}%")
