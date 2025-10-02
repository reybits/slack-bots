# Slack Message Migrator

A Python script to migrate selected messages from one Slack channel to another while preserving threads.
It can also delete original messages if the bot has sufficient permissions.

## Features

- Migrates messages containing specific keywords:
  - `SUGGESTION:`
  - `OTHER:`
  - `PROGRESS NOT SAVED:`
- Preserves thread structure (parent message + replies)
- Deletes original messages:
  - **Bot Token (`xoxb-…`)** — only messages sent by the bot
  - **Admin Token (`xoxa-…`)** — any messages (Slack Enterprise Grid only)
- `DRY_RUN` mode for testing without actually migrating or deleting messages

## Requirements

- Python 3.9+
- Slack API token (Bot Token required; Admin Token optional)
- Python packages:

```bash
pip install slack_sdk
```

## Setup

### Create a Slack App

1. Go to [Slack API Apps](https://api.slack.com/apps) and create a new app.
2. Click Create New App → From scratch.
3. Add a Bot User.
4. In OAuth & Permissions, add scopes:
   - Bot Token: `channels:history`, `groups:history`, `chat:write`
   - Admin Token (optional, Enterprise Grid): `admin.*`
5. Install the app to your workspace.
6. Invite the bot to channels it will access.

### Obtain Tokens

  1. Bot Token (`xoxb-…`) — available after installing the app.
  2. Admin Token (`xoxa-…`) — for Enterprise Grid only, requires Org Admin/Owner rights.

### Configure Environment Variables

```bash
export SLACK_BOT_TOKEN="xoxb-your-bot-token"
export SLACK_ADMIN_TOKEN="xoxa-your-admin-token"   # optional
```

### Configure Channels

Set the channel IDs in the script:

```python
TITLE_MSG = 'Migrated Message'        # title for migrated messages
SOURCE_CHANNEL_ID = "AAAAAAAAA"       # source channel
DESTINATION_CHANNEL_ID = "BBBBBBBBB"  # destination channel
```

To find channel IDs open the channel in Slack web. The URL looks like:

```
https://app.slack.com/client/T12345678/C87654321
```

`C87654321` is the channel ID.

### Usage

Running the script:

```bash
python migrate.py
```

Dry-run mode. Set in the script:

```
DRY_RUN = True
```

In this mode, the script logs actions without migrating or deleting messages.

### How it works

1. Reads all messages from the source channel.
2. Filters messages containing the keywords.
3. Posts the message to the destination channel.
4. Posts all replies in the thread.
5. Deletes the original messages (if permissions allow and `DRY_RUN = False`).

### Limitations

- Without Admin Token, the bot can delete only its own messages.
- Admin Token is only available on Slack Enterprise Grid.
- Slack API rate limits are considered with a delay (DELAY).
- In free or standard workspaces, deleting other users' messages must be done manually.

### Security

- Do not share tokens publicly.
- Store tokens in environment variables or a secrets manager.
- Always run DRY_RUN first to test.
