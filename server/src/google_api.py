import os
import httpx
from dotenv import load_dotenv
from datetime import datetime, timezone
import uuid

load_dotenv()

PROJECT_ID = os.getenv("PROJECT_ID")
PUB_SUB_TOPIC = os.getenv("PUB_SUB_TOPIC_ID")
CALENDAR_PUB_SUB_TOPIC = os.getenv("CALENDAR_PUB_SUB_TOPIC_ID")


print(f"Project ID: {PROJECT_ID}")
print(f"Pub/Sub Topic: {PUB_SUB_TOPIC}")
print(f"Calendar Pub/Sub Topic: {CALENDAR_PUB_SUB_TOPIC}")

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GMAIL_API_BASE_URL = "https://gmail.googleapis.com/gmail/v1/users/me"

CALENDAR_API_BASE_URL = "https://www.googleapis.com/calendar/v3"
DRIVE_API_BASE_URL = "https://www.googleapis.com/drive/v3"


async def get_new_access_token(refresh_token: str) -> str:
    """
    Uses a refresh token to get a new access token from Google.
    """
    params = {
        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(GOOGLE_TOKEN_URI, data=params)
        response.raise_for_status() 
        return response.json()["access_token"]
    
    
async def start_gmail_watch(access_token: str) -> dict:
    """
    Tells Google to start sending notifications for the user's inbox to our Pub/Sub topic.
    This only needs to be called once per user.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    watch_request = {
        "labelIds": ["INBOX"],
        "topicName": f"projects/{PROJECT_ID}/topics/{PUB_SUB_TOPIC}"
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(f"{GMAIL_API_BASE_URL}/watch", json=watch_request, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            print("Gmail watch failed:", e.response.status_code, e.response.text)
            raise e
    

async def get_gmail_history(access_token: str, start_history_id: str) -> dict:
    """
    Fetches the user's email history since the last known historyId.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"startHistoryId": start_history_id}
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{GMAIL_API_BASE_URL}/history", params=params, headers=headers)
        response.raise_for_status()
        return response.json()
    

async def get_gmail_message_details(access_token: str, message_id: str) -> dict:
    """
    Fetches the details of a specific message.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"id": message_id, "format": "FULL"}
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{GMAIL_API_BASE_URL}/messages/{message_id}", params=params, headers=headers)
        response.raise_for_status()
        return response.json()
    


async def start_calendar_watch(access_token: str) -> dict:
    """ 
    Tells Google to start sending notifications for the user's calendar to our Pub/Sub topic.
    This only needs to be called once per user.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    # For Calendar API, webhooks must target YOUR publicly reachable HTTPS endpoint (e.g., ngrok URL),
    # not a Google Pub/Sub topic URL. The body does not support topicName like Gmail.
    # We expect the caller to provide this URL via environment and pass it in here.
    raise RuntimeError(
        "start_calendar_watch(access_token) signature changed. Use start_calendar_watch_with_webhook(access_token, webhook_url)."
    )
    url = f"{CALENDAR_API_BASE_URL}/calendars/primary/events/watch"
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=watch_request, headers=headers)
        response.raise_for_status()
        return response.json()


async def start_calendar_watch_with_webhook(access_token: str, webhook_url: str, channel_token: str | None = None) -> dict:
    """
    Start a Calendar watch channel that sends notifications to your HTTPS webhook endpoint.
    channel_token will be echoed back in X-Goog-Channel-Token header and can be used to identify the user.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    watch_request: dict = {
        "id": str(uuid.uuid4()),
        "type": "web_hook",
        "address": webhook_url,
    }
    if channel_token:
        watch_request["token"] = channel_token

    url = f"{CALENDAR_API_BASE_URL}/calendars/primary/events/watch"
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=watch_request, headers=headers)
        response.raise_for_status()
        return response.json()
    

async def get_calendar_changes(access_token: str, sync_token: str | None, page_token: str | None = None) -> dict:
    """
    List calendar events changes using syncToken when available.
    If sync_token is None, we request a baseline nextSyncToken without returning history
    by using a `timeMin` of now. This allows us to skip historical events on first sync.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    params: dict = {
        "singleEvents": "true",
        "showDeleted": "true",
        "maxResults": 2500,
    }
    if page_token:
        params["pageToken"] = page_token
    if sync_token:
        params["syncToken"] = sync_token
    else:
        # Baseline: request a nextSyncToken starting from "now" so we don't fetch history
        params["timeMin"] = datetime.now(timezone.utc).isoformat()

    url = f"{CALENDAR_API_BASE_URL}/calendars/primary/events"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            # If syncToken is invalid/expired (410 Gone), reset baseline
            if e.response.status_code == 410:
                reset_params = {
                    "singleEvents": "true",
                    "showDeleted": "true",
                    "maxResults": 1,
                    "timeMin": datetime.now(timezone.utc).isoformat(),
                }
                reset_resp = await client.get(url, headers=headers, params=reset_params)
                reset_resp.raise_for_status()
                return reset_resp.json()
            raise

async def get_drive_file_content(access_token: str, file_id: str) -> str:
    """
    Downloads and returns the content of a file from Google Drive as plain text.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    # Use the 'export' method for Google Docs to get them as plain text
    url = f"{DRIVE_API_BASE_URL}/files/{file_id}/export"
    params = {"mimeType": "text/plain"}
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers, params=params)
        response.raise_for_status()
        return response.text
    

async def stop_channel(access_token: str, channel_id: str, resource_id: str):
    """
    Tells Google to stop sending notifications for a specific channel.
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    stop_request = {
        "id": channel_id,
        "resourceId": resource_id
    }
    url = f"{CALENDAR_API_BASE_URL}/channels/stop"
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=stop_request, headers=headers)
        # We don't raise for status here, as stopping a non-existent channel is ok
        if response.status_code == 204:
            print(f"Successfully stopped channel {channel_id}")
        else:
            print(f"Could not stop channel {channel_id}, it may have already expired. Status: {response.status_code}")
