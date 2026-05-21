"""
firebase_client.py — Handles all Firebase operations:
  - Firestore: stores the structured briefing JSON
  - Storage: stores the rendered HTML file
"""

import json
import logging
import os
from datetime import date

import firebase_admin
from firebase_admin import credentials, firestore, storage

logger = logging.getLogger(__name__)

COLLECTION = "briefings"


def _init_app():
    """Initialise Firebase app from env (idempotent)."""
    if firebase_admin._apps:
        return  # already initialised

    service_account_raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT")
    if not service_account_raw:
        raise EnvironmentError("FIREBASE_SERVICE_ACCOUNT environment variable not set")

    storage_bucket = os.environ.get("FIREBASE_STORAGE_BUCKET")
    if not storage_bucket:
        raise EnvironmentError("FIREBASE_STORAGE_BUCKET environment variable not set")

    service_account = json.loads(service_account_raw)
    cred = credentials.Certificate(service_account)
    firebase_admin.initialize_app(cred, {"storageBucket": storage_bucket})
    logger.info("Firebase app initialised")


class FirebaseClient:
    def __init__(self):
        _init_app()
        self.db = firestore.client()
        self.bucket = storage.bucket()

    def briefing_exists(self, target_date: date) -> bool:
        """Check if a briefing already exists for the given date."""
        doc_id = target_date.isoformat()           # e.g. "2026-05-20"
        doc = self.db.collection(COLLECTION).document(doc_id).get()
        return doc.exists

    def save_briefing(self, briefing: dict, html: str, target_date: date) -> str:
        """
        Save the structured briefing to Firestore and the HTML to Storage.
        Returns the public HTML URL.
        """
        doc_id = target_date.isoformat()

        # ── Upload HTML to Storage ───────────────────────────────────────
        blob_path = f"briefings/{doc_id}.html"
        blob = self.bucket.blob(blob_path)
        blob.upload_from_string(html, content_type="text/html; charset=utf-8")
        blob.make_public()
        html_url = blob.public_url
        logger.info(f"HTML uploaded → {html_url}")

        # ── Write structured data to Firestore ───────────────────────────
        doc_data = {
            **briefing,
            "html_url": html_url,
            "audio_url": None,            # filled in later by TTS pipeline
            "created_at": firestore.SERVER_TIMESTAMP,
        }

        self.db.collection(COLLECTION).document(doc_id).set(doc_data)
        logger.info(f"Briefing saved to Firestore: {COLLECTION}/{doc_id}")

        return html_url

    def update_audio_url(self, target_date: date, audio_url: str) -> None:
        """Called by the TTS pipeline once the podcast audio is ready."""
        doc_id = target_date.isoformat()
        self.db.collection(COLLECTION).document(doc_id).update(
            {"audio_url": audio_url}
        )
        logger.info(f"Audio URL updated for {doc_id}: {audio_url}")

    def get_briefing(self, target_date: date) -> dict | None:
        """Fetch a briefing by date. Returns None if not found."""
        doc_id = target_date.isoformat()
        doc = self.db.collection(COLLECTION).document(doc_id).get()
        return doc.to_dict() if doc.exists else None

    def list_briefing_dates(self, limit: int = 30) -> list[str]:
        """Return the most recent briefing document IDs (ISO date strings)."""
        docs = (
            self.db.collection(COLLECTION)
            .order_by("date", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .stream()
        )
        return [doc.id for doc in docs]
