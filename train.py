# Step 1: train a tiny AI that understands what a message means (intent)
import pandas as pd, joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

data = pd.read_csv("data/training_data.csv")
model = make_pipeline(
    TfidfVectorizer(ngram_range=(1, 2)),
    LogisticRegression(C=20, max_iter=1000),
)
model.fit(data["text"], data["label"])
joblib.dump(model, "model/my_ai.joblib")
print(f"Trained on {len(data)} examples. Saved to model/my_ai.joblib")
