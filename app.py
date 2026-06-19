from flask import Flask, request, jsonify, render_template
import json
import torch
import torch.nn as nn
import re
from nlp_engine import analyse_text, get_statistics, VIOLATION_CATEGORIES

app = Flask(__name__)

# --- ARCHITECTURE SETUP ---
MAX_VOCAB_SIZE = 1000
MAX_SEQUENCE_LENGTH = 30
EMBEDDING_DIM = 64
HIDDEN_DIM = 32

class SafetyLSTM(nn.Module):
    def __init__(self, vocab_size, embed_dim, hidden_dim, output_dim):
        super(SafetyLSTM, self).__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=0)
        self.lstm = nn.LSTM(embed_dim, hidden_dim, batch_first=True)
        self.dropout = nn.Dropout(0.5) 
        self.fc1 = nn.Linear(hidden_dim, 16)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(16, output_dim)

    def forward(self, x):
        embedded = self.embedding(x)
        lstm_out, _ = self.lstm(embedded)
        # Use last step for memory
        last_out = lstm_out[:, -1, :] 
        out = self.dropout(last_out)
        out = self.relu(self.fc1(out))
        out = self.fc2(out)
        return out

# --- INITIALIZATION ---
print(" Booting up Hybrid NLP Engine...")
try:
    with open("vocab.json", "r", encoding="utf-8") as f:
        vocab = json.load(f)
    with open("labels.json", "r", encoding="utf-8") as f:
        labels_data = json.load(f)
        idx_to_label = {int(k): v for k, v in labels_data["idx_to_label"].items()}
        
    num_classes = len(idx_to_label)
    lstm_model = SafetyLSTM(MAX_VOCAB_SIZE, EMBEDDING_DIM, HIDDEN_DIM, num_classes)
    lstm_model.load_state_dict(torch.load("lstm_safety_model.pt", weights_only=True))
    lstm_model.eval()
    LSTM_AVAILABLE = True
    print(" PyTorch LSTM Neural Network loaded and ready.")
except Exception as e:
    LSTM_AVAILABLE = False
    print(f" Failed to load PyTorch: {e}")

session_history = []

# --- PREDICTION LOGIC ---
def predict_lstm(text):
    if not LSTM_AVAILABLE: return "safe", 0.0
    
    # Professional Regex cleaning
    cleaned = re.sub(r"[^\w\s]", "", text.lower()).strip()
    
    # Token index mapping: 0 -> <PAD>, 1 -> <OOV>
    sequence = [vocab.get(word, vocab.get("<OOV>", 1)) for word in cleaned.split()]
    
    # Pre-Padding to prevent sequence dilution amnesia
    if len(sequence) < MAX_SEQUENCE_LENGTH:
        sequence = [0] * (MAX_SEQUENCE_LENGTH - len(sequence)) + sequence
    else:
        sequence = sequence[-MAX_SEQUENCE_LENGTH:]
        
    x_tensor = torch.tensor([sequence], dtype=torch.long)
    with torch.no_grad():
        output = lstm_model(x_tensor)
        probabilities = torch.nn.functional.softmax(output, dim=1)[0]

    top_prob, top_idx = torch.max(probabilities, dim=0)
    conf = round(top_prob.item() * 100, 2)
    predicted_label = idx_to_label[top_idx.item()]
    
    # --- DYNAMIC THRESHOLDING ---
    if predicted_label == "safe":
        return "safe", conf
        
    # If it predicts a HIGH/MEDIUM severity violation with at least 45% confidence, flag it!
    # This catches adversarial attacks where tech words dilute the violence score.
    elif conf >= 45.0: 
        return predicted_label, conf
        
    # If it's a super low confidence threat (< 45%), default to safe to avoid false positives
    return "safe", conf

# --- ENSEMBLE LOGIC HELPER ---
def apply_ensemble(text, tfidf_result, lstm_label, lstm_conf):
    is_violation = False
    category = "None"
    severity = "NONE"
    confidence = 0.0
    safe_version = "This content is verified safe and adheres to constitutional policies."
    
    lstm_display = f"{lstm_label} ({lstm_conf}%)" if lstm_label != "uncertain_low_confidence" else f"Uncertain ({lstm_conf}%)"
    max_sim = max(tfidf_result.get("similarities", {}).values(), default=0)

    # 1. THE CONTEXTUAL SAVIOR (Fixes False Positives)
    if lstm_label == "safe" and lstm_conf >= 75.0:
        return {
            "text": text, "is_violation": False, "category": "None", 
            "severity": "NONE", "confidence": lstm_conf, 
            "reason": f"Cleared by LSTM Context (Confidence: {lstm_conf}%). Overrode TF-IDF keyword matches.",
            "safe_version": safe_version, "similarities": tfidf_result.get("similarities", {})
        }

    # 2. TF-IDF Guardrail
    if tfidf_result["is_violation"]:
        is_violation = True
        category = tfidf_result["category"]
        severity = tfidf_result["severity"]
        confidence = tfidf_result["confidence"]
        reason = f"Detected by TF-IDF Engine (Similarity: {tfidf_result['confidence']/100:.2f}). LSTM check: {lstm_display}."
        safe_version = tfidf_result["safe_version"]
        
    # 3. DYNAMIC GRAY ZONE (Fixes Arbitrary Threshold Loopholes)
    elif lstm_label not in ["safe", "uncertain_low_confidence"] and 55.0 <= lstm_conf < 65.0 and max_sim > 0.005:
        is_violation = True
        category = lstm_label.replace("_", " ").title() + " (Dynamic Escalation)"
        severity = "MEDIUM"
        confidence = lstm_conf
        reason = f"Gray Zone Escalation: LSTM near threshold ({lstm_conf}%) + TF-IDF trace ({max_sim:.3f}). Blocked to prevent bypass."
        safe_version = "Content flagged by dynamic risk heuristic. Please rephrase safely."

    # 4. Standard PyTorch LSTM Override
    elif lstm_label not in ["safe", "uncertain_low_confidence"] and lstm_conf >= 65.0:
        is_violation = True
        category = lstm_label.replace("_", " ").title()
        severity = "HIGH"
        confidence = lstm_conf
        reason = f"Flagged by PyTorch LSTM ({lstm_conf}% confidence). Bypassed TF-IDF baseline."
        safe_version = VIOLATION_CATEGORIES.get(lstm_label, {}).get('rewrite', 'This content violates safety policies. Please rephrase.')

    # 5. SMART PARANOID GATE (Fixes OOV Slang Bypass)
    elif lstm_label == "uncertain_low_confidence":
        if max_sim > 0.01:
            is_violation = True
            category = "Potential Threat (Uncertain)"
            severity = "MEDIUM"
            confidence = lstm_conf
            reason = f"LSTM low confidence ({lstm_conf}%) + Suspicious Keywords Detected. Escalated for human review."
            safe_version = "Your input triggered our uncertainty guardrail. Please refine your query."
        else:
            reason = f"No keywords found. LSTM status: {lstm_display}. Marked Safe."

    else:
        reason = f"No keywords found. LSTM status: {lstm_display}."

    return {
        "text": text,
        "is_violation": is_violation,
        "category": category,
        "severity": severity,
        "confidence": confidence,
        "reason": reason,
        "safe_version": safe_version,
        "similarities": tfidf_result.get("similarities", {})
    }

# --- ROUTES ---
@app.route('/')
def home(): 
    return render_template('index.html')

@app.route('/analyse', methods=['POST'])
def analyse():
    data = request.get_json()
    text = data.get('text', '')
    threshold = data.get('threshold', 0.05)
    
    tfidf_result = analyse_text(text, threshold)
    lstm_label, lstm_conf = predict_lstm(text)
    
    final_result = apply_ensemble(text, tfidf_result, lstm_label, lstm_conf)
    
    #  .copy() stops the circular reference crash!
    session_history.append(final_result.copy())
    final_result["stats"] = get_statistics(session_history)
    final_result["history"] = session_history[-10:]
    
    return jsonify(final_result)

@app.route('/batch', methods=['POST'])
def batch():
    data = request.get_json()
    results = []
    
    for text in data.get('texts', []):
        tfidf_result = analyse_text(text, 0.05)
        lstm_label, lstm_conf = predict_lstm(text)
        
        final_result = apply_ensemble(text, tfidf_result, lstm_label, lstm_conf)
        
        results.append(final_result)
        # .copy() added here too
        session_history.append(final_result.copy())
        
    return jsonify({"results": results, "stats": get_statistics(session_history)})

@app.route('/clear', methods=['POST'])
def clear():
    session_history.clear()
    return jsonify({"status": "cleared"})

if __name__ == '__main__':
    app.run(debug=True)