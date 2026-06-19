import csv
import json
import torch
import torch.nn as nn
import torch.optim as optim

DATA_FILE = "safety_dataset.csv"
MAX_VOCAB_SIZE = 1000
MAX_SEQUENCE_LENGTH = 30
EMBEDDING_DIM = 64
HIDDEN_DIM = 32

print(" Starting Pure-Python Data Pipeline & PyTorch LSTM...")

# 1. Native Python CSV Extraction (NO PANDAS)
texts = []
labels = []
try:
    with open(DATA_FILE, mode='r', encoding='utf-8') as file:
        reader = csv.reader(file)
        next(reader)  # Skip header
        for row in reader:
            if len(row) == 2:
                texts.append(row[0])
                labels.append(row[1])
    print(f" Loaded {len(texts)} rows using native Python.")
except FileNotFoundError:
    print(f" Error: {DATA_FILE} not found. Run generate_dataset.py first!")
    exit()

# 2. Pure Python Tokenizer (NO SCIKIT/KERAS)
print(" Building custom Tokenizer dictionary...")
word_counts = {}
for text in texts:
    cleaned = text.lower().replace(".", "").replace(",", "").replace("?", "")
    for word in cleaned.split():
        word_counts[word] = word_counts.get(word, 0) + 1

sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
vocab = {"<PAD>": 0, "<OOV>": 1}
for idx, (word, _) in enumerate(sorted_words[:MAX_VOCAB_SIZE - 2]):
    vocab[word] = idx + 2

# 3. String-To-Index Array Transformation & PRE-PADDING
print(" Vectorizing string data nodes and applying Pre-Padding...")
X_padded = []
for text in texts:
    cleaned = text.lower().replace(".", "").replace(",", "").replace("?", "")
    sequence = [vocab.get(word, vocab["<OOV>"]) for word in cleaned.split()]
    
    #  THE FIX: Zeros at the START, words at the END
    if len(sequence) < MAX_SEQUENCE_LENGTH:
        sequence = [0] * (MAX_SEQUENCE_LENGTH - len(sequence)) + sequence
    else:
        sequence = sequence[-MAX_SEQUENCE_LENGTH:] # Keep the end of long sentences
    X_padded.append(sequence)

# 4. Pure Python Label Encoder
print(" Indexing labels...")
unique_labels = sorted(list(set(labels)))
label_to_idx = {label: i for i, label in enumerate(unique_labels)}
idx_to_label = {i: label for i, label in enumerate(unique_labels)}
y_encoded = [label_to_idx[l] for l in labels]
num_classes = len(unique_labels)

# --- ONLY PYTORCH BELOW THIS LINE ---

# Convert Python lists to PyTorch Tensors
X_tensor = torch.tensor(X_padded, dtype=torch.long)
y_tensor = torch.tensor(y_encoded, dtype=torch.long)

# 5. Define PyTorch LSTM Model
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
        last_out = lstm_out[:, -1, :]
        out = self.dropout(last_out)
        out = self.relu(self.fc1(out))
        out = self.fc2(out)
        return out

print(" Initializing Neural Network...")
model = SafetyLSTM(MAX_VOCAB_SIZE, EMBEDDING_DIM, HIDDEN_DIM, num_classes)
criterion = nn.CrossEntropyLoss()
optimizer = optim.Adam(model.parameters(), lr=0.005)

# 6. Training Loop
print(" Training model...")
epochs = 15
for epoch in range(epochs):
    model.train()
    optimizer.zero_grad()
    
    outputs = model(X_tensor)
    loss = criterion(outputs, y_tensor)
    loss.backward()
    optimizer.step()
    
    if (epoch + 1) % 3 == 0:
        print(f"Epoch [{epoch+1}/{epochs}], Loss: {loss.item():.4f}")

# 7. Save Models and Configs
print(" Saving execution components...")
torch.save(model.state_dict(), "lstm_safety_model.pt")

with open("vocab.json", "w", encoding="utf-8") as f:
    json.dump(vocab, f)

with open("labels.json", "w", encoding="utf-8") as f:
    json.dump({"label_to_idx": label_to_idx, "idx_to_label": idx_to_label}, f)

print(" DONE! PyTorch LSTM trained and saved.")