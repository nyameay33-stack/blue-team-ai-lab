# Step 2: talk to your AI
import joblib, datetime
model = joblib.load("model/my_ai.joblib")

replies = {
    "greeting": "Hello! How can I help you?",
    "goodbye": "Goodbye, take care!",
    "thanks": "You're welcome!",
    "about_ai": "I'm your first AI model, built from scratch.",
    "help_cv": "I can help with your CV soon. Send me your details.",
}

def respond(text):
    probs = model.predict_proba([text])[0]
    best = probs.argmax()
    label, confidence = model.classes_[best], probs[best]
    if confidence < 0.35:
        return "I'm not sure I understand yet. Teach me by adding examples to data/training_data.csv."
    if label == "time":
        return "It is " + datetime.datetime.now().strftime("%H:%M")
    return replies[label]

if __name__ == "__main__":
    print("Type 'quit' to stop.")
    while True:
        msg = input("You: ")
        if msg.lower() == "quit":
            break
        print("AI:", respond(msg))
