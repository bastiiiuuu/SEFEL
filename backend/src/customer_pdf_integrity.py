"""Shared integrity rules for archived customer documents."""

import hashlib


MAX_CUSTOMER_PDF_BYTES = 20_000_000
BOUNDED_PDF_CONTENT = f'CASE WHEN length(d.content)<={MAX_CUSTOMER_PDF_BYTES} THEN d.content END AS content'
DRAFT_PROJECTS = """FROM projects p JOIN budgets b ON b.id=p.budget_id WHERE b.status<>'Emitido' AND p.state<>'En elaboración'"""


def valid_customer_pdf(content):
    return (isinstance(content, (bytes, bytearray)) and len(content) <= MAX_CUSTOMER_PDF_BYTES
            and content.startswith(b'%PDF-'))


def matches_customer_pdf_hash(content, expected):
    return valid_customer_pdf(content) and hashlib.sha256(content).hexdigest() == expected


def archived_pdf_rows(db):
    return db.execute(f"""SELECT b.status,{BOUNDED_PDF_CONTENT},d.sha256
        FROM customer_documents d JOIN budgets b ON b.id=d.budget_id""")
