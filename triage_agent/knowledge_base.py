"""Built-in knowledge base for reply drafting.

Each category has one short, deterministic reply template: a greeting,
an acknowledgement of the issue, concrete next steps drawn from the
knowledge base, and a closing. Demo mode fills the template from the
ticket only — no model call — so the same ticket always gets the same
draft. Urgent tickets (P1/P2) get an extra line flagging the priority.

Nothing here is ever sent automatically: drafts are held for a human
approve / edit / reject step (see review.py).
"""

from __future__ import annotations

from .models import Category, Ticket, Urgency

# Category -> (what we tell the customer, what we do next).
KNOWLEDGE_BASE: dict[Category, dict[str, str]] = {
    Category.BILLING: {
        "acknowledge": (
            "Thanks for flagging this — billing mistakes are frustrating, "
            "and we'll sort out the charge."
        ),
        "steps": (
            "1. We've opened a billing review for this charge and will "
            "check it against your plan.\n"
            "2. If the charge is confirmed as a duplicate or an error, "
            "we'll refund it to your original payment method within "
            "3–5 business days.\n"
            "3. We'll reply here with the corrected invoice once the "
            "review is complete."
        ),
    },
    Category.TECHNICAL: {
        "acknowledge": (
            "Sorry you're hitting this — we've logged it as a technical "
            "issue and our team is looking into it."
        ),
        "steps": (
            "1. We've reproduced the issue from the details you shared "
            "and opened a bug report.\n"
            "2. As a first step, please try signing out and back in, "
            "and make sure you're on the latest version of the app.\n"
            "3. We'll update this ticket as soon as we have a fix or a "
            "workaround — if you can share a screenshot or the exact "
            "error message, that helps us move faster."
        ),
    },
    Category.ACCOUNT: {
        "acknowledge": (
            "Sorry you're locked out — let's get you back into your "
            "account."
        ),
        "steps": (
            "1. Please check your spam folder for the reset email, and "
            "add our support address to your contacts so future mail "
            "arrives.\n"
            "2. If the reset link still doesn't arrive, reply here and "
            "we'll send a fresh link manually and check the email on "
            "file.\n"
            "3. Once you're back in, we recommend turning on two-factor "
            "authentication and saving your backup codes somewhere safe."
        ),
    },
    Category.SHIPPING: {
        "acknowledge": (
            "Sorry about the trouble with your order — let's track it "
            "down."
        ),
        "steps": (
            "1. We've checked the shipment status and opened a trace "
            "with the carrier.\n"
            "2. If the package hasn't moved in 48 hours, we'll arrange "
            "a replacement shipment or a refund — whichever you prefer.\n"
            "3. We'll post an update here as soon as the carrier "
            "responds."
        ),
    },
    Category.GENERAL: {
        "acknowledge": (
            "Thanks for the suggestion — we read every one of these, "
            "and this is a good idea."
        ),
        "steps": (
            "1. We've passed your suggestion to the product team and "
            "added it to our feature requests.\n"
            "2. We can't promise a date, but popular requests like "
            "this are how our roadmap gets built.\n"
            "3. We'll let you know here if it ships."
        ),
    },
}

URGENT_LINE = (
    "We're treating this as urgent and have escalated it — a member of "
    "the team will follow up with you directly."
)


def draft_reply(ticket: Ticket, category: Category,
                urgency: Urgency) -> str:
    """Draft a reply for a ticket from the knowledge base.

    Deterministic: same ticket + category + urgency always produces
    the same text.
    """
    entry = KNOWLEDGE_BASE[category]
    first_name = ticket.customer.split()[0]
    lines = [
        f"Hi {first_name},",
        "",
        entry["acknowledge"],
    ]
    if urgency in (Urgency.P1, Urgency.P2):
        lines += ["", URGENT_LINE]
    lines += ["", "Here's what happens next:", "", entry["steps"], "",
              "Thanks for your patience,",
              "The Support Team"]
    return "\n".join(lines)
