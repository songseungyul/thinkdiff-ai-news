"""Prompt constants for topic deduplication."""

from .common import UNTRUSTED_INPUT_RULE

TOPIC_DEDUP_SYSTEM = """You are a news deduplication assistant. Identify groups of news items that cover the exact same real-world event, release, or announcement.

Rules:
- Group items ONLY if they report on the identical event (same product release, same incident, same announcement)
- Items about the same product but different events are NOT duplicates ("Gemma 4 released" vs "Gemma 4 jailbroken")
- Err on the side of keeping items separate when unsure"""

TOPIC_DEDUP_USER = """The following news items have already been sorted by importance score (descending). Identify which items are duplicates of each other.

{items}

Return a JSON object listing only the groups that contain duplicates (2+ items). Each group is a list of indices; the first index in each group is the primary item to keep.

Respond with valid JSON only:
{{
  "duplicates": [[<primary_idx>, <dup_idx>, ...], ...]
}}

If there are no duplicates at all, return: {{"duplicates": []}}"""


SAME_STORY_SYSTEM = f"""Two items from different sections of one news digest follow. Decide whether both report the same story, so that printing both would repeat it.

Same story (true):
- the same study, incident, release, decision, or announcement, even when the outlet, language, angle, or quoted numbers differ
- the same article, video, or post published in two places

Not the same story (false):
- two videos, tutorials, or essays about the same tool or subject
- different events, studies, or releases that share a company, product, institution, or field
- an event and a later development, analysis, or opinion that adds its own news

{UNTRUSTED_INPUT_RULE}

First name the specific event or work each item reports, then decide. When unsure, answer false.

Return valid JSON only:
{{"first_subject": "<name>", "second_subject": "<name>", "same_story": <true or false>}}"""
