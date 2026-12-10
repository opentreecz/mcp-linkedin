"""Member Snapshot domains of LinkedIn's DMA Member Data Portability API.

Source: https://learn.microsoft.com/en-us/linkedin/dma/member-data-portability/shared/snapshot-domain
Domain names are case-sensitive and upper-case.
"""

from __future__ import annotations

import re

# The member's own profile sections and published content. Readable by default.
PROFILE_DOMAINS = frozenset(
    {
        "ARTICLES",
        "CAUSES_YOU_CARE_ABOUT",
        "CERTIFICATIONS",
        "COURSES",
        "EDUCATION",
        "ENDORSEMENTS",
        "HONORS",
        "JOB_SEEKER_PREFERENCES",
        "LANGUAGES",
        "MEMBER_SHARE_INFO",
        "ORGANIZATIONS",
        "PATENTS",
        "POSITIONS",
        "PROFILE",
        "PROFILE_SUMMARY",
        "PROJECTS",
        "PUBLICATIONS",
        "RECOMMENDATIONS",
        "REGISTRATION",
        "RICH_MEDIA",
        "SKILLS",
        "TEST_SCORES",
        "VOLUNTEERING_EXPERIENCES",
    }
)

# Messages, connections, contacts, sign-ins, ads, purchases, applications and
# other private records. Readable only with include_private=true.
PRIVATE_DOMAINS = frozenset(
    {
        "ACCOUNT_HISTORY",
        "ACTOR_SAVE_ITEM",
        "AD_TARGETING",
        "ADS_CLICKED",
        "ADS_LAN",
        "ALL_COMMENTS",
        "ALL_LIKES",
        "ALL_VOTES",
        "COMPANY_FOLLOWS",
        "CONNECTIONS",
        "CONTACTS",
        "EASYAPPLY_BLOCKING",
        "EMAIL_ADDRESSES",
        "EVENTS",
        "GROUPS",
        "IDENTITY_CREDENTIALS_AND_ASSETS",
        "INBOX",
        "INFERENCE_TAKEOUT",
        "INSTANT_REPOSTS",
        "INVITATIONS",
        "JOB_APPLICANT_SAVED_ANSWERS",
        "JOB_APPLICATIONS",
        "JOB_POSTINGS",
        "LEARNING",
        "LEARNING_COACH_AI_TAKEOUT",
        "LEARNING_COACH_INBOX",
        "LEARNING_ROLEPLAY_INBOX",
        "LOGIN",
        "MARKETPLACE_ENGAGEMENTS",
        "MARKETPLACE_OPPORTUNITIES",
        "MARKETPLACE_PROVIDERS",
        "MEMBER_FOLLOWING",
        "PHONE_NUMBERS",
        "PREMIUM_NOTES",
        "RECEIPTS",
        "RECEIPTS_LBP",
        "REVIEWS",
        "SAVED_JOB_ALERTS",
        "SAVED_JOBS",
        "SEARCHES",
        "SECURITY_CHALLENGE_PIPE",
        "TALENT_QUESTION_SAVED_RESPONSE",
        "TRUSTED_GRAPH",
    }
)

_DOMAIN_PATTERN = re.compile(r"[A-Z][A-Z0-9_]*")


def resolve_domain(domain: str, include_private: bool) -> str:
    """Normalize a domain name and enforce the opt-in for private domains.

    Domains LinkedIn adds later are accepted but treated as private.
    """
    name = domain.strip().upper()
    if not _DOMAIN_PATTERN.fullmatch(name):
        raise ValueError(f"invalid snapshot domain {domain!r}")
    if name not in PROFILE_DOMAINS and not include_private:
        raise PermissionError(
            f"{name} is not a profile domain; pass include_private=true to read it"
        )
    return name
