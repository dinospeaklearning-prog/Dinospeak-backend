"""Predefined Rounds 21-100 generator for all 9 DinoSpeak guided learning modules.

Rounds 1-20 remain mandatory & published by default in `module_rounds_catalog.py`.
Rounds 21-100 are predefined in PostgreSQL with `is_published=False` by default so
Administrators can preview, edit, individually publish, or bulk-publish them.
"""

from typing import Any


EXTENDED_WORLD_THEMES: tuple[tuple[int, int, str, str], ...] = (
    (21, 30, "Crystal Cave", "intermediate"),
    (31, 40, "Rainbow Valley", "intermediate"),
    (41, 50, "Dino Island", "intermediate"),
    (51, 60, "Golden Desert", "intermediate"),
    (61, 70, "Snow Kingdom", "advanced"),
    (71, 80, "Volcano Adventure", "advanced"),
    (81, 90, "Sky Kingdom", "advanced"),
    (91, 100, "Dino Champion Castle", "challenge"),
)

TOPIC_DOMAINS: tuple[tuple[str, str, str, str], ...] = (
    ("Morning Habits & Routines", "habit", "Every morning I drink clean water and greet my family politely.", "greet"),
    ("Classroom Curiosity", "curiosity", "Curiosity helps students ask meaningful questions in class.", "wonder"),
    ("Library Adventures", "reading", "Quiet reading builds strong concentration and bright imagination.", "chapter"),
    ("Kindness & Teamwork", "teamwork", "Sharing ideas patiently turns a difficult project into joy.", "cooperate"),
    ("Healthy Food & Energy", "nutrition", "Fresh fruits and vegetables keep our bodies active all day.", "vitamin"),
    ("Clean Water & Rivers", "conservation", "Saving pure rainwater protects gardens, farms, and rivers.", "protect"),
    ("Solar & Wind Energy", "energy", "Sunlight and wind provide clean renewable power for towns.", "renewable"),
    ("Animal Habitats", "habitat", "Forests, ponds, and grasslands shelter countless wild creatures.", "shelter"),
    ("Weather & Seasons", "climate", "Monsoon clouds bring cooling rain across green plains.", "monsoon"),
    ("Community Helpers", "service", "Nurses, firefighters, and teachers serve neighborhoods bravely.", "community"),
    ("Time Management", "schedule", "Planning study blocks carefully leaves extra time for play.", "organize"),
    ("Map & Direction Skills", "compass", "North, south, east, and west guide travelers across oceans.", "compass"),
    ("Space & Planets", "planet", "Eight planets orbit our bright glowing star called the Sun.", "orbit"),
    ("Friction & Motion", "motion", "Force changes the speed or direction of any moving object.", "velocity"),
    ("Sound & Music", "harmony", "Gentle vibrations travel through air to reach our ears.", "vibration"),
    ("Seed Germination", "sprout", "Warmth, water, and air help a tiny seed sprout upward.", "germinate"),
    ("Bridges & Architecture", "structure", "Strong triangle trusses help steel bridges carry heavy loads.", "balance"),
    ("Digital Safety & Focus", "privacy", "Never share private passwords or personal details online.", "security"),
    ("Sportsmanship & Fairness", "fairness", "Honest athletes congratulate opponents after every close match.", "respect"),
    ("Public Speaking Poise", "clarity", "Speaking slowly with steady breathing makes every message clear.", "confident"),
    ("Art & Colour Harmony", "palette", "Mixing yellow and blue paints creates refreshing jungle green.", "creative"),
    ("Memory & Revision Habits", "recall", "Short daily revision notes keep important lessons fresh longer.", "summary"),
    ("Polite Requests & Manners", "courtesy", "Saying please, excuse me, and thank you spreads warmth.", "polite"),
    ("Math Problem Solving", "logic", "Reading units carefully prevents simple calculation mistakes.", "accuracy"),
    ("Light & Mirrors", "reflection", "Smooth shiny surfaces reflect light rays cleanly to our eyes.", "reflect"),
    ("Microbes & Hygiene", "hygiene", "Washing hands with soap removes invisible harmful germs cleanly.", "cleanse"),
    ("Mountains & Valleys", "peak", "High snowy peaks feed cool streams down into fertile valleys.", "glacier"),
    ("Trains & Clean Transit", "journey", "Electric rail lines move thousands of passengers smoothly.", "station"),
    ("Storytelling Beginnings", "opening", "Every memorable story introduces a vivid setting and hero.", "setting"),
    ("Storytelling Resolutions", "ending", "Thoughtful endings show what the brave hero learned.", "lesson"),
    ("Ocean Coral Reefs", "coral", "Colorful coral gardens shelter bright schools of tropical fish.", "marine"),
    ("Inventions That Help", "invent", "Simple wheels and levers multiply human strength efficiently.", "gadget"),
    ("Active Listening Focus", "listen", "Maintaining eye contact shows speakers you value their words.", "attention"),
    ("Goal Setting Steps", "milestone", "Breaking big dreams into weekly steps brings steady success.", "achieve"),
    ("Respecting Nature Trails", "trail", "Carrying reusable bottles keeps jungle trails spotless and clean.", "recycle"),
    ("Electricity Safety", "circuit", "Dry hands and insulated wires keep home appliances safe.", "insulate"),
    ("Historical Heritage", "heritage", "Ancient stone carvings preserve stories from centuries ago.", "monument"),
    ("Poetry & Rhythm", "rhythm", "Rhyming lines give joyful poems a musical heartbeat.", "stanza"),
    ("Comparing Ideas", "contrast", "Charts help readers compare patterns quickly and accurately.", "compare"),
    ("Calm Problem Solving", "calm", "Taking a deep breath helps you think clearly under pressure.", "steady"),
    ("Writing Clear Emails", "greeting", "A clear subject line tells busy readers why you wrote.", "concise"),
    ("Soil & Gardening", "compost", "Rich compost nourishes backyard tomatoes and flowering shrubs.", "fertile"),
    ("Air & Breathing", "oxygen", "Fresh green trees replenish oxygen across our neighborhood.", "breathe"),
    ("Team Debates", "reason", "Supporting opinions with calm evidence convinces listeners well.", "evidence"),
    ("Animal Migration", "migrate", "Flocks travel thousands of miles when winter winds arrive.", "seasonal"),
    ("Measurement & Precision", "measure", "Using standard centimeters keeps science experiments fair.", "meter"),
    ("Festivals & Unity", "lantern", "Warm lanterns illuminate streets when families celebrate together.", "festival"),
    ("Vocabulary Roots", "prefix", "Knowing word roots helps you unlock unfamiliar meanings fast.", "meaning"),
    ("Reading Comprehension Keys", "detail", "Scanning topic sentences reveals each paragraph's main point.", "context"),
    ("Cause and Effect", "result", "Heavy rainfall fills reservoirs that supply nearby cities.", "outcome"),
    ("Fact vs Opinion", "verify", "Facts can be checked with data while opinions express preference.", "factual"),
    ("Grammar Clauses", "clause", "Joining ideas with although or because clarifies relationships.", "connect"),
    ("Descriptive Adjectives", "vivid", "Precise adjectives paint bright pictures in readers' minds.", "express"),
    ("Active & Passive Voice", "active", "Active sentences highlight who performed each key action.", "perform"),
    ("Synonyms & Precision", "precise", "Choosing exact words avoids vague repetition in essays.", "synonym"),
    ("Antonyms & Contrast", "opposite", "Pairing antonyms sharpens explanations in debates and notes.", "antonym"),
    ("Idioms in Context", "idiom", "Helpful phrases add friendly color to everyday conversation.", "phrase"),
    ("Compound Words", "combine", "Joining two simple words forms fresh descriptive meanings.", "sunlight"),
    ("Punctuation Power", "comma", "Well-placed commas keep long instructions clear and natural.", "pause"),
    ("Verb Tense Harmony", "tense", "Matching time markers with verb tenses keeps stories smooth.", "timeline"),
    ("Preposition Accuracy", "among", "Between pairs two items while among covers three or more.", "relation"),
    ("Modal Politeness", "could", "Using could and would makes requests gentle and respectful.", "request"),
    ("Conditionals & Planning", "ifclause", "First conditionals describe realistic plans for tomorrow.", "imagine"),
    ("Summarizing Passages", "brief", "Good summaries keep central ideas while trimming extra filler.", "capture"),
    ("Data Tables & Trends", "trend", "Upward lines on graphs show steady weekly improvement.", "growth"),
    ("First Aid Basics", "bandage", "Clean bandages protect minor scrapes while they heal cleanly.", "careful"),
    ("Critical Thinking", "evaluate", "Asking why and how helps uncover deeper truths gently.", "analyze"),
    ("Environmental Heroes", "sapling", "Planting native saplings restores shade and bird songs.", "forest"),
    ("Creative Journaling", "journal", "Writing three grateful notes nightly lifts peaceful spirits.", "reflect"),
    ("Cultural Diversity", "culture", "Learning diverse greetings builds friendship across regions.", "harmony"),
    ("Time & Calendars", "century", "Ten decades make a century full of changing discoveries.", "decade"),
    ("Geometric Shapes", "polygon", "Honeybees build hexagonal cells that pack space wisely.", "hexagon"),
    ("States of Matter", "vapor", "Heating liquid water turns it smoothly into rising steam.", "liquid"),
    ("Gravity & Orbits", "gravity", "Earth's gravity keeps oceans, air, and moons in place.", "attract"),
    ("Leadership & Service", "mentor", "Kind mentors encourage younger classmates to keep trying.", "inspire"),
    ("Science Lab Care", "beaker", "Labeling glass beakers clearly keeps every lab team safe.", "observe"),
    ("Public Transport", "commute", "Sharing clean buses lowers traffic noise across cities.", "transit"),
    ("Decision Making", "choice", "Weighing pros and cons leads to wiser daily choices.", "decide"),
    ("Exam Revision Strategy", "strategy", "Solving past problems calmly builds unshakeable exam readiness.", "mastery"),
    ("Champion Confidence", "victory", "Persistent daily effort turns small sparks into lasting mastery.", "triumph"),
)

GRAMMAR_STEMS: tuple[tuple[str, str, list[str], int, str], ...] = (
    ("Which word correctly completes: 'She ___ to school daily'?", "walk / walks / walking / walked", ["walk", "walks", "walking", "were walk"], 1, "Singular present subject 'She' takes 'walks'."),
    ("Choose the correct plural form of 'leaf'.", "leafs / leaves / leavs / leafes", ["leafs", "leaves", "leavs", "leafes"], 1, "Nouns ending in -f often form plurals with -ves (leaves)."),
    ("Select the right preposition: 'The bird flew ___ the bridge.'", "over / in / between / at", ["over", "in", "between", "on to"], 0, "'Over' expresses movement above something."),
    ("Which sentence uses past tense correctly?", "Yesterday he go / went / goes / going", ["Yesterday he go home.", "Yesterday he went home.", "Yesterday he goes home.", "Yesterday he going home."], 1, "'Went' is the irregular past tense of 'go'."),
    ("Pick the polite modal verb: '___ you please pass that pen?'", "Could / Mustn't / Did / Was", ["Could", "Mustn't", "Were", "Shalln't"], 0, "'Could you please...' is polite and natural."),
    ("Choose the correct conjunction: 'He stayed inside ___ it rained.'", "because / but / unless / yet", ["because", "or", "whose", "unless"], 0, "'Because' explains the reason."),
    ("Identify the adjective in 'Bright stars shine.'", "stars / shine / Bright / none", ["stars", "shine", "Bright", "quickly"], 2, "'Bright' describes the noun 'stars'."),
    ("Which pronoun fits: 'Maya and I finished ___ project.'", "our / us / my / their", ["our", "us", "its", "him"], 0, "'Maya and I' equals 'we', so 'our' fits."),
)

WORD_POOL_EXTRA: tuple[tuple[str, str], ...] = (
    ("HARMONY", "Peaceful agreement in sounds or teamwork"),
    ("COURAGE", "Bravery to try new challenges calmly"),
    ("LANTERN", "Warm glowing lamp for night paths"),
    ("VICTORY", "Happy success after steady effort"),
    ("CHAPTER", "Main numbered section of a book"),
    ("COMPASS", "Navigation tool showing North and South"),
    ("BALANCE", "Steady equal distribution of weight"),
    ("PROTECT", "Guard safely from harm or waste"),
    ("ORCHARD", "Garden filled with fruit-bearing trees"),
    ("CRYSTAL", "Clear sparkling mineral prism"),
    ("GLACIER", "Slow-moving river of mountain ice"),
    ("RAINBOW", "Seven colorful arcs after rain"),
    ("MEADOW", "Open sunny field of wildflowers"),
    ("SPARKLE", "Shine brightly like tiny stars"),
    ("HORIZON", "Line where distant sky meets earth"),
    ("WISDOM", "Deep understanding used gently"),
)


def _world_for_round(round_number: int) -> tuple[str, str]:
    for lo, hi, world, diff in EXTENDED_WORLD_THEMES:
        if lo <= round_number <= hi:
            return world, diff
    return "Dino Champion Castle", "challenge"


def _scramble(word: str) -> str:
    chars = list(word.upper())
    if len(chars) <= 2:
        return "".join(reversed(chars))
    rotated = chars[1:] + chars[:1]
    if rotated == chars:
        rotated = list(reversed(chars))
    if rotated == chars and len(chars) >= 3:
        rotated[0], rotated[1] = rotated[1], rotated[0]
    return "".join(rotated)


def build_extended_rounds_21_to_100() -> list[dict[str, Any]]:
    """Build 720 predefined Rounds 21-100 across all 9 learning modules (is_published=False)."""
    out: list[dict[str, Any]] = []
    for idx in range(21, 101):
        domain_idx = idx - 21
        topic, keyword, fact, focus_word = TOPIC_DOMAINS[domain_idx]
        world, diff = _world_for_round(idx)
        xp_val = 45 + (idx - 20) * 2
        coin_val = 20 + ((idx - 20) // 4) * 2
        w1, h1 = WORD_POOL_EXTRA[domain_idx % len(WORD_POOL_EXTRA)]
        w2, h2 = WORD_POOL_EXTRA[(domain_idx + 5) % len(WORD_POOL_EXTRA)]
        w3, h3 = WORD_POOL_EXTRA[(domain_idx + 11) % len(WORD_POOL_EXTRA)]
        clean_focus = focus_word.upper()

        # 1. AI English Tutor (Structured Interactive Quiz Items)
        stem_q, _, opts, cidx, expl = GRAMMAR_STEMS[domain_idx % len(GRAMMAR_STEMS)]
        _, _, opts2, cidx2, expl2 = GRAMMAR_STEMS[(domain_idx + 2) % len(GRAMMAR_STEMS)]
        tutor_items = [
            {
                "question": stem_q,
                "options": opts,
                "correct_option_index": cidx,
                "answer": opts[cidx],
                "explanation": expl,
            },
            {
                "question": f"What does '{w1.title()}' mean in '{topic}'?",
                "options": [h1, "Broken wooden ladder", "Salty ocean foam", "Noisy traffic horn"],
                "correct_option_index": 0,
                "answer": h1,
                "explanation": f"'{w1.title()}' means: {h1}.",
            },
            {
                "question": f"Choose the clearest sentence about {topic.lower()}:",
                "options": [
                    fact,
                    f"Yesterday they {focus_word} doesn't cleanly.",
                    f"Why {keyword} always is breaking now?",
                    f"Me going {world} for {keyword}.",
                ],
                "correct_option_index": 0,
                "answer": fact,
                "explanation": "Check natural subject-verb agreement and clear sentence structure.",
            },
            {
                "question": GRAMMAR_STEMS[(domain_idx + 2) % len(GRAMMAR_STEMS)][0],
                "options": opts2,
                "correct_option_index": cidx2,
                "answer": opts2[cidx2],
                "explanation": expl2,
            },
        ]
        out.append({
            "module_key": "ai_tutor",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — {topic}",
            "description": f"AI Tutor curated grammar, vocabulary & sentence practice in {world}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": fact,
            "explanation": expl,
            "class_variants": {
                "1-4": {"items": tutor_items[:3]},
                "5-8": {"items": tutor_items},
                "9-12": {"items": tutor_items},
            },
        })

        # 2. Speaking Practice (Multi-exercise Guided Speaking Rounds 21-100)
        sp_14_items = [
            {
                "id": f"sp-r{idx}-1",
                "topic": f"{topic} — Part 1",
                "prompt": f"Look at {topic}: say 1 friendly sentence using the word '{keyword}'.",
                "instruction": "Speak 1–2 short, clear sentences in English.",
                "example_sentence": fact,
                "hint": f"Try starting with 'I like...' or 'We see...' and include '{keyword}'.",
                "keywords": [keyword, topic.split()[0].lower()],
            },
            {
                "id": f"sp-r{idx}-2",
                "topic": f"{topic} — Part 2",
                "prompt": f"Say how '{focus_word}' helps children or families in daily life.",
                "instruction": "Use simple present tense cleanly.",
                "example_sentence": f"Using '{focus_word}' well helps everyone stay happy in {world}.",
                "hint": f"Use '{focus_word}' inside a complete sentence.",
                "keywords": [focus_word, "help", "daily"],
            },
            {
                "id": f"sp-r{idx}-3",
                "topic": f"{topic} — Part 3",
                "prompt": f"Ask a polite question to a friend about {topic.lower()}.",
                "instruction": "Begin politely with 'Do you...' or 'Would you like...'",
                "example_sentence": f"Would you like to learn more about {topic.lower()} together?",
                "hint": "End your spoken question smoothly with rising curiosity.",
                "keywords": ["please", "would", "you", topic.split()[0].lower()],
            },
        ]
        sp_58_items = [
            {
                "id": f"sp-r{idx}-1",
                "topic": f"{topic} — Explanation",
                "prompt": f"{world} Quest #{idx}: Explain in 2 clear sentences why {topic.lower()} matters at school or home.",
                "instruction": "Speak 2 complete sentences with clear details.",
                "example_sentence": fact,
                "hint": f"Include key concepts like '{keyword}' and '{focus_word}'.",
                "keywords": [keyword, focus_word, "helps"],
            },
            {
                "id": f"sp-r{idx}-2",
                "topic": f"{topic} — Personal Example",
                "prompt": f"Give one real-life example of {topic.lower()} you noticed recently.",
                "instruction": "Use clear past or present tense consistently.",
                "example_sentence": f"Last week at school we practiced {topic.lower()} using our '{focus_word}' plan.",
                "hint": "Start with 'At school...' or 'Yesterday I saw...'.",
                "keywords": [keyword, "school", "home", focus_word],
            },
            {
                "id": f"sp-r{idx}-3",
                "topic": f"{topic} — Helpful Advice",
                "prompt": f"Share one practical tip for classmates learning about {topic.lower()}.",
                "instruction": "Use helpful modal verbs like 'should' or 'can'.",
                "example_sentence": f"Classmates should practice '{focus_word}' daily to master {topic.lower()}.",
                "hint": "Include 'should' or 'can' in your advice sentence.",
                "keywords": ["should", "can", focus_word, keyword],
            },
        ]
        sp_912_items = [
            {
                "id": f"sp-r{idx}-1",
                "topic": f"{topic} — Core Concept",
                "prompt": f"{world} Seminar #{idx}: Present a concise 2–3 sentence explanation of {topic.lower()} using '{focus_word}'.",
                "instruction": "Speak 2–3 well-structured sentences with clear reasons.",
                "example_sentence": fact,
                "hint": f"Define '{keyword}' clearly and connect it to '{focus_word}'.",
                "keywords": [keyword, focus_word, topic.split()[0].lower()],
            },
            {
                "id": f"sp-r{idx}-2",
                "topic": f"{topic} — Cause & Impact",
                "prompt": f"Discuss how {topic.lower()} shapes academic growth or community life.",
                "instruction": "Connect cause and effect using 'because' or 'therefore'.",
                "example_sentence": f"Because {topic.lower()} strengthens '{focus_word}', communities thrive steadily.",
                "hint": "Use connectors such as 'because', 'since', or 'therefore'.",
                "keywords": [focus_word, "because", keyword],
            },
            {
                "id": f"sp-r{idx}-3",
                "topic": f"{topic} — Action Proposal",
                "prompt": f"Propose one realistic step students can adopt this week regarding {topic.lower()}.",
                "instruction": "Close cleanly with one actionable suggestion.",
                "example_sentence": f"Students can organize a weekly '{focus_word}' check-in to improve {topic.lower()}.",
                "hint": "Conclude clearly with 'Students can...' or 'We ought to...'.",
                "keywords": ["students", focus_word, keyword],
            },
        ]
        out.append({
            "module_key": "speaking",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — {topic}",
            "description": f"Speak aloud about {topic.lower()} in {world}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": fact,
            "explanation": f"Use complete, polite sentences with clear key words like '{keyword}'.",
            "class_variants": {
                "1-3": {
                    "prompt": sp_14_items[0]["prompt"],
                    "sample_answer": sp_14_items[0]["example_sentence"],
                    "keywords": sp_14_items[0]["keywords"],
                    "items": sp_14_items,
                },
                "4-5": {
                    "prompt": sp_58_items[0]["prompt"],
                    "sample_answer": sp_58_items[0]["example_sentence"],
                    "keywords": sp_58_items[0]["keywords"],
                    "items": sp_58_items,
                },
                "6-8": {
                    "prompt": sp_58_items[0]["prompt"],
                    "sample_answer": sp_58_items[0]["example_sentence"],
                    "keywords": sp_58_items[0]["keywords"],
                    "items": sp_58_items,
                },
                "9-12": {
                    "prompt": sp_912_items[0]["prompt"],
                    "sample_answer": sp_912_items[0]["example_sentence"],
                    "keywords": sp_912_items[0]["keywords"],
                    "items": sp_912_items,
                },
            },
        })

        # 3. Pronunciation Practice (Multi-word Pronunciation Rounds 21-100)
        pron_items_base = [
            {
                "word": focus_word.title(),
                "phonetic": f"/{focus_word.lower()}/",
                "syllables": " · ".join([focus_word.title()[k : k + 3] for k in range(0, len(focus_word), 3)]),
                "picture_emoji": "🌟",
                "meaning_en": f"Core keyword related to {topic.lower()}",
                "meaning_ta": f"{topic} சார்ந்த முக்கியச் சொல்",
                "example_sentence": fact,
                "pronunciation_tip": f"Articulate every syllable of '{focus_word.title()}' cleanly and pause after.",
            },
            {
                "word": keyword.title(),
                "phonetic": f"/{keyword.lower()}/",
                "syllables": " · ".join([keyword.title()[k : k + 3] for k in range(0, len(keyword), 3)]),
                "picture_emoji": "📖",
                "meaning_en": f"Key concept connected with {world}",
                "meaning_ta": "அடிப்படைக் கருத்துச் சொல்",
                "example_sentence": f"Understanding '{keyword.lower()}' helps in {topic.lower()}.",
                "pronunciation_tip": f"Keep consonants crisp when saying '{keyword.title()}'.",
            },
            {
                "word": w1.title(),
                "phonetic": f"/{w1.lower()}/",
                "syllables": " · ".join([w1.title()[k : k + 3] for k in range(0, len(w1), 3)]),
                "picture_emoji": "✨",
                "meaning_en": h1,
                "meaning_ta": h1,
                "example_sentence": f"Speak '{w1.lower()}' calmly inside a clear sentence.",
                "pronunciation_tip": f"Stress the primary syllable clearly in '{w1.title()}'.",
            },
            {
                "word": w2.title(),
                "phonetic": f"/{w2.lower()}/",
                "syllables": " · ".join([w2.title()[k : k + 3] for k in range(0, len(w2), 3)]),
                "picture_emoji": "🌿",
                "meaning_en": h2,
                "meaning_ta": h2,
                "example_sentence": f"Using '{w2.lower()}' accurately strengthens speaking clarity.",
                "pronunciation_tip": f"Maintain steady vowel tone on '{w2.title()}'.",
            },
        ]
        out.append({
            "module_key": "pronunciation",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — {topic}",
            "description": f"Practice crisp syllable stress & clarity on {topic.lower()}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": pron_items_base[0]["word"],
            "explanation": "Pause briefly between words and sound every ending consonant clearly.",
            "class_variants": {
                "1-3": {
                    "target_text": pron_items_base[0]["word"],
                    "phonetic_tip": pron_items_base[0]["pronunciation_tip"],
                    "items": pron_items_base[:3],
                },
                "4-5": {
                    "target_text": pron_items_base[0]["word"],
                    "phonetic_tip": pron_items_base[0]["pronunciation_tip"],
                    "items": pron_items_base[:4],
                },
                "6-8": {
                    "target_text": pron_items_base[0]["word"],
                    "phonetic_tip": pron_items_base[0]["pronunciation_tip"],
                    "items": pron_items_base,
                },
                "9-12": {
                    "target_text": pron_items_base[0]["word"],
                    "phonetic_tip": pron_items_base[0]["pronunciation_tip"],
                    "items": pron_items_base,
                },
            },
        })

        # 4. Listening Exercises (5 matched questions across all 4 class bands)
        script_13 = f"Hello friends! In {world}, let us learn about {topic}. {fact} Remember the word {focus_word}!"
        script_45 = f"Welcome to {world} Round {idx}. Today's story focus is {topic}. Notice the key word '{keyword}'. Remember: {fact}"
        script_912 = f"Welcome to {world} Seminar Round {idx}. Today's communication briefing examines {topic} through '{keyword}' and '{focus_word}'. {fact}"
        out.append({
            "module_key": "listening",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — Listening Brief ({topic})",
            "description": f"Listen carefully to Leo's audio note on {topic.lower()} and answer 5 questions.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": script_45,
            "explanation": f"Listen for the main action and key word '{keyword}'.",
            "class_variants": {
                "1-3": {
                    "instruction": "Listen slowly to Leo and choose the matching answer.",
                    "narration_speed": "slow",
                    "story": script_13,
                    "audio_script": script_13,
                    "items": [
                        {"id": f"lst-r{idx}-1", "question": "Which world are we visiting?", "options": [world, "Dark basement", "Broken street", "Empty moon"], "option_emojis": ["🗺️", "🌑", "🚧", "🌑"], "correct_option_index": 0, "answer": world, "explanation": f"Leo says: In {world}!"},
                        {"id": f"lst-r{idx}-2", "question": "What topic are we learning today?", "options": ["Snow shoes", topic, "Yellow paint", "Loud drums"], "option_emojis": ["🥾", "📖", "🎨", "🥁"], "correct_option_index": 1, "answer": topic, "explanation": f"Today's focus is {topic}."},
                        {"id": f"lst-r{idx}-3", "question": "Which true sentence did Leo share?", "options": ["Ignore homework", fact, "Skip water", "Never read"], "option_emojis": ["❌", "✅", "💧", "🚫"], "correct_option_index": 1, "answer": fact, "explanation": fact},
                        {"id": f"lst-r{idx}-4", "question": "Which special word did Leo tell us to remember?", "options": [focus_word.title(), "Plastic box", "Rusty lock", "Zero"], "option_emojis": ["⭐", "📦", "🔒", "0️⃣"], "correct_option_index": 0, "answer": focus_word.title(), "explanation": f"Leo says: Remember the word {focus_word}!"},
                        {"id": f"lst-r{idx}-5", "question": "How did Leo greet listeners at the beginning?", "options": ["Good night!", "Hello friends!", "Go home!", "Stop talking!"], "option_emojis": ["🌙", "👋", "🏠", "🛑"], "correct_option_index": 1, "answer": "Hello friends!", "explanation": "Leo opened warmly with 'Hello friends!'."},
                    ],
                },
                "4-5": {
                    "instruction": "Listen to the story and answer five comprehension questions.",
                    "narration_speed": "normal",
                    "story": script_45,
                    "audio_script": script_45,
                    "items": [
                        {"id": f"lst-r{idx}-1", "question": f"What is the main topic of Leo's Round {idx} audio clip?", "options": [topic, "Empty desert rocks", "Broken clocks", "Midnight traffic"], "correct_option_index": 0, "answer": topic, "explanation": f"Leo introduces '{topic}' right at the start."},
                        {"id": f"lst-r{idx}-2", "question": f"Which key idea does Leo highlight in '{topic}'?", "options": ["Ignore directions and rush", fact, "Throw plastic in rivers", "Stop reading forever"], "correct_option_index": 1, "answer": fact, "explanation": f"Audio states: {fact}"},
                        {"id": f"lst-r{idx}-3", "question": "Which key vocabulary word did Leo highlight?", "options": [keyword.title(), "Bumpy bridge", "Foggy glass", "Loud horn"], "correct_option_index": 0, "answer": keyword.title(), "explanation": f"Leo asks you to notice '{keyword}'."},
                        {"id": f"lst-r{idx}-4", "question": "Which DinoSpeak adventure zone hosts this round?", "options": [world, "Underground sewer", "Crowded highway", "Dark alley"], "correct_option_index": 0, "answer": world, "explanation": f"Welcome to {world} Round {idx}."},
                        {"id": f"lst-r{idx}-5", "question": "Which round number was announced?", "options": [f"Round {idx - 1}", f"Round {idx}", f"Round {idx + 5}", "Round 1"], "correct_option_index": 1, "answer": f"Round {idx}", "explanation": f"The greeting explicitly welcomes you to Round {idx}."},
                    ],
                },
                "6-8": {
                    "instruction": "Listen carefully to intermediate details and facts.",
                    "narration_speed": "normal",
                    "story": script_45,
                    "audio_script": script_45,
                    "items": [
                        {"id": f"lst-r{idx}-1", "question": f"What is the main topic of Leo's Round {idx} audio clip?", "options": [topic, "Empty desert rocks", "Broken clocks", "Midnight traffic"], "correct_option_index": 0, "answer": topic, "explanation": f"Leo introduces '{topic}' right at the start."},
                        {"id": f"lst-r{idx}-2", "question": f"Which key idea does Leo highlight in '{topic}'?", "options": ["Ignore directions and rush", fact, "Throw plastic in rivers", "Stop reading forever"], "correct_option_index": 1, "answer": fact, "explanation": f"Audio states: {fact}"},
                        {"id": f"lst-r{idx}-3", "question": "Which keyword is emphasized for attention?", "options": [keyword.title(), "Careless guess", "Silent alarm", "Wasted paper"], "correct_option_index": 0, "answer": keyword.title(), "explanation": f"The narration spotlights '{keyword}'."},
                        {"id": f"lst-r{idx}-4", "question": "Where does this guided round take place?", "options": [world, "Outer asteroid", "Empty warehouse", "Subway tunnel"], "correct_option_index": 0, "answer": world, "explanation": f"Takes place in {world}."},
                        {"id": f"lst-r{idx}-5", "question": "Which habit best supports remembering this audio note?", "options": ["Remember the core fact clearly", "Skip listening altogether", "Guess randomly", "Ignore keywords"], "correct_option_index": 0, "answer": "Remember the core fact clearly", "explanation": f"Audio highlights remembering: {fact}"},
                    ],
                },
                "9-12": {
                    "instruction": "Listen to the briefing and answer analytical comprehension questions.",
                    "narration_speed": "normal",
                    "story": script_912,
                    "audio_script": script_912,
                    "items": [
                        {"id": f"lst-r{idx}-1", "question": "What subject does this seminar briefing examine?", "options": [topic, "Traffic fines", "Cancelled flights", "Broken timers"], "correct_option_index": 0, "answer": topic, "explanation": f"The briefing examines {topic}."},
                        {"id": f"lst-r{idx}-2", "question": "Which two anchor concepts frame the discussion?", "options": [f"'{keyword}' and '{focus_word}'", "Guessing and rushing", "Silence and delay", "Noise and clutter"], "correct_option_index": 0, "answer": f"'{keyword}' and '{focus_word}'", "explanation": f"It examines {topic} through '{keyword}' and '{focus_word}'."},
                        {"id": f"lst-r{idx}-3", "question": "Which central claim is presented in the briefing?", "options": ["Ignore evidence", fact, "Avoid practice", "Close notes early"], "correct_option_index": 1, "answer": fact, "explanation": fact},
                        {"id": f"lst-r{idx}-4", "question": "Which adventure zone and round index are cited?", "options": [f"{world} Round {idx}", "City Park Round 1", "Sector Z Round 0", "Harbour Round 2"], "correct_option_index": 0, "answer": f"{world} Round {idx}", "explanation": f"Opens with Welcome to {world} Seminar Round {idx}."},
                        {"id": f"lst-r{idx}-5", "question": "What communication format describes this clip best?", "options": ["Informative seminar briefing", "Fictional comedy dialogue", "Sports score ticker", "Train timetable list"], "correct_option_index": 0, "answer": "Informative seminar briefing", "explanation": "It delivers a concise educational seminar summary."},
                    ],
                },
            },
        })

        # 5. Grammar Practice (MCQ + Fill-blank + Rearrange across Rounds 21-100)
        _, _, opts2, cidx2, expl2 = GRAMMAR_STEMS[(domain_idx + 3) % len(GRAMMAR_STEMS)]
        fact_tokens = fact.split()
        shuf_fact = fact_tokens[1:] + fact_tokens[:1] if len(fact_tokens) > 2 else list(reversed(fact_tokens))
        gram_items = [
            {
                "id": f"gram-r{idx}-1",
                "question_type": "mcq",
                "question": stem_q,
                "instruction": "Choose the grammatically accurate option.",
                "options": opts,
                "correct_option_index": cidx,
                "answer": opts[cidx],
                "accepted_answers": [opts[cidx]],
                "hint": f"Focus carefully on tense and subject agreement ({topic}).",
                "explanation": expl,
                "tamil_explanation": f"இலக்கண விதி ({topic}): {expl}",
            },
            {
                "id": f"gram-r{idx}-2",
                "question_type": "mcq",
                "question": f"Choose the grammatically sound sentence about {topic.lower()}:",
                "instruction": "Check verb agreement and tense consistency.",
                "options": [fact, f"They was learning {keyword} yesterday.", f"He don't likes {keyword}.", f"Me going {world} now."],
                "correct_option_index": 0,
                "answer": fact,
                "accepted_answers": [fact],
                "hint": "Look for clear Subject + Verb agreement without 'don't likes'.",
                "explanation": "Subject and verb match cleanly in standard tense.",
                "tamil_explanation": "எழுவாயும் வினைச்சொல்லும் சரியாகப் பொருந்தும் வாக்கியத்தைத் தேர்ந்தெடுக்கவும்.",
            },
            {
                "id": f"gram-r{idx}-3",
                "question_type": "mcq",
                "question": GRAMMAR_STEMS[(domain_idx + 3) % len(GRAMMAR_STEMS)][0],
                "instruction": "Pick the correct grammatical form.",
                "options": opts2,
                "correct_option_index": cidx2,
                "answer": opts2[cidx2],
                "accepted_answers": [opts2[cidx2]],
                "hint": f"Apply {world} grammar precision cleanly.",
                "explanation": expl2,
                "tamil_explanation": f"இலக்கண விளக்கம்: {expl2}",
            },
            {
                "id": f"gram-r{idx}-4",
                "question_type": "rearrange",
                "question": f"Arrange the {topic.lower()} words into a clear sentence:",
                "instruction": "Tap words in order or type the complete sentence.",
                "options": [],
                "correct_option_index": -1,
                "answer": fact,
                "accepted_answers": [fact, fact.rstrip(".")],
                "shuffled_tokens": shuf_fact,
                "hint": f"Begin with '{fact_tokens[0]}' and end cleanly.",
                "explanation": f"Natural word order forms: '{fact}'",
                "tamil_explanation": f"சரியான வாக்கிய வரிசை: '{fact}'",
            },
        ]
        out.append({
            "module_key": "grammar",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — {topic}",
            "description": f"Master sentence structure & usage in {world}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": fact,
            "explanation": expl,
            "class_variants": {
                "1-4": {"items": gram_items[:3], "tip": f"Check simple subject and verb carefully ({topic})."},
                "5-8": {"items": gram_items, "tip": f"Practice MCQ and sentence order ({topic})."},
                "9-12": {"items": gram_items, "tip": f"Exam accuracy check ({topic})."},
            },
        })

        # 6. Vocabulary Practice (Words, Phonetics, Tamil meanings & Spelling across Rounds 21-100)
        voc_items = [
            {
                "id": f"voc-r{idx}-1",
                "question_type": "mcq",
                "word": w1.title(),
                "phonetic": f"/{w1.lower()}/",
                "picture_emoji": "📘",
                "meaning_en": h1,
                "meaning_ta": f"{w1.title()}: {h1}",
                "synonyms": [w2.lower()],
                "antonyms": [],
                "example_sentence": f"Using '{w1.lower()}' clearly makes speaking about {topic.lower()} stronger.",
                "question": f"What does '{w1.title()}' mean?",
                "instruction": "Pick the exact definition.",
                "options": [h1, "Broken wooden chair", "Salty ocean wave", "Loud alarm bell"],
                "correct_option_index": 0,
                "answer": h1,
                "accepted_answers": [h1],
                "hint": f"Connect '{w1.title()}' to {world}.",
                "explanation": f"'{w1.title()}' refers to: {h1}.",
                "tamil_explanation": f"'{w1.title()}' என்பதன் பொருள்: {h1}.",
            },
            {
                "id": f"voc-r{idx}-2",
                "question_type": "mcq",
                "word": w2.title(),
                "phonetic": f"/{w2.lower()}/",
                "picture_emoji": "🌟",
                "meaning_en": h2,
                "meaning_ta": f"{w2.title()}: {h2}",
                "synonyms": [focus_word],
                "antonyms": [],
                "example_sentence": f"Try practicing '{w2.lower()}' in a friendly sentence.",
                "question": f"Which word matches the meaning: '{h2}'?",
                "instruction": "Select the matching vocabulary word.",
                "options": [w3.title(), w2.title(), "Sandstone", "Puddle"],
                "correct_option_index": 1,
                "answer": w2.title(),
                "accepted_answers": [w2.title()],
                "hint": f"Starts with '{w2[:2].upper()}...'",
                "explanation": f"'{w2.title()}' means {h2.lower()}.",
                "tamil_explanation": f"'{w2.title()}' என்றால் {h2.lower()}.",
            },
            {
                "id": f"voc-r{idx}-3",
                "question_type": "spelling",
                "word": focus_word.title(),
                "phonetic": f"/{focus_word.lower()}/",
                "picture_emoji": "🔤",
                "meaning_en": f"Key concept connected with {topic.lower()}",
                "meaning_ta": f"{topic} சார்ந்த முக்கியச் சொல்",
                "synonyms": [keyword],
                "antonyms": [],
                "example_sentence": fact,
                "question": f"Spell the {topic.lower()} keyword you hear or see in the clue: '{keyword} / {focus_word[:2]}...'",
                "instruction": "Tap Listen or read the clue and type the exact spelling.",
                "options": [],
                "correct_option_index": -1,
                "answer": focus_word.title(),
                "accepted_answers": [focus_word.title(), focus_word.lower()],
                "hint": f"Starts with '{focus_word[:3].lower()}' and has {len(focus_word)} letters.",
                "explanation": f"Correct spelling: {focus_word.upper()}.",
                "tamil_explanation": f"சரியான எழுத்துக்கூட்டு: {focus_word.upper()}.",
            },
        ]
        out.append({
            "module_key": "vocabulary",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — {w1.title()} & {topic}",
            "description": f"Build active vocabulary for {topic.lower()}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": w1.title(),
            "explanation": f"'{w1.title()}' means: {h1}.",
            "class_variants": {
                "1-4": {"items": voc_items[:2]},
                "5-8": {"items": voc_items},
                "9-12": {"items": voc_items},
            },
        })

        # 7. Reading Practice (Passage + Highlighted Vocab + MCQ / True-False / Vocab / Summary Rounds 21-100)
        passage = (
            f"In Round {idx} at {world}, Leo explored {topic}. "
            f"{fact} Students who focus thoughtfully on '{focus_word}' understand {keyword} cleanly every week."
        )
        p_vocab = [
            {"word": focus_word, "meaning_en": f"central concept in {topic.lower()}", "meaning_ta": f"{topic} முக்கியச் சொல்"},
            {"word": "thoughtfully", "meaning_en": "with calm careful attention", "meaning_ta": "கவனத்துடன்"},
        ]
        read_items = [
            {
                "id": f"read-r{idx}-1",
                "question_type": "mcq",
                "question": f"Where did Leo explore {topic} in Round {idx}?",
                "options": [world, "Underground Subway", "Empty Garage", "Snowy Rooftop"],
                "correct_option_index": 0,
                "answer": world,
                "accepted_answers": [world],
                "hint": "Check the opening words of the passage.",
                "explanation": f"The passage states Leo explored {topic} at {world}.",
                "tamil_explanation": f"{world} பகுதியில் லியோ {topic} பற்றி ஆராய்ந்தார்.",
            },
            {
                "id": f"read-r{idx}-2",
                "question_type": "true_false",
                "question": f"True or False: Focusing on '{focus_word}' helps students understand {keyword} better.",
                "options": ["True", "False"],
                "correct_option_index": 0,
                "answer": "True",
                "accepted_answers": ["True"],
                "hint": "Re-read the final sentence carefully.",
                "explanation": f"True — students focusing on '{focus_word}' understand {keyword} cleanly every week.",
                "tamil_explanation": f"ஆம் — '{focus_word}' மீது கவனம் செலுத்துவது புரிதலை மேம்படுத்தும்.",
            },
            {
                "id": f"read-r{idx}-3",
                "question_type": "vocab_context",
                "question": f"In the passage, 'thoughtfully' means acting:",
                "options": ["With calm careful attention", "In a messy rush", "Without reading", "Loudly outdoors"],
                "correct_option_index": 0,
                "answer": "With calm careful attention",
                "accepted_answers": ["With calm careful attention"],
                "hint": "Thought + ful + ly -> with thoughtful care.",
                "explanation": "'Thoughtfully' describes calm, careful focus.",
                "tamil_explanation": "'Thoughtfully' என்றால் ஆழ்ந்த கவனத்துடன் எனப் பொருள்.",
            },
            {
                "id": f"read-r{idx}-4",
                "question_type": "summary",
                "question": f"Summarize Round {idx}'s '{topic}' passage in 1–2 sentences.",
                "options": [],
                "correct_option_index": -1,
                "answer": passage,
                "accepted_answers": [passage],
                "keywords": [world.lower().split()[0], focus_word.lower(), keyword.lower(), topic.split()[0].lower()],
                "hint": f"Include '{world}', '{focus_word}', or '{keyword}'.",
                "explanation": "A strong summary mentions where Leo explored and the key idea from the passage.",
                "tamil_explanation": "கதையின் இடம் மற்றும் முக்கியக் கருத்தை 1-2 வாக்கியங்களில் எழுதவும்.",
            },
        ]
        out.append({
            "module_key": "reading",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — Reading '{topic}'",
            "description": f"Read the {world} passage and answer comprehension questions.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": passage,
            "explanation": "Find exact supporting clues inside the short passage.",
            "class_variants": {
                band: {
                    "passage_title": f"{world}: {topic}",
                    "illustration_theme": "🌿📖✨",
                    "passage": passage,
                    "passage_vocab": p_vocab,
                    "items": read_items[:3] if band == "1-4" else read_items,
                }
                for band in ("1-4", "5-8", "9-12")
            },
        })

        # 8. Word Games
        out.append({
            "module_key": "word_games",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — Word Puzzle ({w1.title()})",
            "description": f"Unscramble three {world} theme words.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": f"Unscramble {w1.lower()}, {w2.lower()}, and {w3.lower()}.",
            "explanation": f"Check letter patterns for {w1.title()}, {w2.title()}, and {w3.title()}.",
            "class_variants": {
                band: {
                    "items": [
                        {"id": f"wg-r{idx}-1", "answer": w1, "scrambled": _scramble(w1), "hint": h1},
                        {"id": f"wg-r{idx}-2", "answer": w2, "scrambled": _scramble(w2), "hint": h2},
                        {"id": f"wg-r{idx}-3", "answer": w3, "scrambled": _scramble(w3), "hint": h3},
                    ]
                }
                for band in ("1-4", "5-8", "9-12")
            },
        })

        # 9. English / Sentence Learning Games
        s_a = f"Leo explores {topic.split()[0].lower()} cleanly today."
        s_b = fact
        out.append({
            "module_key": "english_games",
            "round_number": idx,
            "class_scope": 0,
            "is_published": False,
            "min_pass_score": 60,
            "title": f"Round {idx}: {world} — Sentence Builder ({topic})",
            "description": f"Arrange words cleanly for {topic.lower()}.",
            "difficulty": diff,
            "xp_reward": xp_val,
            "coins_reward": coin_val,
            "audio_text": s_b,
            "explanation": "Place Subject -> Verb -> Complement in clear natural order.",
            "class_variants": {
                band: {
                    "items": [
                        {
                            "id": f"eg-r{idx}-1",
                            "correct_sentence": s_a,
                            "shuffled_tokens": s_a.split()[1:] + s_a.split()[:1],
                            "hint": f"Start with 'Leo' ({len(s_a.split())} words).",
                        },
                        {
                            "id": f"eg-r{idx}-2",
                            "correct_sentence": s_b,
                            "shuffled_tokens": s_b.split()[2:] + s_b.split()[:2],
                            "hint": f"Build the key idea from {topic} ({len(s_b.split())} words).",
                        },
                    ]
                }
                for band in ("1-4", "5-8", "9-12")
            },
        })

    return out
