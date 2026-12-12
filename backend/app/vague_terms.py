"""Curated vague-term dictionary and boundary-aware detection."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class VagueTermRule:
    """Represents a vague expression and why it requires client clarification."""

    term: str
    explanation: str
    suggested_question: str


VAGUE_TERM_RULES: tuple[VagueTermRule, ...] = (
    VagueTermRule(
        term="as soon as possible",
        explanation="'as soon as possible' does not specify an actual launch date or milestone.",
        suggested_question="What exact calendar date do you need this completed or launched by?",
    ),
    VagueTermRule(
        term="asap",
        explanation="'ASAP' does not define a concrete deadline or urgency level.",
        suggested_question="What specific target date or week are you aiming for?",
    ),
    VagueTermRule(
        term="modern",
        explanation="'modern' is subjective and can mean very different visual styles to client and developer.",
        suggested_question="Can you share 2 or 3 websites or designs whose look and feel you consider modern?",
    ),
    VagueTermRule(
        term="simple",
        explanation="'simple' could refer to visual minimalism or reduced functionality.",
        suggested_question="By 'simple', do you mean a clean visual layout, or only a minimal set of features?",
    ),
    VagueTermRule(
        term="user-friendly",
        explanation="'user-friendly' does not specify which user journeys, accessibility needs, or usability expectations matter.",
        suggested_question="Who are the primary users, and what key tasks must be effortless for them?",
    ),
    VagueTermRule(
        term="user friendly",
        explanation="'user friendly' does not specify concrete usability workflows or accessibility targets.",
        suggested_question="Who are the primary users, and what key tasks must be effortless for them?",
    ),
    VagueTermRule(
        term="quickly",
        explanation="'quickly' does not give a measurable timeline (days, weeks, or a target date).",
        suggested_question="What specific target date or number of weeks do you have in mind?",
    ),
    VagueTermRule(
        term="quick",
        explanation="'quick' does not define an actual delivery date or timeframe.",
        suggested_question="What exact delivery date or timeframe do you need?",
    ),
    VagueTermRule(
        term="fast",
        explanation="'fast' can refer either to delivery speed or runtime performance targets.",
        suggested_question="Are you referring to a target delivery date, or specific loading speed requirements?",
    ),
    VagueTermRule(
        term="soon",
        explanation="'soon' is not a verifiable deadline.",
        suggested_question="What exact date do you need the final delivery by?",
    ),
    VagueTermRule(
        term="soonest",
        explanation="'soonest' does not define a fixed target date.",
        suggested_question="What is the earliest fixed date you are targeting?",
    ),
    VagueTermRule(
        term="affordable",
        explanation="'affordable' does not state a numeric budget or spending range.",
        suggested_question="What budget range have you set aside for this project?",
    ),
    VagueTermRule(
        term="budget-friendly",
        explanation="'budget-friendly' does not specify a concrete budget limit.",
        suggested_question="What is your approximate budget range for this project?",
    ),
    VagueTermRule(
        term="reasonable",
        explanation="'reasonable' is subjective regarding price, timeline, or scope.",
        suggested_question="Could you share the specific numbers or range you consider reasonable?",
    ),
    VagueTermRule(
        term="cheap",
        explanation="'cheap' does not define an actual budget ceiling.",
        suggested_question="What maximum budget are you working within?",
    ),
    VagueTermRule(
        term="professional",
        explanation="'professional' does not specify tone, branding rules, or required quality criteria.",
        suggested_question="Do you have existing brand guidelines or example sites that match the professional look you want?",
    ),
    VagueTermRule(
        term="clean",
        explanation="'clean' describes a subjective visual preference without concrete layout criteria.",
        suggested_question="Can you share reference examples that show the visual style you have in mind?",
    ),
    VagueTermRule(
        term="sleek",
        explanation="'sleek' is subjective without reference designs or style guidelines.",
        suggested_question="Are there any example designs you would like us to use as visual inspiration?",
    ),
    VagueTermRule(
        term="minimal",
        explanation="'minimal' could apply to visual styling or to reducing features and pages.",
        suggested_question="Does 'minimal' refer to the visual design style, or keeping the feature set small?",
    ),
    VagueTermRule(
        term="minimalist",
        explanation="'minimalist' is a subjective visual term without specific brand references.",
        suggested_question="Can you share 1 or 2 minimalist design examples you like?",
    ),
    VagueTermRule(
        term="basic",
        explanation="'basic' does not specify exactly which features or pages are included vs. omitted.",
        suggested_question="Which exact features or pages must be included in this basic version?",
    ),
    VagueTermRule(
        term="standard",
        explanation="'standard' assumes shared expectations that are often different between client and builder.",
        suggested_question="Which specific pages, features, or quality checks do you expect as standard?",
    ),
    VagueTermRule(
        term="nice",
        explanation="'nice' is subjective and does not describe measurable visual or functional requirements.",
        suggested_question="What specific style, layout, or reference examples would feel right to you?",
    ),
    VagueTermRule(
        term="good",
        explanation="'good' does not define objective acceptance criteria.",
        suggested_question="How will you judge that the finished result meets your expectations?",
    ),
    VagueTermRule(
        term="intuitive",
        explanation="'intuitive' does not specify concrete navigation or user flow requirements.",
        suggested_question="Which user actions should be prioritized on the main screen or navigation?",
    ),
    VagueTermRule(
        term="seamless",
        explanation="'seamless' does not define technical integrations or specific UX flows.",
        suggested_question="Which systems or steps need to connect, and how should the handoff work for users?",
    ),
    VagueTermRule(
        term="etc",
        explanation="'etc.' leaves the list of required items open-ended and undefined.",
        suggested_question="Could you list the exact remaining items instead of 'etc.' so nothing is missed?",
    ),
    VagueTermRule(
        term="and more",
        explanation="'and more' leaves additional scope undefined.",
        suggested_question="What specific items are included under 'and more'?",
    ),
    VagueTermRule(
        term="a few",
        explanation="'a few' does not specify an exact count (such as number of pages or screens).",
        suggested_question="Exactly how many items or pages do you need?",
    ),
    VagueTermRule(
        term="mobile-friendly",
        explanation="'mobile-friendly' states a goal for mobile usability without specifying breakpoints, supported devices, mobile navigation, or checkout priorities.",
        suggested_question="Which devices and screen sizes should be prioritised for 'mobile-friendly' (phone, tablet, desktop), and which flows such as menu browsing or ordering need mobile-specific layouts?",
    ),
    VagueTermRule(
        term="mobile friendly",
        explanation="'mobile friendly' states a goal for mobile usability without specifying breakpoints, supported devices, mobile navigation, or checkout priorities.",
        suggested_question="Which devices and screen sizes should be prioritised for 'mobile friendly' (phone, tablet, desktop), and which flows such as menu browsing or ordering need mobile-specific layouts?",
    ),
    VagueTermRule(
        term="responsive design",
        explanation="'responsive design' indicates multi-screen layout support without defining target breakpoints, touch usability expectations, or supported browsers.",
        suggested_question="Which target screen sizes (phone, tablet, desktop) and mobile-specific layout behaviours must be supported for responsive design?",
    ),
    VagueTermRule(
        term="responsive",
        explanation="'responsive' does not specify target screen breakpoints, mobile layout priorities, or supported devices/browsers.",
        suggested_question="Which screen breakpoints and devices (phone, tablet, desktop) should the responsive layout support, and do any workflows need a dedicated mobile view?",
    ),
)

# Precompile regex patterns ordered longest-first so multi-word phrases match before substrings.
_COMPILED_RULES: list[tuple[VagueTermRule, re.Pattern[str]]] = [
    (
        rule,
        re.compile(rf"(?<!\w){re.escape(rule.term)}(?!\w)", re.IGNORECASE),
    )
    for rule in sorted(VAGUE_TERM_RULES, key=lambda r: len(r.term), reverse=True)
]


def detect_vague_terms(text: str) -> list[VagueTermRule]:
    """Return all distinct vague-term rules matched inside a phrase."""
    if not text:
        return []

    matched: list[VagueTermRule] = []
    matched_spans: list[tuple[int, int]] = []

    for rule, pattern in _COMPILED_RULES:
        for match in pattern.finditer(text):
            start, end = match.span()
            # Avoid double-counting sub-terms like 'soon' inside 'as soon as possible'.
            overlaps = any(not (end <= s or start >= e) for s, e in matched_spans)
            if not overlaps:
                matched.append(rule)
                matched_spans.append((start, end))
                break

    return matched
