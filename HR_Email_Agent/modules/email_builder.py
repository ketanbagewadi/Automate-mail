from email.message import EmailMessage


def build(recipient, subject, body, resume_name, resume_data):
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    message.add_attachment(
        resume_data, maintype="application", subtype="pdf", filename=resume_name
    )
    return message
