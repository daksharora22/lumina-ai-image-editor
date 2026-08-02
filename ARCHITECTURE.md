# Lumina MVP — Technical Architecture Summary

Lumina follows a small service-oriented design inside a single Streamlit deployment. The interface calls a Gemini adapter for all model work and a storage adapter for all persistence. This separation keeps the MVP simple while preserving a clean path to managed cloud storage, authentication, job queues, and a separate API service later.

## Request flow

1. An upload is verified and normalized with Pillow.
2. Gemini 3.6 Flash creates structured visual metadata.
3. Gemini Embedding 2 turns the search document into a 768-dimensional vector.
4. SQLite stores metadata and the vector; the immutable PNG is stored under its asset ID.
5. Search combines cosine similarity (82%) with exact lexical evidence (18%).
6. An edit prompt is wrapped in preservation constraints and sent with the current image to Gemini 3.1 Flash Image.
7. The returned pixels become a new immutable version. The original is never overwritten.

## Production evolution

- Replace the local filesystem with Google Cloud Storage or S3.
- Replace SQLite with Postgres plus pgvector.
- Add identity and an `owner_id` to assets.
- Move long-running edits to a queue and expose progress through polling.
- Add signed upload URLs, quotas, moderation review, audit logs, and billing metering.
