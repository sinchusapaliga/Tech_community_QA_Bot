import json
import os
from tqdm import tqdm # Make sure to install: pip install tqdm

def clean_data(input_file_path, output_file_path):
    """
    Loads raw JSON data, cleans it (removes duplicates, filters short entries),
    and saves the cleaned data to a new JSON file.
    """
    if not os.path.exists(input_file_path):
        print(f"Error: Input file not found at {input_file_path}")
        return

    print(f"Loading raw data from {input_file_path}...")
    with open(input_file_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    print(f"Initial raw data points: {len(raw_data)}")

    cleaned_data = []
    seen_combinations = set()

    for item in tqdm(raw_data, desc="Cleaning data"):
        title = item.get("title", "").strip()
        question = item.get("question", "").strip()
        answer = item.get("answer", "").strip()
        url = item.get("url", "").strip()
        score = item.get("score", 0)
        source = item.get("source", "unknown") # Ensure source is preserved
        tag = item.get("tag", "general")     # Ensure tag is preserved

        timestamp = item.get("timestamp", 0)
        reputation = item.get("reputation", 0)

        # Create a unique identifier for duplicate checking
        # Using a hash of title+question+answer to catch duplicates
        combined_text = f"{title}_{question}_{answer}"
        if not combined_text: # Skip if all are empty
            continue

        item_hash = hash(combined_text)

        # Basic filtering for empty/too short entries
        min_question_len = 20
        min_answer_len = 50 # Increase this if answers are too short

        is_valid = True
        if not question and not answer:
            is_valid = False
        elif question and len(question) < min_question_len:
            is_valid = False
        elif answer and len(answer) < min_answer_len and not item.get("is_accepted"):
            # If there's an answer but it's very short and not accepted, might not be useful
            is_valid = False

        if item_hash not in seen_combinations and is_valid:
            seen_combinations.add(item_hash)
            # Reconstruct the item to ensure consistent structure and clean values
            cleaned_data.append({
                "title": title,
                "question": question,
                "answer": answer,
                "score": score,
                "url": url,
                "source": source, # Preserve source
                "tag": tag,        # Preserve tag
                "timestamp": timestamp,
                "reputation": reputation
            })
    
    print(f"Cleaned data points: {len(cleaned_data)}")

    # Ensure output directory exists
    output_dir = os.path.dirname(output_file_path)
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    print(f"Saving cleaned data to {output_file_path}...")
    with open(output_file_path, "w", encoding="utf-8") as f:
        json.dump(cleaned_data, f, indent=4, ensure_ascii=False)
    print("Cleaning complete!")

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, "data")
    
    raw_data_path = os.path.join(data_dir, "combined_data.json")
    cleaned_data_path = os.path.join(data_dir, "combined_cleaned.json")
    clean_data(raw_data_path, cleaned_data_path)