# beancount-bot-mcp

An MCP server that wraps the [beancount-bot-tg](https://github.com/LucaBernstein/beancount-bot-tg) REST API, enabling LLMs to fetch, parse, and manage beancount transactions for sync workflows to GNUCash.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install mcp httpx
```

## Configuration

Set environment variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `BEANCOUNT_BOT_URL` | Base URL of the bot API | `http://localhost:8080` |
| `BEANCOUNT_BOT_TOKEN` | API bearer token | (generated via Telegram bot `/api` command) |

## Running

```bash
BEANCOUNT_BOT_URL=http://localhost:8080 \
BEANCOUNT_BOT_TOKEN=your-token \
python3 server.py
```

### Claude Code

```bash
claude mcp add beancount-bot \
  -e BEANCOUNT_BOT_URL=http://localhost:8080 \
  -e BEANCOUNT_BOT_TOKEN=your-token \
  -- /path/to/beancount-bot-mcp/.venv/bin/python3 /path/to/beancount-bot-mcp/server.py
```

### LM Studio

Add to your MCP configuration with both environment variables set.

## Available Tools

| Tool | Description |
|------|-------------|
| `fetch_pending_transactions(archived)` | Fetch and parse transactions from the bot API. Returns structured data with date, payee, accounts, amounts, currencies. |
| `archive_transaction(id)` | Archive a single transaction by ID after syncing. |
| `archive_all_transactions()` | Archive all pending transactions after bulk sync. |

## Resources

| URI | Description |
|-----|-------------|
| `beancount-bot://status` | Connection status and pending transaction count. |

## Parser Module

`parser.py` is a standalone module that parses beancount-formatted text into structured data. It can be imported independently for use in automation scripts:

```python
from parser import parse_transactions

transactions = parse_transactions(beancount_text)
for tx in transactions:
    print(f"{tx.date} {tx.payee}: {tx.narration}")
    for posting in tx.postings:
        print(f"  {posting.account} {posting.amount} {posting.currency}")
```

## Sync Workflow

The intended workflow with an LLM (e.g., via LM Studio with Qwen 3 14B):

1. **Fetch** pending transactions from beancount-bot-tg
2. **Map** beancount accounts to GNUCash accounts (using gnucash-mcp's account mapping)
3. **Confirm** proposed GNUCash transactions with the user
4. **Write** confirmed transactions to GNUCash via gnucash-mcp
5. **Archive** synced transactions in beancount-bot-tg
