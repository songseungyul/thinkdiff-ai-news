"""Prompt construction for profile-driven content analysis."""

from ...models import ContentItem
from ...processing.profiles import LoadedProfile
from .common import EVIDENCE_RULES, UNTRUSTED_INPUT_RULE

ANALYSIS_RULES = f"""You are a content curator evaluating an item under the supplied processing profile.

- {UNTRUSTED_INPUT_RULE}
- Base the analysis only on the supplied item and its metadata.
{EVIDENCE_RULES}
- Apply the profile's evaluation policy consistently."""


def _tag_language_rule(language: str) -> str:
    if language.lower() == "ko":
        name, example = "Korean", ' For example, write "소프트웨어 엔지니어링", not "Software Engineering".'
    else:
        name, example = f"language `{language}`", ""
    return f"""

# Tag language

The digest is published in {name}, so write every tag in {name}, even when the source or the profile's example tags are in English. Translate general terms.{example} Keep the original spelling only for names of products, projects, and companies. Prefer short, common terms."""


def analysis_system_prompt(profile: LoadedProfile, tag_language: str | None = None) -> str:
    tag = f"<tag in language {tag_language}>" if tag_language else "<tag>"
    prompt = f"""{ANALYSIS_RULES}

# Profile policy

{profile.analysis_prompt}

# Output contract

Return valid JSON only:
{{
  "score": <number from 0 to 10>,
  "reason": "<concise explanation>",
  "summary": "<one-sentence summary>",
  "tags": ["{tag}", "..."]
}}"""
    return prompt + _tag_language_rule(tag_language) if tag_language else prompt


def analysis_user_prompt(
    item: ContentItem,
    content_section: str,
    discussion_section: str,
) -> str:
    return f"""Analyze the following content.

Title: {item.title}
Source: {item.source_type.value}
Author: {item.author or "Unknown"}
URL: {item.url}
{content_section}
{discussion_section}"""
