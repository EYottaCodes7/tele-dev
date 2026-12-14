# Tele Dev --- Product Vision, MVP Scope & Build Brief

**Working tagline:** Discover. Build. Connect. Get recognized.

**Document purpose:** Give Claude the product context, scope boundaries,
architectural direction, and implementation expectations for building
Tele Dev. This document captures the current brainstorm and proposes a
focused first release. The product owner may revise priorities; do not
silently invent requirements.

------------------------------------------------------------------------

## 1. Product vision

Tele Dev is a developer-centered discovery and professional identity
platform inspired by the content-discovery experience of daily.dev and
the community dynamics of developer networks.

It addresses two connected problems:

1.  Valuable developer-related information is scattered across Telegram
    communities, channels, news sources, and other places. Important
    jobs, internships, freelance opportunities, hackathons, events,
    technical resources, and discussions get buried in busy feeds.
2.  Developers often have difficulty demonstrating what they actually
    know, what they have built, what they contribute, what they are
    learning, and what kind of collaboration or opportunity they are
    looking for. A CV or a list of self-reported skills alone may not
    demonstrate practical ability.

Tele Dev should help people: - Discover relevant developer
information. - Build a visible professional identity over time. -
Demonstrate knowledge and contribution through evidence. - Find
developers with complementary interests and skills. - Ask for help,
offer help, and find collaborators. - Discover opportunities and make
themselves easier to discover.

The intended product loop is:

**Discover → Learn / contribute → Build a reputation → Become
discoverable → Connect / collaborate → Contribute more.**

## 2. Product pillars

### A. Discovery

A personalized, searchable feed of developer news, technical resources,
community posts, and opportunities.

### B. Identity and reputation

Profiles that communicate skills, interests, experience, projects,
contributions, achievements, and availability. Reputation should reflect
relevant contribution and trust, not just popularity.

### C. Collaboration

Posts and discovery tools that help people find teammates, study
partners, mentors, assistance, and project collaborators.

### D. Engagement and gamification

XP, badges, streaks, achievements, reading activity, and progress
tracking that reward meaningful participation rather than empty
activity.

------------------------------------------------------------------------

## 3. Proposed MVP

The MVP should be a coherent, usable first product---not a collection of
disconnected screens. It should test whether users value the combination
of developer discovery, visible identity, and lightweight collaboration.

### 3.1 Accounts and onboarding

-   Registration and login.
-   Basic account settings.
-   Username and public profile URL.
-   Onboarding to select interests, skills, technologies, and topics.
-   User-controlled profile visibility.

### 3.2 Discovery feed

-   A main feed of developer-relevant content.
-   Initial categories such as jobs, internships, freelance work,
    hackathons, events, AI/ML, programming, and learning resources.
-   Search and category filtering.
-   Content detail view.
-   Source attribution and a link to the original post/article.
-   Basic feed ordering; do not build a complex recommendation engine
    initially.

### 3.3 Content sources and Telegram ingestion

-   Integrate only sources that the application is authorized to access.
-   Start with a small, configurable set of public Telegram channels
    and/or channels where an authorized account or bot has access.
-   Use Telegram Bot API or MTProto according to the source-access
    requirements. Telethon is a candidate Python MTProto client, not a
    predetermined requirement.
-   Store source/channel metadata and original message identifiers.
-   Preserve original message text and publication timestamp.
-   Generate original Telegram post links where available.
-   Handle edited, deleted, unavailable, and duplicate messages
    appropriately where technically possible.
-   Provide source attribution and a way to open the original content.
-   Respect Telegram's terms, rate limits, privacy expectations, and
    access controls. Do not attempt to bypass private-channel
    restrictions or scrape sources contrary to their terms.

**Important:** Telegram access is a technical and product dependency to
validate early. Do not assume that a bot can read arbitrary public
channels or that an MTProto account can read channels it has not joined
or is not authorized to access.

### 3.4 User profiles / living developer portfolio

A public profile should include: - Profile photo and optional banner. -
Display name and username. - Bio and location (optional). - Skills,
areas of interest, and technology stack. - Experience and work history
(basic MVP version). - Projects and portfolio links. - GitHub, LinkedIn,
X, Telegram, personal website, and other external links. - CV/resume
upload or an external resume link, subject to safe file handling. -
Follow button and follower/following counts. - Reputation and XP
summaries. - Badges and achievements. - Recent posts and
contributions. - What the person is currently learning, building,
seeking, or available to help with (user-controlled).

Include a clear public-profile preview / "view as others see you" mode.
Do not expose private reading history or sensitive account information
by default.

### 3.5 Community posts and interactions

Support a small number of clear post types: - General technical post /
discussion. - Question or request for help. - Looking for a teammate /
collaborator. - Looking for a study or learning partner. - Offering help
(optional if manageable in MVP).

Each post should support: - Text and relevant tags. - Category / post
type. - Creation and edit timestamps. - Author profile. - Upvote or
like. - Comments and replies. - Report / moderation action. - Visibility
and status where relevant (e.g. open/closed for collaboration requests).

Do not build a complex rich-text editor or advanced media system unless
needed by the MVP.

### 3.6 Lightweight collaboration board

-   Dedicated page for collaboration and help requests.
-   Filter by request type, skills/tags, and topic.
-   Show author profile and request details.
-   Allow users to respond through comments or a simple contact action.
-   Allow request owners to mark a request as fulfilled/closed.

Do not build automated AI matchmaking in the MVP. Basic filtering and
relevant tags are sufficient to test demand.

### 3.7 Following and bookmarks

-   Follow/unfollow developers.
-   A feed view for followed users, if manageable.
-   Save/bookmark content.
-   A simple "Saved" or "Read later" list.

Folder organization can be deferred unless it is essential to the first
release.

### 3.8 Basic reputation and gamification

Keep the first version transparent and simple: - XP for a small set of
meaningful actions. - A limited set of badges. - Basic contribution
reputation from community feedback, with abuse controls. - Basic streak
tracking only if it can be implemented without rewarding compulsive
use. - Explain how points are earned.

Do not equate XP, reputation, expertise, and popularity: - **XP:**
activity/participation progression. - **Reputation:** community trust
and contribution quality. - **Topic expertise:** evidence of
contribution in a specific domain; defer advanced scoring until enough
data exists. - **Achievements:** milestones or evidence-backed
accomplishments.

Do not let a single global reputation score make someone automatically
authoritative in every technical subject. Avoid paid or reputation-based
privileges that enable spam or unfair reach.

### 3.9 Notifications

Basic in-app notifications for: - New followers. - Replies/comments. -
Reactions/upvotes. - Relevant collaboration responses.

Email/push notifications can be deferred.

### 3.10 Feedback and support

-   A simple feedback/report mechanism.
-   Basic help/support information.
-   Basic content moderation and abuse reporting must be considered from
    the start.

------------------------------------------------------------------------

## 4. Explicitly defer beyond MVP

These are part of the longer-term vision, but should not block the first
usable release:

-   Duo streaks and squad streaks.
-   Full squad creation, membership, and squad dashboards.
-   Advanced matching and personalized collaborator recommendations.
-   Native direct messaging and Telegram DM synchronization.
-   AI-powered recommendations and semantic search.
-   LLM-based classification and extraction at scale.
-   Advanced expertise ranking and reputation-based advertising
    privileges.
-   Creator monetization and self-promotion marketplace.
-   Advanced analytics for profile views, post impressions, and article
    performance.
-   Full CV/resume builder.
-   Advanced experience timeline comparable to LinkedIn.
-   Complex achievement / plan tracker.
-   Dedicated React Native mobile application.
-   Broad international creator/news aggregation.
-   Scraping daily.dev or other sites without explicit permission or an
    authorized API/feed.
-   Extensive personalization and feed-ranking algorithms.

These should be reconsidered based on user feedback, usage data,
technical cost, and validated demand.

------------------------------------------------------------------------

## 5. Product and UX principles

1.  **Useful before addictive:** Gamification should encourage
    meaningful learning, contribution, and collaboration---not endless
    scrolling.
2.  **Evidence over self-claims:** Profiles should make it easy to show
    projects, contributions, work, and learning evidence. Do not present
    unverified skills as verified expertise.
3.  **Transparent reputation:** Explain scoring. Build anti-spam,
    anti-brigading, and anti-manipulation protections before reputation
    affects visibility or privileges.
4.  **User control:** Users choose what profile, reading, availability,
    and activity information is public.
5.  **Source attribution:** Aggregated content should retain its
    original source, author/channel where available, timestamp, and
    original link.
6.  **Respect source permissions:** Only ingest content the integration
    is authorized to access and use.
7.  **Mobile-friendly:** Design responsive layouts. A dedicated mobile
    app can follow after validating the web product.
8.  **Accessible and understandable:** Clear navigation, readable
    content, useful empty states, loading states, and error messages.
9.  **Moderation and safety:** Provide reporting, blocking or equivalent
    safeguards, rate limits, and administrative moderation capabilities
    appropriate to the release.

------------------------------------------------------------------------

## 6. Suggested technical direction

These are candidate choices to evaluate, not immutable requirements.
Explain trade-offs before locking them in.

### Frontend

-   Start with a responsive web application.
-   React with Next.js is a reasonable candidate.
-   React Native with Expo can be considered for a later cross-platform
    mobile application.
-   Avoid maintaining two separate frontends during the MVP unless
    mobile-first validation justifies it.

### Backend

-   Python with FastAPI.
-   Modular application structure with clear boundaries between API
    routes, business logic, persistence, and external integrations.
-   Pydantic schemas for request/response validation.

### Database

-   PostgreSQL.
-   SQLAlchemy for ORM/data access and migrations using Alembic.
-   Use database constraints and indexes for integrity and common feed
    queries.

### Telegram integration

-   Evaluate Telegram Bot API versus MTProto based on the actual source
    types and permissions.
-   Telethon is a candidate for MTProto integration.
-   Isolate Telegram integration from the rest of the application so it
    can be tested and changed independently.
-   Keep credentials and session files out of source control.

### Background processing

-   Start with the simplest reliable approach for ingestion.
-   Introduce a task queue (e.g. Redis-backed workers) only when
    workload, retries, scheduling, or reliability requirements justify
    it.
-   Do not add Redis/Celery/Docker merely by default.

### Storage

-   Store structured application data in PostgreSQL.
-   Use object storage for uploaded CVs and media if needed.
-   Validate file type and size; restrict access to private files; do
    not expose uploaded documents publicly by default.

### Search

-   Start with PostgreSQL full-text search and indexed filters.
-   Add embeddings/vector search only when a demonstrated search or
    recommendation use case requires them.

### AI

-   AI is optional in the first release.
-   Begin with deterministic rules where they are adequate.
-   Later evaluate LLM-assisted classification, structured extraction
    (deadline, skills, location, compensation, opportunity type),
    summarization, duplicate detection, and semantic matching.
-   Validate AI outputs and preserve links to source content. Do not
    fabricate missing details.

### Deployment

-   Select managed hosting appropriate to budget and operational needs.
-   Keep secrets in environment variables / secret management.
-   Include migrations, backups, logs, health checks, and error
    monitoring before public launch.

------------------------------------------------------------------------

## 7. Conceptual architecture

``` text
Authorized content sources
  ├── Telegram Bot API / MTProto
  ├── RSS / permitted publisher feeds
  └── Manually created community posts
          |
          v
Source-specific ingestion adapters
          |
          v
Normalization and validation
          |
          +----> Duplicate detection
          |
          v
PostgreSQL
          |
          v
FastAPI application services
  ├── Authentication and users
  ├── Profiles and portfolio
  ├── Feed and content
  ├── Posts and interactions
  ├── Bookmarks and following
  ├── Collaboration board
  ├── Reputation and achievements
  └── Notifications
          |
          v
Responsive web frontend
```

Later additions may include: - Background workers and scheduled
ingestion. - AI classification and extraction services. - Search/vector
infrastructure. - Messaging and squad services. - Mobile clients.

Keep external-source ingestion separate from user-generated posts. They
have different ownership, moderation, update, and attribution
requirements.

------------------------------------------------------------------------

## 8. Suggested data domains

Claude should propose and justify the schema before implementation.
Likely domains include:

-   Users and authentication.
-   Profiles and external links.
-   Skills, topics, and interests.
-   Projects and experience.
-   Content sources and source channels.
-   Imported content / Telegram messages.
-   Categories and tags.
-   Community posts and post types.
-   Comments and replies.
-   Reactions / votes.
-   Follows.
-   Bookmarks.
-   Collaboration requests.
-   XP events, reputation events, badges, and achievements.
-   Notifications.
-   Reports and moderation actions.
-   Uploaded files / portfolio assets.

Do not create every table blindly. Derive the initial schema from the
agreed MVP user flows and data lifecycle.

------------------------------------------------------------------------

## 9. Risks and feasibility questions to resolve

Before or during implementation, validate:

### Telegram

-   Which public channels can be accessed by the chosen authorized
    account?
-   Which sources require joining or bot membership?
-   Can historical and new messages both be collected?
-   How will rate limits, flood waits, edits, deletions, and reconnects
    be handled?
-   What source attribution and content-use restrictions apply?
-   Is the ingestion approach compliant with Telegram's current terms
    and privacy requirements?

### Product

-   Which user problem is most important to early adopters: discovery,
    professional visibility, or collaboration?
-   How will the first users and useful content sources be acquired?
-   What prevents the feed from becoming another noisy social network?
-   What moderation is required before opening community posting?
-   What does "expertise" mean, and what evidence supports it?

### Operations

-   What is the realistic hosting and API budget?
-   What data is retained, and how can users request deletion?
-   How will uploaded CVs and personal information be protected?
-   What happens if a Telegram source becomes unavailable?

------------------------------------------------------------------------

## 10. Suggested implementation sequence

Build the actual product incrementally. Each stage should contribute to
the final codebase; avoid disposable prototypes.

### Stage 0 --- Architecture and plan

-   Review this brief and the owner's more detailed MVP drafts, if
    supplied.
-   Identify ambiguities, contradictions, dependencies, and risky
    assumptions.
-   Propose a modular architecture, stack, repository structure, and
    implementation milestones.
-   Identify Telegram feasibility tests that must happen early.
-   Do not begin large-scale code generation before the plan is
    reviewed.

### Stage 1 --- Foundation

-   Repository and environment setup.
-   Configuration and secret handling.
-   Database connection and migrations.
-   Basic FastAPI application and health check.
-   Frontend foundation and design system.
-   Automated test setup.

### Stage 2 --- Telegram ingestion vertical slice

-   Implement authorized Telegram connection.
-   Retrieve historical messages from a configured, accessible source.
-   Capture message ID, channel/source identity, text, timestamp, and
    original link where available.
-   Persist normalized records.
-   Handle duplicates and expected API failures.
-   Test the end-to-end path.
-   This stage is a real part of the product, not throwaway code.

### Stage 3 --- Accounts and profiles

-   Authentication.
-   Profile editing and public profile.
-   Skills, interests, links, projects, and basic resume/portfolio
    support.
-   Privacy controls.

### Stage 4 --- Discovery

-   Feed and content detail pages.
-   Categories, search, and filters.
-   Source attribution.
-   Bookmarks and read-later.
-   Basic following feed if in scope.

### Stage 5 --- Community and collaboration

-   Create posts.
-   Questions and collaboration requests.
-   Comments/replies and reactions.
-   Collaboration board and filters.
-   Reporting/moderation basics.

### Stage 6 --- Reputation and notifications

-   Transparent XP/reputation event rules.
-   Initial badges.
-   Basic notifications.
-   Abuse protections and tests.

### Stage 7 --- Integration, QA, and launch readiness

-   End-to-end testing.
-   Authorization and privacy checks.
-   Performance checks for core queries.
-   Error handling and logging.
-   Database backups and migration checks.
-   Responsive UI and accessibility checks.
-   Deployment and documentation.

The exact order may change if the owner's MVP drafts or technical
validation reveal a dependency.

------------------------------------------------------------------------

## 11. MVP acceptance criteria

The MVP is not complete merely because screens exist. At minimum, a user
should be able to:

1.  Register, log in, and edit a profile.
2.  View a feed containing properly attributed developer content.
3.  Browse categories and search/filter content.
4.  Open the original source for imported content.
5.  Save content for later.
6.  Publish a community post or collaboration request.
7.  Interact with posts through the agreed reactions and comments.
8.  Discover another developer's public profile and follow them.
9.  View meaningful profile evidence such as skills, projects, links,
    and contributions.
10. See basic, explainable XP/badges or reputation information.
11. Report inappropriate content.
12. Use the application on common mobile and desktop screen sizes.

Telegram ingestion must reliably persist and deduplicate messages from
at least one authorized test source. Do not claim broad Telegram
coverage until it has been tested.

------------------------------------------------------------------------

## 12. Instructions to Claude

You are assisting with engineering a real product, not generating a
one-shot demo.

-   Treat this document as the current product brief, not permission to
    invent unapproved features.
-   If the owner provides a more detailed MVP specification, treat that
    as the source of truth for feature-level decisions and reconcile
    conflicts explicitly.
-   First inspect the existing repository and its current state. Do not
    overwrite or restructure existing work without explaining why.
-   Before implementation, present architecture, key trade-offs,
    repository structure, data model proposal, and milestones.
-   Identify uncertainties and ask only questions that block a sound
    decision. Make clearly labeled, reversible assumptions for
    non-blocking details.
-   Implement in small, integrated vertical slices.
-   Keep code modular, typed where appropriate, documented, and tested.
-   Explain important implementation decisions without overwhelming the
    owner.
-   Do not generate huge amounts of code in one response.
-   Do not add infrastructure or dependencies without a concrete need.
-   Do not hardcode credentials or commit secrets.
-   Do not scrape sites or access Telegram content in ways that violate
    permissions or terms.
-   Preserve source attribution and user privacy.
-   Include migrations and tests for data-model changes.
-   Run relevant tests and report what passed, failed, or remains
    unverified.
-   Never claim a feature works unless it has actually been run or
    tested.
-   Keep a concise implementation log: completed, changed files, tests,
    known limitations, and next step.
-   Wait for the owner's direction at major decision points; the owner
    controls product scope and priorities.

**First task:** Read this brief and any additional MVP document supplied
by the owner. Return: 1. Your understanding of the product. 2. A
proposed MVP boundary and any scope conflicts. 3. A proposed
architecture and technology trade-offs. 4. The main technical and
product risks. 5. A staged implementation plan. 6. The first concrete
implementation step.

Do not start implementing the entire application before presenting this
plan.
