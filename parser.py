"""
Beancount text parser — extracts structured transaction data from beancount-formatted text.

This module is designed to be importable outside the MCP server for reuse
in automation scripts (e.g., cron-based polling and sync).
"""

import re
from dataclasses import dataclass, field


@dataclass
class Posting:
    account: str
    amount: float
    currency: str


@dataclass
class ParsedTransaction:
    date: str
    flag: str  # typically "*" or "!"
    payee: str
    narration: str
    postings: list[Posting] = field(default_factory=list)


# Matches a beancount transaction header line:
#   2024-03-19 * "Payee" "Narration"
#   2024-03-19 * "Description"
_HEADER_RE = re.compile(
    r'^(\d{4}-\d{2}-\d{2})\s+([*!])\s+'
    r'"([^"]*)"'           # first quoted string (payee or description)
    r'(?:\s+"([^"]*)")?'   # optional second quoted string (narration)
)

# Matches a posting line:
#   Assets:Checking    -100.00 USD
#   Expenses:Food       100.00 USD
_POSTING_RE = re.compile(
    r'^\s+(\S+)\s+([-\d,.]+)\s+(\S+)\s*$'
)


def parse_transaction(text: str) -> ParsedTransaction | None:
    """Parse a single beancount transaction block into structured data.

    Returns None if the text doesn't contain a valid transaction header.
    """
    lines = text.strip().splitlines()
    if not lines:
        return None

    header_match = _HEADER_RE.match(lines[0])
    if not header_match:
        return None

    date = header_match.group(1)
    flag = header_match.group(2)
    first_str = header_match.group(3)
    second_str = header_match.group(4)

    if second_str is not None:
        payee = first_str
        narration = second_str
    else:
        payee = ""
        narration = first_str

    postings = []
    for line in lines[1:]:
        posting_match = _POSTING_RE.match(line)
        if posting_match:
            account = posting_match.group(1)
            amount_str = posting_match.group(2).replace(",", "")
            currency = posting_match.group(3)
            postings.append(Posting(
                account=account,
                amount=float(amount_str),
                currency=currency,
            ))

    return ParsedTransaction(
        date=date,
        flag=flag,
        payee=payee,
        narration=narration,
        postings=postings,
    )


def parse_transactions(text: str) -> list[ParsedTransaction]:
    """Parse multiple beancount transactions separated by blank lines."""
    blocks = re.split(r'\n\s*\n', text.strip())
    results = []
    for block in blocks:
        tx = parse_transaction(block)
        if tx is not None:
            results.append(tx)
    return results
