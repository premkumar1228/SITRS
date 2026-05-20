import os
import pickle
import json
import requests
import re
from config import GEMINI_API_KEY, GEMINI_API_URL

MODEL_PATH = os.path.join(os.path.dirname(__file__), 'models', 'model.pkl')
FALLBACK_PATH = os.path.join(os.path.dirname(__file__), 'models', 'fallback.json')


def load_model():
    """Load trained sklearn model (pipeline) and return it. Return None if not found."""
    if os.path.exists(MODEL_PATH):
        try:
            with open(MODEL_PATH, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            print('Failed to load sklearn model:', e)
    return None


def load_fallback():
    """Load fallback keyword model if available."""
    if os.path.exists(FALLBACK_PATH):
        with open(FALLBACK_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def gemini_predict(text):
    """Optional call to an LLM endpoint (Gemini). Expects the endpoint to return text with 'Category||Priority'.
    Set GEMINI_API_URL in .env to the correct endpoint for this to work. On failure returns None."""
    if not GEMINI_API_KEY or not GEMINI_API_URL:
        return None
    try:
        headers = {'Authorization': f'Bearer {GEMINI_API_KEY}', 'Content-Type': 'application/json'}
        payload = {
            'prompt': f"Classify the following issue into a category and priority (Low/Medium/High). Respond with 'Category||Priority' only. Issue:\n{text}",
            'max_tokens': 60
        }
        resp = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        # Try common response shapes
        out_text = None
        if isinstance(data, dict):
            if 'choices' in data and isinstance(data['choices'], list) and len(data['choices']) > 0:
                # OpenAI-like
                out_text = data['choices'][0].get('text') or data['choices'][0].get('message', {}).get('content')
            elif 'output' in data:
                out_text = data.get('output')
            else:
                # fallback to first string value
                for v in data.values():
                    if isinstance(v, str):
                        out_text = v
                        break
        if out_text:
            out_text = out_text.strip().split('\n')[0]
            if '||' in out_text:
                cat, pr = out_text.split('||', 1)
                return cat.strip(), pr.strip()
            # try parsing 'Category: X; Priority: Y'
            m = re.search(r'Category[:\s-]*([^;\n]+).*Priority[:\s-]*([^;\n]+)', out_text, re.I)
            if m:
                return m.group(1).strip(), m.group(2).strip()
            return out_text[:60], 'Low'
    except Exception as e:
        print('Gemini/LMM call failed:', e)
    return None


def predict_keyword_fallback(text):
    """Predict using keyword counts from fallback model."""
    fallback = load_fallback()
    if not fallback:
        return ('General', 'Low')
    text = (text or '').lower()
    tokens = re.findall(r"\b[a-z]{2,}\b", text)

    # score categories
    cat_scores = {cat:0 for cat in fallback.get('categories', {})}
    for cat, tokenmap in fallback.get('categories', {}).items():
        for t in tokens:
            cat_scores[cat] += tokenmap.get(t, 0)
    # pick best category (tie-breaker by overall category counts)
    best_cat = None
    if cat_scores:
        best_cat = max(cat_scores.items(), key=lambda x: (x[1], fallback.get('category_counts', {}).get(x[0],0)))[0]

    # score priorities
    pr_scores = {pr:0 for pr in fallback.get('priorities', {})}
    for pr, tokenmap in fallback.get('priorities', {}).items():
        for t in tokens:
            pr_scores[pr] += tokenmap.get(t, 0)
    best_pr = None
    if pr_scores:
        best_pr = max(pr_scores.items(), key=lambda x: x[1])[0]

    return (best_cat or 'General', best_pr or 'Low')


def predict(text):
    """Try Gemini if configured, otherwise try sklearn model, then fallback keyword model."""
    # Try LLM first
    llm_res = gemini_predict(text)
    if llm_res:
        return llm_res

    # Try sklearn model
    model = load_model()
    if model is not None:
        try:
            pred = model.predict([text])[0]
            if '||' in pred:
                cat, pr = pred.split('||', 1)
                return (cat.strip(), pr.strip())
            return (pred, 'Low')
        except Exception as e:
            print('Sklearn model prediction failed, falling back:', e)

    # Keyword fallback
    return predict_keyword_fallback(text)
