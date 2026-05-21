"""
news_agent.py — Agentic loop that drives Claude to search the web and
produce a structured economic briefing JSON.
"""

import json
import logging
from datetime import date
from typing import Any

import anthropic
from tavily import TavilyClient

from agent.prompts import get_briefing_prompt

logger = logging.getLogger(__name__)

# Tool definition Claude will use to trigger Tavily searches
WEB_SEARCH_TOOL = {
    "name": "web_search",
    "description": (
        "Search the web for current news and economic information. "
        "Use specific, targeted queries. Prefer queries that include the current date."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query string"
            }
        },
        "required": ["query"]
    }
}


class NewsAgent:
    def __init__(self, anthropic_api_key: str, tavily_api_key: str):
        self.claude = anthropic.Anthropic(api_key=anthropic_api_key)
        self.tavily = TavilyClient(api_key=tavily_api_key)
        self.search_count = 0

    def _run_search(self, query: str) -> str:
        """Execute a Tavily search and return formatted results."""
        self.search_count += 1
        logger.info(f"  Search #{self.search_count}: {query}")

        try:
            response = self.tavily.search(
                query=query,
                search_depth="advanced",   # richer snippets
                max_results=5,
                include_answer=True        # Tavily's own summary at the top
            )

            # Format results for Claude
            parts = []

            if response.get("answer"):
                parts.append(f"Summary: {response['answer']}\n")

            for i, result in enumerate(response.get("results", []), 1):
                parts.append(
                    f"[{i}] {result.get('title', 'No title')}\n"
                    f"    Source: {result.get('url', '')}\n"
                    f"    {result.get('content', '')[:600]}\n"
                )

            return "\n".join(parts) if parts else "No results found."

        except Exception as e:
            logger.warning(f"Search failed for '{query}': {e}")
            return f"Search error: {e}"

    def _handle_tool_calls(self, content_blocks: list) -> list[dict]:
        """Process tool_use blocks and return tool_result messages."""
        tool_results = []

        for block in content_blocks:
            if block.type != "tool_use":
                continue

            if block.name == "web_search":
                result_text = self._run_search(block.input["query"])
            else:
                result_text = f"Unknown tool: {block.name}"

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_text
            })

        return tool_results

    def _extract_json(self, content_blocks: list) -> dict:
        """Extract and parse the JSON briefing from Claude's final response."""
        for block in content_blocks:
            if block.type != "text":
                continue

            text = block.text.strip()

            # Strip any accidental markdown fences
            if text.startswith("```"):
                lines = text.split("\n")
                text = "\n".join(lines[1:-1]).strip()

            try:
                return json.loads(text)
            except json.JSONDecodeError:
                # Try to find JSON object within the text
                start = text.find("{")
                end = text.rfind("}") + 1
                if start != -1 and end > start:
                    try:
                        return json.loads(text[start:end])
                    except json.JSONDecodeError:
                        pass

        raise ValueError("Could not extract valid JSON from Claude's response")

    def generate_briefing(self, target_date: date | None = None) -> dict[str, Any]:
        """
        Run the full agentic loop and return the structured briefing dict.
        Raises on failure after exhausting retries.
        """
        if target_date is None:
            target_date = date.today()

        date_str = target_date.strftime("%A, %d %B %Y")
        logger.info(f"Generating briefing for {date_str}")
        self.search_count = 0

        system_prompt = get_briefing_prompt(date_str)

        messages = [
            {
                "role": "user",
                "content": (
                    f"Generate the economic briefing for {date_str}. "
                    "Run all the specified searches, analyse the results, "
                    "then output the JSON briefing."
                )
            }
        ]

        max_iterations = 20  # safety cap — agent should finish well before this
        iteration = 0

        while iteration < max_iterations:
            iteration += 1
            logger.info(f"Agent iteration {iteration}")

            response = self.claude.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=8000,
                system=system_prompt,
                tools=[WEB_SEARCH_TOOL],
                messages=messages
            )

            logger.info(f"  Stop reason: {response.stop_reason}")

            if response.stop_reason == "end_turn":
                # Claude is done — extract and return the JSON
                briefing = self._extract_json(response.content)
                logger.info(
                    f"Briefing generated after {iteration} iterations "
                    f"and {self.search_count} searches"
                )
                return briefing

            if response.stop_reason == "tool_use":
                # Claude wants to search — execute and loop
                messages.append({
                    "role": "assistant",
                    "content": response.content
                })
                tool_results = self._handle_tool_calls(response.content)
                messages.append({
                    "role": "user",
                    "content": tool_results
                })
                continue

            # Unexpected stop reason
            raise RuntimeError(
                f"Unexpected stop reason from Claude: {response.stop_reason}"
            )

        raise RuntimeError(
            f"Agent did not complete after {max_iterations} iterations"
        )
