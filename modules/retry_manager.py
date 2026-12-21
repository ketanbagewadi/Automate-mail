import logging
import time


class SendError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind  # temporary, permanent, unknown, stop


def send_with_retry(sender, message, tracker, email, max_attempts, base_delay, sleep=time.sleep):
    """Send one email and record the result. Returns the final status."""
    for attempt in range(1, max_attempts + 1):
        tracker.save(email, "sending", attempt)
        try:
            message_id = sender.send(message)
        except SendError as e:
            logging.warning("%s attempt %d: %s", email, attempt, e)
            if e.kind == "temporary" and attempt < max_attempts:
                tracker.save(email, "pending", attempt, error=str(e))
                sleep(base_delay * 2 ** (attempt - 1))
                continue
            status = {"permanent": "failed", "unknown": "unknown"}.get(e.kind, "pending")
            tracker.save(email, status, attempt, error=str(e))
            # "pending" here means a quota or login problem: stop the whole run.
            return "stop" if status == "pending" else status
        tracker.save(email, "accepted", attempt, message_id=message_id)
        logging.info("%s accepted by Gmail (%s)", email, message_id)
        return "accepted"
