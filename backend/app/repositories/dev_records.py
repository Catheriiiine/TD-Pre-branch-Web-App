"""Sample policy records used until the knowledge base file exists.

These are development fixtures, not TD policy. They let the backend run
end to end before backend/app/data/knowledge_base.json is written.
"""

from app.schemas.knowledge import KnowledgeRecord

DEV_RECORDS: list[KnowledgeRecord] = [
    KnowledgeRecord(
        id="dev-tfsa-1",
        title="Opening a TFSA (development sample)",
        intent="open_tfsa",
        keywords=["tfsa", "open", "savings", "tax"],
        content="Development sample: a TFSA is opened with an advisor at a branch.",
        recommended_channel="branch",
        steps=["Book a branch appointment", "Meet an advisor to open the account"],
        preparation_checklist=["Government photo ID", "Social Insurance Number"],
        appointment_purpose="open_tfsa",
        provenance="mock",
    ),
    KnowledgeRecord(
        id="dev-cash-1",
        title="Withdrawing cash (development sample)",
        intent="withdraw_cash",
        keywords=["cash", "withdraw", "atm", "money"],
        content="Development sample: cash withdrawals are done at an ATM.",
        recommended_channel="atm",
        steps=["Go to any ATM", "Insert your card and enter your PIN"],
        provenance="mock",
    ),
    KnowledgeRecord(
        id="dev-access-1",
        title="Online banking sign-in help (development sample)",
        intent="online_access",
        keywords=["password", "login", "locked", "access", "sign"],
        content="Development sample: sign-in problems are handled by phone support.",
        recommended_channel="phone",
        steps=["Call phone banking", "Verify your identity", "Reset your password"],
        provenance="mock",
    ),
    KnowledgeRecord(
        id="dev-chequing-1",
        title="Opening a chequing account (development sample)",
        intent="open_chequing",
        keywords=["chequing", "checking", "account", "open"],
        content="Development sample: a chequing account can be opened online.",
        recommended_channel="online",
        steps=[
            "Go to online banking",
            "Choose a chequing account",
            "Confirm your details",
        ],
        provenance="mock",
    ),
]
