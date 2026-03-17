"""
Fallback text generators for when no LLM API key is configured.

Generates funny agile/scrum-themed text for standup updates,
story point estimations, and sprint goals.
"""

import random

from app.i18n import tr


# ---------------------------------------------------------------------------
# Standup nonsense data
# ---------------------------------------------------------------------------

STANDUP_YESTERDAY = [
    "Yesterday I mass-refactored the entire codebase because I didn't like the font in the comments.",
    "I spent 6 hours in a meeting about meetings, which was very productive.",
    "I aligned some divs. They're still not centered, but they're aligned with my soul.",
    "Investigated why the tests were failing. Turns out they were testing the wrong app.",
    "Reviewed 47 pull requests. Approved all of them because life is short.",
    "Debugged a production issue that was caused by my 'quick fix' from last Friday.",
    "Attended a workshop on time management. It ran 3 hours over.",
    "Migrated our database to the cloud. Then migrated it back because the cloud was too cloudy.",
    "Wrote documentation. Nobody will read it, but at least it exists.",
    "Pair programmed with the rubber duck. The duck had better ideas.",
    "Optimized a function from O(n squared) to O(n). It now runs 0.3ms faster. Worth it.",
    "Had a heated debate about tabs vs spaces. We agreed to use both, randomly.",
    "Spent the day renaming variables. 'data' is now 'theData'. Clarity achieved.",
    "Fixed a bug by deleting the feature. Users haven't noticed yet.",
    "Attended three stand-ups, two retros, and one existential crisis.",
]

STANDUP_TODAY = [
    "Today I plan to stare at my code until it works.",
    "I'll be converting caffeine to code, as per my job description.",
    "Planning to refactor the refactor of the refactored module.",
    "Will attend 5 standups, 2 retros, and 1 meeting about reducing meetings.",
    "Going to write tests for tests that test the testing framework.",
    "I'll investigate why our CI/CD takes 45 minutes for a 'Hello World' app.",
    "Planning to learn a new JavaScript framework that was released 10 minutes ago.",
    "Will deploy to production. What could possibly go wrong?",
    "Going to rename variables to be more descriptive. 'x' will become 'xButBetter'.",
    "Today I'll finally understand what our microservices actually do.",
    "Planning to close all 200 browser tabs. Right after I check them one more time.",
    "Will attempt to make the login page pixel-perfect. For the 17th time.",
    "I'll be moving tickets from 'To Do' to 'In Progress' to feel productive.",
    "Planning to understand the legacy code. Wish me luck.",
    "Today I'll write a script to automate the thing I do once a year.",
]

STANDUP_BLOCKERS = [
    "I'm blocked by the existential dread of merge conflicts.",
    "Blocked: The wifi works, but the code doesn't. Possibly related.",
    "No blockers, unless you count my imposter syndrome.",
    "Blocked by a pull request that's been 'under review' since last quarter.",
    "The only thing blocking me is my own incompetence, and I've learned to work around that.",
    "Blocked by a third-party API that returns 200 OK for every error.",
    "No blockers. Just vibes.",
    "Blocked by the fact that time is a linear construct and I need more of it.",
    "Blocked: The documentation says 'this is left as an exercise for the reader.'",
    "I'm blocked by Jira. Not a task in Jira - just Jira itself.",
    "Blocked by a 'quick 5-minute chat' that lasted 2 hours.",
    "No blockers, but I do have a strong sense of impending doom.",
    "Blocked by the realization that 'it works on my machine' isn't a deployment strategy.",
]

# ---------------------------------------------------------------------------
# Story point data
# ---------------------------------------------------------------------------

STORY_POINT_FIBONACCI = [1, 2, 3, 5, 8, 13, 21]

STORY_POINT_CHAOS = [0, 0.5, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 100, 1000, "infinity", "coffee-break"]

STORY_POINT_REASONS = [
    "because the requirements are written in hieroglyphics",
    "since nobody knows what 'done' means for this task",
    "because the last person who tried this quit",
    "according to my horoscope",
    "based on the number of tabs I have open right now",
    "because that's how many coffees I'll need to finish it",
    "purely based on vibes",
    "because that's what the Magic 8-Ball said",
    "since the stakeholder changed the requirements mid-sentence",
    "because it involves touching legacy code written by someone named 'Dave'",
    "according to the Fibonacci sequence and my gut feeling",
    "because it's technically possible but emotionally devastating",
    "based on how many times I sighed while reading the ticket",
    "since the acceptance criteria includes 'make it pop'",
    "because the architect drew the solution on a napkin and I can't read it",
    "since the QA team will find bugs we haven't even written yet",
]

# ---------------------------------------------------------------------------
# Sprint goal data
# ---------------------------------------------------------------------------

SPRINT_GOAL_TEMPLATES = [
    "Deliver {feature} while maintaining the illusion that we have a plan.",
    "Implement {feature} without breaking anything (aspirational goal).",
    "Complete {feature} and only cry twice during code review.",
    "Ship {feature} before the next framework migration is announced.",
    "Build {feature} that works on all browsers except the one the CEO uses.",
    "Launch {feature} and immediately start planning its replacement.",
    "Deploy {feature} with zero bugs (lol) and full test coverage (double lol).",
    "Achieve {feature} through the power of copy-paste and Stack Overflow.",
    "Finalize {feature} before anyone realizes we estimated it wrong.",
    "Release {feature} and celebrate by adding it to the tech debt backlog.",
    "Somehow finish {feature} despite the requirements changing daily.",
    "Pretend we planned {feature} all along when it accidentally works.",
]

SPRINT_FEATURES = [
    "the new dashboard",
    "user authentication 2.0",
    "the dark mode nobody asked for",
    "real-time notifications",
    "the search feature that actually searches",
    "microservice number 47",
    "the analytics nobody will look at",
    "the redesign of the redesign",
    "SSO integration",
    "the onboarding flow (attempt 3)",
    "payment processing",
    "the mobile app that's just a webview",
    "API v7",
    "the chatbot that tells users to email support",
    "the settings page with 200 toggles",
    "the feature flag system for our feature flags",
]


# ---------------------------------------------------------------------------
# Public generator functions
# ---------------------------------------------------------------------------

def _tr_list(key: str, fallback: list) -> list:
    value = tr(key)
    return value if isinstance(value, list) and value else fallback


def _tr_text(key: str, fallback: str, **kwargs) -> str:
    value = tr(key, **kwargs)
    if isinstance(value, str) and value != key:
        return value
    return fallback.format(**kwargs)


def generate_standup_nonsense(keywords: str = "") -> str:
    """Generate a funny fake standup meeting update."""
    yesterday = random.choice(_tr_list("generators.yesterday", STANDUP_YESTERDAY))
    today = random.choice(_tr_list("generators.today", STANDUP_TODAY))
    blocker = random.choice(_tr_list("generators.blockers", STANDUP_BLOCKERS))

    yesterday_label = _tr_text("generators.yesterday_label", "Yesterday:")
    today_label = _tr_text("generators.today_label", "Today:")
    blockers_label = _tr_text("generators.blockers_label", "Blockers:")

    parts = [
        f"{yesterday_label} {yesterday}",
        f"{today_label} {today}",
        f"{blockers_label} {blocker}",
    ]

    if keywords:
        extras = _tr_list("generators.keyword_extras", [])
        if extras:
            extra = random.choice(extras).format(kw=keywords)
        else:
            extra = f"RE '{keywords}': still broken, but differently now."
        parts.insert(2, extra)

    return "\n\n".join(parts)


def generate_story_point(keywords: str = "") -> str:
    """Generate a random story point estimation with a funny reason."""
    use_chaos = random.random() < 0.3
    points = random.choice(STORY_POINT_CHAOS if use_chaos else STORY_POINT_FIBONACCI)
    reason = random.choice(_tr_list("generators.story_point_reasons", STORY_POINT_REASONS))

    task_desc = ""
    if keywords:
        task_desc = _tr_text("generators.story_point_task_prefix", " for '{keywords}'", keywords=keywords)

    label = _tr_text(
        "generators.story_point_label",
        "Story Points{task}: {points}",
        task=task_desc,
        points=points,
    )
    why = _tr_text("generators.story_point_why", "Why? {reason}.", reason=reason)
    return f"{label}\n\n{why}"


def generate_sprint_goals(keywords: str = "") -> str:
    """Generate funny sprint goals."""
    num_goals = random.randint(2, 3)
    templates = random.sample(_tr_list("generators.sprint_goal_templates", SPRINT_GOAL_TEMPLATES), num_goals)
    goals = []
    for i, t in enumerate(templates):
        feature = keywords if keywords else random.choice(_tr_list("generators.sprint_features", SPRINT_FEATURES))
        goals.append(f"{i + 1}. {t.format(feature=feature)}")

    return "\n\n".join(goals)


# ---------------------------------------------------------------------------
# Ask Steve data
# ---------------------------------------------------------------------------

ASK_STEVE_RESPONSES = [
    "'{q}'? Try turning it off and on again. Seriously.",
    "'{q}' — the answer is 'it depends'. On everything.",
    "RE '{q}': go with the simplest thing that works.",
    "'{q}'? Either a one-line fix or a complete rewrite. No in-between.",
    "'{q}'? Check your semicolons. Trust me.",
    "'{q}': Google it, find a 2014 answer, realize it's outdated, figure it out yourself.",
    "'{q}'? Abstract it. Then add three design patterns nobody asked for.",
    "'{q}'? Write tests first. Or at least pretend you will.",
]

ASK_STEVE_NO_QUESTION = [
    "You didn't ask anything. I'll just hang here.",
    "No question? Cool. Just dangling.",
    "Ask Steve... but ask Steve WHAT?",
]


def generate_ask_steve(keywords: str = "") -> str:
    """Generate a funny Steve response to a general question.

    Args:
        keywords: The question or topic to respond to.

    Returns:
        A humorous developer-flavoured response.
    """
    if not keywords:
        return random.choice(_tr_list("generators.ask_steve_no_question", ASK_STEVE_NO_QUESTION))
    return random.choice(_tr_list("generators.ask_steve_responses", ASK_STEVE_RESPONSES)).format(q=keywords)
