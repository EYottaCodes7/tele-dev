"""Product constants: categories, post types, and the *transparent* XP / badge rules.

Everything the UI shows under "how points work" is generated from this file, so the
rules a user reads are always the rules the code enforces.
"""
from __future__ import annotations

# --- Discovery -------------------------------------------------------------------
CATEGORIES: dict[str, str] = {
    "jobs": "Jobs",
    "internships": "Internships",
    "freelance": "Freelance",
    "hackathons": "Hackathons",
    "events": "Events",
    "ai-ml": "AI / ML",
    "programming": "Programming",
    "learning": "Learning resources",
    "news": "Tech & business news",
    "other": "Other",
}

# --- Community -------------------------------------------------------------------
POST_TYPES: dict[str, str] = {
    "discussion": "Discussion",
    "question": "Question / help request",
    "collab_build": "Looking for someone to build with",
    "collab_study": "Looking for a study / learning partner",
    "offer_help": "Offering help",
}
# Types that appear on the collaboration board.
BOARD_TYPES = ("question", "collab_build", "collab_study", "offer_help")
# Types that can be opened/closed ("fulfilled").
CLOSABLE_TYPES = BOARD_TYPES

POST_STATUSES = ("open", "closed", "hidden", "removed")

# --- Profiles --------------------------------------------------------------------
VISIBILITY = ("public", "members", "private")
LINK_KINDS = ("github", "linkedin", "x", "telegram", "website", "resume", "other")

# --- Gamification ----------------------------------------------------------------
# XP = participation. Not expertise, not reputation, not popularity.
# daily_cap = max number of XP-granting events of this kind counted per UTC day.
XP_RULES: dict[str, dict] = {
    "profile_completed": {
        "points": 20, "daily_cap": None, "once": True,
        "label": "Complete your profile (bio, headline, 3+ skills, and a project or link)",
    },
    "post_created": {
        "points": 10, "daily_cap": 3, "once": False,
        "label": "Publish a post or request (up to 3 per day earn XP)",
    },
    "comment_created": {
        "points": 3, "daily_cap": 10, "once": False,
        "label": "Write a comment on someone else's post (up to 10 per day earn XP)",
    },
    "upvote_received": {
        "points": 2, "daily_cap": 20, "once": False,
        "label": "Receive an upvote from another member (up to 20 per day earn XP)",
    },
    "request_fulfilled": {
        "points": 15, "daily_cap": None, "once": False,
        "label": "Close a help/collaboration request as fulfilled after someone responded",
    },
}
# Deliberately absent: XP for reading, scrolling, opening the app, or sharing.

LEVEL_STEP = 100  # level = xp // LEVEL_STEP + 1

# Reputation = community trust in contributions. Separate from XP.
REPUTATION_RULES = {
    "post_upvote": 1,
    "comment_upvote": 1,
    "max_points_per_voter_per_author": 5,  # anti-brigading
    "self_votes_count": False,
    "note": (
        "Reputation only counts upvotes from other members whose accounts are old enough, "
        "and any single member can contribute at most 5 points to another member's reputation. "
        "Reputation is a trust signal, not a privilege: it does not boost reach or grant powers yet."
    ),
}

BADGES: dict[str, dict] = {
    "welcome": {"name": "Welcome", "description": "Joined Tele Dev."},
    "profile_complete": {"name": "Show your work", "description": "Completed your profile."},
    "first_post": {"name": "First post", "description": "Published your first post."},
    "conversationalist": {"name": "Conversationalist", "description": "Wrote 10 comments."},
    "collaborator": {"name": "Collaborator", "description": "Closed a request as fulfilled."},
    "trusted_contributor": {
        "name": "Trusted contributor",
        "description": "Earned 10 reputation from other members.",
    },
}

# --- Moderation ------------------------------------------------------------------
REPORT_REASONS = ("spam", "abuse", "scam", "off_topic", "privacy", "other")
REPORT_TARGETS = ("post", "comment", "user", "item")
AUTO_HIDE_REPORT_THRESHOLD = 3  # distinct reporters before content is hidden pending review
