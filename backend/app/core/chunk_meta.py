"""Allowed values of the chunk metadata fields `permissions` and `source` (CC-034).

`permissions` decides who may see a chunk. Today there is no sharing feature, so the only value
is `private` (visible to the owner, `user_id`, only). The field is stored on every document and
chunk and enforced in the retrieval SQL (`services/hybrid_search.py`) so that a later multi-user
model can add values (and extend the CHECK constraints and the SQL clause together) without
changing the table shape.

`source` records how the text arrived: `upload` (a PDF file) or `paste` (text sent as JSON, for
example from the paste form). The server sets it; a client cannot choose it.
"""
from typing import Literal

PERMISSION_PRIVATE = "private"
PERMISSIONS: tuple[str, ...] = (PERMISSION_PRIVATE,)

SOURCE_UPLOAD = "upload"
SOURCE_PASTE = "paste"
SOURCES: tuple[str, ...] = (SOURCE_UPLOAD, SOURCE_PASTE)

SourceName = Literal["upload", "paste"]
