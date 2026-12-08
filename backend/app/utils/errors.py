class ProcessingError(Exception):
    """A failure that retrying won't fix. The message is shown to the user."""
