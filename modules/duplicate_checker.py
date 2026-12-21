def split(emails, tracker):
    """Only new or pending addresses may be sent."""
    eligible, skipped = [], []
    for email in emails:
        row = tracker.get(email)
        if row is None or row["status"] == "pending":
            eligible.append(email)
        else:
            skipped.append((email, row["status"]))
    return eligible, skipped
