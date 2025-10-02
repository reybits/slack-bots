# Description:
#   Move selected messages and their threads from one Slack channel to another, based on keywords.
#
# Requirements:
#   pip install slack_sdk
#
# autors:
#   Andrey Ugolnik, ChatGPT, and Copilot

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
import time
import re
import os

SLACK_BOT_TOKEN = os.environ.get('SLACK_BOT_TOKEN', '') # or token in format 'xoxb-************-*************-************************'
ADMIN_TOKEN = os.environ.get('SLACK_ADMIN_TOKEN'  None) # or token in format 'xoxp-************-************-*************-********************************'

TITLE_MSG = '*Project_Name* at *CrazyGames*'
SOURCE_CHANNEL_ID = '*********'

DESTINATION_CHANNEL_ID = '***********'

# Keywords to search for in messages
KEYWORDS = [
        'BUGS / CRASHES:',
        'CONTROLS NOT WORKING:',
        'INAPPROPRIATE USER / AD:',
        'INGAME PURCHASE ISSUE:',
        'LOADING ISSUE:',
        'OTHER:',
        'PROGRESS NOT SAVED:',
        'SUGGESTION:',
        '[BUGS / CRASHES]',
        '[CONTROLS NOT WORKING]',
        '[INAPPROPRIATE USER / AD]',
        '[INGAME PURCHASE ISSUE]',
        '[LOADING ISSUE]',
        '[OTHER]',
        '[PROGRESS NOT SAVED]',
        '[SUGGESTION]'
        ]

DRY_RUN = False # True - will not delete anything, only log
DELAY = 0.6     # pause between requests to reduce risk of rate-limiting

client = WebClient(token=SLACK_BOT_TOKEN)
admin_client = WebClient(token=ADMIN_TOKEN) if ADMIN_TOKEN else None

"""
Get bot identifiers (user_id / bot_id) to check message ownership.
auth_test returns different fields depending on the token type, so we take both options.
"""
def get_bot_identity():
    try:
        resp = client.auth_test()
        # Possible fields: 'user_id' (for user token) and 'bot_id' (for bot token)
        bot_user_id = resp.get('user_id')
        bot_bot_id = resp.get('bot_id')
        print(f"auth_test OK: user_id={bot_user_id} bot_id={bot_bot_id}")
        return bot_user_id, bot_bot_id
    except SlackApiError as e:
        print("auth_test failed:", e.response.get('error'))
        return None, None

BOT_USER_ID, BOT_BOT_ID = get_bot_identity()

"""
Decide if we can delete a specific message:
- if there is an admin_client, allow (we will use admin_client)
- otherwise allow only if the message belongs to our bot (user_id or bot_id)
"""
def can_delete_message(msg):
    if admin_client:
        return True

    # Messages from users have the 'user' field == U...
    if 'user' in msg and BOT_USER_ID and msg['user'] == BOT_USER_ID:
        return True
    # Messages from apps/bots have 'bot_id'
    if 'bot_id' in msg and BOT_BOT_ID and msg['bot_id'] == BOT_BOT_ID:
        return True

    return False

def delete_message(channel_id, ts, use_admin=False):
    if DRY_RUN:
        print(f"[DRY RUN] would delete: channel={channel_id} ts={ts} (use_admin={use_admin})")
        return True

    try:
        # Choose client: admin_client (if present and required), otherwise regular client
        cl = admin_client if (use_admin and admin_client) else client
        cl.chat_delete(channel=channel_id, ts=ts)
        print(f"Deleted: {channel_id} @ {ts}")
        return True
    except SlackApiError as e:
        err = e.response.get('error')
        print(f"Failed to delete {channel_id} @ {ts} -> {err}")
        return False

def fetch_messages(channel_id):
    messages = []
    cursor = None
    while True:
        try:
            resp = client.conversations_history(channel=channel_id, cursor=cursor, limit=200)
            messages.extend(resp['messages'])
            cursor = resp.get('response_metadata', {}).get('next_cursor')
            if not cursor:
                break
        except SlackApiError as e:
            print("Error fetching messages:", e.response.get('error'))
            break
    return list(reversed(messages))  # from oldest to newest

def fetch_thread(channel_id, parent_ts):
    try:
        resp = client.conversations_replies(channel=channel_id, ts=parent_ts, limit=100)
        return resp['messages']  # the first element is the parent
    except SlackApiError as e:
        print("Thread fetch error:", e.response.get('error'))
        return []

def contains_keywords(text):
    if not text:
        return False
    for kw in KEYWORDS:
        if kw in text:
            return True
    return False

def post_message(channel_id, text, thread_ts=None):
    try:
        resp = client.chat_postMessage(channel=channel_id, text=text, thread_ts=thread_ts)
        return resp['ts']
    except SlackApiError as e:
        print("Send error:", e.response.get('error'))
        return None

def transfer_selected_messages():
    messages = fetch_messages(SOURCE_CHANNEL_ID)
    for msg in messages:
        if 'subtype' in msg and msg['subtype'] != '':
            continue  # skip system/typed messages

        text = msg.get('text','')
        ts = msg['ts']

        if not contains_keywords(text):
            continue

        # Post to the target channel
        user = msg.get('user', 'unknown')
        new_text = f"{TITLE_MSG}:\n\n{text}"
        new_parent_ts = post_message(DESTINATION_CHANNEL_ID, new_text)
        time.sleep(DELAY)

        # Take the thread only once
        replies = []
        if msg.get('reply_count'):
            replies = fetch_thread(SOURCE_CHANNEL_ID, ts)

            # Publish replies (starting from the second element)
            for reply in replies:
                if reply.get('ts') == ts:
                    continue  # это родитель
                reply_user = reply.get('user', 'unknown')
                reply_text = reply.get('text','')
                reply_new_text = f"<@{reply_user}>: {reply_text}"
                post_message(DESTINATION_CHANNEL_ID, reply_new_text, thread_ts=new_parent_ts)
                time.sleep(DELAY)

        # Delete replies (do not delete the parent in this loop)
        # replies can be empty or contain only the parent
        for reply in replies:
            # Skip the parent message
            if reply.get('ts') == ts:
                continue

            # Check permissions for deletion
            if can_delete_message(reply):
                # If admin_client is available, use it
                deleted = delete_message(SOURCE_CHANNEL_ID, reply['ts'], use_admin=True if admin_client else False)
                if not deleted:
                    print(f"Failed to delete reply {reply['ts']}")
            else:
                print(f"Skipping deletion of reply {reply['ts']} — no permission (author={reply.get('user')}, bot_id={reply.get('bot_id')})")

            time.sleep(DELAY)

        # Delete the main message
        if can_delete_message(msg):
            deleted = delete_message(SOURCE_CHANNEL_ID, ts, use_admin=True if admin_client else False)
            if not deleted:
                print(f"Failed to delete main message {ts}")
        else:
            print(f"Skipping deletion of main message {ts} — no permission (author={msg.get('user')}, bot_id={msg.get('bot_id')})")

        time.sleep(DELAY)

if __name__ == '__main__':
    transfer_selected_messages()

