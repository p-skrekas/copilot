import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from dotenv import load_dotenv


load_dotenv()


NOTION_API_BASE_URL = "https://api.notion.com/v1"
NOTION_VERSION = os.getenv("NOTION_VERSION", "2022-06-28")


def _get_notion_auth_token() -> str:
    token = os.getenv("NOTION_API_KEY")
    if not token:
        raise RuntimeError("NOTION_API_KEY is not set in environment.")
    return token


def _get_default_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {_get_notion_auth_token()}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def extract_database_id_from_url(database_url: str) -> str:
    """
    Extracts the Notion database ID (32 hex chars, with or without dashes) from a Notion URL.

    Examples:
    - https://www.notion.so/workspace/3d177f7b267f47119f39c1be6b680d7d?v=...
    - https://www.notion.so/workspace/3d177f7b-267f-4711-9f39-c1be6b680d7d?v=...
    """
    # Match either dashed or undashed 32-hex IDs
    dashed_match = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", database_url)
    if dashed_match:
        return dashed_match.group(1).replace("-", "")

    plain_match = re.search(r"([0-9a-fA-F]{32})", database_url)
    if plain_match:
        return plain_match.group(1)

    raise ValueError("Could not extract a Notion database ID from the provided URL.")


async def query_database(
    database_id: str,
    *,
    filter: Optional[Dict[str, Any]] = None,
    sorts: Optional[List[Dict[str, Any]]] = None,
    page_size: int = 100,
    start_cursor: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Query a Notion database by ID using the Notion API.
    Returns the raw Notion response payload.
    """
    url = f"{NOTION_API_BASE_URL}/databases/{database_id}/query"
    payload: Dict[str, Any] = {"page_size": page_size}
    if filter is not None:
        payload["filter"] = filter
    if sorts is not None:
        payload["sorts"] = sorts
    if start_cursor is not None:
        payload["start_cursor"] = start_cursor

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(url, headers=_get_default_headers(), json=payload)
        response.raise_for_status()
        return response.json()


async def fetch_all_pages_by_url(
    database_url: str,
    *,
    filter: Optional[Dict[str, Any]] = None,
    sorts: Optional[List[Dict[str, Any]]] = None,
    page_size: int = 100,
) -> List[Dict[str, Any]]:
    """
    Resolve the database ID from a Notion URL and fetch all rows (pages), handling pagination.
    Returns the list of page objects as returned by Notion.
    """
    database_id = extract_database_id_from_url(database_url)

    all_results: List[Dict[str, Any]] = []
    start_cursor: Optional[str] = None

    while True:
        payload = await query_database(
            database_id,
            filter=filter,
            sorts=sorts,
            page_size=page_size,
            start_cursor=start_cursor,
        )
        results = payload.get("results", [])
        all_results.extend(results)
        if payload.get("has_more"):
            start_cursor = payload.get("next_cursor")
        else:
            break

    return all_results


def _extract_rich_text(segments: List[Dict[str, Any]]) -> str:
    return "".join([(seg.get("plain_text") or "") for seg in segments])


def _normalize_property_value(prop: Dict[str, Any]) -> Any:
    """Normalize a Notion property value to a simple Python value where practical."""
    prop_type = prop.get("type")
    value = prop.get(prop_type)

    if prop_type == "title":
        return _extract_rich_text(value or [])
    if prop_type == "rich_text":
        return _extract_rich_text(value or [])
    if prop_type == "url":
        return value
    if prop_type == "number":
        return value
    if prop_type == "checkbox":
        return bool(value)
    if prop_type == "select":
        return (value or {}).get("name") if value else None
    if prop_type == "multi_select":
        return [opt.get("name") for opt in (value or [])]
    if prop_type == "email":
        return value
    if prop_type == "phone_number":
        return value
    if prop_type == "date":
        if not value:
            return None
        return {
            "start": value.get("start"),
            "end": value.get("end"),
            "time_zone": value.get("time_zone"),
        }
    if prop_type == "people":
        return [p.get("name") or p.get("id") for p in (value or [])]
    if prop_type == "files":
        # Return list of file names and URLs when available
        files_out: List[Dict[str, Any]] = []
        for f in (value or []):
            name = f.get("name")
            file_url = None
            if f.get("type") == "file":
                file_url = (f.get("file") or {}).get("url")
            elif f.get("type") == "external":
                file_url = (f.get("external") or {}).get("url")
            files_out.append({"name": name, "url": file_url})
        return files_out

    # Fallback: return raw
    return value


def normalize_page(page: Dict[str, Any]) -> Dict[str, Any]:
    """
    Flatten a Notion page object to a simple dict with id, url and normalized properties.
    """
    properties = page.get("properties", {})
    normalized_props: Dict[str, Any] = {}
    for prop_name, prop_value in properties.items():
        normalized_props[prop_name] = _normalize_property_value(prop_value)

    return {
        "id": page.get("id"),
        "url": page.get("url"),
        "created_time": page.get("created_time"),
        "last_edited_time": page.get("last_edited_time"),
        "properties": normalized_props,
    }


async def get_clients(database_url: str) -> List[Dict[str, Any]]:
    """
    Convenience helper to fetch and normalize all pages from the provided Notion database URL.
    """
    pages = await fetch_all_pages_by_url(database_url)
    return [normalize_page(p) for p in pages]


# ---------
# Lookups
# ---------
async def fetch_page_title(page_id: str) -> Optional[str]:
    """Fetch a Notion page and return its title (first property of type 'title')."""
    url = f"{NOTION_API_BASE_URL}/pages/{page_id}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=_get_default_headers())
        resp.raise_for_status()
        page = resp.json()

    props: Dict[str, Any] = page.get("properties", {})
    for name, prop in props.items():
        if prop.get("type") == "title":
            segments = prop.get("title") or []
            return _extract_rich_text(segments)
    return None


