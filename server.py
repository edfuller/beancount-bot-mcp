"""
MCP server wrapping the beancount-bot-tg REST API.

Provides tools for an LLM to fetch, parse, and manage transactions
from beancount-bot-tg, enabling sync workflows to GNUCash.

Configuration via environment variables:
  BEANCOUNT_BOT_URL   — base URL of the bot API (e.g., http://localhost:8080)
  BEANCOUNT_BOT_TOKEN — API bearer token for authentication
"""

import os
import json
from dataclasses import asdict

import httpx
from mcp.server.fastmcp import FastMCP

from parser import parse_transaction, ParsedTransaction

mcp = FastMCP("beancount-bot-mcp")

# Configuration from environment
BOT_URL = os.environ.get("BEANCOUNT_BOT_URL", "http://localhost:8080")
BOT_TOKEN = os.environ.get("BEANCOUNT_BOT_TOKEN", "")


def _headers() -> dict:
    """Return authorization headers for the bot API."""
    if not BOT_TOKEN:
        raise ValueError(
            "BEANCOUNT_BOT_TOKEN environment variable not set. "
            "Generate a token via the Telegram bot's /api command."
        )
    return {"Authorization": f"Bearer {BOT_TOKEN}"}


def _format_parsed_tx(tx_id: int, created_at: str, parsed: ParsedTransaction, raw: str) -> dict:
    """Format a parsed transaction for tool output."""
    result = {
        "id": tx_id,
        "created_at": created_at,
        "date": parsed.date,
        "flag": parsed.flag,
        "payee": parsed.payee,
        "narration": parsed.narration,
        "postings": [asdict(p) for p in parsed.postings],
    }
    return result


@mcp.tool()
def fetch_pending_transactions(archived: bool = False) -> str:
    """
    Fetch transactions from beancount-bot-tg and return them as parsed structured data.

    Args:
        archived: If True, fetch archived transactions instead of pending ones.
    """
    try:
        params = {"archived": str(archived).lower()}
        with httpx.Client(timeout=30) as client:
            resp = client.get(
                f"{BOT_URL}/api/transactions/list",
                headers=_headers(),
                params=params,
            )
            resp.raise_for_status()

        data = resp.json()
        if not data:
            return "No pending transactions found."

        results = []
        parse_errors = []
        for item in data:
            tx_id = item.get("id")
            created_at = item.get("createdAt", "")
            booking = item.get("booking", "")

            parsed = parse_transaction(booking)
            if parsed:
                results.append(_format_parsed_tx(tx_id, created_at, parsed, booking))
            else:
                parse_errors.append({
                    "id": tx_id,
                    "error": "Failed to parse beancount text",
                    "raw": booking,
                })

        output = {"transactions": results, "count": len(results)}
        if parse_errors:
            output["parse_errors"] = parse_errors
        return json.dumps(output, indent=2)

    except httpx.HTTPStatusError as e:
        return f"Error: API returned {e.response.status_code}: {e.response.text}"
    except ValueError as e:
        return f"Error: {e}"
    except httpx.ConnectError:
        return f"Error: Could not connect to beancount-bot-tg at {BOT_URL}"
    except Exception as e:
        return f"Error fetching transactions: {e}"


@mcp.tool()
def archive_transaction(id: int) -> str:
    """
    Delete (archive) a single transaction by ID after it has been synced.

    Args:
        id: The transaction ID to archive.
    """
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.delete(
                f"{BOT_URL}/api/transactions/list/{id}",
                headers=_headers(),
            )
            resp.raise_for_status()
        return f"Transaction {id} archived successfully."
    except httpx.HTTPStatusError as e:
        return f"Error: API returned {e.response.status_code}: {e.response.text}"
    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error archiving transaction {id}: {e}"


@mcp.tool()
def archive_all_transactions() -> str:
    """
    Delete (archive) all pending transactions. Use after all transactions have been
    successfully synced to GNUCash.
    """
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.delete(
                f"{BOT_URL}/api/transactions/list",
                headers=_headers(),
            )
            resp.raise_for_status()
        return "All pending transactions archived successfully."
    except httpx.HTTPStatusError as e:
        return f"Error: API returned {e.response.status_code}: {e.response.text}"
    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error archiving transactions: {e}"


@mcp.resource("beancount-bot://status")
def bot_status() -> str:
    """Connection status and pending transaction count."""
    try:
        with httpx.Client(timeout=10) as client:
            # Check health endpoint
            health_resp = client.get(f"{BOT_URL}/health")
            health_ok = health_resp.status_code == 200

            # Count pending transactions
            tx_resp = client.get(
                f"{BOT_URL}/api/transactions/list",
                headers=_headers(),
            )
            tx_resp.raise_for_status()
            pending_count = len(tx_resp.json() or [])

        return json.dumps({
            "status": "connected" if health_ok else "unhealthy",
            "bot_url": BOT_URL,
            "pending_transactions": pending_count,
        })
    except Exception as e:
        return json.dumps({
            "status": "disconnected",
            "bot_url": BOT_URL,
            "error": str(e),
        })


if __name__ == "__main__":
    mcp.run()
