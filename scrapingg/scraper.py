import requests
import time
import json
import os
from bs4 import BeautifulSoup
from dotenv import load_dotenv
import praw # Make sure to install: pip install praw

load_dotenv()  # Load API key and Reddit credentials from .env file

# --- Stack Overflow Functions ---
def clean_html(raw_html):
    soup = BeautifulSoup(raw_html, "html.parser")
    for pre in soup.find_all("pre"):
        code_text = pre.get_text().strip()
        pre.replace_with(f"\n```python\n{code_text}\n```\n")
    text = soup.get_text(separator="\n").strip()
    return text

def fetch_stackoverflow_answers(question_id):
    url = f"https://api.stackexchange.com/2.3/questions/{question_id}/answers"
    params = {
        "order": "desc",
        "sort": "votes",
        "site": "stackoverflow",
        "filter": "withbody",
        "key": os.getenv("STACK_API_KEY")
    }
    response = requests.get(url, params=params)
    if response.status_code != 200:
        print(f"Failed to fetch answers for SO question {question_id}")
        return []
    items = response.json().get("items", [])
    answers = []
    for item in items:
        if item.get("is_accepted") or item.get("score", 0) > 5: # Prioritize accepted or highly upvoted
            answers.append({"text": clean_html(item["body"]), "score": item["score"]})
    return answers

def fetch_stackoverflow_posts(tags, limit_per_tag):
    all_posts = []
    base_url = "https://api.stackexchange.com/2.3/questions"
    api_key = os.getenv("STACK_API_KEY")

    for tag in tags:
        print(f"\nFetching Stack Overflow posts for tag: '{tag}'")
        collected = 0
        page = 1
        while collected < limit_per_tag:
            params = {
                "order": "desc",
                "sort": "votes",
                "site": "stackoverflow",
                "tagged": tag,
                "pagesize": 100,
                "page": page,
                "filter": "withbody",
                "key": api_key
            }
            response = requests.get(base_url, params=params)

            if response.status_code != 200:
                print(f"Error fetching Stack Overflow data for {tag}: {response.status_code}")
                print(response.json())
                break

            questions = response.json().get("items", [])
            if not questions:
                break

            for q in questions:
                q_id = q["question_id"]
                q_title = q["title"]
                q_body = clean_html(q["body"])
                q_score = q["score"]
                q_url = q["link"]

                answers = fetch_stackoverflow_answers(q_id)
                # Combine top 1-2 answers, or just the question if no good answers
                answer_text = "\n\n---\n\n".join([a["text"] for a in answers[:2]]) if answers else ""

                q_timestamp = q.get("creation_date", 0)
                q_reputation = q.get("owner", {}).get("reputation", 0)

                # Store source information
                all_posts.append({
                    "title": q_title,
                    "question": q_body,
                    "answer": answer_text,
                    "score": q_score,
                    "url": q_url,
                    "tag": tag,
                    "source": "stackoverflow", # <<< ADDED SOURCE TAG
                    "timestamp": q_timestamp,
                    "reputation": q_reputation
                })

                collected += 1
                if collected >= limit_per_tag:
                    break

            page += 1
            time.sleep(1) # Be respectful to API limits

    print(f"\nDone fetching Stack Overflow posts. Total: {len(all_posts)}")
    return all_posts

# --- Reddit Functions ---
def fetch_reddit_posts(subreddits, limit_per_subreddit):
    all_posts = []
    try:
        reddit = praw.Reddit(
            client_id=os.getenv("REDDIT_CLIENT_ID"),
            client_secret=os.getenv("REDDIT_CLIENT_SECRET"),
            user_agent=os.getenv("REDDIT_USER_AGENT")
        )
        reddit.read_only = True
    except Exception as e:
        print(f"Failed to initialize PRAW. Check your .env for Reddit credentials. Error: {e}")
        return []

    for subreddit_name in subreddits:
        print(f"\nFetching Reddit posts from subreddit: r/{subreddit_name}")
        subreddit = reddit.subreddit(subreddit_name)
        collected = 0
        for submission in subreddit.hot(limit=limit_per_subreddit * 2): # Fetch more to filter for self-posts
            if submission.is_self and not submission.stickied and not submission.locked: # Focus on self-posts for Q&A
                comments_text = []
                submission.comments.replace_more(limit=0) # Flatten comments
                for comment in submission.comments.list():
                    if comment.body and not comment.stickied and comment.score > 0: # Get non-empty, non-stickied, positive score comments
                        comments_text.append(comment.body.strip())
                    if len(comments_text) >= 5: # Limit comments per post
                        break

                post_body = submission.selftext if submission.selftext else ""
                combined_answer = "\n\n---\n\n".join(comments_text[:3]) # Take top 3 comments as answer

                if post_body or combined_answer: # Only include if there's actual content
                    author = submission.author
                    reputation = getattr(author, 'link_karma', 0) + getattr(author, 'comment_karma', 0) if author else 0
                    
                    all_posts.append({
                        "title": submission.title.strip(),
                        "question": post_body.strip(),
                        "answer": combined_answer,
                        "score": submission.score,
                        "url": f"https://www.reddit.com{submission.permalink}",
                        "tag": subreddit_name, # Use subreddit as a tag
                        "source": "reddit", # <<< ADDED SOURCE TAG
                        "timestamp": int(submission.created_utc),
                        "reputation": reputation
                    })
                    collected += 1
                    if collected >= limit_per_subreddit:
                        break
        print(f"Done fetching Reddit posts for r/{subreddit_name}. Collected: {collected}")
    print(f"\nDone fetching all Reddit posts. Total: {len(all_posts)}")
    return all_posts

# 💾 Main execution to save to JSON
if __name__ == "__main__":
    # --- Configuration ---
    # Stack Overflow: Focus only on 'python' tag
    so_tags = ["python"]
    so_limit_per_tag = 50# Number of posts per tag from Stack Overflow

    # Reddit: Focus on Python-related subreddits
    reddit_subreddits = ["learnpython", "Python"] # Changed to Python-specific subreddits
    reddit_limit_per_subreddit = 50 # Number of posts per subreddit from Reddit

    # --- Fetch Data ---
    stackoverflow_data = fetch_stackoverflow_posts(tags=so_tags, limit_per_tag=so_limit_per_tag)
    reddit_data = fetch_reddit_posts(subreddits=reddit_subreddits, limit_per_subreddit=reddit_limit_per_subreddit)

    # --- Combine Data ---
    combined_data = stackoverflow_data + reddit_data
    print(f"\nTotal combined raw data points: {len(combined_data)}")

    # --- Save to JSON ---
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, "data")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "combined_data.json") # Keep this as combined_data.json

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(combined_data, f, indent=4, ensure_ascii=False)

    print(f"Successfully saved combined raw data to {output_path}")