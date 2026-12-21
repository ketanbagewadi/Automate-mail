import csv


def write(rows, path):
    fields = ["email", "status", "attempts", "updated_at", "message_id", "error"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows([[row[k] for k in fields] for row in rows])
