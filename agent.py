"""
A minimal data-question agent.

The agent takes a natural-language question, lets the LLM decide whether to call
the `query_data` tool, runs the tool, feeds the result back to the LLM, and
returns a final natural-language answer.

The agent depends only on the `LLM` interface from llm.py -- it must not care
which provider is behind it.

Protocol (what the LLM is told to produce):
  - To query the data, the model replies with ONLY a JSON object:
        {"tool": "query_data", "sql": "SELECT ..."}
  - To answer, the model replies with ONLY:
        {"answer": "..."}
"""

from __future__ import annotations

import json

from llm import LLM, Message, get_llm
from tools import load_programs_db, query_data

SYSTEM_PROMPT = """You are a data assistant. Answer questions about a SQLite table
named `programs` with columns:
  program_id (TEXT), program_name (TEXT), region (TEXT), sector (TEXT),
  year (INTEGER), budget_usd (INTEGER), people_served (INTEGER), status (TEXT).

sector is one of: health, education, energy.

To read the data, reply with ONLY a JSON object:
{"tool": "query_data", "sql": "SELECT ..."}

When you can answer, reply with ONLY:
{"answer": "..."}

If the data cannot answer the question, reply with:
{"answer": "I don't have that information in the dataset."}

Reply with JSON only -- no extra text.
"""

MAX_STEPS = 4


class Agent:
    def __init__(self, llm: LLM | None = None):
        self.llm = llm or get_llm()
        self.con = load_programs_db()

    def answer(self, question: str) -> str:
        """
        Run the question through the agent loop and return a final answer string.
        """

        # ------------------------------------------------------------------
        # 1. Validate input
        # ------------------------------------------------------------------
        if not isinstance(question, str) or not question.strip():
            return "Please provide a non-empty question."

        messages: list[Message] = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": question.strip(),
            },
        ]

        retries = 1

        # ------------------------------------------------------------------
        # 2. Agent loop
        # ------------------------------------------------------------------
        for _ in range(MAX_STEPS):

            # Retry malformed JSON once
            for attempt in range(retries + 1):
                try:
                    response = self.llm.complete(messages)
                    reply = json.loads(response)
                    break
                except (json.JSONDecodeError, TypeError, ValueError):
                    if attempt == retries:
                        return "Sorry, I couldn't understand the model response."
            else:
                return "Sorry, something went wrong."

            # --------------------------------------------------------------
            # Final answer
            # --------------------------------------------------------------
            if "answer" in reply:
                return reply["answer"]

            # --------------------------------------------------------------
            # Tool call
            # --------------------------------------------------------------
            if reply.get("tool") == "query_data":

                sql = reply.get("sql")

                if not isinstance(sql, str):
                    return "Invalid tool request."

                try:
                    rows = query_data(sql, self.con)

                except Exception as e:
                    return f"Tool error: {e}"

                # Record assistant tool request
                messages.append(
                    {
                        "role": "assistant",
                        "content": response,
                    }
                )

                # Feed tool result back to the LLM
                messages.append(
                    {
                        "role": "tool",
                        "content": json.dumps(rows),
                    }
                )

                continue

            # Unknown JSON format
            return "Unexpected response from the language model."

        return "Sorry, I couldn't complete the request within the allowed number of steps."


if __name__ == "__main__":
    import sys

    agent = Agent()

    question = (
        " ".join(sys.argv[1:])
        or "How many programs are in the education sector?"
    )

    print(agent.answer(question))