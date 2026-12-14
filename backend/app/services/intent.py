"""Small deterministic router; no extra LLM round trip for routing."""
from __future__ import annotations

import re
from enum import Enum


class ChatIntent(str, Enum):
    GENERAL = 'general'
    DOCUMENT_QUESTION = 'document_question'
    SUMMARY = 'summary'
    RECOMMENDATIONS = 'recommendations'


_GREETING = re.compile(
    r'(?i)^\s*(?:hi+|hello+|hey+|good\s+(?:morning|evening|afternoon)|'
    r'thanks?(?:\s+you)?|thank\s+you|how\s+are\s+you|'
    r'اهلا|أهلا|مرحبا|هاي|ازيك|إزيك|شكرا|شكرًا|صباح الخير|مساء الخير)[!?.\s]*$'
)
_SUMMARY = re.compile(
    r'(?i)\b(?:summari[sz]e|summary|overview|main points?|key takeaways?|'
    r'key policies|brief(?:ly)? (?:describe|explain)|what(?:\s+did\s+you)?\s+find\s+in\s+(?:the|this)\s+(?:file|pdf|document))\b|'
    r'لخ[صّ]|ملخص|تلخيص|لخّص|أهم النقاط|ملخّص|محتوى الملف'
)
_RECOMMEND = re.compile(
    r'(?i)\b(?:recommend(?:ation|ations)?|suggest(?:ion|ions)?|advise|advice|'
    r'improv(?:e|ement|ements)|next steps?|action items?|what should (?:i|we) do|'
    r'propose|best practices?)\b|'
    r'توصي[ةات]*|توصيات|اقتراحات|اقترح|أنصح|تنصح|تحسينات|مقترحات'
)
_EXPLICIT_GENERAL = re.compile(
    r'(?i)\b(?:in general|not about (?:the|my|this) (?:pdf|document|file)|'
    r'ignore (?:the|my|this) (?:pdf|document|file)|general question)\b|'
    r'بشكل عام|مش عن الملف|بعيد عن الملف'
)
_EXPLICIT_DOCUMENT = re.compile(
    r'(?i)\b(?:pdf|document|uploaded files?|attached files?|in the file|from the file|'
    r'from the policy|according to the|this report|the report)\b|'
    r'الملف|المستند|الوثيقة|المرفق|الـpdf'
)


def classify(question: str, *, has_documents: bool) -> ChatIntent:
    if _GREETING.fullmatch(question.strip()) or _EXPLICIT_GENERAL.search(question):
        return ChatIntent.GENERAL
    if _SUMMARY.search(question):
        return ChatIntent.SUMMARY if has_documents or _EXPLICIT_DOCUMENT.search(question) else ChatIntent.GENERAL
    if _RECOMMEND.search(question):
        return ChatIntent.RECOMMENDATIONS if has_documents else ChatIntent.GENERAL
    if has_documents:
        return ChatIntent.DOCUMENT_QUESTION
    return ChatIntent.DOCUMENT_QUESTION if _EXPLICIT_DOCUMENT.search(question) else ChatIntent.GENERAL
