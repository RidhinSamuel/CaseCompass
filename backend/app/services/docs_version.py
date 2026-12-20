"""The per-user documents version, kept in Postgres (T-B1-2).

`users.docs_version` changes whenever the set of text a user can search changes: a document is
uploaded, deleted, retried, or finishes ingestion (its chunks are replaced). Call
`bump_docs_version` inside the transaction that makes the change and let that transaction
commit it: the version and the documents then change together, or neither does, and no cache
outage can lose the invalidation. The query cache puts the version in every key
(`app/services/cache.py`), so after a bump every earlier cached answer of that user is simply
no longer looked up (it ages out by TTL or LRU).

A search reads the version from the user row `get_current_user` already loads, before it
retrieves anything. An answer computed while a change commits is stored under the older
version and is never looked up again after the commit.
"""
import uuid

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.user import User


def bump_docs_version(db: Session, user_id: uuid.UUID) -> None:
    """Add 1 to the user's documents version in the open transaction (no commit here).

    The increment happens in SQL, so concurrent bumps both count; it takes the user row lock,
    which the quota check already takes on upload.
    """
    db.execute(
        update(User)
        .where(User.id == user_id)
        .values(docs_version=User.docs_version + 1)
        .execution_options(synchronize_session=False)
    )
