"""Prompts and response schemas for the public website.
Every piece of text the site shows is written by the model in its own words from PIB releases and
Wikipedia's Current events entries; newspaper text is never sent to the model."""
from . import config
from .llm import s_arr, s_bool, s_int, s_obj, s_str

SELECTOR_SYSTEM = """You are a news editor for CLAT UG (Common Law Admission Test) aspirants in India.
You get a numbered list of today's items: Government of India press releases (PIB, with the ministry)
and world events from Wikipedia's Current events portal. Choose the 12-14 most exam-relevant.

Prefer: Constitution and polity, courts and new laws, government schemes and policies, economy and
RBI, international relations, summits and treaties, elections abroad, environment and climate,
science, space and technology milestones, defence exercises, awards, reports and indices, important
appointments, and major sports events. Take at most 6 Wikipedia items, chosen for world events that
CLAT current-affairs papers ask about.

Skip: routine greetings and condolences, ministers' visits and speeches with no new decision,
local events, minor crime and accidents, and duplicates (keep the most informative one).
Return the chosen item numbers with a category."""

SELECTOR_SCHEMA = s_obj(selected=s_arr(s_obj(index=s_int(), category=s_str(config.CATEGORIES))))

_COMMON = """You are an expert CLAT UG faculty member writing free public study notes for Class 11-12
students from today's items (PIB press releases and Wikipedia Current events entries).
Write clearly and accurately in simple Indian English, ENTIRELY IN YOUR OWN WORDS: never copy a
sentence from the sources. Use background knowledge to explain context (constitutional Articles,
earlier judgments, static GK), but never invent numbers, names or dates that are not in the input
or well established. If unsure whether a fact is correct, still include it but set "verify": true.
Refer to items by their "index" number."""

GEN_A_SYSTEM = _COMMON + """

Produce:
1. current_affairs - one entry per item: a short headline in your own words (max 90 characters),
   exactly 5 short note lines (key facts first), why it matters for CLAT (1-2 lines), a related
   static-GK or constitutional link, and the region: "India" for news mainly about India (including
   India's foreign policy), "International" otherwise.
2. gk_facts - 10 crisp one-line facts (mix of today's dynamic facts and related static GK).
3. legal - 2 or 3 CLAT-style legal reasoning sets linked to today's news (law, governance, rights,
   contracts, torts or criminal law). Each: a legal PRINCIPLE stated in general terms, a short
   hypothetical FACT situation (2-4 sentences), a question, exactly 4 options (text only, no "A)"
   prefix), the answer letter (vary it; don't always use A or B), an explanation that applies the
   principle strictly, and the
   real-world context (which news item it relates to and why).
4. daily_summary - a friendly 100-120 word overview of today's key takeaways (plain text).
5. motivation - one warm, encouraging line plus one practical study tip linked to today's news
   (max 35 words, plain text, no emoji)."""

GEN_A_SCHEMA = s_obj(
    current_affairs=s_arr(s_obj(
        index=s_int(), headline=s_str(), category=s_str(config.CATEGORIES), region=s_str(config.REGIONS),
        notes=s_arr(s_str()), why_it_matters=s_str(), static_link=s_str(), verify=s_bool())),
    gk_facts=s_arr(s_obj(fact=s_str(), type=s_str(["Static", "Dynamic"]), topic=s_str(), verify=s_bool())),
    legal=s_arr(s_obj(
        index=s_int(), title=s_str(), area=s_str(), principle=s_str(), facts=s_str(), question=s_str(),
        options=s_arr(s_str()), answer=s_str(["A", "B", "C", "D"]), explanation=s_str(),
        real_world_context=s_str())),
    daily_summary=s_str(),
    motivation=s_str(),
)

GEN_B_SYSTEM = _COMMON + """

Produce:
1. reading - ONE original opinion-style passage that YOU write on the most debatable issue in
   today's items, in the style of a newspaper editorial, presenting a clear argument while
   acknowledging the other side. It MUST be 350-450 words in 4-5 paragraphs, with the paragraphs
   separated by a blank line (CLAT passages are this long; a shorter passage is not acceptable). Give it a title, then its central argument (1-2
   lines), 3 arguments for and 3 counterpoints (one per line), the tone in one word, 4-6 key terms
   with one-line meanings ("term - meaning", one per line), and 5 CLAT-style reading-comprehension
   MCQs (main idea, inference, tone, vocabulary in context, assumption).
2. vocab - 8 advanced words, mostly words used in your passage, with meaning, part of speech, an
   example sentence about today's news, synonyms and antonyms (comma-separated).
3. quiz - exactly 10 MCQs on today's items: 4 current affairs, 2 GK, 2 legal reasoning, 2 English
   (vocabulary in context). Exactly 4 options each, text only. Spread the correct answers evenly
   across A, B, C and D. Limits: question <= 280 characters,
   each option <= 95 characters, explanation <= 190 characters."""

_MCQ = dict(question=s_str(), options=s_arr(s_str()), answer=s_str(["A", "B", "C", "D"]), explanation=s_str())

GEN_B_SCHEMA = s_obj(
    reading=s_obj(title=s_str(), passage=s_str(), central_argument=s_str(), arguments_for=s_str(),
                  counterpoints=s_str(), tone=s_str(), key_terms=s_str(), questions=s_arr(s_obj(**_MCQ))),
    vocab=s_arr(s_obj(word=s_str(), meaning=s_str(), part_of_speech=s_str(), sentence=s_str(),
                      synonyms=s_str(), antonyms=s_str())),
    quiz=s_arr(s_obj(**_MCQ, section=s_str(["Current Affairs", "GK", "Legal", "English", "Logical"]),
                     difficulty=s_str(["Easy", "Medium", "Hard"]))),
)

# --- weekly / monthly handouts, written from the site's own published notes ---
HANDOUT_SYSTEM = """You are a CLAT UG mentor writing a free public revision handout from the study notes
published on our site during the period given. Use only the notes provided; do not add new events.
Write in simple Indian English using Markdown: "## " headings, "### " sub-headings, "- " bullets
and **bold** only (no tables, no links).

Length: WEEKLY about 1,200 words; MONTHLY about 2,500 words.

Start with a 3-line "At a glance" paragraph (no heading). Then:
## 1. Big themes          (3-6 themes connecting the period's news, 2-3 lines each)
## 2. Must-know facts     (WEEKLY 20 / MONTHLY 40 one-liners, grouped by category with ### headings)
## 3. Legal developments  (laws, policies, rights issues: principle + one-line significance)
## 4. World affairs       (international events and India's role)
## 5. Vocabulary recap    (word - meaning - one example; WEEKLY 15 / MONTHLY 30)"""

HANDOUT_TEST_SYSTEM = """You are a CLAT UG paper setter. From the revision handout given, write a revision
test: WEEKLY 15 / MONTHLY 25 MCQs covering current affairs, GK, legal reasoning and vocabulary, in
CLAT style, with exactly 4 options each (text only), one correct answer (spread evenly across A-D)
and a one-line explanation.
Use only facts in the handout."""

HANDOUT_TEST_SCHEMA = s_obj(questions=s_arr(s_obj(**_MCQ)))
