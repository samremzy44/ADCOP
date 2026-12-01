"""Terminal chat: play the learner. Run ``python chat.py``."""
from app.bot import handle_message
print(handle_message("cli", "START"))
while True:
    print("\n" + handle_message("cli", input("> ")))
