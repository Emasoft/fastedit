"""The undo-history limits, in a module with no imports (issue 49).

``mcp/backup.py`` enforces these limits and the help texts (``cli_help.py``, the
``fast_diff`` tool description) quote them. Keeping the numbers here lets the
help read them without importing the backup store (and its filesystem and
logging machinery), while the store and the help still share ONE source, so
the quoted text cannot drift from the behavior.
"""

# B38: backups kept per file; every write stores a new one and prunes the oldest beyond this.
MAX_BACKUPS_PER_FILE = 5

# Backups older than this (24 hours) are deleted when a store is opened.
MAX_BACKUP_AGE_SECS = 86400
