"""
Train model script for SITRS AI categorization. Trains TF-IDF + Naive Bayes classifier.
It expects sample data in sample_data/sample_issues.csv with columns: description, category, priority
This script will produce models/model.pkl file (a pipeline predicting 'category||priority').
"""
import os
import pickle
import csv
import json
import re

BASE = os.path.dirname(__file__)
SAMPLE = os.path.join(BASE, 'sample_data', 'sample_issues.csv')
MODEL_DIR = os.path.join(BASE, 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'model.pkl')
FALLBACK_PATH = os.path.join(MODEL_DIR, 'fallback.json')

os.makedirs(MODEL_DIR, exist_ok=True)

# Small built-in stopwords so we don't strictly require NLTK for fallback
BUILTIN_STOPWORDS = {
    'the','and','is','in','to','of','for','on','with','a','an','it','this','that','i','you','we','they','be'
}


def tokenize(text):
    text = (text or '').lower()
    tokens = re.findall(r"\b[a-z]{2,}\b", text)
    return [t for t in tokens if t not in BUILTIN_STOPWORDS]


# Try to use sklearn/pandas if available; otherwise build a simple fallback rule-based model
try:
    import pandas as pd
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import classification_report
    import nltk
    nltk.download('stopwords')
    from nltk.corpus import stopwords
    SKLEARN_AVAILABLE = True
except Exception:
    SKLEARN_AVAILABLE = False

if __name__ == '__main__':
    if SKLEARN_AVAILABLE:
        print('Loading sample data with pandas...')
        df = pd.read_csv(SAMPLE)
        # combine category and priority into single label to predict both
        df['label'] = df['category'].str.strip() + '||' + df['priority'].str.strip()

        X = df['description']
        y = df['label']

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        pipe = Pipeline([
            ('tfidf', TfidfVectorizer(stop_words=stopwords.words('english'))),
            ('nb', MultinomialNB())
        ])

        print('Training model (sklearn)...')
        pipe.fit(X_train, y_train)

        print('Evaluating...')
        preds = pipe.predict(X_test)
        print(classification_report(y_test, preds))

        print('Saving sklearn model to', MODEL_PATH)
        with open(MODEL_PATH, 'wb') as f:
            pickle.dump(pipe, f)

        print('Training complete (sklearn).')
    else:
        # Fallback: create keyword frequencies per category and priority
        print('Sklearn/pandas not available - building fallback keyword model...')
        cat_token_counts = {}
        pr_token_counts = {}
        cat_counts = {}

        with open(SAMPLE, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                desc = row.get('description','')
                cat = (row.get('category') or 'Uncategorized').strip()
                pr = (row.get('priority') or 'Low').strip()
                toks = tokenize(desc)
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
                if cat not in cat_token_counts:
                    cat_token_counts[cat] = {}
                for t in toks:
                    cat_token_counts[cat][t] = cat_token_counts[cat].get(t, 0) + 1
                # priority tokens as well
                if pr not in pr_token_counts:
                    pr_token_counts[pr] = {}
                for t in toks:
                    pr_token_counts[pr][t] = pr_token_counts[pr].get(t, 0) + 1

        fallback = {
            'categories': cat_token_counts,
            'priorities': pr_token_counts,
            'category_counts': cat_counts
        }
        with open(FALLBACK_PATH, 'w', encoding='utf-8') as f:
            json.dump(fallback, f, indent=2)
        print('Fallback model written to', FALLBACK_PATH)
        print('Training complete (fallback).')
