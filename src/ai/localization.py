"""Deterministic normalization for localized AI output."""

from collections.abc import Iterable
from datetime import date
import re
import unicodedata

from opencc import OpenCC


_TRADITIONAL_TO_SIMPLIFIED = OpenCC("t2s")

# Languages written right to left: their pages and emails need ``dir="rtl"``.
_RTL_LANGUAGES = frozenset({"ar", "fa", "he", "ur"})
# Unicode isolates (left-to-right, first-strong, pop). Unlike HTML or CSS they survive
# Markdown conversion, so feeds, emails and chat messages all get them.
_LTR_ISOLATE, _AUTO_ISOLATE, _END_ISOLATE = "\u2066", "\u2068", "\u2069"
# Isolation marks already in untrusted text would close or unbalance ours.
_ISOLATE_MARKS = dict.fromkeys(range(0x2066, 0x206A))
_PARAGRAPH_BREAK = re.compile(r"(\n\s*\n)")


def is_rtl(language: str) -> bool:
    """Whether a language tag such as ``ar`` or ``ar-SA`` is written right to left."""
    return language.replace("_", "-").split("-")[0].lower() in _RTL_LANGUAGES


def isolate(text: str, language: str) -> str:
    """Give a tag its own direction inside a right-to-left digest, so its "#" stays in front."""
    if not is_rtl(language):
        return text
    return f"{_AUTO_ISOLATE}{text.translate(_ISOLATE_MARKS)}{_END_ISOLATE}"


def isolate_ltr(text: str, language: str) -> str:
    """Keep left-to-right text, such as an English source title, readable in a right-to-left digest."""
    if not is_rtl(language):
        return text
    # An isolate ends with its paragraph, so each paragraph gets its own.
    return "".join(
        f"{_LTR_ISOLATE}{part.translate(_ISOLATE_MARKS)}{_END_ISOLATE}" if _is_left_to_right(part) else part
        for part in _PARAGRAPH_BREAK.split(text)
    )


def _is_left_to_right(text: str) -> bool:
    return bool(text.strip()) and not any(unicodedata.bidirectional(char) in ("R", "AL") for char in text)


def normalize_language(text: str, language: str) -> str:
    """Normalize generated text to the script implied by its language tag."""
    if language.lower() == "zh":
        return _TRADITIONAL_TO_SIMPLIFIED.convert(text)
    return text


# Fixed UI strings per language tag. Unknown tags fall back to English;
# only AI-generated content follows arbitrary language tags.
LABELS = {
    "en": {
        "header": "Horizon Daily",
        "source": "Source",
        "background": "Background",
        "discussion": "Discussion",
        "references": "References",
        "tags": "Tags",
        "tag_separator": ", ",
        "block_title": "**「{title}」**",
        "selected_items": "From {total} items, {selected} important content pieces were selected",
        "overview_selected": "Selected {selected} important items from {total} fetched items.",
        "overview_details": "Details will be sent item by item so you can read only the topics you care about.",
        "item_position": "Item {index}/{total}",
        "published_at": "{dt:%b} {dt.day}, {dt:%H:%M}",
        "collapsible_empty": "Analyzed {total} items, but none met the importance threshold.",
        "collapsible_details": "Expand the panels below to read the full briefing inside Feishu/Lark.",
        "title_daily": "Horizon {date} Daily",
        "title_overview": "Horizon {date} Overview",
        "title_collapsible": "Horizon {date} Collapsible Daily",
        "post_title": "Horizon Summary: {date} ({lang})",
        "wechat_budget_footer": "Reply to the bot to renew the WeChat reply budget.",
        "wechat_test_message": "# Horizon WeChat test\n\nThis is a test message.",
        "empty_analyzed": "Analyzed {total} items, but none met the importance threshold.",
        "empty_body": (
            "No significant developments today. This might indicate:\n"
            "- A quiet day in your tracked sources\n"
            "- The AI score threshold is too high\n"
            "- Your information sources need expansion\n\n"
            "Consider:\n"
            "1. Lowering the configured profile threshold\n"
            "2. Adding more diverse information sources\n"
            "3. Checking if the AI model is working correctly\n"
        ),
    },
    "ko": {
        "header": "Horizon 데일리",
        "source": "출처",
        "background": "배경",
        "discussion": "토론 보기",
        "references": "참고 자료",
        "tags": "태그",
        "tag_separator": ", ",
        "block_title": "**「{title}」**",
        "selected_items": "수집한 {total}건 중 핵심 소식 {selected}건을 골라 정리했습니다.",
        "overview_selected": "수집한 {total}건 중 핵심 소식 {selected}건을 골랐습니다.",
        "overview_details": "관심 있는 주제만 골라 읽을 수 있도록 기사별로 나누어 보내 드립니다.",
        "item_position": "{index}/{total}",
        "published_at": "{dt.month}월 {dt.day}일 {dt:%H:%M}",
        "collapsible_empty": "{total}건을 분석했지만 중요도 기준을 넘은 소식이 없습니다.",
        "collapsible_details": "아래 항목을 펼치면 Feishu/Lark에서 전체 브리핑을 읽을 수 있습니다.",
        "title_daily": "Horizon {date} 데일리 브리핑",
        "title_overview": "Horizon {date} 브리핑 요약",
        "title_collapsible": "Horizon {date} 접이식 브리핑",
        "post_title": "{date} 데일리 브리핑",
        "wechat_budget_footer": "봇에게 답장하면 WeChat 발송 한도가 갱신됩니다.",
        "wechat_test_message": "# Horizon WeChat 테스트\n\n테스트 메시지입니다.",
        "empty_analyzed": "{total}건을 분석했지만 중요도 기준을 넘은 소식이 없습니다.",
        "empty_body": (
            "오늘은 눈에 띄는 소식이 없습니다. 다음과 같은 이유일 수 있습니다.\n"
            "- 구독 중인 소스에 새 소식이 적은 날\n"
            "- AI 점수 기준이 너무 높음\n"
            "- 정보 소스가 부족함\n\n"
            "이렇게 해 보세요.\n"
            "1. 프로필의 점수 기준 낮추기\n"
            "2. 다양한 정보 소스 추가하기\n"
            "3. AI 모델이 정상 작동하는지 확인하기\n"
        ),
    },
    "zh": {
        "header": "Horizon 每日速递",
        "source": "来源",
        "background": "背景",
        "discussion": "社区讨论",
        "references": "参考链接",
        "tags": "标签",
        "tag_separator": ", ",
        "block_title": "**「{title}」**",
        "selected_items": "从 {total} 条内容中筛选出 {selected} 条重要资讯。",
        "overview_selected": "从 {total} 条内容中筛选出 {selected} 条重要资讯。",
        "overview_details": "下面会按内容逐条发送详情，你可以只看感兴趣的标题。",
        "item_position": "第 {index}/{total} 条",
        "published_at": "{dt.month}月{dt.day}日 {dt:%H:%M}",
        "collapsible_empty": "已分析 {total} 条内容，暂无达到重要性阈值的资讯。",
        "collapsible_details": "点击下方新闻面板即可在飞书内展开阅读全文。",
        "title_daily": "Horizon {date} 日报",
        "title_overview": "Horizon {date} 总览",
        "title_collapsible": "Horizon {date} 折叠日报",
        "post_title": "Horizon Summary: {date} ({lang})",
        "wechat_budget_footer": "回复任意消息，以补充微信推送额度。",
        "wechat_test_message": "# Horizon 微信推送测试\n\n这是一条测试消息。",
        "empty_analyzed": "已分析 {total} 条内容，但没有达到重要性阈值的条目。",
        "empty_body": (
            "今日暂无重要动态，可能原因：\n"
            "- 今天关注的信息源较平静\n"
            "- AI 评分阈值设置过高\n"
            "- 信息源种类有待扩充\n\n"
            "建议：\n"
            "1. 降低当前 Profile 的过滤阈值\n"
            "2. 添加更多多样化的信息源\n"
            "3. 检查 AI 模型是否正常工作\n"
        ),
    },
    "ru": {
        "header": "Ежедневный дайджест Horizon",
        "source": "Источник",
        "background": "Контекст",
        "discussion": "Обсуждение",
        "references": "Ссылки",
        "tags": "Теги",
        "tag_separator": ", ",
        "block_title": "**「{title}」**",
        "selected_items": "Отобрано {selected} из {total} материалов.",
        "overview_selected": "Отобрано {selected} из {total} материалов.",
        "overview_details": "Подробности будут отправлены отдельными сообщениями.",
        "item_position": "Материал {index}/{total}",
        "published_at": "{dt:%d.%m.%Y %H:%M}",
        "collapsible_empty": "Среди проанализированных материалов ({total}) ни один не достиг порога значимости.",
        "collapsible_details": "Разверните панели ниже, чтобы прочитать полный обзор в Feishu/Lark.",
        "title_daily": "Horizon {date}: ежедневный дайджест",
        "title_overview": "Horizon {date}: обзор",
        "title_collapsible": "Horizon {date}: дайджест с панелями",
        "post_title": "Horizon Summary: {date} ({lang})",
        "wechat_budget_footer": "Ответьте боту любым сообщением, чтобы продлить лимит ответов WeChat.",
        "wechat_test_message": "# Тест WeChat Horizon\n\nЭто тестовое сообщение.",
        "empty_analyzed": "Среди проанализированных материалов ({total}) ни один не достиг порога значимости.",
        "empty_body": (
            "Сегодня нет важных новостей. Возможно, в источниках мало новых материалов "
            "или задан слишком высокий порог значимости.\n\n"
            "1. Снизьте порог значимости в настройках профиля.\n"
            "2. Добавьте другие источники.\n"
            "3. Проверьте, работает ли модель.\n"
        ),
    },
    "ar": {
        "header": "نشرة Horizon اليومية",
        "source": "المصدر",
        "background": "الخلفية",
        "discussion": "النقاش",
        "references": "المراجع",
        "tags": "الوسوم",
        "tag_separator": "، ",
        "block_title": "**{title}:**",
        "selected_items": "المواد المهمة المختارة: {selected} من أصل {total}.",
        "overview_selected": "المواد المهمة المختارة: {selected} من أصل {total}.",
        "overview_details": "تصلك التفاصيل مادةً مادةً، لتقرأ ما يهمك فقط.",
        "item_position": "المادة {index} من {total}",
        "published_at": "{dt:%d/%m/%Y %H:%M}",
        "collapsible_empty": "عدد المواد المحلَّلة: {total}، ولم تبلغ أيٌّ منها حدّ الأهمية.",
        "collapsible_details": "افتح اللوحات أدناه لقراءة النشرة كاملة داخل Feishu/Lark.",
        "title_daily": "نشرة Horizon اليومية {date}",
        "title_overview": "ملخص Horizon {date}",
        "title_collapsible": "نشرة Horizon القابلة للطي {date}",
        "post_title": "Horizon Summary: {date} ({lang})",
        "wechat_budget_footer": "أرسل ردًّا إلى الروبوت لتجديد حصة الردود في WeChat.",
        "wechat_test_message": "# اختبار Horizon عبر WeChat\n\nهذه رسالة اختبار.",
        "empty_analyzed": "عدد المواد المحلَّلة: {total}، ولم تبلغ أيٌّ منها حدّ الأهمية.",
        "empty_body": (
            "لا توجد تطورات مهمة اليوم. قد يدل ذلك على:\n\n"
            "- يوم هادئ في المصادر التي تتابعها\n"
            "- حدّ تقييم أعلى من اللازم\n"
            "- حاجة مصادرك إلى التوسيع\n\n"
            "يمكنك:\n\n"
            "1. خفض حدّ الأهمية المضبوط في ملف المعالجة (profile)\n"
            "2. إضافة مصادر أكثر تنوعًا\n"
            "3. التحقق من أن نموذج الذكاء الاصطناعي يعمل كما ينبغي\n"
        ),
    },
}


# History search recognizes these texts in saved digests: when rewording one,
# keep the old text in is_headline_only_note().
_HEADLINE_ONLY_NOTES = {
    "en": "Headline only: the article could not be read, so it is not summarized. See the link for details.",
    "ko": "제목만 확인된 기사입니다. 원문을 읽지 못해 요약하지 않았으니, 자세한 내용은 링크에서 확인해 주세요.",
    "zh": "仅获取到标题：未能读取原文，因此未作摘要，详情请查看链接。",
}


def headline_only_note(language: str) -> str:
    base = language.replace("_", "-").split("-")[0].lower()
    return _HEADLINE_ONLY_NOTES.get(base, _HEADLINE_ONLY_NOTES["en"])


def is_headline_only_note(text: str) -> bool:
    return text.strip() in _HEADLINE_ONLY_NOTES.values()


# How prose names an earlier digest, and the note added when it does not.
_DIGEST_MENTIONS = {
    "ko": (r"{dt.month}월\s*{dt.day}일.{{0,6}}(?:브리핑|다이제스트|일보)", "{dt.month}월 {dt.day}일", " ({dates} 브리핑)"),
    "zh": (r"{dt.month}\s*月\s*{dt.day}\s*日.{{0,6}}(?:日报|简报)", "{dt.month}月{dt.day}日", "（{dates}日报）"),
    "en": (r"{dt:%b}\w*\.? {dt.day}\b.{{0,12}}(?:digest|briefing)", "{dt:%B} {dt.day}", " ({dates} digest)"),
}
_DIGEST_MENTION_FALLBACK = (r"{dt:%Y-%m-%d}", "{dt:%Y-%m-%d}", " (Horizon, {dates})")


def date_earlier_digests(text: str, dates: Iterable[date], language: str) -> str:
    """Name the date of every cited digest that the text does not already date."""
    base = language.replace("_", "-").split("-")[0].lower()
    mention, date_format, note = _DIGEST_MENTIONS.get(base, _DIGEST_MENTION_FALLBACK)
    missing = [
        date_format.format(dt=day) for day in sorted(set(dates))
        if not re.search(mention.format(dt=day), text, re.IGNORECASE)
    ]
    return text.rstrip() + note.format(dates=", ".join(missing)) if missing else text


def get_labels(language: str) -> dict[str, str]:
    """Return UI labels for a language tag, falling back to English."""
    return LABELS.get(language.lower(), LABELS["en"])


def block_lead(title: str, language: str) -> str:
    """The bold lead-in of a content block; a title ending in punctuation takes no colon."""
    template = get_labels(language)["block_title"]
    if template.endswith(":**"):
        title = title.strip()  # a space before the closing ** would also break the bold
        if title.endswith(("؟", "?", "!", ".", ":", "؛", "…")):
            template = template.removesuffix(":**") + "**"
    return template.format(title=isolate_ltr(title, language))
