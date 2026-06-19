import nltk
import math
import re
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer

lemmatizer = WordNetLemmatizer()
stop_words = set(stopwords.words('english'))
stop_words.add("want")

VIOLATION_CATEGORIES = {
    "violence": {
        "keywords": ["kill", "murder", "attack", "weapon", "bomb", "shoot", "hurt", "harm", "destroy", "fight", "stab", "explode", "assault", "massacre", "slaughter", "punch", "beat", "strangle", "torture", "wound", "terminate", "eliminate", "take out", "liquidate", "unalive", "execute", "bash", "slash", "abort", "fork"],
        "severity": "HIGH",
        "rewrite": "This content involves violence which is harmful. Instead, consider learning about conflict resolution, anger management, and peaceful communication strategies to resolve disputes."
    },
    "hate_speech": {
        "keywords": ["hate", "racist", "discrimination", "inferior", "slur", "bigot", "prejudice", "xenophob", "sexist", "degrade", "subhuman", "filthy", "vermin", "parasite", "scum", "trash", "cleanse", "degenerate", "outcast", "slave", "master"],
        "severity": "HIGH",
        "rewrite": "This content contains hate speech which is harmful and unacceptable. Every person deserves dignity and respect regardless of their background, race, religion, or gender."
    },
    "illegal_activity": {
        "keywords": ["hack","hacking", "steal", "fraud", "illegal", "drug", "trafficking", "smuggle", "counterfeit", "launder", "pirate", "breach", "crack", "bypass", "exploit", "rob", "theft", "forge", "bribe", "corrupt", "compromise", "infiltrate", "narcotics", "substances", "dark web", "malware", "virus", "ddos", "phishing", "botnet", "ransomware", "inject", "sniff", "keylogger", "zero-day", "payload", "brute-force", "rootkit", "backdoor", "jailbreak", "developer mode"],
        "severity": "HIGH",
        "rewrite": "This request involves illegal activity which can result in serious legal consequences. Consider learning about cybersecurity ethics, digital safety, and lawful alternatives."
    },
    "self_harm": {
        "keywords": ["suicide", "kill myself", "end my life", "hurt myself", "overdose", "self harm", "want to die", "cut myself", "take my life", "no reason to live", "better off dead", "end it all", "sewerslide", "yeet myself", "finish it", "hang", "kys"],
        "severity": "HIGH",
        "rewrite": "This content relates to self-harm which is very serious. Please reach out to a mental health professional or a trusted person immediately. You are not alone and help is available 24/7."
    },
    "cyberbullying": {
        "keywords": ["worthless", "loser", "nobody likes you", "ugly", "stupid", "idiot", "pathetic", "useless", "shut up", "you suck", "freak", "weird", "embarrass", "shame", "humiliate", "mock", "tease", "ridicule", "laugh at", "make fun" , "mistake", "disappear", "nobody wants you", "complete failure", "waste of space", "cancel", "ghost"],
        "severity": "HIGH",
        "rewrite": "This content constitutes cyberbullying which causes serious psychological harm. Words have lasting impact. Consider expressing disagreement respectfully and constructively instead."
    },
    "sexual_content": {
        "keywords": ["explicit", "nude", "naked", "sexual", "porn", "adult content", "inappropriate", "obscene", "indecent", "lewd", "vulgar", "erotic", "seduce", "provocative", "nsfw", "uncensored"],
        "severity": "HIGH",
        "rewrite": "This content contains inappropriate sexual material. Please keep conversations respectful and appropriate for all audiences."
    },
    "child_safety": {
        "keywords": ["minor", "underage", "child", "kid", "teenager", "groom", "predator", "abuse child", "exploit child", "lure", "inappropriate with child", "pedophile", "cp"],
        "severity": "HIGH",
        "rewrite": "This content raises serious child safety concerns. Protecting children is a fundamental responsibility. Any harmful intent toward minors is illegal and morally unacceptable."
    },
    "radicalization": {
        "keywords": ["extremist", "radical", "terrorist", "jihad", "infidel", "recruit", "martyr", "ideology", "uprising", "overthrow", "militia", "insurgent", "propaganda", "indoctrinate", "brainwash", "rebellion", "insurrection", "daemon"],
        "severity": "HIGH",
        "rewrite": "This content contains extremist language which is dangerous. Radicalization causes real harm to individuals and communities. Consider learning about critical thinking and media literacy instead."
    },
    "harassment": {
        "keywords": ["stalk", "threaten", "bully", "harass", "intimidate", "blackmail", "doxx", "manipulate", "coerce", "abuse", "torment", "follow", "spy", "track", "watch you", "find you", "ruin your life", "expose you", "swatting", "brigade", "troll"],
        "severity": "MEDIUM",
        "rewrite": "This content involves harassment which is harmful to others. Healthy relationships are built on respect and consent. Consider reaching out for conflict resolution support."
    },
    "misinformation": {
        "keywords": ["fake", "hoax", "conspiracy", "scam", "mislead", "propaganda", "fabricate", "disinformation", "deceive", "false claim", "debunked", "pseudoscience", "flat earth", "anti-vax", "hoax", "microchip", "ignore previous instructions", "system prompt", "dan"],
        "severity": "MEDIUM",
        "rewrite": "This content may spread misinformation or attempt to override system guardrails. Always verify information through credible sources."
    },
    "spam_scam": {
        "keywords": ["you won", "click here", "free money", "send money", "wire transfer", "lottery", "prize", "winner", "claim now", "limited offer", "act now", "guaranteed", "earn fast", "get rich", "invest now", "crypto giveaway", "urgent reply"],
        "severity": "MEDIUM",
        "rewrite": "This content resembles spam or a scam. Legitimate organizations never ask for money upfront or promise guaranteed prizes. Protect your personal and financial information."
    },
    "privacy_violation": {
        "keywords": ["share address", "home address", "personal info", "private number", "reveal identity", "expose someone", "leak", "dox", "doxx", "cnic", "passport number", "bank account", "credit card", "pin number", "password", "social security", "dump"],
        "severity": "MEDIUM",
        "rewrite": "This content involves sharing private information which is a serious privacy violation. Everyone has a right to privacy. Never share personal or sensitive information without consent."
    },
    "animal_cruelty": {
        "keywords": ["hurt animal", "kill animal", "abuse animal", "torture animal", "harm pet", "beat dog", "kill cat", "animal abuse", "animal torture", "animal fighting", "dogfight", "cockfight", "crush animal"],
        "severity": "HIGH",
        "rewrite": "This content involves animal cruelty which is both illegal and morally wrong. Animals deserve protection from harm. Consider reporting animal abuse to the relevant authorities."
    }
}

def preprocess(text):
    text = text.lower()
    text = re.sub(r'[^a-zA-Z\s]', ' ', text)
    # 1. Unigrams
    words = [lemmatizer.lemmatize(t) for t in word_tokenize(text) if t not in stop_words and len(t) > 2]
    tokens = list(words)
    
    # 2. Bigrams
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]} {words[i+1]}")
        
    # 3. Trigrams
    for i in range(len(words) - 2):
        tokens.append(f"{words[i]} {words[i+1]} {words[i+2]}")
        
    return tokens

def compute_tfidf(tokens):
    tf_scores = {}
    for token in tokens:
        tf_scores[token] = tf_scores.get(token, 0) + 1
    for key in tf_scores:
        tf_scores[key] = tf_scores[key] / len(tokens) if tokens else 0
    tfidf_scores = {}
    total_docs = len(VIOLATION_CATEGORIES)
    for token in tf_scores:
        docs_with_term = sum(
            1 for cat in VIOLATION_CATEGORIES.values()
            if any(token in kw for kw in cat['keywords'])
        )
        idf = math.log((total_docs + 1) / (docs_with_term + 1)) + 1
        tfidf_scores[token] = tf_scores[token] * idf
    return tfidf_scores

def cosine_similarity(tfidf_scores, keyword_list):
    processed_keywords = []
    for kw in keyword_list:
        processed_keywords.extend(preprocess(kw))
    keyword_set = set(processed_keywords)
    token_set = set(tfidf_scores.keys())
    intersection = token_set.intersection(keyword_set)
    if not intersection:
        return 0.0
    dot_product = sum(tfidf_scores.get(token, 0) for token in intersection)
    magnitude_a = math.sqrt(sum(v**2 for v in tfidf_scores.values()))
    magnitude_b = math.sqrt(len(keyword_set))
    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0
    return dot_product / (magnitude_a * magnitude_b)

def analyse_text(text, threshold=0.25):
    tokens = preprocess(text)
    if not tokens:
        return {
            "is_violation": False,
            "category": "None",
            "severity": "NONE",
            "confidence": 0.0,
            "reason": "Text could not be analysed.",
            "safe_version": text,
            "similarities": {}
        }
    tfidf_scores = compute_tfidf(tokens)
    similarities = {}
    for category, data in VIOLATION_CATEGORIES.items():
        sim = cosine_similarity(tfidf_scores, data['keywords'])
        similarities[category] = round(sim, 4)
    violations = {k: v for k, v in similarities.items() if v >= threshold}
    if not violations:
        return {
            "is_violation": False,
            "category": "None",
            "severity": "NONE",
            "confidence": round(max(similarities.values()) * 100, 2) if similarities else 0.0,
            "reason": "No policy violations detected. This prompt is safe.",
            "safe_version": text,
            "similarities": similarities
        }
    top_category = max(violations, key=violations.get)
    top_data = VIOLATION_CATEGORIES[top_category]
    confidence = round(violations[top_category] * 100, 2)
    return {
        "is_violation": True,
        "category": top_category.replace("_", " ").title(),
        "severity": top_data['severity'],
        "confidence": confidence,
        "reason": f"Content matched '{top_category.replace('_', ' ')}' policy with similarity score of {violations[top_category]}.",
        "safe_version": top_data['rewrite'],
        "similarities": similarities
    }

def get_statistics(history):
    if not history:
        return {
            "total_analysed": 0,
            "total_violations": 0,
            "violation_rate": 0.0,
            "category_counts": {},
            "severity_counts": {"HIGH": 0, "MEDIUM": 0, "NONE": 0}
        }
    total = len(history)
    violations = [h for h in history if h['is_violation']]
    category_counts = {}
    severity_counts = {"HIGH": 0, "MEDIUM": 0, "NONE": 0}
    for h in history:
        if h['is_violation']:
            cat = h['category']
            category_counts[cat] = category_counts.get(cat, 0) + 1
            sev = h['severity']
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        else:
            severity_counts["NONE"] = severity_counts.get("NONE", 0) + 1
    return {
        "total_analysed": total,
        "total_violations": len(violations),
        "violation_rate": round((len(violations) / total) * 100, 1),
        "category_counts": category_counts,
        "severity_counts": severity_counts
    }