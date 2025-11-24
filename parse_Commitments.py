import re
import pandas as pd

# Load raw text
with open("Commitments.md", "r", encoding="utf-8") as f:
    raw = f.read()

# Split blocks by blank lines
blocks = [b.strip() for b in raw.split("\n\n") if b.strip()]

data = []

for block in blocks:
    text = " ".join(block.split())  # normalize whitespace

    # Commitment text: strip confidence/outcomes away
    commit_match = re.search(r"(?:Commitment.*?:|New commitment:)?\s*(I will.*?)(?=\(|\d+%|$)", text, re.IGNORECASE)
    commitment_text = commit_match.group(1).strip() if commit_match else None

    # Confidence: e.g., "85%" or "75% confidence" or "I am 85% sure"
    conf_match = re.search(r"(\d+)\s*%+", text)
    confidence = int(conf_match.group(1)) if conf_match else None

    # Deadline (phrase after "by")
    deadline_match = re.search(r"\bby\s+([^.)]+)", text, re.IGNORECASE)
    deadline = deadline_match.group(1).strip() if deadline_match else None

    # Outcome: achieved or failed
    outcome = None
    if re.search(r"achieved", text, re.IGNORECASE):
        outcome = "Achieved"
    elif re.search(r"failed", text, re.IGNORECASE):
        outcome = "Failed"

    # Completion time: look for "at ~7pm" or "(finished at ~9pm)" or "~1:28pm"
    comp_match = re.search(r"at\s*~?(\d{1,2}:\d{2}\s*[ap]m|\d{1,2}\s*[ap]m)", text, re.IGNORECASE)
    completion = comp_match.group(1).strip() if comp_match else None

    data.append({
        "raw_text": text,
        "commitment": commitment_text,
        "confidence": confidence,
        "deadline_raw": deadline,
        "outcome": outcome,
        "completion_raw": completion
    })

# Create DataFrame
df = pd.DataFrame(data)

# Convert times to delta if possible
df["confidence_float"] = df["confidence"] / 100

# Save to CSV
df.to_csv("parsed_commitments.csv", index=False)
print(df)
print("\nSaved parsed_commitments.csv!")
