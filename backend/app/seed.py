"""Idempotent database seeding: languages, courses, lessons, content, achievements, demo users."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select

from . import models, services
from .config import get_settings
from .database import SessionLocal
from .security import hash_password

# ---------------------------------------------------------------------------
# Content item builders
# ---------------------------------------------------------------------------

POINTS = {"vocab": 10, "grammar": 15, "listening": 15, "shadowing": 20}


def vocab(word, reading, meaning, romaji="", pos="", example="", example_translation=""):
    return {
        "kind": "vocab",
        "prompt": word,
        "answer": meaning,
        "explanation": f"{word}（{reading}） means “{meaning}”.",
        "points": POINTS["vocab"],
        "payload": {
            "word": word,
            "reading": reading,
            "romaji": romaji,
            "meaning": meaning,
            "pos": pos,
            "example": example,
            "example_translation": example_translation,
        },
    }


def grammar(question, options, correct_index, sentence="", translation="", note=""):
    return {
        "kind": "grammar",
        "prompt": question,
        "answer": options[correct_index],
        "explanation": note or f"Correct answer: {options[correct_index]}",
        "points": POINTS["grammar"],
        "payload": {
            "question": question,
            "options": options,
            "correct_index": correct_index,
            "sentence": sentence,
            "translation": translation,
            "note": note,
        },
    }


def listening(transcript, reading, translation, options, correct_index, audio_text=""):
    return {
        "kind": "listening",
        "prompt": "Listen and choose the correct meaning.",
        "answer": options[correct_index],
        "explanation": f"“{transcript}” means “{options[correct_index]}”.",
        "points": POINTS["listening"],
        "payload": {
            "transcript": transcript,
            "reading": reading,
            "translation": translation,
            "audio_text": audio_text or transcript,
            "options": options,
            "correct_index": correct_index,
        },
    }


def shadowing(text, reading, translation, romaji="", tip="", audio_text=""):
    return {
        "kind": "shadowing",
        "prompt": "Listen, then shadow (repeat aloud) the sentence.",
        "answer": text,
        "explanation": tip or "Focus on matching the rhythm and pitch of the native speaker.",
        "points": POINTS["shadowing"],
        "payload": {
            "text": text,
            "reading": reading,
            "romaji": romaji,
            "translation": translation,
            "tip": tip,
            "audio_text": audio_text or text,
        },
    }


# ---------------------------------------------------------------------------
# Course definitions
# ---------------------------------------------------------------------------

LANGUAGES = [
    dict(code="en", name="English", native_name="English", flag="🇬🇧", tts_locale="en-US",
         script="Latin", speakers="1.5B learners", order_index=0,
         description="The global lingua franca — master everyday conversation, business English and idioms."),
    dict(code="ja", name="Japanese", native_name="日本語", flag="🇯🇵", tts_locale="ja-JP",
         script="Hiragana · Katakana · Kanji", speakers="125M native speakers", order_index=1,
         description="Dive into hiragana, katakana and kanji through an immersive N5→N3 pathway."),
    dict(code="ko", name="Korean", native_name="한국어", flag="🇰🇷", tts_locale="ko-KR",
         script="Hangul", speakers="80M native speakers", order_index=2,
         description="Learn Hangul quickly and build toward confident everyday Korean."),
    dict(code="zh", name="Chinese", native_name="中文", flag="🇨🇳", tts_locale="zh-CN",
         script="Hanzi · Pinyin", speakers="1.1B native speakers", order_index=3,
         description="Master tones, pinyin and characters on a HSK-aligned path."),
    dict(code="es", name="Spanish", native_name="Español", flag="🇪🇸", tts_locale="es-ES",
         script="Latin", speakers="550M speakers", order_index=4,
         description="One of the most learnable languages for English speakers."),
    dict(code="fr", name="French", native_name="Français", flag="🇫🇷", tts_locale="fr-FR",
         script="Latin", speakers="300M speakers", order_index=5,
         description="The language of culture, cuisine and diplomacy."),
    dict(code="de", name="German", native_name="Deutsch", flag="🇩🇪", tts_locale="de-DE",
         script="Latin", speakers="135M speakers", order_index=6,
         description="Structured grammar for precise, powerful expression."),
]


def _lesson(title, title_native, description, skill, items, xp=50, minutes=8):
    return {
        "title": title,
        "title_native": title_native,
        "description": description,
        "skill": skill,
        "xp_reward": xp,
        "estimated_minutes": minutes,
        "items": items,
    }


def japanese_courses():
    a1_lessons = [
        _lesson("Greetings & Introductions", "あいさつ", "Say hello, thank people and introduce yourself.", "mixed", [
            vocab("こんにちは", "こんにちは", "Hello / Good afternoon", romaji="konnichiwa", pos="expression",
                  example="こんにちは、田中さん。", example_translation="Hello, Mr. Tanaka."),
            vocab("ありがとう", "ありがとう", "Thank you", romaji="arigatou", pos="expression",
                  example="ありがとう ございます。", example_translation="Thank you very much."),
            vocab("はじめまして", "はじめまして", "Nice to meet you", romaji="hajimemashite", pos="expression",
                  example="はじめまして、ケンです。", example_translation="Nice to meet you, I'm Ken."),
            grammar("Which particle marks the topic of a sentence?",
                    ["は (wa)", "を (o)", "に (ni)", "が (ga)"], 0,
                    sentence="私は田中です。", translation="I am Tanaka.",
                    note="「は」 marks the topic of the sentence. So 私は = 'as for me'."),
            shadowing("はじめまして。私はケンです。", "はじめまして わたしは ケンです",
                      "Nice to meet you. I am Ken.", romaji="Hajimemashite. Watashi wa Ken desu.",
                      tip="Keep a steady pitch on 'desu' — a flat, falling tone."),
            listening("おはようございます", "おはようございます", "Good morning",
                      ["Good morning", "Good evening", "Good night", "Goodbye"], 0),
        ], xp=60, minutes=10),
        _lesson("Numbers & Counting", "すうじ", "Count from one to ten and ask about numbers.", "vocab", [
            vocab("いち", "いち", "One (1)", romaji="ichi", pos="numeral"),
            vocab("に", "に", "Two (2)", romaji="ni", pos="numeral"),
            vocab("さん", "さん", "Three (3)", romaji="san", pos="numeral"),
            vocab("よん", "よん", "Four (4)", romaji="yon", pos="numeral",
                  example="よん と ご。", example_translation="Four and five."),
            vocab("ご", "ご", "Five (5)", romaji="go", pos="numeral"),
            listening("さん", "さん", "Three", ["One", "Two", "Three", "Four"], 2),
            grammar("How do you write the number 7?",
                    ["しち / なな", "なな / ろく", "しち / はち", "ご / ろく"], 0,
                    note="Seven is read しち or なな (なな avoids confusion with いち)."),
        ], xp=55, minutes=9),
        _lesson("Everyday Objects", "まわりのもの", "Name the things around you at home and school.", "mixed", [
            vocab("ほん", "ほん", "Book", romaji="hon", pos="noun", example="これは ほんです。",
                  example_translation="This is a book."),
            vocab("つくえ", "つくえ", "Desk", romaji="tsukue", pos="noun"),
            vocab("いす", "いす", "Chair", romaji="isu", pos="noun"),
            vocab("かばん", "かばん", "Bag", romaji="kaban", pos="noun"),
            vocab("とけい", "とけい", "Clock / Watch", romaji="tokei", pos="noun"),
            listening("つくえ", "つくえ", "Desk", ["Chair", "Desk", "Book", "Bag"], 1),
        ], xp=55, minutes=9),
        _lesson("Grammar: です・は・か", "ぶんぽう", "Build simple sentences and ask questions.", "grammar", [
            grammar("Which sentence correctly says 'I am a student.'?",
                    ["私は学生です。", "私が学生です。", "私は学生ます。", "学生は私です。"], 0,
                    sentence="私は学生です。", translation="I am a student.",
                    note="Use『です』after nouns and adjectives for polite statements."),
            grammar("How do you turn『これは本です。』into a question?",
                    ["Add 「か」 at the end", "Add 「ね」 at the end", "Change 「です」 to 「だ」", "Remove 「は」"], 0,
                    sentence="これは本ですか。", translation="Is this a book?",
                    note="Add the particle か at the end to form a polite question."),
            grammar("What does『これは本です』mean?",
                    ["This is a book.", "That is a desk.", "This is a pen.", "I am a student."], 0,
                    translation="This is a book."),
            grammar("Make it negative:『私は先生です。』→『私は先生＿＿。』",
                    ["ではありません", "です", "ですか", "でした"], 0,
                    sentence="私は先生ではありません。", translation="I am not a teacher.",
                    note="The polite negative of です is ではありません."),
        ], xp=60, minutes=10),
        _lesson("Listening: At the Café", "カフェで", "Understand short phrases you'll hear when ordering.", "listening", [
            listening("コーヒーをください。", "コーヒーをください", "Coffee, please.",
                      ["Coffee, please.", "Tea, please.", "The bill, please.", "Water, please."], 0),
            listening("いくらですか。", "いくらですか", "How much is it?",
                      ["Where is it?", "How much is it?", "What is it?", "Who is it?"], 1),
            listening("おいしいです。", "おいしいです", "It's delicious.",
                      ["It's expensive.", "It's delicious.", "It's cold.", "It's small."], 1),
            listening("ありがとうございます。", "ありがとうございます", "Thank you very much.",
                      ["Goodbye.", "Excuse me.", "Thank you very much.", "See you tomorrow."], 2),
        ], xp=60, minutes=9),
        _lesson("Shadowing: Self Introduction", "じこしょうかい", "Shadow a full self-introduction to build fluency.", "shadowing", [
            shadowing("こんにちは。私はケンです。よろしくお願いします。",
                      "こんにちは わたしは ケンです よろしくおねがいします",
                      "Hello. I'm Ken. Pleased to meet you.", romaji="Konnichiwa. Watashi wa Ken desu. Yoroshiku onegaishimasu.",
                      tip="The final『お願いします』rises gently then falls — keep it smooth."),
            shadowing("私は日本語を勉強しています。", "わたしは にほんごを べんきょうしています",
                      "I am studying Japanese.", romaji="Watashi wa nihongo o benkyou shiteimasu.",
                      tip="『しています』is one flowing unit — don't pause in the middle."),
            shadowing("趣味は音楽です。", "しゅみは おんがくです", "My hobby is music.",
                      romaji="Shumi wa ongaku desu.", tip="Stress『音楽』lightly, keep the rest even."),
        ], xp=65, minutes=10),
    ]

    a2_lessons = [
        _lesson("Daily Routine", "まいにちの せいかつ", "Describe your day with common verbs.", "mixed", [
            vocab("おきる", "おきる", "To get up / wake up", romaji="okiru", pos="verb",
                  example="まいにち ろくじに おきます。", example_translation="I get up at six every day."),
            vocab("たべる", "たべる", "To eat", romaji="taberu", pos="verb"),
            vocab("はたらく", "はたらく", "To work", romaji="hataraku", pos="verb"),
            grammar("Fill in:『毎朝、パンを＿＿。』(I eat bread every morning.)",
                    ["たべます", "たべました", "たべて", "たべる"], 0,
                    sentence="毎朝、パンをたべます。", translation="I eat bread every morning.",
                    note="The polite present/future form ends in ~ます."),
            listening("まいにち しちじに おきます。", "まいにち しちじに おきます",
                      "I get up at seven every day.", ["I get up at seven.", "I go to bed at seven.", "I eat at seven.", "I work at seven."], 0),
        ], xp=55, minutes=9),
        _lesson("Past Tense & Adjectives", "かこけいと けいようし", "Talk about the past and describe things.", "grammar", [
            grammar("Past polite form of『たべます』?",
                    ["たべました", "たべません", "たべます", "たべて"], 0,
                    sentence="きのう すしを たべました。", translation="I ate sushi yesterday.",
                    note="Replace ます with ました to form the polite past."),
            grammar("Which is the correct past negative of『おいしいです』?",
                    ["おいしくありませんでした", "おいしいでした", "おいしくありません", "おいしいません"], 0,
                    note="i-adjectives: drop い → くありませんでした for past negative."),
            listening("きのう は さむかったです。", "きのうは さむかったです", "It was cold yesterday.",
                      ["It was cold yesterday.", "It is cold today.", "It was hot yesterday.", "It will be cold."], 0),
        ], xp=60, minutes=10),
        _lesson("Listening: Making Plans", "よていを たてる", "Understand invitations and scheduling.", "listening", [
            listening("どようびに えいがを みませんか。", "どようびに えいがを みませんか",
                      "Would you like to see a movie on Saturday?",
                      ["Let's see a movie on Saturday?", "Where is the movie?", "I watched a movie.", "Is the movie good?"], 0),
            listening("なんじに あいましょうか。", "なんじに あいましょうか", "What time shall we meet?",
                      ["Where shall we meet?", "What time shall we meet?", "Who are you meeting?", "Shall we go?"], 1),
        ], xp=60, minutes=9),
    ]

    b1_lessons = [
        _lesson("Expressing Opinions", "いけんを のべる", "Share what you think with confidence.", "grammar", [
            grammar("Which sentence means 'I think it will rain tomorrow.'?",
                    ["あした あめが ふると おもいます。", "あした あめが ふります。", "あした あめが ふりました。", "あめは ふりません。"], 0,
                    sentence="あした あめが ふると おもいます。", translation="I think it will rain tomorrow.",
                    note="Use plain form + と おもいます to express an opinion."),
            grammar("Politely disagree:『この かばんは たかいですね。』—『いいえ、＿＿』",
                    ["そう おもいません", "たかいです", "そうです", "おもいます"], 0,
                    note="『そうは おもいません』politely softens disagreement."),
            listening("私は この ほうが いいと おもいます。", "わたしは このほうが いいと おもいます",
                      "I think this one is better.", ["I think this one is better.", "I don't like this one.", "Which one is better?", "This one is cheaper."], 0),
        ], xp=65, minutes=11),
        _lesson("Shadowing: Describing Experiences", "けいけんを はなす", "Shadow longer sentences about past experiences.", "shadowing", [
            shadowing("日本に 行った ことが あります。", "にほんに いったことが あります",
                      "I have been to Japan.", romaji="Nihon ni itta koto ga arimasu.",
                      tip="Link『行った』and『ことが』smoothly; don't stress the small particles."),
            shadowing("子供の とき、よく 川で 遊びました。", "こどもの とき よく かわで あそびました",
                      "When I was a child, I often played in the river.",
                      romaji="Kodomo no toki, yoku kawa de asobimashita.",
                      tip="Keep the past『遊びました』flat and even."),
        ], xp=70, minutes=11),
    ]

    return [
        dict(code="ja-a1", level="A1", title="Japanese Foundations", subtitle="JLPT N5 · Absolute beginner",
             emoji="🌸", color="#ef4444", order_index=0, lessons=a1_lessons,
             description="Start from zero: master hiragana sounds, essential vocabulary and polite sentence patterns."),
        dict(code="ja-a2", level="A2", title="Japanese Elementary", subtitle="JLPT N4 · Building fluency",
             emoji="🎏", color="#f97316", order_index=1, lessons=a2_lessons,
             description="Talk about daily life, the past and your plans with confidence."),
        dict(code="ja-b1", level="B1", title="Japanese Intermediate", subtitle="JLPT N3 · Natural expression",
             emoji="🗻", color="#0ea5e9", order_index=2, lessons=b1_lessons,
             description="Express opinions and describe experiences with natural, flowing Japanese."),
    ]


def _stub_courses(code_prefix, greeting_word, greeting_reading, greeting_meaning, thanks_word, thanks_reading, thanks_meaning,
                  sentence, sentence_translation, listen_word, listen_meaning, numbers):
    l1_items = [
        vocab(greeting_word, greeting_reading, greeting_meaning,
              example=sentence, example_translation=sentence_translation),
        vocab(thanks_word, thanks_reading, thanks_meaning),
        grammar(f"Which phrase means “{sentence_translation}”?",
                [sentence, "Goodbye.", "Please.", "Excuse me."], 0,
                sentence=sentence, translation=sentence_translation),
        listening(listen_word, listen_reading(listen_word), listen_meaning,
                  [listen_meaning, "Goodbye", "Please", "Excuse me"], 0),
    ]
    l2_items = [
        vocab(numbers[0][0], numbers[0][1], "One", romaji=numbers[0][2]),
        vocab(numbers[1][0], numbers[1][1], "Two", romaji=numbers[1][2]),
        vocab(numbers[2][0], numbers[2][1], "Three", romaji=numbers[2][2]),
        listening(numbers[2][0], numbers[2][1], "Three", ["One", "Two", "Three", "Four"], 2),
    ]
    return [
        dict(code=f"{code_prefix}-a1", level="A1", title="Everyday Basics", subtitle="Greetings & essential phrases",
             emoji="💬", color="#8b5cf6", order_index=0,
             lessons=[
                 _lesson("Greetings & Essentials", "Greetings & Essentials",
                         "Say hello, thank people and introduce yourself.", "mixed", l1_items),
                 _lesson("Numbers 1–3", "Numbers", "Count from one to three.", "vocab", l2_items),
             ],
             description="A friendly first step into the language: greetings, politeness and core vocabulary."),
    ]


def listen_reading(text):
    return text


OTHER_LANGUAGE_COURSES = {
    "en": _stub_courses(
        "en", "Hello", "Hello", "Hello / Greeting", "Thank you", "Thank you", "Thank you",
        "I am a student.", "I am a student.", "Good morning", "Good morning",
        [("one", "one", "one"), ("two", "two", "two"), ("three", "three", "three")],
    ),
    "ko": _stub_courses(
        "ko", "안녕하세요", "annyeonghaseyo", "Hello", "감사합니다", "gamsahamnida", "Thank you",
        "저는 학생입니다.", "I am a student.", "안녕히 가세요", "Goodbye (to someone leaving)",
        [("하나", "hana", "hana"), ("둘", "dul", "dul"), ("셋", "set", "set")],
    ),
    "zh": _stub_courses(
        "zh", "你好", "nǐ hǎo", "Hello", "谢谢", "xièxie", "Thank you",
        "我是学生。", "I am a student.", "早上好", "Good morning",
        [("一", "yī", "yi"), ("二", "èr", "er"), ("三", "sān", "san")],
    ),
    "es": _stub_courses(
        "es", "Hola", "Hola", "Hello", "Gracias", "Gracias", "Thank you",
        "Soy estudiante.", "I am a student.", "Buenos días", "Good morning",
        [("uno", "uno", "uno"), ("dos", "dos", "dos"), ("tres", "tres", "tres")],
    ),
    "fr": _stub_courses(
        "fr", "Bonjour", "Bonjour", "Hello / Good day", "Merci", "Merci", "Thank you",
        "Je suis étudiant.", "I am a student.", "Bonjour", "Good morning",
        [("un", "un", "un"), ("deux", "deux", "deux"), ("trois", "trois", "trois")],
    ),
    "de": _stub_courses(
        "de", "Hallo", "Hallo", "Hello", "Danke", "Danke", "Thank you",
        "Ich bin Student.", "I am a student.", "Guten Morgen", "Good morning",
        [("eins", "eins", "eins"), ("zwei", "zwei", "zwei"), ("drei", "drei", "drei")],
    ),
}


ACHIEVEMENTS = [
    dict(code="first_lesson", title="First Steps", description="Complete your very first lesson.", icon="🎯", tier="bronze", xp_reward=50, criteria={"metric": "lessons_completed", "target": 1}),
    dict(code="ten_lessons", title="Dedicated Learner", description="Complete 10 lessons.", icon="📚", tier="silver", xp_reward=150, criteria={"metric": "lessons_completed", "target": 10}),
    dict(code="vocab_rookie", title="Word Collector", description="Answer 20 vocabulary questions correctly.", icon="🔤", tier="bronze", xp_reward=80, criteria={"metric": "correct_vocab", "target": 20}),
    dict(code="vocab_master", title="Vocabulary Master", description="Answer 100 vocabulary questions correctly.", icon="🧠", tier="gold", xp_reward=300, criteria={"metric": "correct_vocab", "target": 100}),
    dict(code="grammar_guru", title="Grammar Guru", description="Answer 40 grammar questions correctly.", icon="✍️", tier="silver", xp_reward=200, criteria={"metric": "correct_grammar", "target": 40}),
    dict(code="perfect_lesson", title="Flawless", description="Finish a lesson with a perfect score.", icon="💯", tier="gold", xp_reward=250, criteria={"metric": "perfect_lessons", "target": 1}),
    dict(code="shadow_starter", title="Shadow Speaker", description="Complete 10 shadowing exercises.", icon="🎤", tier="bronze", xp_reward=100, criteria={"metric": "shadow_attempts", "target": 10}),
    dict(code="listener", title="Active Listener", description="Complete 15 listening exercises.", icon="🎧", tier="silver", xp_reward=150, criteria={"metric": "listen_attempts", "target": 15}),
    dict(code="streak_3", title="On a Roll", description="Keep a 3-day learning streak.", icon="🔥", tier="bronze", xp_reward=60, criteria={"metric": "streak", "target": 3}),
    dict(code="streak_7", title="Unstoppable", description="Keep a 7-day learning streak.", icon="🌋", tier="gold", xp_reward=200, criteria={"metric": "streak", "target": 7}),
    dict(code="xp_1000", title="XP Climber", description="Earn 1,000 XP.", icon="⭐", tier="gold", xp_reward=200, criteria={"metric": "xp", "target": 1000}),
    dict(code="social_starter", title="Say Hello", description="Share your first community post.", icon="💬", tier="bronze", xp_reward=40, criteria={"metric": "posts", "target": 1}),
    dict(code="helper", title="Community Helper", description="Leave 5 comments to help others.", icon="🤝", tier="silver", xp_reward=120, criteria={"metric": "comments", "target": 5}),
    dict(code="polyglot", title="Polyglot", description="Start learning 2 different languages.", icon="🌍", tier="gold", xp_reward=300, criteria={"metric": "languages", "target": 2}),
    dict(code="reviewer_25", title="Reviewer", description="Review 25 activities with spaced repetition.", icon="🔁", tier="bronze", xp_reward=90, criteria={"metric": "reviews", "target": 25}),
    dict(code="memory_keeper", title="Memory Keeper", description="Master 10 activities through review.", icon="🗝️", tier="silver", xp_reward=180, criteria={"metric": "mastered_items", "target": 10}),
    dict(code="listener_ace", title="Sharp Ear", description="Answer 10 listening questions correctly.", icon="🎧", tier="bronze", xp_reward=90, criteria={"metric": "correct_listening", "target": 10}),
    dict(code="streak_30", title="Habit Formed", description="Keep a 30-day learning streak.", icon="🗓️", tier="gold", xp_reward=400, criteria={"metric": "streak", "target": 30}),
]

DEMO_USERS = [
    dict(username="learner", email="demo@lingosphere.app", password="demo1234", display_name="Demo Learner",
         avatar="🦊", native_language="en", xp=860, streak=4, is_demo=True,
         bio="Learning Japanese 30 minutes a day. Aiming for JLPT N4!"),
    dict(username="sofia", email="sofia@lingosphere.app", password="demo1234", display_name="Sofia García",
         avatar="🐼", native_language="es", xp=5620, streak=21, is_demo=True,
         bio="Polyglot in progress — Japanese, Korean and Mandarin."),
    dict(username="minho", email="minho@lingosphere.app", password="demo1234", display_name="Minho Kim",
         avatar="🐯", native_language="ko", xp=3120, streak=6, is_demo=True,
         bio="Korean native, hooked on Japanese listening practice."),
    dict(username="hiro", email="hiro@lingosphere.app", password="demo1234", display_name="Hiro Sato",
         avatar="🐻", native_language="ja", xp=1840, streak=3, is_demo=True,
         bio="Studying English for work. Coffee enthusiast ☕"),
    dict(username="amelie", email="amelie@lingosphere.app", password="demo1234", display_name="Amélie Laurent",
         avatar="🐨", native_language="fr", xp=2410, streak=12, is_demo=True,
         bio="French teacher learning Chinese characters one day at a time."),
]

DEMO_POSTS = [
    ("sofia", "Just hit a 21-day streak studying Japanese! 🎉 Consistency really is everything. 頑張りましょう!", "milestone", "ja"),
    ("minho", "Quick tip for learners: shadow the same sentence 5 times before moving on. My pronunciation improved so much.", "tips", "ja"),
    ("hiro", "Anyone else find は vs が tricky? Finally understood it — は = topic, が = subject focus. 🙌", "question", "ja"),
    ("amelie", "Day 12 of Mandarin. Tones are hard but the listening module really helps!", "general", "zh"),
    ("learner", "Started Japanese Foundations today. The vocabulary flashcards are addictive. 😄", "general", "ja"),
]


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def run_seed() -> None:
    """Idempotent seeding.

    Content is inserted once. Achievements are upserted by code on every start,
    so new achievements reach databases that already exist. Demo data is only
    created when ``LINGO_SEED_DEMO`` is enabled and no demo user is present.
    """
    settings = get_settings()
    db = SessionLocal()
    try:
        _seed_content(db)
        _seed_achievements(db)
        if settings.seed_demo:
            _seed_demo(db)
        db.commit()
    finally:
        db.close()


def _seed_content(db) -> None:
    if db.execute(select(func.count()).select_from(models.Language)).scalar_one():
        return

    lang_by_code: dict[str, models.Language] = {}
    for data in LANGUAGES:
        lang = models.Language(**data)
        db.add(lang)
        lang_by_code[data["code"]] = lang
    db.flush()

    course_defs: dict[str, list[dict]] = {"ja": japanese_courses()}
    for code, courses in OTHER_LANGUAGE_COURSES.items():
        course_defs[code] = courses

    for code, courses in course_defs.items():
        lang = lang_by_code[code]
        for course_data in courses:
            course = models.Course(
                language_id=lang.id,
                code=course_data["code"],
                level=course_data["level"],
                title=course_data["title"],
                subtitle=course_data["subtitle"],
                description=course_data.get("description", ""),
                emoji=course_data["emoji"],
                color=course_data["color"],
                order_index=course_data["order_index"],
            )
            db.add(course)
            db.flush()
            for lesson_index, lesson_data in enumerate(course_data["lessons"]):
                lesson = models.Lesson(
                    course_id=course.id,
                    title=lesson_data["title"],
                    title_native=lesson_data.get("title_native", ""),
                    description=lesson_data.get("description", ""),
                    skill=lesson_data.get("skill", "mixed"),
                    order_index=lesson_index,
                    xp_reward=lesson_data.get("xp_reward", 50),
                    estimated_minutes=lesson_data.get("estimated_minutes", 8),
                )
                db.add(lesson)
                db.flush()
                for item_index, item in enumerate(lesson_data["items"]):
                    db.add(models.ContentItem(
                        lesson_id=lesson.id,
                        kind=item["kind"],
                        order_index=item_index,
                        prompt=item["prompt"],
                        answer=item["answer"],
                        explanation=item.get("explanation", ""),
                        payload=item["payload"],
                        points=item.get("points", 10),
                    ))
    db.flush()


def _seed_achievements(db) -> None:
    existing = {
        achievement.code: achievement
        for achievement in db.execute(select(models.Achievement)).scalars().all()
    }
    for data in ACHIEVEMENTS:
        current = existing.get(data["code"])
        if current is None:
            db.add(models.Achievement(**data))
            continue
        # Keep definitions in sync when wording or targets change.
        current.title = data["title"]
        current.description = data["description"]
        current.icon = data["icon"]
        current.tier = data["tier"]
        current.xp_reward = data["xp_reward"]
        current.criteria = data["criteria"]
    db.flush()


def _seed_demo(db) -> None:
    if db.execute(select(func.count()).select_from(models.User).where(models.User.is_demo.is_(True))).scalar_one():
        return

    lang_by_code = {
        lang.code: lang for lang in db.execute(select(models.Language)).scalars().all()
    }
    if "ja" not in lang_by_code:
        return

    user_by_name: dict[str, models.User] = {}
    for data in DEMO_USERS:
        user = models.User(
            email=data["email"],
            username=data["username"],
            password_hash=hash_password(data["password"]),
            display_name=data["display_name"],
            avatar=data["avatar"],
            native_language=data["native_language"],
            bio=data.get("bio", ""),
            xp=data["xp"],
            streak=data["streak"],
            best_streak=data["streak"],
            last_active=datetime.utcnow().date(),
            is_demo=True,
        )
        db.add(user)
        user_by_name[data["username"]] = user
    db.flush()

    ja = lang_by_code["ja"]
    zh = lang_by_code.get("zh")
    for username in user_by_name:
        db.add(models.Enrollment(user_id=user_by_name[username].id, language_id=ja.id, current_level="A1", target_level="B1"))
    if zh is not None and "amelie" in user_by_name:
        db.add(models.Enrollment(user_id=user_by_name["amelie"].id, language_id=zh.id, current_level="A1", target_level="A2"))
    db.flush()

    # Give the demo 'learner' account completed progress so dashboards look alive.
    demo = user_by_name["learner"]
    a1 = db.execute(select(models.Course).where(models.Course.code == "ja-a1")).scalar_one_or_none()
    if a1 is None:
        return
    ordered_lessons = db.execute(
        select(models.Lesson).where(models.Lesson.course_id == a1.id).order_by(models.Lesson.order_index)
    ).scalars().all()
    now = datetime.utcnow()

    for index, lesson in enumerate(ordered_lessons[:3]):
        when = now - timedelta(days=3 - index)
        db.add(models.LessonProgress(
            user_id=demo.id, lesson_id=lesson.id, status="completed",
            score=90 if index < 2 else 100, attempts=len(lesson.items),
            completed_at=when,
        ))
        for item in lesson.items:
            db.add(models.Attempt(
                user_id=demo.id, item_id=item.id, lesson_id=lesson.id, kind=item.kind,
                correct=True, score=item.points, user_answer=item.answer,
                created_at=when - timedelta(hours=index),
            ))
            db.add(models.XpEvent(
                user_id=demo.id, amount=item.points, source="attempt", ref_id=item.id,
                created_at=when - timedelta(hours=index),
            ))
            db.add(models.ReviewCard(
                user_id=demo.id, item_id=item.id, ease=2.5, interval_days=1, reps=2,
                due_on=(when - timedelta(hours=index)).date(), last_reviewed_at=when - timedelta(hours=index),
                last_result=True, mastered_at=when - timedelta(hours=index),
            ))
        db.add(models.XpEvent(
            user_id=demo.id, amount=45, source="lesson", ref_id=lesson.id, created_at=when,
        ))

    # One wrong grammar attempt to make recommendations interesting.
    if len(ordered_lessons) > 3 and ordered_lessons[3].items:
        grammar_item = next(
            (item for item in ordered_lessons[3].items if item.kind == "grammar"),
            ordered_lessons[3].items[0],
        )
        db.add(models.Attempt(
            user_id=demo.id, item_id=grammar_item.id, lesson_id=ordered_lessons[3].id, kind="grammar",
            correct=False, score=0, user_answer="wrong", created_at=now - timedelta(hours=2),
        ))
    db.flush()

    # Badges the demo account has already earned (granted without XP so the
    # curated demo XP total stays put).
    metrics = services.compute_metrics(db, demo)
    for achievement in db.execute(select(models.Achievement)).scalars().all():
        criteria = achievement.criteria or {}
        if metrics.get(criteria.get("metric"), 0) >= criteria.get("target", 0):
            db.add(models.UserAchievement(user_id=demo.id, achievement_id=achievement.id))

    created_posts = []
    for username, content, tag, lang_code in DEMO_POSTS:
        post = models.Post(
            user_id=user_by_name[username].id, content=content, tag=tag,
            language_code=lang_code, likes=0, created_at=now - timedelta(hours=len(created_posts) * 5 + 1),
        )
        db.add(post)
        created_posts.append(post)
    db.flush()

    if created_posts:
        created_posts[0].likes = 12
        created_posts[1].likes = 8
        created_posts[2].likes = 5
        db.add(models.PostLike(post_id=created_posts[0].id, user_id=user_by_name["learner"].id))
        db.add(models.Comment(
            post_id=created_posts[2].id, user_id=user_by_name["learner"].id,
            content="Great explanation — the は/が distinction finally clicked for me too!",
            created_at=now - timedelta(hours=1),
        ))
    db.flush()
