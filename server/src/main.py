import os
import asyncio
from datetime import datetime, timezone
from pydantic import BaseModel

from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import contextlib
from .database import connect_to_mongo, close_mongo_connection, db_repo
from motor.motor_asyncio import AsyncIOMotorDatabase

from fastapi.responses import RedirectResponse, JSONResponse, Response
from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv
import re
import hashlib

from .models import encrypt_token, decrypt_token 
from .google_api import start_gmail_watch

import base64
import json
from .google_api import (
    get_new_access_token,
    get_gmail_history,
    get_gmail_message_details,
    start_calendar_watch_with_webhook,
    get_calendar_changes,
)
import traceback
from cryptography.fernet import InvalidToken
import base64

from .services.google.vertex import get_gemini_text_service
from .services.notion.notion import get_clients, fetch_page_title

load_dotenv()

client_url = os.getenv("CLIENT_URL")
mongodb_uri = os.getenv("MONGODB_URI")
calendar_webhook_url = os.getenv("CALENDAR_WEBHOOK_URL")

# --------------------
# Roles configuration
# --------------------
ALLOWED_ROLES = {"user", "admin"}
ADMIN_EMAILS: set[str] = {
    e.strip().lower()
    for e in (os.getenv("ADMIN_EMAILS", "").split(",") if os.getenv("ADMIN_EMAILS") else [])
    if e.strip()
}

 
DRIVE_API_BASE_URL = "https://www.googleapis.com/drive/v3"

vertex_service = get_gemini_text_service()



# Pydantic model from before
class PubSubMessage(BaseModel):
    message: dict
    subscription: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles startup and shutdown events for the application.
    Connects to the database on startup and closes the connection on shutdown.
    """
    await connect_to_mongo()

    # Start Notion polling worker if URL is configured
    notion_db_url = os.getenv("NOTION_CLIENTS_DB_URL")
    # Default interval in seconds (1 hour). DB-admin setting overrides this per cycle.
    notion_poll_interval_seconds = 3600
    polling_task: asyncio.Task | None = None

    async def notion_polling_worker() -> None:
        """
        Poll Notion database to fetch and store normalized clients at a configurable interval.
        Controlled by the presence of NOTION_CLIENTS_DB_URL env variable.
        """
        if not notion_db_url:
            print("Notion polling disabled: NOTION_CLIENTS_DB_URL not set.")
            return
        print(f"Starting Notion polling worker (interval: {notion_poll_interval_seconds} seconds)...")
        while True:
            try:
                from .services.notion.notion import get_clients  # local import to avoid cycles
                items = await get_clients(notion_db_url)
                db = db_repo.db
                if db is not None:
                    inserted_count = 0
                    for item in items:
                        # Only insert new projects; skip if already present
                        existing = await db.reborrn_projects.find_one({"id": item.get("id")}, {"_id": 1})
                        if existing:
                            continue
                        await db.reborrn_projects.insert_one(item)
                        inserted_count += 1
                    print(f"Notion polling: inserted {inserted_count} new clients, skipped {len(items) - inserted_count} existing.")
                else:
                    print("Notion polling: db not initialized.")
            except asyncio.CancelledError:
                print("Notion polling worker cancelled.")
                break
            except Exception as e:
                print(f"Notion polling error: {e}")
            # Load current interval from admin settings if available; fallback to env-based default
            try:
                db = db_repo.db
                if db is not None:
                    doc = await db.admin_settings.find_one({"_id": "global"})
                    if doc and isinstance(doc.get("notion_poll_interval_seconds"), int) and doc["notion_poll_interval_seconds"] > 0:
                        interval = int(doc["notion_poll_interval_seconds"])
                    else:
                        interval = notion_poll_interval_seconds
                else:
                    interval = notion_poll_interval_seconds
            except Exception:
                interval = notion_poll_interval_seconds
            await asyncio.sleep(interval)

    try:
        if notion_db_url:
            polling_task = asyncio.create_task(notion_polling_worker())
    except Exception as e:
        print(f"Failed to start Notion polling: {e}")

    try:
        yield
    finally:
        # Shutdown: cancel polling task and close DB
        if polling_task is not None:
            polling_task.cancel()
            with contextlib.suppress(Exception):
                await polling_task
        await close_mongo_connection()

# Initialize FastAPI with the lifespan manager
app = FastAPI(lifespan=lifespan)

# Enable CORS for client app and allow credentials (cookies)
if client_url:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[client_url],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Dependecy to get the database instance
def get_db() -> AsyncIOMotorDatabase:
    """Dependency function to get the database instance."""
    return db_repo.db

# Add a session middleware to handle user sessions
# NOTE: The secret_key is just for demonstration. 
# In a real application, use a strong, securely generated key.
app.add_middleware(SessionMiddleware, secret_key="!secret")

oauth = OAuth()
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile ' +
            'https://www.googleapis.com/auth/gmail.readonly'
        }
)


@app.get("/")
def index(request: Request):
    user = request.session.get("user")
    if user:
        return {'user_info': user}
    return {'message': 'Hello please login', 'login_url': ''}


async def get_real_session_user(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    """Return the real (non-impersonated) session user document."""
    session_user = request.session.get('user')
    if not session_user or not session_user.get('email'):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Not authenticated')
    real_email = session_user['email']
    real_user = await db.users.find_one({'email': real_email})
    if not real_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='User not found')
    return real_user


async def get_current_user(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    """Fetch the effective user (impersonated if active) from DB, or raise 401."""
    session_user = request.session.get('user')
    if not session_user or not session_user.get('email'):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Not authenticated')
    # If impersonation is active, resolve to the impersonated user's email
    impersonate_email = request.session.get('impersonate')
    email = impersonate_email or session_user['email']
    user = await db.users.find_one({'email': email})
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='User not found')
    return user


async def require_admin(real_user=Depends(get_real_session_user)):
    """Ensure the real session user has admin role (ignore impersonation)."""
    role = (real_user or {}).get('role') or 'user'
    if role != 'admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Admin access required')
    return real_user


@app.get('/me')
async def me(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    # Will raise if not authenticated
    effective_user = await get_current_user(request, db)
    real_user = await get_real_session_user(request, db)
    is_impersonating = bool(request.session.get('impersonate'))
    return {
        'email': effective_user.get('email'),
        'name': effective_user.get('name'),
        'picture': effective_user.get('picture'),
        'role': (effective_user or {}).get('role') or 'user',
        'impersonating': is_impersonating,
        'real_user_email': real_user.get('email') if is_impersonating else None,
        'real_user_role': (real_user or {}).get('role') if is_impersonating else None,
    }

@app.get('/login')
async def login_with_google(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    redirect_uri = request.url_for('auth_callback')
    # Default: do NOT force consent. Ask for offline access and include previously granted scopes.
    oauth_params = {
        'access_type': 'offline',
        'include_granted_scopes': 'true',
        'prompt': 'consent',
    }

    # If we know the user and they don't have a stored refresh token yet, or we marked reauth_required, keep consent prompt
    session_user = request.session.get('user')
    if session_user and session_user.get('email'):
        try:
            user = await db.users.find_one({'email': session_user['email']})
            if (not user) or (not user.get('encrypted_refresh_token')) or (user.get('reauth_required') is True):
                oauth_params['prompt'] = 'consent'
        except Exception:
            # If DB check fails, fall back to no prompt
            pass

    return await oauth.google.authorize_redirect(
        request,
        redirect_uri,
        **oauth_params
    )


@app.get('/auth/callback')
async def auth_callback(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    try:
        # 1. Get tokens from Google
        token = await oauth.google.authorize_access_token(request)
        user_info = token.get('userinfo')

        if not user_info:
            return RedirectResponse(url='/error?meg=No-user-info')
        
        # Fetch existing user (for role preservation)
        existing_user = await db.users.find_one({'email': user_info.get('email')})
            
        # Determine role for new users via allowlist; preserve for existing users
        email_lower = (user_info.get('email') or '').lower()
        insert_role = 'admin' if email_lower in ADMIN_EMAILS else 'user'

        # 2. Upsert user and initialize Gmail and Calendar watches
        user_updates = {
            'email': user_info.get('email'),
            'name': user_info.get('name'),
            'picture': user_info.get('picture'),
            'updated_at': datetime.now(timezone.utc)
        }
        if 'refresh_token' in token:
            print(f"Found refresh token for user: {user_info['email']}")
            user_updates['encrypted_refresh_token'] = encrypt_token(token.get('refresh_token'))
        await db.users.update_one(
            {'email': user_info.get('email')},
            {'$set': user_updates, '$setOnInsert': {'role': insert_role}, '$unset': {'reauth_required': ""}},
            upsert=True
        )
        print(f"User {user_info.get('email')} saved/updated in MongoDB")

        # Resolve final role and store in session
        resolved_role = (existing_user or {}).get('role') or insert_role
        request.session['user'] = {
            'email': user_info.get('email'),
            'name': user_info.get('name'),
            'picture': user_info.get('picture'),
            'role': resolved_role,
        }
        # Clear any previous impersonation on fresh login
        request.session.pop('impersonate', None)

        # Gmail watch
        try:
            watch_response = await start_gmail_watch(token.get('access_token'))
            initial_history_id = watch_response.get('historyId')
            if initial_history_id:
                await db.users.update_one(
                    {'email': user_info.get('email')},
                    {'$set': {'historyId': initial_history_id}},
                )
            print(f"Gmail watch initialized for user: {user_info.get('email')}. HistoryId: {initial_history_id}")
        except Exception as e:
            print(f"Error initializing Gmail watch for user: {user_info.get('email')}: {e}")

        # Calendar watch (webhook-based). Only start if webhook URL is configured.
        try:
            if calendar_webhook_url:
                cal = await start_calendar_watch_with_webhook(token.get('access_token'), calendar_webhook_url, channel_token=user_info.get('email'))
                # Store channel identifiers to stop/renew later
                await db.users.update_one(
                    {'email': user_info.get('email')},
                    {'$set': {
                        'calendar_channel_id': cal.get('id'),
                        'calendar_resource_id': cal.get('resourceId'),
                    }}
                )
                print(f"Calendar watch initialized for user: {user_info.get('email')} channel={cal.get('id')} resource={cal.get('resourceId')}")
            else:
                print("Calendar webhook URL not set; skipping calendar watch.")
        except Exception as e:
            print(f"Error initializing Calendar watch for user {user_info.get('email')}: {e}")

        return RedirectResponse(url=f'{client_url}/dashboard')


    except Exception as e:
        print(f"An error occurred during auth callback: {e}")
        return RedirectResponse(url='/error?msg=Auth-failed')
    

@app.post('/gmail/webhook')
async def gmail_webhook(payload: PubSubMessage, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Receives and processes notifications from Google Pub/Sub.
    """
    try:
        # 1. Decode the message from Google
        message_data = base64.b64decode(payload.message['data']).decode('utf-8')
        message_json = json.loads(message_data)
        user_email = message_json['emailAddress']
        new_history_id = message_json['historyId']

        # 2. Find the corresponding user in our database
        user = await db.users.find_one({'email': user_email})
        if not user:
            print(f"Webhook received for unknown user: {user_email}")
            return {"status": "error", "message": "User not found"}, 404

        last_history_id = user.get('historyId')

        # If first time (no baseline), store historyId and return success to start tracking
        if not last_history_id:
            await db.users.update_one(
                {'email': user_email},
                {'$set': {'historyId': new_history_id}}
            )
            print(f"Initialized historyId for {user_email}: {new_history_id}")
            return {"status": "initialized"}, 200

        # 3. Decrypt the refresh token and get a new access token
        encrypted_refresh = user.get('encrypted_refresh_token')
        if not encrypted_refresh:
            await db.users.update_one(
                {'email': user_email},
                {'$set': {'historyId': new_history_id}}
            )
            print(f"No refresh token for {user_email}. Updated historyId and skipping. User should re-login with consent.")
            return {"status": "no-refresh-token"}, 200

        try:
            refresh_token = decrypt_token(encrypted_refresh)
        except InvalidToken:
            # ENCRYPTION_KEY changed or token corrupted. Clear token and mark reauth_required so next login forces consent.
            await db.users.update_one(
                {'email': user_email},
                {'$set': {'historyId': new_history_id, 'reauth_required': True}, '$unset': {'encrypted_refresh_token': ""}}
            )
            print(f"Invalid refresh token encryption for {user_email}. Cleared token and marked reauth_required. Prompt user to re-login with consent.")
            return {"status": "invalid-refresh-token"}, 200
        access_token = await get_new_access_token(refresh_token)

        # 4. Fetch the changes from Gmail since the last update
        history = await get_gmail_history(access_token, last_history_id)
        
        # 5. Process the changes
        if 'history' in history:
            for change in history['history']:
                if 'messagesAdded' in change:
                    for msg_added in change['messagesAdded']:
                        msg_id = msg_added['message']['id']
                        # Now you can use the access_token to fetch the full message
                        # e.g., GET https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg_id}
                        print(f"New message received for {user_email}: ID {msg_id}")

                        # PARSE THE GMAIL MESSAGE
                        # 1. Use the access_token to fetch the full message details
                        message_details = await get_gmail_message_details(access_token, msg_id)

                        # 2. Extract useful information (payload contains the data)
                        payload = message_details.get('payload', {})
                        headers = payload.get('headers', [])

                        subject = next((header['value'] for header in headers if header['name'] == 'Subject'), 'No subject')
                        sender = next((header['value'] for header in headers if header['name'] == 'From'), 'No sender')

                        # 3. Decode the email body (its base64 encoded)
                        body = "No body"
                        if 'parts' in payload:
                            # Find the plain text part of the email
                            part = next((p for p in payload['parts'] if p['mimeType'] == 'text/plain'), None)
                            if part:
                                data = part.get('body', {}).get('data', '')
                                if data:
                                    # Decode the base64 encoded data
                                    body_bytes = base64.urlsafe_b64decode(data)
                                    body = body_bytes.decode('utf-8')


                        # 4. Use Gemini to summarize the email
                        prompt = f"""
                        You are a helpful assistant that summarizes emails.
                        Here is the email:
                        Subject: {subject}
                        Sender: {sender}
                        Body: {body}
                        """

                        summary = await vertex_service.generate_text(prompt)
                        print(f"--- Summary ---")
                        print(summary)
                        print("----------------")

                        print(f"--- New message received ---")
                        print(f"Subject: {subject}")
                        print(f"Sender: {sender}")
                        print(f"Body: {body}")
                        print(f"--------------------------------")
        
        # 6. IMPORTANT: Update the historyId in the database for the next sync
        await db.users.update_one(
            {'email': user_email},
            {'$set': {'historyId': new_history_id}}
        )

        # 7. Acknowledge the message by returning a 200 status
        return {"status": "success"}, 200

    except Exception as e:
        print(f"Error processing webhook for {user_email}: {e}")
        traceback.print_exc()
        # It's often better to return 200 even on some errors to prevent Pub/Sub retrying forever
        return {"status": "error processing"}, 200
    

@app.post('/calendar/webhook')
async def calendar_webhook(request: Request, db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Google Calendar webhook push handler.
    We use X-Goog-Channel-Token to identify the user email (set during watch start).
    On first sync per user (no nextSyncToken stored), we store the baseline token and skip history.
    """
    try:
        # Identify user from token header if present
        user_email = request.headers.get('X-Goog-Channel-Token')
        if not user_email:
            # Fallback: accept but cannot process without mapping
            print('Calendar webhook missing X-Goog-Channel-Token; ignoring')
            return {"status": "ignored"}, 200

        user = await db.users.find_one({'email': user_email})
        if not user:
            print(f"Calendar webhook for unknown user: {user_email}")
            return {"status": "unknown-user"}, 200

        encrypted_refresh = user.get('encrypted_refresh_token')
        if not encrypted_refresh:
            print(f"Calendar webhook: no refresh token for {user_email}; skipping")
            return {"status": "no-refresh-token"}, 200

        try:
            refresh_token = decrypt_token(encrypted_refresh)
        except InvalidToken:
            await db.users.update_one({'email': user_email}, {'$set': {'reauth_required': True}, '$unset': {'encrypted_refresh_token': ""}})
            print(f"Calendar webhook: invalid refresh token for {user_email}; marked reauth_required")
            return {"status": "invalid-refresh-token"}, 200

        access_token = await get_new_access_token(refresh_token)
        next_sync = user.get('calendar_next_sync_token')

        # Fetch changes (or baseline token when next_sync is None)
        changes = await get_calendar_changes(access_token, next_sync)

        # If this was the baseline call (no sync token yet), just store nextSyncToken and return
        if not next_sync and changes.get('nextSyncToken'):
            await db.users.update_one({'email': user_email}, {'$set': {'calendar_next_sync_token': changes['nextSyncToken']}})
            print(f"Calendar baseline set for {user_email}")
            return {"status": "initialized"}, 200

        # Process events if present
        for item in changes.get('items', []) or []:
            status = item.get('status')
            summary = item.get('summary')
            start = (item.get('start') or {}).get('dateTime') or (item.get('start') or {}).get('date')
            end = (item.get('end') or {}).get('dateTime') or (item.get('end') or {}).get('date')
            print(f"Calendar change for {user_email}: {status} '{summary}' {start} -> {end}")

        # Update nextSyncToken for subsequent notifications
        if changes.get('nextSyncToken'):
            await db.users.update_one({'email': user_email}, {'$set': {'calendar_next_sync_token': changes['nextSyncToken']}})

        return {"status": "success"}, 200

    except Exception as e:
        print(f"Calendar webhook error: {e}")
        traceback.print_exc()
        return {"status": "error processing"}, 200

@app.get('/logout')
async def logout(request: Request):
    request.session.pop('user', None)
    request.session.pop('impersonate', None)
    return RedirectResponse(url=f'{client_url}/')




@app.get('/notion/clients')
async def notion_clients(url: str, user=Depends(require_admin)):
    if not url:
        return {"error": "Missing required query parameter 'url'"}, 400
    try:
        items = await get_clients(url)
        return {"count": len(items), "items": items}
    except Exception as e:
        return {"error": str(e)}, 400


 
# -------------------
# Admin user endpoints
# -------------------
class ImpersonateStartBody(BaseModel):
    email: str


@app.post('/admin/impersonate/start')
async def start_impersonation(body: ImpersonateStartBody, request: Request, db: AsyncIOMotorDatabase = Depends(get_db), user=Depends(require_admin)):
    target_email = (body.email or '').strip().lower()
    if not target_email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Email is required')
    # Ensure target user exists
    target = await db.users.find_one({'email': target_email})
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Target user not found')
    request.session['impersonate'] = target_email
    return {'status': 'ok', 'impersonating': True, 'email': target_email}


@app.post('/admin/impersonate/stop')
async def stop_impersonation(request: Request, user=Depends(require_admin)):
    request.session.pop('impersonate', None)
    return {'status': 'ok', 'impersonating': False}
@app.get('/admin/users')
async def list_users(
    page: int = 1,
    page_size: int = 10,
    q: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(require_admin),
):
    page = max(1, int(page or 1))
    page_size = max(1, min(100, int(page_size or 10)))
    skip = (page - 1) * page_size

    # Build search filter
    if q:
        query_filter = {
            "$or": [
                {"email": {"$regex": q, "$options": "i"}},
                {"name": {"$regex": q, "$options": "i"}},
            ]
        }
    else:
        query_filter = {}

    total = await db.users.count_documents(query_filter)
    cursor = (
        db.users
        .find(query_filter, {"_id": 0, "email": 1, "name": 1, "picture": 1, "role": 1, "updated_at": 1})
        .sort("email", 1)
        .skip(skip)
        .limit(page_size)
    )
    items = await cursor.to_list(length=page_size)
    pages = max(1, (total + page_size - 1) // page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}


class RoleUpdate(BaseModel):
    role: str


@app.post('/admin/users/{email}/role')
async def update_user_role(email: str, body: RoleUpdate, db: AsyncIOMotorDatabase = Depends(get_db), user=Depends(require_admin)):
    if body.role not in ALLOWED_ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Invalid role')
    result = await db.users.update_one({"email": email}, {"$set": {"role": body.role}})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='User not found')
    return {"email": email, "role": body.role}


# ----------------------
# Admin projects endpoint
# ----------------------
@app.get('/admin/projects')
async def list_projects(
    page: int = 1,
    page_size: int = 10,
    q: str | None = None,
    request: Request = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(require_admin),
):
    page = max(1, int(page or 1))
    page_size = max(1, min(100, int(page_size or 10)))
    skip = (page - 1) * page_size

    # Build search filter
    if q:
        query_filter = {
            "$or": [
                {"url": {"$regex": q, "$options": "i"}},
                {"id": {"$regex": q, "$options": "i"}},
                {"properties.Project Name": {"$regex": q, "$options": "i"}},
            ]
        }
    else:
        query_filter = {}

    total = await db.reborrn_projects.count_documents(query_filter)
    cursor = (
        db.reborrn_projects
        .find(
            query_filter,
            {"_id": 0, "id": 1, "created_time": 1, "last_edited_time": 1, "url": 1, "properties.Project Name": 1, "properties.Client": 1, "properties.Project Lead": 1, "properties.Working Team": 1},
        )
        .sort("last_edited_time", -1)
        .skip(skip)
        .limit(page_size)
    )
    raw_items = await cursor.to_list(length=page_size)

    # Fetch client names for any Notion page IDs (e.g., UUID strings) found in Client property
    async def resolve_client(props: dict) -> str | None:
        client_val = (props or {}).get("Client")
        # Direct string
        if isinstance(client_val, str):
            # If it's a UUID-like string, try to resolve via Notion
            if re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", client_val):
                title = await fetch_page_title(client_val)
                return title or client_val
            return client_val
        # If it's an array, collect page IDs and names
        if isinstance(client_val, list) and client_val:
            names: list[str] = []
            for item in client_val:
                # If dict with id, try fetch title
                if isinstance(item, dict) and item.get("id"):
                    title = await fetch_page_title(item["id"])  # may raise; let FastAPI handle
                    if title:
                        names.append(title)
                    else:
                        names.append(item.get("id"))
                elif isinstance(item, str):
                    names.append(item)
            return ", ".join([n for n in names if n]) or None
        # Notion typed object
        if isinstance(client_val, dict):
            # Try simple string first
            if client_val.get("string"):
                return client_val.get("string")
            # Try array of rich_text with an id field on objects
            if client_val.get("type") == "array":
                names: list[str] = []
                for obj in (client_val.get("array") or []):
                    page_id = obj.get("id")
                    if page_id:
                        title = await fetch_page_title(page_id)
                        names.append(title or page_id)
                return ", ".join([n for n in names if n]) or None
        return None

    EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

    def extract_emails(value) -> list[str]:
        emails: list[str] = []
        if value is None:
            return emails
        if isinstance(value, str):
            emails.extend(EMAIL_RE.findall(value))
            return emails
        if isinstance(value, list):
            for v in value:
                if isinstance(v, str):
                    emails.extend(EMAIL_RE.findall(v))
                elif isinstance(v, dict):
                    person = v.get("person") if v.get("object") == "user" else None
                    if isinstance(person, dict) and person.get("email"):
                        emails.append(person.get("email"))
                    rich_text = v.get("rich_text")
                    if isinstance(rich_text, list):
                        for rt in rich_text:
                            text = (rt.get("text") or {}).get("content") or rt.get("plain_text")
                            if text:
                                emails.extend(EMAIL_RE.findall(text))
        if isinstance(value, dict):
            if value.get("string"):
                emails.extend(EMAIL_RE.findall(value.get("string") or ""))
            if value.get("type") == "array":
                for obj in (value.get("array") or []):
                    if isinstance(obj, dict):
                        person = obj.get("person") if obj.get("object") == "user" else None
                        if isinstance(person, dict) and person.get("email"):
                            emails.append(person.get("email"))
                        rich_text = obj.get("rich_text")
                        if isinstance(rich_text, list):
                            for rt in rich_text:
                                text = (rt.get("text") or {}).get("content") or rt.get("plain_text")
                                if text:
                                    emails.extend(EMAIL_RE.findall(text))
        return sorted(set([e.strip() for e in emails if e]))

    items = []
    for doc in raw_items:
        props = (doc.get("properties") or {})
        item = {
            "created_time": doc.get("created_time"),
            "last_edited_time": doc.get("last_edited_time"),
            "url": doc.get("url"),
            "project_name": props.get("Project Name"),
            "client": await resolve_client(props),
            "project_lead": None,
            "working_team": None,
        }
        # Normalize project lead (string or list or Notion typed object)
        lead_val = props.get("Project Lead")
        if isinstance(lead_val, list):
            # Items can be strings or objects with rich_text/name
            normalized = []
            for v in lead_val:
                if isinstance(v, str):
                    normalized.append(v)
                elif isinstance(v, dict):
                    name = v.get("name") or v.get("plain_text") or (v.get("text") or {}).get("content")
                    if name:
                        normalized.append(name)
            item["project_lead"] = ", ".join(normalized) or None
        elif isinstance(lead_val, str):
            item["project_lead"] = lead_val
        elif isinstance(lead_val, dict):
            if lead_val.get("string"):
                item["project_lead"] = lead_val.get("string")
            elif lead_val.get("type") == "array":
                names: list[str] = []
                for obj in (lead_val.get("array") or []):
                    # people can be plain text arrays
                    rt = obj.get("rich_text")
                    if isinstance(rt, list) and rt:
                        text = (rt[0].get("text") or {}).get("content") or rt[0].get("plain_text")
                        if text:
                            names.append(text)
                item["project_lead"] = ", ".join(names) or None

        # Normalize working team (string or list or Notion typed object)
        team_val = props.get("Working Team")
        if isinstance(team_val, list):
            normalized = []
            for v in team_val:
                if isinstance(v, str):
                    normalized.append(v)
                elif isinstance(v, dict):
                    name = v.get("name") or v.get("plain_text") or (v.get("text") or {}).get("content")
                    if name:
                        normalized.append(name)
            item["working_team"] = ", ".join(normalized) or None
        elif isinstance(team_val, str):
            item["working_team"] = team_val
        elif isinstance(team_val, dict):
            if team_val.get("string"):
                item["working_team"] = team_val.get("string")
            elif team_val.get("type") == "array":
                names: list[str] = []
                for obj in (team_val.get("array") or []):
                    rt = obj.get("rich_text")
                    if isinstance(rt, list) and rt:
                        text = (rt[0].get("text") or {}).get("content") or rt[0].get("plain_text")
                        if text:
                            names.append(text)
                item["working_team"] = ", ".join(names) or None
        # Extract emails for lead and team
        item["project_lead_emails"] = extract_emails(props.get("Project Lead"))
        item["working_team_emails"] = extract_emails(props.get("Working Team"))

        # Persist resolved client into db if missing or different
        if item["client"] and (props.get("Client") != item["client"]):
            await db.reborrn_projects.update_one(
                {"id": doc.get("id")},
                {"$set": {"properties.Client": item["client"]}},
                upsert=False,
            )
        # Persist extracted emails to speed up future loads
        updates: dict = {}
        if item["project_lead_emails"]:
            updates["properties.Project Lead Emails"] = item["project_lead_emails"]
        if item["working_team_emails"]:
            updates["properties.Working Team Emails"] = item["working_team_emails"]
        if updates:
            await db.reborrn_projects.update_one(
                {"id": doc.get("id")},
                {"$set": updates},
                upsert=False,
            )
        items.append(item)
    pages = max(1, (total + page_size - 1) // page_size)
    payload = {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}

    # Compute a lightweight ETag based on the payload summary
    latest_edit = items[0]["last_edited_time"] if items else ""
    etag_source = f"{total}:{page}:{page_size}:{pages}:{latest_edit}:{q or ''}"
    etag_value = '"' + hashlib.sha1(etag_source.encode('utf-8')).hexdigest() + '"'

    # Shared caching headers
    headers = {
        "Cache-Control": "private, max-age=60, stale-while-revalidate=120",
        "ETag": etag_value,
    }

    # If client sent the same ETag, return 304 with no body
    if request and request.headers.get("if-none-match") == etag_value:
        return Response(status_code=304, headers=headers)

    return JSONResponse(content=payload, headers=headers)


# ------------------------------
# User projects summary endpoint
# ------------------------------
@app.get('/projects/count')
async def user_projects_count(
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """Return the number of projects considered active for the current user.

    A project is considered active for the user if their email appears in either
    the precomputed arrays 'properties.Project Lead Emails' or
    'properties.Working Team Emails'. As a fallback (for older records), we also
    try a case-insensitive regex match on the original string fields.
    """
    email = (user or {}).get('email')
    if not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Not authenticated')

    query_filter = {
        "$or": [
            {"properties.Project Lead Emails": email},
            {"properties.Working Team Emails": email},
            {"properties.Project Lead": {"$regex": email, "$options": "i"}},
            {"properties.Working Team": {"$regex": email, "$options": "i"}},
        ]
    }

    count = await db.reborrn_projects.count_documents(query_filter)
    return {"count": int(count)}


# ---------------------
# Admin settings schema
# ---------------------
class AdminSettings(BaseModel):
    notion_poll_interval_seconds: int | None = None


@app.get('/admin/settings')
async def get_admin_settings(db: AsyncIOMotorDatabase = Depends(get_db), user=Depends(require_admin)):
    doc = await db.admin_settings.find_one({"_id": "global"}, {"_id": 0})
    if not doc:
        # Provide defaults (None means fall back to env defaults server-side)
        return {"notion_poll_interval_seconds": None}
    return {
        "notion_poll_interval_seconds": doc.get("notion_poll_interval_seconds"),
    }


@app.post('/admin/settings')
async def update_admin_settings(body: AdminSettings, db: AsyncIOMotorDatabase = Depends(get_db), user=Depends(require_admin)):
    update_doc: dict = {}
    if body.notion_poll_interval_seconds is not None:
        try:
            v = int(body.notion_poll_interval_seconds)
            # Guardrail: minimum 60 seconds
            update_doc["notion_poll_interval_seconds"] = max(60, v)
        except Exception:
            pass
    # Upsert singleton document
    await db.admin_settings.update_one(
        {"_id": "global"},
        {"$set": update_doc},
        upsert=True,
    )
    # Return merged current settings
    doc = await db.admin_settings.find_one({"_id": "global"}, {"_id": 0})
    return {
        "notion_poll_interval_seconds": (doc or {}).get("notion_poll_interval_seconds"),
    }
