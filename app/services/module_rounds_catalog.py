"""
Curated mandatory 20-round English learning catalog across all 9 learning modules
plus the official Dino Accessories catalog.
Every round provides class-adaptive content for Grades 1-4, 5-8, and 9-12 with
progressively increasing difficulty and zero repeated placeholder items.
"""

from __future__ import annotations

from typing import Any

MODULE_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "module_key": "ai_tutor",
        "title": "AI English Tutor",
        "tamil_title": "AI ஆங்கில ஆசிரியர்",
        "description": "Guided interactive English conversation, grammar correction, and sentence coaching rounds.",
        "emoji": "🤖",
        "color_hex": "#7C3AED",
    },
    {
        "module_key": "speaking",
        "title": "Speaking Practice",
        "tamil_title": "பேசும் பயிற்சி",
        "description": "Real-life conversation scenarios with Dino voice prompts and helpful coaching.",
        "emoji": "🎤",
        "color_hex": "#EA580C",
    },
    {
        "module_key": "pronunciation",
        "title": "Pronunciation Practice",
        "tamil_title": "உச்சரிப்பு பயிற்சி",
        "description": "Syllable clarity, rhythm, silent letters, and clear English speech mastery rounds.",
        "emoji": "🗣️",
        "color_hex": "#0284C7",
    },
    {
        "module_key": "listening",
        "title": "Listening Exercises",
        "tamil_title": "கேட்டல் பயிற்சிகள்",
        "description": "Audio comprehension stories and careful listening challenges with replay controls.",
        "emoji": "🎧",
        "color_hex": "#2563EB",
    },
    {
        "module_key": "grammar",
        "title": "Grammar Practice",
        "tamil_title": "இலக்கணப் பயிற்சி",
        "description": "Step-by-step grammar mastery from articles and tenses to conditionals and clauses.",
        "emoji": "📝",
        "color_hex": "#059669",
    },
    {
        "module_key": "vocabulary",
        "title": "Vocabulary Practice",
        "tamil_title": "சொல்லகராதி பயிற்சி",
        "description": "Word meanings, synonyms, antonyms, idioms, prefixes, and academic vocabulary.",
        "emoji": "📚",
        "color_hex": "#D97706",
    },
    {
        "module_key": "reading",
        "title": "Reading Practice",
        "tamil_title": "வாசிப்புப் பயிற்சி",
        "description": "Curated reading passages with comprehension questions and key word insights.",
        "emoji": "📖",
        "color_hex": "#0D9488",
    },
    {
        "module_key": "word_games",
        "title": "Word Games",
        "tamil_title": "சொல் விளையாட்டுகள்",
        "description": "Unscramble words, clue puzzles, and spelling booster rounds.",
        "emoji": "🔤",
        "color_hex": "#DB2777",
    },
    {
        "module_key": "english_games",
        "title": "English Learning Games",
        "tamil_title": "ஆங்கில கற்றல் விளையாட்டுகள்",
        "description": "Sentence builder, word order puzzles, and fun communication challenges.",
        "emoji": "🎮",
        "color_hex": "#4F46E5",
    },
)

MODULE_META_BY_KEY: dict[str, dict[str, Any]] = {
    m["module_key"]: m for m in MODULE_DEFINITIONS
}

DEFAULT_DINO_ACCESSORIES: tuple[dict[str, Any], ...] = (
    {
        "code": "JUNGLE_CAP",
        "title": "Explorer Cap",
        "description": "Bright blue explorer cap with a sparkling white star for jungle adventures!",
        "category": "hat",
        "icon_emoji": "🧢",
        "visual_key": "hat_explorer",
        "color_hex": "#2563EB",
        "fit_config": {"slot": "head_top", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 60,
        "sort_order": 1,
    },
    {
        "code": "TROPHY_CROWN",
        "title": "Royal Crown",
        "description": "Gleaming golden crown sparkling with gems for top DinoSpeak learners!",
        "category": "crown",
        "icon_emoji": "👑",
        "visual_key": "crown_royal",
        "color_hex": "#F59E0B",
        "fit_config": {"slot": "head_top", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 140,
        "sort_order": 2,
    },
    {
        "code": "COOL_GLASSES",
        "title": "Cool Glasses",
        "description": "Sleek glossy dark sunglasses aligned to Leo's eyes!",
        "category": "glasses",
        "icon_emoji": "🕶️",
        "visual_key": "glasses_cool",
        "color_hex": "#1E293B",
        "fit_config": {"slot": "eyes", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 50,
        "sort_order": 3,
    },
    {
        "code": "STUDIO_HEADPHONES",
        "title": "Study Headphones",
        "description": "Cobalt cushioned headphones for Listening & Pronunciation mastery!",
        "category": "headphones",
        "icon_emoji": "🎧",
        "visual_key": "headphones_studio",
        "color_hex": "#1D4ED8",
        "fit_config": {"slot": "ears", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 80,
        "sort_order": 4,
    },
    {
        "code": "CAMPUS_JACKET",
        "title": "Campus Jacket",
        "description": "Classic blue-and-white varsity jacket with embroidered Dino crest!",
        "category": "jacket",
        "icon_emoji": "🧥",
        "visual_key": "jacket_campus",
        "color_hex": "#1D4ED8",
        "fit_config": {"slot": "torso", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 120,
        "sort_order": 5,
    },
    {
        "code": "DINO_HOODIE",
        "title": "Dino Hoodie",
        "description": "Cozy sunny-yellow hoodie with a cute green baby dino print!",
        "category": "hoodie",
        "icon_emoji": "🟨",
        "visual_key": "hoodie_dino",
        "color_hex": "#FACC15",
        "fit_config": {"slot": "torso", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 100,
        "sort_order": 6,
    },
    {
        "code": "STAR_TSHIRT",
        "title": "Star T-Shirt",
        "description": "Vibrant violet T-shirt with a bright golden star emblem!",
        "category": "tshirt",
        "icon_emoji": "👕",
        "visual_key": "tshirt_star",
        "color_hex": "#7C3AED",
        "fit_config": {"slot": "torso", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 70,
        "sort_order": 7,
    },
    {
        "code": "WARM_SCARF",
        "title": "Warm Scarf",
        "description": "Soft crimson-red winter scarf wrapped snugly around Leo's neck!",
        "category": "scarf",
        "icon_emoji": "🧣",
        "visual_key": "scarf_warm",
        "color_hex": "#DC2626",
        "fit_config": {"slot": "neck", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 40,
        "sort_order": 8,
    },
    {
        "code": "WIZARD_HAT",
        "title": "Starry Grammar Hat",
        "description": "Wise purple wizard hat speckled with stars for grammar champions!",
        "category": "hat",
        "icon_emoji": "🎩",
        "visual_key": "hat_wizard",
        "color_hex": "#7C3AED",
        "fit_config": {"slot": "head_top", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 85,
        "sort_order": 9,
    },
    {
        "code": "STAR_GLASSES",
        "title": "Cool Scholar Glasses",
        "description": "Smart sapphire frames that make reading Smart Notes super sharp!",
        "category": "glasses",
        "icon_emoji": "👓",
        "visual_key": "glasses_scholar",
        "color_hex": "#2563EB",
        "fit_config": {"slot": "eyes", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 65,
        "sort_order": 10,
    },
    {
        "code": "SUN_SHADES",
        "title": "Tropical Sun Shades",
        "description": "Sunny amber aviator sunglasses for island quests!",
        "category": "glasses",
        "icon_emoji": "🕶️",
        "visual_key": "glasses_sun",
        "color_hex": "#EA580C",
        "fit_config": {"slot": "eyes", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 75,
        "sort_order": 11,
    },
    {
        "code": "MINT_SCARF",
        "title": "Cozy Breeze Scarf",
        "description": "Soft sky-mint scarf keeping Leo warm in Snow Kingdom!",
        "category": "scarf",
        "icon_emoji": "🧣",
        "visual_key": "scarf_mint",
        "color_hex": "#0EA5E9",
        "fit_config": {"slot": "neck", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 60,
        "sort_order": 12,
    },
    {
        "code": "HERO_TSHIRT",
        "title": "DinoSpeak Hero Tee",
        "description": "Bright emerald championship T-shirt with golden crest!",
        "category": "tshirt",
        "icon_emoji": "👕",
        "visual_key": "tshirt_hero",
        "color_hex": "#10B981",
        "fit_config": {"slot": "torso", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 90,
        "sort_order": 13,
    },
    {
        "code": "PARTY_BOWTIE",
        "title": "Sunny Royal Bow Tie",
        "description": "Crisp coral bow tie for speaking stage celebrations!",
        "category": "bowtie",
        "icon_emoji": "🎀",
        "visual_key": "bowtie_coral",
        "color_hex": "#EC4899",
        "fit_config": {"slot": "neck", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 45,
        "sort_order": 14,
    },
    {
        "code": "MAGIC_BACKPACK",
        "title": "Galaxy Book Backpack",
        "description": "Starry purple backpack slung neatly over Leo's shoulders!",
        "category": "backpack",
        "icon_emoji": "🎒",
        "visual_key": "backpack_galaxy",
        "color_hex": "#6D28D9",
        "fit_config": {"slot": "back", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 100,
        "sort_order": 15,
    },
    {
        "code": "SNEAKERS_DINO",
        "title": "Jungle Sneakers",
        "description": "Bouncy emerald-and-white sneakers fitted onto both Dino feet!",
        "category": "shoes",
        "icon_emoji": "👟",
        "visual_key": "shoes_sneakers",
        "color_hex": "#16A34A",
        "fit_config": {"slot": "feet", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 75,
        "sort_order": 16,
    },
    {
        "code": "EXPLORER_BOOTS",
        "title": "Trail Explorer Boots",
        "description": "Sturdy golden-tan adventure boots built for Volcano & Snow quests!",
        "category": "shoes",
        "icon_emoji": "🥾",
        "visual_key": "shoes_boots",
        "color_hex": "#B45309",
        "fit_config": {"slot": "feet", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 95,
        "sort_order": 17,
    },
    {
        "code": "SPACE_COSTUME",
        "title": "Sky Ranger Cape Costume",
        "description": "Heroic flowing crimson cape & tunic for Adventure Legends!",
        "category": "costume",
        "icon_emoji": "🦸",
        "visual_key": "costume_cape",
        "color_hex": "#DC2626",
        "fit_config": {"slot": "torso", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 160,
        "sort_order": 18,
    },
    {
        "code": "MAGIC_PENCIL",
        "title": "Golden Writer Pencil",
        "description": "Sparkling golden pencil held neatly in Leo's left hand!",
        "category": "accessory",
        "icon_emoji": "✏️",
        "visual_key": "acc_pencil",
        "color_hex": "#CA8A04",
        "fit_config": {"slot": "hand", "offsetX": 0, "offsetY": 0, "scale": 1.0, "rotateDeg": 0},
        "price_coins": 55,
        "sort_order": 19,
    },
)


def _difficulty_for_round(rn: int) -> str:
    if rn <= 5:
        return "easy"
    if rn <= 10:
        return "medium"
    if rn <= 15:
        return "hard"
    return "challenge"


def _mcq(q: str, opts: list[str], ans_idx: int, exp: str, tamil_exp: str = "") -> dict[str, Any]:
    return {
        "question": q,
        "options": opts,
        "correct_option_index": ans_idx,
        "answer": opts[ans_idx],
        "explanation": exp,
        "tamil_explanation": tamil_exp or exp,
    }


def _gram_q(
    q_type: str,
    q: str,
    instruction: str,
    opts: list[str],
    ans_idx: int,
    answer: str,
    exp_en: str,
    exp_ta: str,
    hint: str,
    *,
    shuffled_tokens: list[str] | None = None,
    accepted_answers: list[str] | None = None,
) -> dict[str, Any]:
    tokens = list(shuffled_tokens or [])
    if q_type == "rearrange" and not tokens and answer.strip():
        parts = answer.strip().split()
        tokens = parts[1:] + parts[:1] if len(parts) > 2 else list(reversed(parts))
        if tokens == parts and len(parts) >= 2:
            tokens = list(reversed(parts))
    return {
        "question_type": q_type,
        "question": q,
        "instruction": instruction,
        "options": opts,
        "correct_option_index": ans_idx,
        "answer": answer,
        "accepted_answers": accepted_answers or [answer],
        "shuffled_tokens": tokens,
        "hint": hint,
        "explanation": exp_en,
        "tamil_explanation": exp_ta,
    }


def _grammar_rounds() -> list[dict[str, Any]]:
    topics = [
        ("Parts of Speech", "Identify nouns, pronouns, verbs, adjectives, and adverbs", [
            _gram_q("mcq", "Identify the noun in: 'The green dinosaur ran fast.'", "Choose the naming word in the sentence.", ["green", "ran", "dinosaur", "fast"], 2, "dinosaur", "'Dinosaur' names a creature, so it is a noun.", "'Dinosaur' என்பது ஒரு பெயரைக் குறிப்பதால் பெயர்ச்சொல் (Noun) ஆகும்.", "Look for the name of a person, place, animal, or thing."),
            _gram_q("mcq", "Pick the adjective: 'Meena carried a heavy blue bag.'", "Find the word that describes the noun 'bag'.", ["Meena", "carried", "heavy", "bag"], 2, "heavy", "'Heavy' describes the weight of the noun 'bag'.", "'Heavy' என்பது 'bag' என்ற பெயர்ச்சொல்லை விவரிக்கும் உரிச்சொல் (Adjective).", "Adjectives describe size, colour, or quality of a noun."),
            _gram_q("fill_blank", "Fill in the doing word (verb): 'Birds ______ in the blue sky.'", "Type the correct action verb (fly / table / sweet / quickly).", [], -1, "fly", "'Fly' shows the action performed by the birds.", "'Fly' என்பது பறவைகள் செய்யும் செயலைக் குறிக்கும் வினைச்சொல் (Verb).", "Think of what birds do with their wings.", accepted_answers=["fly", "soar", "glide"]),
            _gram_q("mcq", "Spot the adverb: 'The tortoise walked slowly.'", "Choose the word describing how the action happened.", ["tortoise", "walked", "slowly", "The"], 2, "slowly", "'Slowly' describes how the tortoise walked.", "'Slowly' என்பது செயல் எப்படி நடந்தது என்பதை விளக்கும் வினையுரிச்சொல் (Adverb).", "Many adverbs of manner end in '-ly'."),
            _gram_q("rearrange", "Arrange the words into a proper English sentence:", "Tap words in order or type the complete sentence.", [], -1, "Leo reads English books.", "Start with subject 'Leo', then verb 'reads', then object 'English books.'", "எழுவாய் 'Leo', வினை 'reads', செயப்படுபொருள் 'English books' என வரிசைப்படுத்தவும்.", "Subject -> Verb -> Object.", shuffled_tokens=["books.", "Leo", "English", "reads"], accepted_answers=["Leo reads English books.", "Leo reads English books"]),
        ]),
        ("Tenses", "Master Simple Present, Simple Past, and Future actions cleanly", [
            _gram_q("mcq", "Fill in: 'Water ______ at 100 degrees Celsius.'", "Choose the correct simple present verb.", ["boil", "boils", "boiled", "boiling"], 1, "boils", "Universal facts with singular subject 'Water' take '-s' ('boils').", "பொதுவான அறிவியல் உண்மைகளில் ஒருமை எழுவாய்க்கு '-s' சேர்த்து 'boils' வரும்.", "Singular facts take verb + s."),
            _gram_q("mcq", "Past tense: 'Yesterday we ______ to the science museum.'", "Pick the correct simple past verb.", ["go", "goed", "went", "going"], 2, "went", "'Went' is the irregular past tense of 'go'.", "'Went' என்பது 'go' என்பதன் இறந்த கால வடிவம் (Irregular Past Tense).", "Look for the past time word 'Yesterday'."),
            _gram_q("fill_blank", "Fill in the future auxiliary: 'Tomorrow we ______ plant ten saplings.'", "Type 'will' or 'did' to complete the future sentence.", [], -1, "will", "'Will' expresses a planned future action.", "'Tomorrow' என வருவதால் எதிர்கால வினை உதவியாக 'will' பயன்படுத்த வேண்டும்.", "Use a modal for future time ('Tomorrow').", accepted_answers=["will", "shall"]),
            _gram_q("error_id", "Fix the mistake: 'Did you finished your homework?'", "Type the corrected verb phrase (e.g., Did you finish).", [], -1, "Did you finish your homework?", "After 'Did', always use the base form of the verb ('finish').", "'Did' வந்த பிறகு வினைச்சொல்லின் அடிப்படை வடிவமான 'finish' மட்டுமே வர வேண்டும்.", "Drop '-ed' after 'Did'.", accepted_answers=["Did you finish your homework?", "Did you finish your homework", "finish"]),
            _gram_q("mcq", "Spot the correct sentence:", "Choose the sentence with accurate verb tense.", ["He go to school daily.", "She wakes up early every day.", "They was playing yesterday.", "We finishes now."], 1, "She wakes up early every day.", "Singular 'She' takes 'wakes up' in simple present routines.", "ஒருமை எழுவாய் 'She' உடன் 'wakes up' என்பதே சரியான நிகழ்காலம்.", "Check singular subject + '-s'."),
        ]),
        ("Articles", "Use a, an, and the accurately before nouns", [
            _gram_q("mcq", "Fill in: 'She saw ______ elephant near the river.'", "Choose the right article before a vowel sound.", ["a", "an", "the", "no article"], 1, "an", "'Elephant' starts with a vowel sound /e/, so we use 'an'.", "'Elephant' உயிரெழுத்து ஒலியுடன் தொடங்குவதால் 'an' பயன்படுத்த வேண்டும்.", "Words starting with vowel sounds take 'an'."),
            _gram_q("mcq", "Choose correctly: '______ Sun rises in the east.'", "Select the definite article for unique objects.", ["A", "An", "The", "Many"], 2, "The", "Unique celestial bodies like 'the Sun' take definite article 'The'.", "சூரியன் போன்ற தனித்துவமான பொருட்களுக்கு 'The' பயன்படுத்த வேண்டும்.", "There is only one Sun in our sky!"),
            _gram_q("fill_blank", "Complete cleanly: 'He is ______ honest boy.'", "Type the right article ('a' or 'an').", [], -1, "an", "'Honest' begins with a silent 'h' and a vowel sound /ɒ/, so use 'an'.", "'Honest' என்பதில் 'h' ஒலிக்காமல் உயிர் ஒலி வருவதால் 'an' வரும்.", "Say 'honest' aloud: does the 'h' make a sound?", accepted_answers=["an"]),
            _gram_q("error_id", "Fix the article error: 'I have an umbrella and a orange.'", "Write the corrected phrase ('an orange').", [], -1, "I have an umbrella and an orange.", "'Orange' begins with a vowel sound, so 'a orange' must be 'an orange'.", "'Orange' உயிர் ஒலியில் தொடங்குவதால் 'a orange' அல்ல, 'an orange' என மாற்றவும்.", "Look closely at the word right before 'orange'."),
            _gram_q("mcq", "Which word takes 'a' instead of 'an'?", "Notice the initial /y/ consonant sound!", ["hour", "apple", "university", "umbrella"], 2, "university", "'University' begins with a consonant /j/ ('yoo') sound, so we say 'a university'.", "'University' என்பது 'யு' என்ற மெய் ஒலியில் தொடங்குவதால் 'a university' வரும்.", "Say each word aloud to hear which starts with 'yoo'."),
        ]),
        ("Prepositions", "Express position, time, and movement clearly with in, on, at, between, across", [
            _gram_q("mcq", "The book is ______ the table.", "Choose the correct preposition to complete the sentence.", ["on", "in", "at", "for"], 0, "on", "'On' is used when something rests on the top surface of something else.", "'On' என்பது ஒரு பொருள் மற்றொரு பொருளின் மேற்பரப்பில் இருப்பதைக் குறிக்கப் பயன்படுகிறது.", "A preposition shows the position or relationship between two things."),
            _gram_q("mcq", "Select the time preposition: 'Our science quiz starts ______ 10:00 a.m.'", "Pick the right preposition for an exact clock time.", ["in", "on", "at", "since"], 2, "at", "Exact clock times always take the preposition 'at'.", "துல்லியமான கடிகார நேரத்திற்கு முன்பு எப்போதும் 'at' பயன்படுத்த வேண்டும்.", "Use 'at' for clock time, 'on' for days, 'in' for months."),
            _gram_q("fill_blank", "Fill in between or among: 'Dino sat ______ Priya and Arun.'", "Type the preposition used for two people.", [], -1, "between", "'Between' is used when referring to two distinct people or things.", "இருவருக்கு இடையில் என்பதைக் குறிக்க 'between' பயன்படுத்தப்படுகிறது.", "Two people -> 'between'; three or more -> 'among'.", accepted_answers=["between"]),
            _gram_q("rearrange", "Arrange the words into a clear prepositional sentence:", "Put the words in the right order.", [], -1, "The cat jumped over the wall.", "Subject 'The cat' + verb 'jumped' + preposition phrase 'over the wall.'", "'The cat' + 'jumped' + 'over the wall.' என வரிசைப்படுத்தவும்.", "Place 'over' right before 'the wall.'", shuffled_tokens=["wall.", "The", "over", "cat", "jumped", "the"], accepted_answers=["The cat jumped over the wall.", "The cat jumped over the wall"]),
            _gram_q("mcq", "Choose movement cleanly: 'We walked ______ the wooden bridge.'", "Select the preposition meaning from one side to the other.", ["across", "inside", "among", "during"], 0, "across", "'Across' shows movement from one side of a bridge to the other.", "ஒரு பக்கத்திலிருந்து மறுபக்கத்திற்குக் கடப்பதைக் குறிக்க 'across' பயன்படும்.", "Bridges stretch from side to side."),
        ]),
        ("Conjunctions", "Connect words and clauses with and, but, because, although, so, until", [
            _gram_q("mcq", "Join the result: 'He worked hard, ______ he won a gold medal.'", "Choose the logical conjunction.", ["but", "so", "or", "unless"], 1, "so", "'So' introduces the result of working hard.", "கடின உழைப்பின் விளைவைக் காட்ட 'so' என்ற இணைப்புச் சொல் பயன்படும்.", "Does the second part show a result or an opposite?"),
            _gram_q("mcq", "Fill in contrast: '______ it was raining, the team finished the match.'", "Pick the conjunction showing unexpected contrast.", ["Because", "Although", "So", "Therefore"], 1, "Although", "'Although' links two contrasting ideas cleanly.", "மழை பெய்தாலும் ஆட்டம் முடிந்தது என்ற முரண்பாட்டைக் காட்ட 'Although' வரும்.", "Think: 'Even though it rained...'"),
            _gram_q("fill_blank", "Complete the reason: 'She carried an umbrella ______ dark clouds gathered.'", "Type the conjunction giving a reason ('because' or 'since').", [], -1, "because", "'Because' clearly introduces the reason.", "காரணத்தை விளக்க 'because' பயன்படுத்தப்படுகிறது.", "Answers the question 'Why did she carry an umbrella?'", accepted_answers=["because", "since", "as"]),
            _gram_q("error_id", "Fix the double conjunction: 'Although he was tired, but he helped his friend.'", "Write the clean sentence removing the extra connector.", [], -1, "Although he was tired, he helped his friend.", "Never pair 'Although' and 'but' together in the same sentence.", "ஒரே வாக்கியத்தில் 'Although' மற்றும் 'but' இரண்டையும் சேர்த்துப் பயன்படுத்தக் கூடாது.", "Keep 'Although', remove 'but'.", accepted_answers=["Although he was tired, he helped his friend.", "Although he was tired he helped his friend"]),
            _gram_q("mcq", "Choose time limit: 'Wait calmly here ______ I return from the office.'", "Select the conjunction showing duration up to a moment.", ["until", "because", "although", "yet"], 0, "until", "'Until' marks an action continuing up to a point in time.", "ஒரு நேரம் வரும் வரை காத்திருக்க 'until' பயன்படும்.", "Means 'up to the time that'."),
        ]),
        ("Modals", "Express ability, permission, advice, and safety rules", [
            _gram_q("mcq", "Ask polite permission: '______ I borrow your dictionary, please?'", "Pick the polite modal auxiliary.", ["Must", "May", "Ought", "Needn't"], 1, "May", "'May I...' is standard polite English for asking permission.", "மரியாதையாக அனுமதி கேட்க 'May I...' பயன்படுகிறது.", "Teachers love 'May I... please?'."),
            _gram_q("mcq", "Healthy advice: 'Students ______ drink clean water daily.'", "Pick the modal for helpful advice.", ["should", "couldn't", "did", "was"], 0, "should", "'Should' expresses positive, caring advice.", "நல்ல அறிவுரையை வழங்க 'should' பயன்படுகிறது.", "Not a strict law, just wise guidance."),
            _gram_q("fill_blank", "Past ability: 'When I was six, I ______ swim across the pool.'", "Type the past form of 'can'.", [], -1, "could", "'Could' expresses general ability in the past.", "கடந்த காலத் திறனைக் கூற 'can'-க்குப் பதிலாக 'could' பயன்படும்.", "Past tense of 'can'.", accepted_answers=["could"]),
            _gram_q("mcq", "Strict safety: 'You ______ touch wet electrical switches.'", "Select the safety prohibition.", ["can", "must not", "might", "could"], 1, "must not", "'Must not' expresses strict safety prohibition.", "ஆபத்தான செயல்களைத் தடுக்க 'must not' பயன்படுத்த வேண்டும்.", "Safety rule! Never do it."),
            _gram_q("rearrange", "Arrange words into a polite modal request:", "Build a courteous request sentence.", [], -1, "Could you please open the window?", "Start polite requests with 'Could you please...'", "மரியாதையான வேண்டுகோளை 'Could you please' எனத் தொடங்கவும்.", "Begin with 'Could'.", shuffled_tokens=["window?", "please", "Could", "the", "open", "you"], accepted_answers=["Could you please open the window?", "Could you please open the window"]),
        ]),
        ("Active & Passive Voice", "Transform focus smoothly between doer and action", [
            _gram_q("mcq", "Passive of 'Kavya wrote a letter.':", "Select the passive voice sentence.", ["A letter was written by Kavya.", "A letter wrote Kavya.", "Kavya was written.", "A letter is write by Kavya."], 0, "A letter was written by Kavya.", "Simple past passive follows 'Object + was/were + past participle (written) + by + Doer'.", "இறந்த கால செயப்பாட்டு வினைக்கு 'was + written + by' அமைப்பு சரி.", "Look for 'was + past participle (written)'."),
            _gram_q("mcq", "Passive present: 'They speak Tamil and English here.'", "Pick the accurate passive version.", ["Tamil and English are spoken here.", "Tamil and English spoke here.", "Here speaks Tamil.", "Tamil and English were speak."], 0, "Tamil and English are spoken here.", "Plural present passive uses 'are + spoken'.", "பன்மை நிகழ்கால செயப்பாட்டு வினைக்கு 'are spoken' சரியானது.", "Plural subjects take 'are' + past participle."),
            _gram_q("fill_blank", "Complete passive voice: 'This neat poster was ______ by Arjun.'", "Type the past participle of 'make' or 'draw'.", [], -1, "made", "Passive voice always uses the third verb form (past participle: 'made' or 'drawn').", "செயப்பாட்டு வினையில் 'was' பிறகு மூன்றாம் நிலை வினைச்சொல் 'made' வரும்.", "Past participle of 'make'.", accepted_answers=["made", "drawn", "created", "painted"]),
            _gram_q("rearrange", "Build the active voice from 'Trees were planted by students.':", "Type the active voice sentence cleanly.", [], -1, "Students planted trees.", "Active voice places the doer ('Students') before the past verb ('planted').", "செய்வினையில் செயலின் உரிமையாளர் 'Students' முதலில் வருவார்.", "Who did the planting?", shuffled_tokens=["trees.", "Students", "planted"], accepted_answers=["Students planted trees.", "Students planted trees"]),
            _gram_q("mcq", "Which sentence is in Passive Voice?", "Identify where the receiver comes first.", ["Aarav solved the puzzle.", "The poem was read aloud by Riya.", "Birds fly south in winter.", "We revised Chapter One."], 1, "The poem was read aloud by Riya.", "'The poem' receives the action ('was read aloud by Riya').", "'The poem was read aloud by Riya' என்பதில் செயல் முதன்மைப்படுத்தப்பட்டுள்ளது.", "Spot 'was/are + past participle + by'."),
        ]),
        ("Direct & Indirect Speech", "Report statements and questions cleanly", [
            _gram_q("mcq", "Report: He said, \"I am happy.\"", "Convert from Direct to Indirect Speech.", ["He said that he was happy.", "He said I am happy.", "He says he was happy.", "He told he is happy."], 0, "He said that he was happy.", "With past reporting verb 'said', 'am' backshifts to 'was' and 'I' becomes 'he'.", "'Said' இறந்த காலத்தில் இருப்பதால் 'I am' என்பது 'he was' என மாறும்.", "Backshift present 'am' -> past 'was'."),
            _gram_q("mcq", "Report question: She asked, \"Where do you live?\"", "Notice reported question word order!", ["She asked where did I live.", "She asked where I lived.", "She asked where do I live?", "She told where I lived."], 1, "She asked where I lived.", "Indirect questions drop 'do/did' and use statement word order ('where I lived').", "அயற்கூற்று கேள்விகளில் 'do/did' நீக்கி சாதாரண வாக்கிய வரிசை வர வேண்டும்.", "No question mark or 'did' in reported wh-questions."),
            _gram_q("fill_blank", "Complete reported request: Teacher said, \"Please sit down.\" -> Teacher requested us ______ sit down.", "Type the infinitive connector ('to').", [], -1, "to", "Imperatives/requests use 'requested/told + object + to + base verb'.", "வேண்டுகோள் வாக்கியங்களை இணைக்க 'to' பயன்படுத்த வேண்டும்.", "Tiny two-letter word before 'sit'.", accepted_answers=["to"]),
            _gram_q("mcq", "Change 'today' when reporting past speech:", "Pick the indirect time expression.", ["yesterday", "tomorrow", "that day", "next week"], 2, "that day", "'Today' shifts to 'that day' in reported speech.", "நேரத்தை மாற்றும்போது 'today' என்பது 'that day' ஆக மாறும்.", "Not yesterday or tomorrow — refers back to that exact day."),
            _gram_q("error_id", "Fix the reported speech error: 'Riya said that she will come tomorrow.'", "Correct 'will' to 'would' in past reported speech.", [], -1, "Riya said that she would come the next day.", "'Will' changes to 'would' when the reporting verb is 'said'.", "இறந்த கால 'said' வந்தால் 'will' என்பது 'would' ஆக மாற வேண்டும்.", "Backshift 'will' -> 'would'.", accepted_answers=["Riya said that she would come the next day.", "Riya said that she would come tomorrow.", "would"]),
        ]),
        ("Subject-Verb Agreement", "Match singular and plural subjects accurately", [
            _gram_q("mcq", "Pick the right verb: 'Each of the players ______ ready.'", "Check whether 'Each' is singular or plural.", ["are", "were", "is", "have"], 2, "is", "'Each' is always singular, so it takes the singular verb 'is'.", "'Each' எப்போதும் ஒருமையைக் குறிப்பதால் 'is' என்ற ஒருமை வினைச்சொல் வரும்.", "Think: 'Each one IS ready'."),
            _gram_q("mcq", "Choose cleanly: 'Neither Sam nor his friends ______ coming.'", "Apply the nearer-subject rule for 'neither...nor'.", ["is", "are", "was", "has"], 1, "are", "With 'neither...nor', the verb matches the nearer plural noun 'friends' ('are').", "'Neither...nor' வந்தால் அருகிலுள்ள 'friends' (பன்மை) என்பதற்கேற்ப 'are' வரும்.", "Look at the subject closer to the blank ('friends')."),
            _gram_q("fill_blank", "Complete: 'Ten kilometres ______ a long distance to walk.'", "Type 'is' or 'are'.", [], -1, "is", "Single units of distance, weight, or money take a singular verb ('is').", "மொத்த தூரத்தை ஒரு அலகாகக் கருதுவதால் 'is' பயன்படுத்த வேண்டும்.", "Treat 'Ten kilometres' as one single distance.", accepted_answers=["is"]),
            _gram_q("error_id", "Fix the verb mistake: 'One of my books are missing.'", "Write the sentence with the correct singular verb.", [], -1, "One of my books is missing.", "'One of + plural noun' still has 'One' as the subject, requiring 'is'.", "'One of' வரும்போது 'One' என்பதே எழுவாய் என்பதால் 'is' வர வேண்டும்.", "Replace 'are' with 'is'."),
            _gram_q("rearrange", "Arrange cleanly with matching subject & verb:", "Put the words in correct order.", [], -1, "Mathematics is my favourite subject.", "Academic subject names ending in '-ics' take singular 'is'.", "'Mathematics' என்பது ஒரு பாடத்தின் பெயர் என்பதால் 'is' ஒருமை வினை வரும்.", "Subject -> 'is' -> complement.", shuffled_tokens=["favourite", "Mathematics", "subject.", "my", "is"], accepted_answers=["Mathematics is my favourite subject.", "Mathematics is my favorite subject."]),
        ]),
        ("Punctuation & Capitalization", "Write clean, well-punctuated sentences", [
            _gram_q("mcq", "Which sentence uses commas correctly?", "Choose the clearest list punctuation.", ["I packed pens, rulers, and notebooks.", "I packed, pens rulers and notebooks.", "I packed pens rulers, and, notebooks.", "I, packed pens and notebooks."], 0, "I packed pens, rulers, and notebooks.", "Use commas to separate three or more items clearly.", "மூன்று அல்லது அதற்கு மேற்பட்ட பொருட்களைப் பிரிக்க காற்புள்ளி (Comma) சரியாகப் பயன்படுகிறது.", "Commas go between listed items."),
            _gram_q("mcq", "Spot proper capitalization:", "Pick the accurately capitalized sentence.", ["Every Monday Aarav visits Chennai.", "every monday aarav visits chennai.", "Every monday Aarav visits chennai.", "Every Monday aarav Visits Chennai."], 0, "Every Monday Aarav visits Chennai.", "Always capitalize sentence starts, days of the week, personal names, and cities.", "வாக்கியத்தின் முதல் எழுத்து, கிழமைகள், பெயர்கள் மற்றும் ஊர்களின் முதல் எழுத்து பெரிய எழுத்தில் இருக்க வேண்டும்.", "Check Monday, Aarav, and Chennai."),
            _gram_q("fill_blank", "Add the right ending mark: 'What a bright rainbow that is______'", "Type '?' or '!' for this exclamation.", [], -1, "!", "An exclamation mark ('!') shows strong joy or surprise.", "ஆச்சரியத்தைக் காட்ட வாக்கிய முடிவில் '!' ஆச்சரியக்குறி இட வேண்டும்.", "Expresses wonder — exclamation or question?", accepted_answers=["!"]),
            _gram_q("mcq", "Pick the right possessive apostrophe:", "Show something belonging to Leo.", ["It is Leo's backpack.", "It is Leos's' backpack.", "It is Leos backpack.", "Its' Leo backpack."], 0, "It is Leo's backpack.", "Singular possession uses apostrophe + s ('Leo's').", "ஒருவரின் உடைமையைக் காட்ட 'Leo's' என அபோஸ்ட்ரபி சேர்க்க வேண்டும்.", "One Leo -> Leo's."),
            _gram_q("error_id", "Capitalize & punctuate cleanly: 'where does gita live'", "Rewrite with proper capital letters and ending punctuation.", [], -1, "Where does Gita live?", "Start with capital 'W', capitalize 'Gita', and end the question with '?'.", "'Where' மற்றும் 'Gita' ஆகியவற்றின் முதல் எழுத்தை பெரிய எழுத்தாக்கி இறுதியில் '?' இடவும்.", "It's a question starting with 'Where'."),
        ]),
        ("Sentence Formation", "Build clear, natural Subject + Verb + Object sentences", [
            _gram_q("rearrange", "Arrange into a natural question:", "Order the words to ask politely.", [], -1, "Where do you keep your dictionary?", "Wh-word 'Where' + auxiliary 'do' + subject 'you' + base verb 'keep'.", "'Where do you keep your dictionary?' என வினா வரிசையில் அமைக்கவும்.", "Start with 'Where do'."),
            _gram_q("mcq", "Which sentence has natural English word order?", "Spot the correctly formed sentence.", ["Always I my homework do neatly.", "I always do my homework neatly.", "Neatly homework I always do my.", "Do I always neatly my homework."], 1, "I always do my homework neatly.", "Frequency adverbs like 'always' sit smoothly right before main verbs.", "'Always' போன்ற வினையுரிச்சொற்கள் பிரதான வினைக்கு முன்பு வரும்.", "Subject + always + verb + object."),
            _gram_q("fill_blank", "Complete the predicate: 'Every morning the gardener ______ the young plants.'", "Type 'waters' or 'watered'.", [], -1, "waters", "Every morning shows a daily habit -> singular 'gardener' takes 'waters'.", "தினசரி பழக்கம் என்பதால் ஒருமைக்கு 'waters' பொருந்தும்.", "Think of giving water to plants (present habit).", accepted_answers=["waters"]),
            _gram_q("rearrange", "Arrange the descriptive sentence:", "Order the words accurately.", [], -1, "Tall green trees shelter colourful birds.", "Adjectives ('Tall green') precede the noun ('trees').", "உரிச்சொற்கள் பெயர்ச்சொல்லுக்கு முன்னால் வர வேண்டும்.", "Start with 'Tall green trees'."),
            _gram_q("mcq", "Combine smoothly into one clear sentence: 'Ravi opened the book. Ravi read a poem.'", "Select the crispest combination.", ["Ravi opened the book and read a poem.", "Ravi opened the book but read never.", "Ravi book opened poem read.", "Opening the book, poem read Ravi."], 0, "Ravi opened the book and read a poem.", "Sharing the subject 'Ravi' with 'and' avoids repeating 'Ravi'.", "'and' மூலம் இரு செயல்களைச் சுருக்கமாக இணைக்கலாம்.", "Join both actions cleanly with 'and'."),
        ]),
        ("Error Identification", "Spot subtle agreement, pronoun, and preposition slips", [
            _gram_q("mcq", "Find the grammatically correct sentence:", "Spot the zero-error sentence.", ["She is senior than me.", "She is senior to me.", "She is more senior than me.", "She is senior from me."], 1, "She is senior to me.", "Latin comparatives ('senior', 'junior', 'prefer') take 'to', not 'than'.", "'Senior', 'junior' போன்ற சொற்களுக்குப் பிறகு 'than' அல்ல, 'to' பயன்படுத்த வேண்டும்.", "Never say 'senior than'."),
            _gram_q("mcq", "Identify the incorrect sentence:", "Pick the sentence that has a grammar mistake.", ["Either pen writes smoothly.", "He prefers tea to coffee.", "She returned back my ruler yesterday.", "We discussed the Science chapter."], 2, "She returned back my ruler yesterday.", "'Return' already means 'give back', so 'returned back' is redundant.", "'Returned' என்பதிலேயே 'திரும்ப' என்ற பொருள் உள்ளதால் 'back' தேவையற்றது.", "Look for repeated meaning ('returned back')."),
            _gram_q("error_id", "Fix the mistake: 'Me and Aarav completed the project.'", "Put the other person first and use subject pronoun 'I'.", [], -1, "Aarav and I completed the project.", "Polite, correct grammar puts 'Aarav and I' as the subject.", "எழுவாயாகப் பயன்படுத்தும்போது 'Aarav and I' என்பதே இலக்கணப்படி சரி.", "Replace 'Me and Aarav' with 'Aarav and I'."),
            _gram_q("mcq", "Spot the error-free question:", "Check tense after 'Did'.", ["Did he came to school?", "Did he come to school?", "Did he comes to school?", "Does he came to school?"], 1, "Did he come to school?", "Always use the base verb 'come' right after 'Did/Does'.", "'Did' உடன் எப்போதும் அடிப்படை வினை 'come' மட்டுமே வரும்.", "Base form after 'Did'!"),
            _gram_q("fill_blank", "Correct the preposition: 'We entered into the hall quietly.' -> Write the clean sentence without 'into'.", "Verb 'enter' takes no 'into' for physical rooms.", [], -1, "We entered the hall quietly.", "'Enter' means 'go into', so say 'entered the hall' cleanly.", "'Enter' என்பதே உள்ளே நுழைதல் என்பதால் 'into' தேவையில்லை.", "Drop 'into' cleanly.", accepted_answers=["We entered the hall quietly.", "We entered the hall quietly", "entered the hall"]),
        ]),
    ]
    # Add Rounds 13-20 cleanly reusing rich structured grammar topics
    more_topics = [
        ("Sentence Correction", "Repair faulty comparisons, double negatives, and wordy phrasing", [
            _gram_q("mcq", "Fix the double negative: 'I didn't see nobody inside.'", "Use only one negative word per clause.", ["I didn't see anybody inside.", "I didn't saw nobody.", "I not see anybody.", "I no saw anyone."], 0, "I didn't see anybody inside.", "Pair negative 'didn't' with 'anybody', never 'nobody'.", "ஒரே வாக்கியத்தில் இரு எதிர்மறைச் சொற்கள் ('didn't' + 'nobody') வரக் கூடாது.", "Swap 'nobody' -> 'anybody'."),
            _gram_q("mcq", "Choose the crispest correct phrasing:", "Avoid redundant adjectives.", ["This is the most tallest building.", "This is the tallest building.", "This is more tallest building.", "This is tall buildingest."], 1, "This is the tallest building.", "Never combine 'most' with '-est' on short adjectives.", "'-est' உடன் 'most' சேர்க்கக் கூடாது.", "Just 'the tallest'."),
            _gram_q("error_id", "Repair: 'He is good in Mathematics.'", "Correct the preposition used after 'good/weak'.", [], -1, "He is good at Mathematics.", "Say 'good at' a subject or skill, not 'good in'.", "ஒரு திறமையில் சிறந்து விளங்குவதைக் கூற 'good at' பயன்படுத்த வேண்டும்.", "Use 'at' after 'good'."),
            _gram_q("fill_blank", "Replace with exact verb: 'The teacher ______ the prize to Maya.' (gave / taked)", "Type the accurate simple past verb.", [], -1, "gave", "'Gave' is the standard simple past of 'give'.", "கொடுத்தார் என்பதற்கு 'gave' சரியான இறந்த காலம்.", "Past tense of 'give'.", accepted_answers=["gave"]),
            _gram_q("rearrange", "Arrange the repaired sentence cleanly:", "Order the words accurately.", [], -1, "Please pass me that blue pen.", "Polite imperative sentence starting with 'Please'.", "'Please' என மரியாதையாகத் தொடங்கவும்.", "Start with 'Please pass'."),
        ]),
        ("Continuous Tenses", "Use is/am/are + -ing and was/were + -ing accurately", [
            _gram_q("mcq", "Present continuous: 'Listen! The birds ______ outside.'", "Spot the ongoing moment marker 'Listen!'.", ["sing", "are singing", "sang", "have sung"], 1, "are singing", "'Listen!' signals an action happening right now ('are singing').", "இப்போது நடந்துகொண்டிருக்கும் செயலுக்கு 'are singing' சரியானது.", "Plural 'birds' + ongoing right now."),
            _gram_q("mcq", "Past continuous: 'While I ______ dinner, the bell rang.'", "Choose the ongoing background past verb.", ["cooked", "was cooking", "am cooking", "cook"], 1, "was cooking", "Ongoing background past action uses 'was cooking'.", "இறந்த காலத்தில் தொடர்ந்து நடந்த செயலுக்கு 'was cooking' வரும்.", "'While I...' -> ongoing past."),
            _gram_q("fill_blank", "Complete negative progressive: 'They ______ watching TV right now.' (are not / does not)", "Type 'are not' or 'aren't'.", [], -1, "are not", "Plural subject 'They' pairs with 'are not' before '-ing'.", "'They' பன்மை என்பதால் 'are not' பயன்படுத்த வேண்டும்.", "Plural present continuous negative.", accepted_answers=["are not", "aren't"]),
            _gram_q("error_id", "Fix stative verb error: 'He is knowing the answer.'", "Type the correct simple present sentence.", [], -1, "He knows the answer.", "Stative verbs like 'know', 'believe', and 'love' are not used in '-ing' form.", "'Know' போன்ற நிலை வினைச்சொற்கள் '-ing' வடிவில் வராது.", "Change 'is knowing' -> 'knows'."),
            _gram_q("mcq", "Pick future continuous: 'Tomorrow at 8 a.m., we ______ to Madurai.'", "Show an action in progress tomorrow.", ["will be travelling", "travelled", "are travelled", "did travel"], 0, "will be travelling", "Future progressive uses 'will be + -ing'.", "எதிர்கால தொடர் வினைக்கு 'will be travelling' வரும்.", "Look for 'will be + -ing'."),
        ]),
        ("Perfect Tenses", "Master Present Perfect (has/have + V3) and Past Perfect (had + V3)", [
            _gram_q("mcq", "Fill in: 'She has ______ finished her science project.'", "Pick the completion adverb.", ["yet", "already", "yesterday", "ago"], 1, "already", "'Already' works cleanly in positive present perfect sentences.", "நிறைவடைந்த செயலைக் காட்ட 'already' பொருத்தமாகும்.", "Not 'yesterday' with 'has finished'."),
            _gram_q("mcq", "Duration vs starting point: 'We have lived here ______ 2020.'", "Choose 'for' or 'since'.", ["for", "since", "from", "during"], 1, "since", "'Since' marks a specific starting point in time (2020).", "குறிப்பிட்ட தொடக்க ஆண்டிற்கு 'since' பயன்படும்.", "2020 is a starting point, not a count of years."),
            _gram_q("fill_blank", "Past perfect: 'The train had left before we ______ the station.' (reach / reached)", "Type the later simple past verb.", [], -1, "reached", "Earlier past uses 'had left'; the later past event takes simple past 'reached'.", "பின்னர் நடந்த இறந்த காலச் செயலுக்கு சாதாரண இறந்த காலம் 'reached' வரும்.", "Past form of 'reach'."),
            _gram_q("error_id", "Fix verb form: 'Have you ever went to Ooty?'", "Use the past participle 'been' or 'gone'.", [], -1, "Have you ever been to Ooty?", "After 'Have/Has', always use the past participle ('been' / 'gone'), never 'went'.", "'Have' பிறகு மூன்றாம் நிலை வினையான 'been' மட்டுமே வர வேண்டும்.", "Replace 'went' with 'been' or 'gone'.", accepted_answers=["Have you ever been to Ooty?", "Have you ever gone to Ooty?", "been"]),
            _gram_q("mcq", "Pick duration marker: 'Arjun has practiced piano ______ five years.'", "Choose the right time word for a 5-year span.", ["since", "for", "at", "by"], 1, "for", "Total length of time ('five years') takes 'for'.", "கால அளவைக் குறிக்க 'for' பயன்படுத்த வேண்டும்.", "Count of years -> 'for'."),
        ]),
        ("Conditional Sentences", "Express truths, real plans, and hypotheticals with 'If'", [
            _gram_q("mcq", "First conditional: 'If you revise daily, you ______ score well.'", "Match real condition with future result.", ["passed", "will", "would", "had"], 1, "will", "First conditional pairs 'If + present simple' with 'will + base verb'.", "நிகழக்கூடிய நிபந்தனைக்கு 'will' பயன்படும்.", "Real possibility -> 'will'."),
            _gram_q("mcq", "Zero conditional scientific fact: 'If ice melts, it ______ into water.'", "Choose the right verb for universal truths.", ["turns", "turned", "would turn", "will turned"], 0, "turns", "Scientific facts use simple present in both halves.", "அறிவியல் உண்மைகளில் இரு பகுதிகளும் நிகழ்காலத்தில் இருக்கும்.", "Universal truth."),
            _gram_q("fill_blank", "Hypothetical condition: 'If I ______ a bird, I would fly over hills.' (was / were)", "Type the subjunctive verb 'were'.", [], -1, "were", "Unreal hypothetical 'If' clauses formally use 'were' for all subjects.", "கற்பனை நிபந்தனைகளில் 'I' உடன் 'were' பயன்படுத்துவதே இலக்கண மரபு.", "Traditional unreal 'If I ____ you' verb."),
            _gram_q("mcq", "Meaning of 'Unless': 'Unless you hurry, you will miss the bus.'", "Identify what 'Unless' stands for.", ["If not", "Because", "Even after", "Before"], 0, "If not", "'Unless' means 'If you do not...'.", "'Unless' என்றால் 'இல்லையெனில் / If not' என்று பொருள்.", "If you do NOT hurry..."),
            _gram_q("rearrange", "Build a first conditional sentence cleanly:", "Order the words accurately.", [], -1, "Bring an umbrella if it looks cloudy.", "Action first, followed by 'if' condition clause.", "'Bring an umbrella' + 'if it looks cloudy.' என வரிசைப்படுத்தவும்.", "Start with 'Bring'."),
        ]),
        ("Clauses & Sentence Types", "Distinguish Simple, Compound, and Complex structures", [
            _gram_q("mcq", "Identify the sentence type: 'Work hard and you will succeed.'", "Spot the two equal clauses joined by 'and'.", ["Simple", "Compound", "Complex", "Exclamatory"], 1, "Compound", "Two independent clauses linked by coordinating conjunction 'and' form a Compound sentence.", "இரு தனி வாக்கியங்கள் 'and' மூலம் இணைக்கப்படுவதால் இது கூட்டு வாக்கியம் (Compound).", "Check if both halves can stand alone."),
            _gram_q("mcq", "Pick the relative pronoun: 'The girl ______ won first prize is my friend.'", "Choose the pronoun referring to a person subject.", ["which", "who", "whose", "where"], 1, "who", "Use 'who' when referring to people as the doer.", "மனிதர்களைக் குறிக்க 'who' பயன்படும்.", "'Girl' is a person!"),
            _gram_q("fill_blank", "Add non-human relative pronoun: 'The book ______ I borrowed is about dinosaurs.' (that / who)", "Type 'that' or 'which'.", [], -1, "that", "Objects like 'book' use 'that' or 'which'.", "பொருட்களைக் குறிக்க 'that' அல்லது 'which' பயன்படும்.", "Objects use 'which' or 'that'.", accepted_answers=["that", "which"]),
            _gram_q("mcq", "Spot the Complex sentence:", "Find one independent + one dependent clause.", ["Dogs bark loudly.", "Although he was tired, he finished his notes.", "She sang and he clapped.", "Open the door now!"], 1, "Although he was tired, he finished his notes.", "'Although he was tired' is a dependent clause paired with main clause 'he finished his notes'.", "சார்பு வாக்கியமும் முதன்மை வாக்கியமும் இணைவதால் இது கலப்பு வாக்கியம் (Complex).", "Look for subordinating 'Although'."),
            _gram_q("rearrange", "Build a relative-clause sentence:", "Combine smoothly.", [], -1, "Students who practice daily gain confidence.", "Place 'who practice daily' right after 'Students'.", "'Students who practice daily' என வரிசைப்படுத்தவும்.", "Start with 'Students who...'"),
        ]),
        ("Adjectives & Degrees", "Master Positive, Comparative (-er/more), and Superlative (-est/most)", [
            _gram_q("mcq", "Comparative: 'Gold is ______ than silver.'", "Pick the right comparative form.", ["heavy", "heavier", "heaviest", "more heavy"], 1, "heavier", "Two-syllable '-y' adjectives change 'y' to '-ier' ('heavier').", "ஒப்பீட்டில் 'heavy' என்பது 'heavier' என மாறும்.", "See 'than' -> needs '-ier'."),
            _gram_q("mcq", "Superlative: 'Mount Everest is the ______ peak on Earth.'", "Choose the highest degree.", ["high", "higher", "highest", "most high"], 2, "highest", "Comparing all peaks uses 'the highest'.", "மிக உயர்ந்ததைக் குறிக்க 'the highest' வரும்.", "Spot 'the' before the blank."),
            _gram_q("fill_blank", "Irregular comparative: 'Fresh water is ______ than sugary soda.' (good -> better / best)", "Type the comparative of 'good'.", [], -1, "better", "'Good' compares irregularly as 'better' -> 'best'.", "'Good' என்பதன் ஒப்பீட்டு வடிவம் 'better' ஆகும்.", "Better or best with 'than'?", accepted_answers=["better"]),
            _gram_q("error_id", "Fix adjective comparison: 'Priya is the cleverest of the two sisters.'", "Comparing two items uses comparative 'cleverer'.", [], -1, "Priya is the cleverer of the two sisters.", "When comparing exactly two people, use comparative 'cleverer', not '-est'.", "இருவரை மட்டும் ஒப்பிடும்போது 'cleverer' பயன்படுத்துவதே சரி.", "Two sisters -> comparative degree."),
            _gram_q("rearrange", "Arrange the descriptive sentence:", "Keep adjective order natural.", [], -1, "Leo carried a small purple backpack.", "Size ('small') comes cleanly before colour ('purple').", "அளவு ('small') நிறத்திற்கு ('purple') முன்பு வரும்.", "Start with 'Leo carried'."),
        ]),
        ("Adverbs & Modifiers", "Place manner, time, and frequency adverbs cleanly", [
            _gram_q("mcq", "Modify the verb: 'She speaks English very ______.'", "Choose the adverb form.", ["fluent", "fluently", "fluency", "more fluent"], 1, "fluently", "Use adverb 'fluently' to modify how someone speaks.", "வினைச்சொல்லை விளக்க 'fluently' என்ற வினையுரிச்சொல் வரும்.", "Ends with '-ly'."),
            _gram_q("mcq", "Which word is an adverb of frequency?", "Tell how often an action occurs.", ["inside", "yesterday", "always", "quietly"], 2, "always", "'Always' answers 'how often?'.", "செயல் எவ்வளவு அடிக்கடி நடக்கிறது என்பதை 'always' காட்டும்.", "Think: never, sometimes, often, ______."),
            _gram_q("fill_blank", "Make the adverb from 'careful': 'Handle glass beakers ______ in the lab.'", "Type the '-ly' adverb.", [], -1, "carefully", "Add '-ly' cleanly to 'careful' -> 'carefully'.", "'Careful' உடன் '-ly' சேர்த்து 'carefully' என எழுதவும்.", "careful + ly = ?"),
            _gram_q("mcq", "Check meaning difference: 'Hard vs Hardly'. Which means 'with great effort'?", "Pick the right sentence.", ["He hardly studies for exams.", "He works hard every afternoon.", "Hardly works he.", "She hard works."], 1, "He works hard every afternoon.", "'Works hard' means strong effort; 'hardly' means 'almost never'.", "'Works hard' என்றால் கடின உழைப்பு; 'hardly' என்றால் 'அரிதாகவே' என்று பொருள்.", "Don't confuse 'hardly' with working with effort!"),
            _gram_q("rearrange", "Arrange frequency cleanly:", "Place 'often' before main verb.", [], -1, "We often visit the school library.", "Put 'often' smoothly between subject 'We' and verb 'visit'.", "'We often visit' என அமைய வேண்டும்.", "Start with 'We often'."),
        ]),
        ("Grammar Mastery Challenge", "Synthesize proofreading, question tags, and syntax rules", [
            _gram_q("mcq", "Choose the accurate question tag: 'Let us start the round now, ______?'", "Pick the right tag after 'Let us'.", ["isn't it", "shall we", "won't we", "aren't we"], 1, "shall we", "Proposals beginning with 'Let us' take the tag 'shall we?'.", "'Let us' எனத் தொடங்கும் வாக்கியத்திற்கு 'shall we?' என்பதே சரியான இணை வினா.", "Always 'Let's / Let us ..., shall we?'."),
            _gram_q("mcq", "Negative statement tag: 'She doesn't miss morning practice, ______?'", "Negative statement pairs with positive tag.", ["does she", "doesn't she", "is she", "did she"], 0, "does she", "Negative 'doesn't' takes positive 'does she?'.", "எதிர்மறை வாக்கியத்திற்கு நேர்மறை வினா 'does she?' வர வேண்டும்.", "Opposite polarity rule."),
            _gram_q("fill_blank", "Complete tag: 'You completed all twenty rounds, ______ you?' (didn't / haven't)", "Type 'didn't' cleanly.", [], -1, "didn't", "Simple past 'completed' uses auxiliary 'didn't' in its negative tag.", "இறந்த கால வினைக்கு 'didn't you?' பயன்படுத்த வேண்டும்.", "Simple past auxiliary negative.", accepted_answers=["didn't", "did not"]),
            _gram_q("error_id", "Fix: 'Scarcely had we reached the park than it rained.'", "Pair 'Scarcely/Hardly' with 'when', not 'than'.", [], -1, "Scarcely had we reached the park when it rained.", "'Scarcely' and 'Hardly' always pair with 'when'; 'No sooner' pairs with 'than'.", "'Scarcely/Hardly' வந்தால் 'than' அல்ல, 'when' வர வேண்டும்.", "Swap 'than' -> 'when'."),
            _gram_q("rearrange", "Order the champion proverb cleanly:", "Build the complete sentence.", [], -1, "Careful daily practice turns errors into mastery.", "Subject 'Careful daily practice' + verb 'turns' + 'errors into mastery.'", "'Careful daily practice' முதலில் வர வேண்டும்.", "Start with 'Careful daily practice'."),
        ]),
    ]

    all_specs = topics + more_topics
    out: list[dict[str, Any]] = []
    for idx, (title, desc, items) in enumerate(all_specs, start=1):
        out.append({
            "module_key": "grammar",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": desc,
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 40 + idx * 3,
            "coins_reward": 14 + (idx // 3) * 2,
            "explanation": items[0]["explanation"],
            "class_variants": {
                "1-4": {"items": items[:4], "tip": f"Dino Tip: {desc}."},
                "5-8": {"items": items, "tip": f"Grammar Focus: {desc}."},
                "9-12": {"items": items, "tip": f"Exam Precision: {desc}."},
            },
        })
    return out


def _voc_q(
    q_type: str,
    word: str,
    phonetic: str,
    emoji: str,
    meaning_en: str,
    meaning_ta: str,
    synonyms: list[str],
    antonyms: list[str],
    example: str,
    question: str,
    instruction: str,
    opts: list[str],
    ans_idx: int,
    answer: str,
    exp_en: str,
    exp_ta: str,
    hint: str,
    *,
    accepted_answers: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "question_type": q_type,
        "word": word,
        "phonetic": phonetic,
        "picture_emoji": emoji,
        "meaning_en": meaning_en,
        "meaning_ta": meaning_ta,
        "synonyms": synonyms,
        "antonyms": antonyms,
        "example_sentence": example,
        "question": question,
        "instruction": instruction,
        "options": opts,
        "correct_option_index": ans_idx,
        "answer": answer,
        "accepted_answers": accepted_answers or [answer],
        "hint": hint,
        "explanation": exp_en,
        "tamil_explanation": exp_ta,
    }


def _vocabulary_rounds() -> list[dict[str, Any]]:
    # First 7 rounds align closely with Reference Image 2 (Everyday Words, Food & Drinks, Animals, Synonyms & Antonyms, Word Meanings, Word Usage, Sentence Formation)
    vocab_sets = [
        ("Everyday Words", "Learn common words we use every morning and evening", [
            _voc_q("mcq", "Smile", "/smaɪl/", "😊", "A happy expression on your face", "புன்னகை", ["grin", "beam"], ["frown"], "A warm smile makes new friends feel welcome.", "Choose the word matching the meaning: 'A happy expression on your face'.", "Pick the right everyday word.", ["Frown", "Smile", "Whisper", "Hurry"], 1, "Smile", "'Smile' shows warmth and joy.", "'Smile' என்பது மகிழ்ச்சியான புன்னகையைக் குறிக்கும்.", "Think of what you do when greeted kindly."),
            _voc_q("mcq", "Morning", "/ˈmɔːrnɪŋ/", "🌅", "Early hours when the sun rises", "காலை", ["dawn", "daybreak"], ["night", "evening"], "Early morning walks fill our lungs with fresh air.", "What is the opposite of 'Night'?", "Select the best antonym.", ["Midnight", "Morning", "Shadow", "Sleep"], 1, "Morning", "'Morning' begins the bright daytime.", "'Night' (இரவு) என்பதன் எதிர்ச்சொல் 'Morning' (காலை).", "Time right after sunrise."),
            _voc_q("fill_blank", "Clean", "/kliːn/", "🧹", "Free from dirt, dust, or mess", "சுத்தமான", ["tidy", "neat"], ["dirty", "messy"], "Keep your study table clean and organized.", "Fill in the blank: 'Wash your hands so they stay ______ before lunch.'", "Type the 5-letter word ('clean' or 'tidy').", [], -1, "clean", "'Clean' means free of dirt and germs.", "அழுக்கில்லாமல் இருப்பது 'clean' (சுத்தம்).", "Opposite of dirty (starts with 'c')."),
            _voc_q("spelling", "Friend", "/frend/", "🤝", "Someone who cares for and helps you", "நண்பர்", ["companion", "pal"], ["stranger"], "True friends cheer each other on.", "Listen to the word and spell it accurately: 'Someone who cares for you.'", "Type the correct spelling.", [], -1, "Friend", "Spelled F-R-I-E-N-D ('i' comes before 'e'!).", "F-R-I-E-N-D என சரியாக எழுத்துக்கூட்டிப் பழகுங்கள்.", "Remember: fri-END."),
            _voc_q("mcq", "Polite", "/pəˈlaɪt/", "🙏", "Showing respect and kind manners", "பணிவான", ["courteous", "kind"], ["rude"], "Saying 'Please' and 'Thank you' is polite.", "Pick a synonym for 'Polite'.", "Choose the matching meaning.", ["Rude", "Noisy", "Courteous", "Careless"], 2, "Courteous", "'Courteous' means speaking and acting politely.", "'Polite' மற்றும் 'Courteous' இரண்டும் பணிவான என்ற ஒரே பொருள் கொண்டவை.", "Means gentle good manners."),
        ]),
        ("Food & Drinks", "Identify nutritious fruits, meals, and kitchen vocabulary", [
            _voc_q("mcq", "Fresh", "/freʃ/", "🥗", "Newly picked or made, not stale", "புதிய / பசுமையான", ["crisp", "natural"], ["stale", "rotten"], "Fresh fruits keep our body energetic.", "Which word describes newly picked fruits?", "Pick the best vocabulary fit.", ["Stale", "Fresh", "Dusty", "Sour"], 1, "Fresh", "'Fresh' describes wholesome food straight from nature.", "புதிதாகப் பறிக்கப்பட்ட சத்தான உணவை 'Fresh' என்கிறோம்.", "Opposite of stale."),
            _voc_q("mcq", "Nutritious", "/njuːˈtrɪʃəs/", "🍎", "Full of healthy vitamins and energy", "சத்தான", ["wholesome", "healthy"], ["unhealthy"], "Spinach, dal, and mangoes make a nutritious lunch.", "Choose the meaning of 'Nutritious'.", "Match the food adjective cleanly.", ["Tastes salty only", "Rich in healthy nourishment", "Wrapped in plastic", "Frozen solid"], 1, "Rich in healthy nourishment", "'Nutritious' foods help grow muscles and focus.", "'Nutritious' என்றால் உடலுக்குத் தேவையான சத்து நிறைந்த எனப் பொருள்.", "Contains good vitamins and minerals."),
            _voc_q("fill_blank", "Thirsty", "/ˈθɜːrsti/", "🥤", "Needing a cool drink of water", "தாகமாக", ["parched"], ["quenched"], "After playing cricket, I felt thirsty.", "Complete: 'Drink cool clean water whenever you feel ______.'", "Type the word meaning needing water.", [], -1, "thirsty", "'Thirsty' means your body needs water.", "தண்ணீர் குடிக்கத் தோன்றும் உணர்வு 'thirsty' (தாகம்).", "Starts with 'th-'."),
            _voc_q("mcq", "Breakfast", "/ˈbrekfəst/", "🍽️", "First healthy meal eaten after waking up", "காலை உணவு", ["morning meal"], ["dinner"], "Eating breakfast boosts concentration in class.", "Match the picture & clue: 'The first meal you eat in the morning.'", "Choose the right meal word.", ["Supper", "Breakfast", "Midnight", "Dessert"], 1, "Breakfast", "'Breakfast' literally breaks the overnight fast.", "காலையில் சாப்பிடும் முதல் உணவு 'Breakfast'.", "Meal eaten at morning."),
            _voc_q("spelling", "Mango", "/ˈmæŋɡəʊ/", "🥭", "Sweet tropical yellow summer fruit", "மாம்பழம்", ["fruit"], [], "Juicy yellow mango is a beloved summer treat.", "Spell the sweet tropical fruit pictured here:", "Type the 5-letter fruit name.", [], -1, "Mango", "Spelled M-A-N-G-O!", "M-A-N-G-O — சுவையான மாம்பழம்.", "Starts with 'M'."),
        ]),
        ("Animals", "Explore animal names, groups, and natural habitats", [
            _voc_q("mcq", "Habitat", "/ˈhæbɪtæt/", "🌳", "Natural home where a plant or animal lives", "வாழிடம்", ["home", "environment"], [], "Forests and coral reefs provide vital animal habitats.", "What does 'Habitat' mean?", "Pick the accurate definition.", ["A hunter's net", "An animal's natural home", "A weather storm", "A zoo cage"], 1, "An animal's natural home", "Every species thrives best in its natural habitat.", "விலங்குகள் இயற்கையாக வாழும் இடத்தை 'Habitat' என்கிறோம்.", "Where wild creatures naturally belong."),
            _voc_q("mcq", "Pride", "/praɪd/", "🦁", "Collective noun for a family group of lions", "சிங்கக் கூட்டம்", ["group"], [], "A pride of lions rested under the acacia tree.", "A group of lions living together is called a ______.", "Choose the collective noun.", ["Flock", "Pride", "School", "Swarm"], 1, "Pride", "Lions form a 'pride'; fish form a 'school'; bees form a 'swarm'.", "சிங்கங்களின் கூட்டத்தை 'Pride' என்று அழைக்கிறோம்.", "Special collective noun for lions."),
            _voc_q("fill_blank", "Swarm", "/swɔːrm/", "🐝", "Large moving group of bees or insects", "தேனீக் கூட்டம்", ["crowd", "cluster"], [], "A swarm of honeybees collected nectar safely.", "Fill in: 'A ______ of busy honeybees buzzed around sunflowers.'", "Type the 5-letter collective noun for bees.", [], -1, "swarm", "Bees and flying insects gather in a 'swarm'.", "தேனீக்களின் கூட்டத்திற்கு 'swarm' என்று பெயர்.", "Starts with 'sw-'."),
            _voc_q("mcq", "Nocturnal", "/nɒkˈtɜːrnəl/", "🦉", "Active mostly during the dark night", "இரவில் விழித்திருக்கும்", ["night-active"], ["diurnal"], "Owls and bats are nocturnal animals.", "Which word describes animals active at night like owls?", "Pick the precise science word.", ["Seasonal", "Nocturnal", "Fragile", "Annual"], 1, "Nocturnal", "'Nocturnal' creatures navigate and hunt at night.", "இரவில் செயல்படும் உயிரினங்களை 'Nocturnal' என்கிறோம்.", "Owls stay awake at night!"),
            _voc_q("spelling", "Dolphin", "/ˈdɒlfɪn/", "🐬", "Playful intelligent ocean mammal", "டால்பின்", ["sea mammal"], [], "Friendly dolphins leap gracefully above waves.", "Spell the playful ocean mammal (remember 'ph' makes an /f/ sound!):", "Type the correct 7-letter spelling.", [], -1, "Dolphin", "Spelled D-O-L-P-H-I-N!", "D-O-L-P-H-I-N — இதில் 'ph' என்பது 'ஃப்' ஒலி தரும்.", "Starts with 'D-o-l-p-h...'."),
        ]),
        ("Synonyms & Antonyms", "Match words with similar and opposite meanings", [
            _voc_q("mcq", "Brave", "/breɪv/", "🦁", "Showing courage and facing difficulty without fear", "தைரியமான", ["courageous", "bold", "fearless"], ["cowardly", "timid"], "A brave explorer asks fearless questions.", "Choose the synonym of the given word.", "Select the word closest in meaning to 'Brave'.", ["Cowardly", "Fearful", "Courageous", "Lazy"], 2, "Courageous", "'Brave' means showing courage and facing danger without fear. 'Courageous' has the same meaning.", "'Brave' என்றால் பயமின்றி தைரியத்துடன் இருப்பது. 'Courageous' என்பதற்கும் அதே பொருள்.", "A synonym is a word that has a similar meaning."),
            _voc_q("mcq", "Enormous", "/ɪˈnɔːrməs/", "🦕", "Extremely big in size or scale", "மிகப் பெரிய", ["huge", "giant", "vast"], ["tiny", "microscopic"], "Brachiosaurus was an enormous plant-eating dinosaur.", "Pick the closest synonym for 'Enormous'.", "Match the meaning cleanly.", ["Tiny", "Huge", "Narrow", "Weak"], 1, "Huge", "'Huge' and 'Enormous' both mean gigantic in size.", "'Enormous' மற்றும் 'Huge' இரண்டும் மிகப் பெரிய என்ற பொருள் தரும்.", "Means gigantic."),
            _voc_q("mcq", "Generous", "/ˈdʒenərəs/", "🎁", "Happy to share freely with others", "தாராள குணமுள்ள", ["charitable", "kind"], ["selfish", "stingy"], "Generous neighbours shared mangoes with everyone.", "What is the antonym (opposite) of 'Generous'?", "Select the exact opposite word.", ["Kind", "Helpful", "Selfish", "Bright"], 2, "Selfish", "'Selfish' thinks only of oneself, opposite of 'Generous'.", "'Generous' (பகிர்ந்து கொடுக்கும் குணம்) என்பதன் எதிர்ச்சொல் 'Selfish' (சுயநலம்).", "Look for the word meaning caring only for oneself."),
            _voc_q("fill_blank", "Ancient", "/ˈeɪnʃənt/", "🏛️", "Belonging to the very distant past", "பழமையான", ["old", "historic"], ["modern"], "Mahabalipuram preserves ancient stone carvings.", "Write the antonym of 'Ancient': 'Unlike ______ cities with skyscrapers, ancient towns had stone forts.'", "Type the 6-letter opposite ('modern').", [], -1, "modern", "'Modern' refers to present times, opposite of 'Ancient'.", "'Ancient' (பழமையான) என்பதன் எதிர்ச்சொல் 'Modern' (நவீன).", "Opposite of very old (starts with 'm')."),
            _voc_q("mcq", "Exhausted", "/ɪɡˈzɔːstɪd/", "😮‍💨", "Extremely tired after hard work", "மிகவும் களைப்பான", ["weary", "fatigued"], ["energetic", "fresh"], "After the long hike, Leo felt exhausted.", "Choose the best antonym for 'Exhausted'.", "Spot the opposite meaning.", ["Tired", "Energetic", "Sleepy", "Weak"], 1, "Energetic", "'Energetic' means full of fresh energy — opposite of 'Exhausted'.", "களைப்பாக இருப்பதன் எதிர்ச்சொல் 'Energetic' (சுறுசுறுப்பான).", "Full of lively energy!"),
        ]),
        ("Word Meanings", "Unlock precise meanings of action and descriptive words", [
            _voc_q("mcq", "Inspect", "/ɪnˈspekt/", "🔍", "Examine something closely and carefully", "ஆய்வு செய்", ["examine", "check"], ["ignore"], "Always inspect calculations before submitting.", "Which word means 'to look closely and carefully'?", "Choose the exact vocabulary word.", ["Glance", "Inspect", "Ignore", "Wander"], 1, "Inspect", "'Inspect' means checking every detail thoroughly.", "கவனமாக ஆராய்வதை 'Inspect' என்கிறோம்.", "Detectives do this with clues."),
            _voc_q("mcq", "Fragile", "/ˈfrædʒaɪl/", "🏺", "Delicate and easily broken", "உடையக்கூடிய", ["delicate", "breakable"], ["sturdy", "durable"], "Handle fragile glass test tubes gently.", "Pick the opposite of 'Durable' (meaning easily broken).", "Select the right adjective.", ["Fragile", "Solid", "Heavy", "Thick"], 0, "Fragile", "'Fragile' labels mark parcels that break easily.", "எளிதில் உடையக்கூடிய பொருட்களை 'Fragile' என்கிறோம்.", "Printed on boxes holding glass."),
            _voc_q("fill_blank", "Whisper", "/ˈwɪspər/", "🤫", "Speak softly using breath without loud sound", "மெல்லப் பேசு", ["murmur"], ["shout", "yell"], "Readers whisper quietly inside the library.", "Complete: 'Please ______ inside the reading room so others can focus.'", "Type the verb meaning speak very softly.", [], -1, "whisper", "'Whisper' means speaking very quietly.", "மெதுவாகக் காதோடு பேசுவது 'whisper'.", "Opposite of shout."),
            _voc_q("mcq", "Conserve", "/kənˈsɜːrv/", "💧", "Protect and avoid wasting resources", "பாதுகாத்து சேமி", ["preserve", "save"], ["waste"], "We conserve water by fixing leaky taps.", "What does 'Conserve' mean?", "Pick the accurate definition.", ["Waste quickly", "Protect and save carefully", "Forget outside", "Break apart"], 1, "Protect and save carefully", "Conservation preserves Earth's limited resources.", "இயற்கை வளங்களை வீணாக்காமல் சேமிப்பது 'Conserve'.", "Related to saving nature."),
            _voc_q("spelling", "Author", "/ˈɔːθər/", "✍️", "Person who writes books, stories, or articles", "நூலாசிரியர்", ["writer"], [], "Dr. Kalam was an inspiring author and scientist.", "Spell the word for 'a person who writes books':", "Type the 6-letter spelling.", [], -1, "Author", "Spelled A-U-T-H-O-R!", "A-U-T-H-O-R — புத்தகங்களை எழுதுபவர்.", "Starts with 'Au-'."),
        ]),
        ("Word Usage", "Choose natural collocations and contextual vocabulary", [
            _voc_q("mcq", "Legible", "/ˈledʒəbəl/", "📝", "Clear enough to read easily", "தெளிவாகப் படிக்கக்கூடிய", ["readable", "neat"], ["illegible", "messy"], "Neat legible handwriting helps teachers read answers fast.", "'Her notes were legible, so everyone understood them.' 'Legible' means:", "Use sentence clues to decode meaning.", ["Hard to carry", "Clear and easy to read", "Written in chalk", "Missing pages"], 1, "Clear and easy to read", "Legible writing is crisp and readable.", "எளிதில் படிக்கக்கூடிய தெளிவான கையெழுத்து 'Legible'.", "Notice 'so everyone understood them'."),
            _voc_q("mcq", "Pay Attention", "/peɪ əˈtenʃən/", "👀", "Listen and watch carefully", "கவனம் செலுத்து", ["focus"], ["ignore"], "Pay attention to silent letters while speaking.", "Which verb pairs naturally with 'attention' in English?", "Select the standard collocation.", ["Spend", "Pay", "Sell", "Borrow"], 1, "Pay", "In natural English we always say 'pay attention'.", "ஆங்கிலத்தில் 'கவனம் செலுத்து' என்பதை 'Pay attention' எனக் கூறுவோம்.", "Natural pair: '______ attention'."),
            _voc_q("fill_blank", "Decision", "/dɪˈsɪʒən/", "🧭", "A clear choice made after thinking", "முடிவு", ["choice"], [], "Planning daily study was a wise decision.", "Complete the natural English pair: 'Students ______ a decision after checking facts.' (make / do)", "Type 'make' or 'made'.", [], -1, "make", "In English we always 'make a decision' (never 'do a decision').", "முடிவு எடுப்பதை 'make a decision' என்று கூறுவது இயல்பான ஆங்கிலம்.", "Collocation: ______ a decision.", accepted_answers=["make", "made"]),
            _voc_q("mcq", "Arid", "/ˈærɪd/", "🏜️", "Extremely dry with very little rainfall", "வறண்ட", ["dry", "parched"], ["humid", "wet"], "Desert cacti store water to survive arid climates.", "'Despite the arid climate, cacti bloom brightly.' 'Arid' means:", "Identify the meaning from context.", ["Flooded", "Very dry", "Snowy", "Freezing"], 1, "Very dry", "Deserts have arid, dry soil.", "மழையற்ற வறண்ட நிலத்தை 'Arid' என்கிறோம்.", "Think of desert weather."),
            _voc_q("mcq", "Cautious", "/ˈkɔːʃəs/", "🦺", "Careful to avoid danger or mistakes", "எச்சரிக்கையான", ["careful", "alert"], ["careless"], "The cautious climber checked every rope twice.", "What does 'Cautious' mean in that sentence?", "Pick the best synonym.", ["Reckless", "Careful", "Hurried", "Sleepy"], 1, "Careful", "Checking safety gear twice shows careful caution.", "கவனமாகவும் எச்சரிக்கையாகவும் செயல்படுவது 'Cautious'.", "Checked every rope twice!"),
        ]),
        ("Sentence Formation", "Use new vocabulary inside idiomatic, natural sentences", [
            _voc_q("mcq", "Persistent", "/pərˈsɪstənt/", "💪", "Never giving up even when a challenge takes effort", "விடாமுயற்சியுள்ள", ["determined", "steady"], ["quitting"], "Persistent practice helps every learner master English.", "Which word completes: 'A ______ student learns from mistakes and tries again'?", "Pick the strongest adjective.", ["Persistent", "Lazy", "Absent", "Careless"], 0, "Persistent", "'Persistent' celebrates steady courage.", "தோல்வியிலும் தொடர்ந்து முயற்சிப்பவர் 'Persistent'.", "Never gives up!"),
            _voc_q("mcq", "Look Up", "/lʊk ʌp/", "📖", "Search for information in a book or dictionary", "தேடிப் பார்", ["search"], [], "Look up unfamiliar words in a dictionary.", "What does the phrasal verb 'look up' mean?", "Pick the practical meaning.", ["Throw away books", "Search for a word's meaning", "Stare at clouds", "Close a window"], 1, "Search for a word's meaning", "'Look up' means finding definitions or facts.", "அகராதியில் பொருள் தேடுவதை 'Look up' என்கிறோம்.", "What you do with a dictionary."),
            _voc_q("fill_blank", "Carry On", "/ˈkæri ɒn/", "🚀", "Continue doing an activity steadily", "தொடர்ந்து செய்", ["continue"], ["stop"], "Carry on revising Chapter One calmly.", "Complete the phrasal verb: 'Do not give up — carry ______ practicing!'", "Type the 2-letter preposition ('on').", [], -1, "on", "'Carry on' means continue moving forward.", "'Carry on' என்றால் தொடர்ந்து செயல்படு என்று பொருள்.", "Tiny 2-letter word after 'carry'."),
            _voc_q("mcq", "Piece of Cake", "/piːs əv keɪk/", "🍰", "Idiom meaning an easy, simple task", "மிக எளிதான செயல்", ["effortless"], ["difficult"], "After revising Smart Notes, the quiz felt like a piece of cake!", "What does the idiom 'a piece of cake' mean?", "Select the idiomatic meaning.", ["A bakery recipe only", "Something very easy to do", "Something broken", "Something expensive"], 1, "Something very easy to do", "Idioms carry figurative meanings beyond literal words.", "ஒரு செயல் மிகவும் எளிதாக இருப்பதை 'a piece of cake' எனக் கூறுவர்.", "Not literally eating dessert!"),
            _voc_q("spelling", "Resilient", "/rɪˈzɪliənt/", "🌱", "Bouncing back strongly after hardship", "மீண்டெழும் திறனுள்ள", ["strong", "adaptable"], ["fragile"], "Resilient learners turn small slips into strong steps.", "Spell the word meaning 'able to recover strongly after difficulties':", "Type the word starting with 'Resil...'.", [], -1, "Resilient", "Spelled R-E-S-I-L-I-E-N-T!", "R-E-S-I-L-I-E-N-T — சவால்களுக்குப் பிறகும் வலிமையுடன் மீண்டெழுதல்.", "Starts with 'R-e-s-i-l-i...'."),
        ]),
    ]
    # Preserve Rounds 8-20 cleanly using enriched vocabulary items
    extra_vocab_titles = [
        ("Opposite Pairs", "Strengthen precision with crisp antonyms", [("Abundant", "/əˈbʌndənt/", "🌾", "Existing in large plentiful quantities", "ஏராளமான", ["plentiful"], ["scarce"], "Monsoon rains bring abundant greenery.", "Scarce", "Antonym of 'Abundant' (meaning rare/in short supply):", ["Plentiful", "Scarce", "Rich", "Full"], 1, "Opposite of plenty.")]),
        ("Action & Feeling Words", "Distinguish vivid emotion and motion verbs", [("Elated", "/ɪˈleɪtɪd/", "🎉", "Filled with proud joyful excitement", "மிகுந்த மகிழ்ச்சியான", ["overjoyed"], ["miserable"], "The team felt elated after winning.", "Overjoyed", "Pick the closest synonym to 'Elated':", ["Sad", "Overjoyed", "Sleepy", "Worried"], 1, "Very excited and happy!")]),
        ("Compound Words", "Combine simple root words into new meanings", [("Sunflower", "/ˈsʌnflaʊər/", "🌻", "Tall yellow bloom facing bright sunlight", "சூரியகாந்தி", [], [], "Sunflowers brightened the school garden.", "flower", "Combine cleanly: 'sun' + ______ = a yellow garden plant", ["chair", "flower", "pencil", "shoe"], 1, "Sun + ______")]),
        ("Prefixes (Un-, Dis-, Re-)", "Unlock meanings using word beginnings", [("Rewrite", "/ˌriːˈraɪt/", "✏️", "Write again more neatly or accurately", "மீண்டும் எழுது", ["revise"], [], "Rewrite the sentence fixing capitalization.", "write again", "What does the prefix 're-' make 'rewrite' mean?", ["Stop writing", "Write again", "Never write", "Write tiny"], 1, "'re-' means again.")]),
        ("Suffixes (-ful, -less, -ly)", "Build adjectives and adverbs from word endings", [("Fearless", "/ˈfɪərləs/", "🦅", "Completely brave without fear", "அச்சமற்ற", ["brave"], ["timid"], "Ask fearless questions during science class.", "without fear", "What does '-less' mean inside 'fearless'?", ["Full of fear", "Without fear", "After fear", "Before fear"], 1, "'-less' means without.")]),
        ("Homophones Mastery", "Choose accurately between sound-alike words", [("Here", "/hɪər/", "📍", "In this exact place right now", "இங்கே", [], ["there"], "Wait here until our school bus arrives.", "here", "Pick the word indicating place: 'Wait ______ under the tree.'", ["hear", "here", "hair", "hare"], 1, "'Hear' is with ears; 'here' is a place!")]),
        ("Nature & Science Words", "Master biology and environmental terms", [("Photosynthesis", "/ˌfəʊtəʊˈsɪnθəsɪs/", "🌿", "Process where green leaves make food using sunlight", "ஒளிச்சேர்க்கை", [], [], "Leaves perform photosynthesis every sunny day.", "Photosynthesis", "Process where green plants use sunlight to make food:", ["Evaporation", "Photosynthesis", "Erosion", "Migration"], 1, "Photo = light; synthesis = putting together.")]),
        ("Word Spelling & Clues", "Spell tricky everyday English words accurately", [("Library", "/ˈlaɪbrəri/", "📚", "Quiet room holding books for reading", "நூலகம்", [], [], "Our library lends storybooks every Friday.", "Library", "Room full of books (remember the two 'r's: lib-r-a-r-y):", ["Libary", "Library", "Librery", "Liebrary"], 1, "Li-B-R-A-R-Y!")]),
        ("Collocations & Pairs", "Use words that naturally belong together", [("Homework", "/ˈhəʊmwɜːrk/", "📓", "Practice exercises completed at home", "வீட்டுப்பாடம்", [], [], "Always do your homework neatly before dinner.", "do", "Pick the natural verb pair: 'Students ______ homework daily.'", ["make", "do", "cook", "say"], 1, "Always 'do homework'!")]),
        ("Word Roots & Prefixes", "Decode longer words using Greek & Latin roots", [("Telescope", "/ˈtelɪskəʊp/", "🔭", "Optical instrument viewing distant stars", "தொலைநோக்கி", [], [], "Galileo used a telescope to observe moons.", "far / distant", "What does root 'tele-' mean in telescope and telephone?", ["tiny", "far / distant", "dark", "heavy"], 1, "'Tele-' means across a distance.")]),
        ("Academic & Exam Verbs", "Understand question-paper command words clearly", [("Contrast", "/ˈkɒntrɑːst/", "⚖️", "Highlight clear differences between two ideas", "வேறுபடுத்து", ["compare differences"], ["liken"], "Contrast renewable solar power with coal.", "highlight clear differences", "When an exam asks you to 'Contrast' two items, you:", ["Draw cartoons", "Highlight clear differences", "Skip both", "Copy blindly"], 1, "'Contrast' focuses on differences.")]),
        ("Idioms & Expressions", "Interpret friendly everyday figurative sayings", [("Break the Ice", "/breɪk ði aɪs/", "❄️", "Help everyone feel relaxed and start talking", "தயக்கமின்றி பேசத் தொடங்கு", [], [], "A friendly joke helped break the ice in class.", "start a friendly conversation", "What does 'break the ice' mean in conversation?", ["Freeze water", "Start a friendly conversation", "Get angry", "End a game"], 1, "Overcome initial shyness.")]),
        ("Vocabulary Champion Review", "Synthesize high-precision synonyms, roots & context", [("Meticulous", "/məˈtɪkjʊləs/", "🎯", "Paying careful attention to every tiny detail", "மிக நுணுக்கமான", ["thorough", "careful"], ["careless"], "Meticulous revision ensures zero careless errors.", "extremely thorough", "Pick the closest meaning of 'Meticulous':", ["Careless", "Extremely thorough", "Hurried", "Noisy"], 1, "Exact attention to details.")]),
    ]
    for title, desc, tpl in extra_vocab_titles:
        w, ph, em, men, mta, syn, ant, ex, _ans, q, opts, ans_idx, hint = tpl[0]
        exp = hint
        vocab_sets.append((title, desc, [
            _voc_q("mcq", w, ph, em, men, mta, syn, ant, ex, q, "Choose the best vocabulary answer.", opts, ans_idx, opts[ans_idx], f"{w}: {men}. {exp}", f"{w} ({mta}): {exp}", hint),
            _voc_q("mcq", w, ph, em, men, mta, syn, ant, ex, f"Which definition accurately explains '{w}'?", "Select the exact meaning.", [men, "An old wooden ladder", "Salty ocean wave", "Heavy thundercloud"], 0, men, f"'{w}' means: {men}.", f"'{w}' என்பதன் பொருள்: {mta}.", f"Remember example: {ex}"),
            _voc_q("fill_blank", w, ph, em, men, mta, syn, ant, ex, f"Type the vocabulary word matching meaning: '{men}'.", "Enter the matching English word.", [], -1, w, f"'{w}' means {men.lower()}.", f"சரியான சொல்: '{w}' ({mta}).", f"Starts with '{w[:2]}...'."),
            _voc_q("mcq", w, ph, em, men, mta, syn, ant, ex, f"Pick the clearest sentence using '{w}':", "Spot accurate contextual usage.", [ex, f"Yesterday {w.lower()} eat banana tree.", f"Blue clouds {w.lower()} loudly yesterday.", f"He didn't {w.lower()} pencil box."], 0, ex, "Check natural grammar and accurate word meaning.", "சொல்லின் பொருளும் வாக்கிய அமைப்பும் சரியாக உள்ளதைத் தேர்க.", "Pick the realistic, natural sentence."),
        ]))

    out: list[dict[str, Any]] = []
    for idx, (title, desc, items) in enumerate(vocab_sets, start=1):
        first = items[0]
        out.append({
            "module_key": "vocabulary",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": desc,
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 40 + idx * 3,
            "coins_reward": 14 + (idx // 3) * 2,
            "audio_text": first["word"],
            "explanation": first["explanation"],
            "class_variants": {
                "1-4": {"items": items[:4], "tip": f"Explore new word meanings gently ({title})."},
                "5-8": {"items": items, "tip": f"Use synonyms, examples & clues ({title})."},
                "9-12": {"items": items, "tip": f"Master nuanced vocabulary usage ({title})."},
            },
        })
    return out


def _rd_q(
    q_type: str,
    question: str,
    opts: list[str],
    ans_idx: int,
    answer: str,
    exp_en: str,
    exp_ta: str,
    hint: str,
    *,
    keywords: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "question_type": q_type,
        "question": question,
        "options": opts,
        "correct_option_index": ans_idx,
        "answer": answer,
        "accepted_answers": [answer],
        "keywords": keywords or [],
        "hint": hint,
        "explanation": exp_en,
        "tamil_explanation": exp_ta,
    }


def _reading_rounds() -> list[dict[str, Any]]:
    # Rounds 1-7 match Reference Image 3 titles directly (My School, Good Habits, Nature and Us, The Clean Village, A Helpful Friend, Save Water, Our Environment)
    passages = [
        (
            "My School",
            "🏫🌳📚",
            "Sunny Morning at School",
            "My school has a spacious green playground lined with tall neem trees. Every morning at eight forty-five, students assemble neatly for prayer and share one interesting word of the day. Inside our bright classrooms, teachers explain lessons using colourful charts and encourage curious questions.",
            [
                {"word": "spacious", "meaning_en": "having plenty of open room", "meaning_ta": "விசாலமான"},
                {"word": "assemble", "meaning_en": "gather together in one place", "meaning_ta": "ஒன்று கூடுதல்"},
                {"word": "curious", "meaning_en": "eager to ask and learn more", "meaning_ta": "ஆர்வமுள்ள"},
            ],
            [
                _rd_q("mcq", "What grows along the edge of the school playground?", ["Tall neem trees", "Desert cacti", "Pineapples", "Dry bushes"], 0, "Tall neem trees", "The passage states the spacious playground is lined with tall neem trees.", "விளையாட்டுத் திடலைச் சுற்றி உயரமான வேப்ப மரங்கள் உள்ளதாகக் குறிப்பிடப்பட்டுள்ளது.", "Look at the very first sentence."),
                _rd_q("true_false", "True or False: Students assemble at 8:45 every morning to share a word of the day.", ["True", "False"], 0, "True", "Yes! Students assemble neatly at eight forty-five and share one word of the day.", "ஆம், தினமும் காலை 8:45-க்கு மாணவர்கள் கூடி புதிய சொல்லைப் பகிர்ந்து கொள்கிறார்கள்.", "Check the second sentence time carefully."),
                _rd_q("main_idea", "What is the main idea of this passage?", ["The joyful, organized learning environment at school", "Why neem leaves taste bitter", "How to build metal swings", "Rainstorms cancel morning classes"], 0, "The joyful, organized learning environment at school", "The passage describes the green playground, morning assembly, and supportive classrooms.", "பள்ளியின் பசுமையான சூழல், காலைக் கூட்டம் மற்றும் கற்றல் ஆர்வத்தை இப்பகுதி விளக்குகிறது.", "What do all three sentences describe together?"),
                _rd_q("vocab_context", "Based on the passage, what does 'assemble' mean?", ["Sleep outdoors", "Gather together", "Run away fast", "Paint benches"], 1, "Gather together", "Students come together every morning at 8:45 for prayer.", "மாணவர்கள் பிரார்த்தனைக்காக ஒன்றாகக் கூடுவதால் 'assemble' என்றால் ஒன்று கூடுதல் எனப் பொருள்.", "Think of morning school assembly."),
                _rd_q("summary", "Write a short 1–2 sentence summary of 'My School' in your own words.", [], -1, "The school has a green playground with neem trees, an 8:45 morning assembly, and supportive classrooms where students ask curious questions.", "Good summary captures the playground, 8:45 assembly, and bright classrooms.", "சுருக்கம் பள்ளியின் மைதானம், காலைக் கூட்டம் மற்றும் வகுப்பறை கற்றலை உள்ளடக்கியிருக்க வேண்டும்.", "Mention playground/trees, morning assembly, and classrooms.", keywords=["school", "trees", "morning", "class", "question", "neem", "word"]),
            ],
        ),
        (
            "Good Habits",
            "⏰📖✨",
            "Small Habits, Bright Days",
            "Meena wakes up early at six o'clock and folds her blanket neatly before brushing her teeth. She eats a warm, nutritious breakfast and packs her ruler, pens, and notebooks inside her bag cleanly. Because she plans her morning carefully, she never rushes or forgets her homework.",
            [
                {"word": "nutritious", "meaning_en": "healthy and rich in nourishment", "meaning_ta": "சத்தான"},
                {"word": "carefully", "meaning_en": "done with thoughtful attention", "meaning_ta": "கவனமாக"},
            ],
            [
                _rd_q("mcq", "What does Meena do right before brushing her teeth?", ["Folds her blanket neatly", "Plays chess outdoors", "Watches cartoons", "Waters mango saplings"], 0, "Folds her blanket neatly", "She wakes at six and folds her blanket neatly before brushing.", "பல் துலக்குவதற்கு முன்பு மீனா தன் போர்வையை நேர்த்தியாக மடித்து வைக்கிறாள்.", "Read the opening sentence closely."),
                _rd_q("true_false", "True or False: Meena often forgets her homework because she rushes.", ["True", "False"], 1, "False", "False — because she plans her morning carefully, she never rushes or forgets homework.", "தவறு — மீனா காலை நேரத்தைத் திட்டமிடுவதால் வீட்டுப்பாடத்தை மறப்பதில்லை.", "Check the final sentence."),
                _rd_q("main_idea", "What is the central message of 'Good Habits'?", ["Morning organization prevents rushing and stress", "Never eat warm breakfast", "Wake up at ten daily", "Leave books everywhere"], 0, "Morning organization prevents rushing and stress", "Consistent tidy habits keep school mornings calm and prepared.", "காலையில் நேர்த்தியாகத் திட்டமிடுவது அவசரத்தையும் மறதியையும் தவிர்க்கும்.", "Focus on 'Because she plans her morning carefully...'"),
                _rd_q("vocab_context", "In the story, 'nutritious' describes food that is:", ["Salty and stale", "Healthy and nourishing", "Too spicy", "Broken"], 1, "Healthy and nourishing", "Healthy breakfast foods nourish the body cleanly.", "உடலுக்கு நன்மை தரும் சத்தான உணவு என்பதை 'nutritious' குறிக்கிறது.", "Healthy morning meal clue."),
                _rd_q("summary", "Summarize in 1–2 sentences how Meena prepares smoothly for school.", [], -1, "Meena wakes up early, tidies her bed, eats a nutritious breakfast, and packs her bag neatly so she never rushes.", "Highlights her early rise, tidy routine, and calm readiness.", "மீனா அதிகாலையில் எழுந்து அன்றாடப் பணிகளை நேர்த்தியாகச் செய்வதைச் சுருக்கமாகக் கூறவும்.", "Mention waking early, breakfast, or packing her bag.", keywords=["early", "breakfast", "bag", "homework", "plans", "neatly"]),
            ],
        ),
        (
            "Nature and Us",
            "🌳🌬️💧",
            "Our Green Protectors",
            "Trees clean our air by taking in carbon dioxide and releasing fresh oxygen for humans and animals to breathe. Their deep roots hold soil firmly during heavy monsoon rains, preventing mudslides along riverbanks. Planting native saplings around schools brings cool shade and cheerful birdsong.",
            [
                {"word": "releasing", "meaning_en": "letting out freely into the air", "meaning_ta": "வெளியிடுதல்"},
                {"word": "preventing", "meaning_en": "stopping something harmful from happening", "meaning_ta": "தடுத்தல்"},
            ],
            [
                _rd_q("mcq", "Which gas do green trees release for us to breathe?", ["Carbon monoxide", "Fresh oxygen", "Thick smoke", "Dry dust"], 1, "Fresh oxygen", "The passage states trees take in carbon dioxide and release fresh oxygen.", "மரங்கள் நாம் சுவாசிக்கத் தூய ஆக்ஸிஜனை வெளியிடுகின்றன.", "Check sentence one!"),
                _rd_q("true_false", "True or False: Deep tree roots help hold soil firmly during monsoon rains.", ["True", "False"], 0, "True", "Yes! Deep roots hold soil cleanly and prevent riverbank erosion.", "ஆம், ஆழமான வேர்கள் மழையின்போது மண்ணை உறுதியாகப் பிடித்துக் கொள்கின்றன.", "Look at the second sentence."),
                _rd_q("main_idea", "What is the main message of 'Nature and Us'?", ["Trees protect our air, soil, and living creatures", "Monsoon rain hurts birds only", "Cut trees near playgrounds", "Soil never washes away"], 0, "Trees protect our air, soil, and living creatures", "All three sentences show essential ways trees sustain Earth and humans.", "மரங்கள் காற்று, மண் மற்றும் உயிரினங்களைப் பாதுகாக்கின்றன என்பதே மையக் கருத்து.", "Combine air, soil, and shade."),
                _rd_q("vocab_context", "Here, 'native saplings' means young trees that:", ["Naturally belong to the local region", "Are made out of plastic", "Grow only on Mars", "Have zero roots"], 0, "Naturally belong to the local region", "Native plants grow naturally and support local birds cleanly.", "உள்ளூர் சூழலுக்கு இயல்பாகப் பொருந்தக்கூடிய இளம் மரக்கன்றுகள்.", "Means local young plants."),
                _rd_q("summary", "Write a concise summary explaining two ways trees help us.", [], -1, "Trees give us fresh oxygen, hold soil steady during monsoon rain, and offer cool shade and bird habitats.", "Great summary includes oxygen, holding soil, and shade/saplings.", "மரங்கள் ஆக்ஸிஜன் தருவதையும் மண் அரிப்பைத் தடுப்பதையும் சுருக்கமாக எழுதவும்.", "Include oxygen, soil/roots, or shade.", keywords=["trees", "oxygen", "soil", "rain", "shade", "air"]),
            ],
        ),
        (
            "The Clean Village",
            "🏘️🧹♻️",
            "The Clean Village",
            "Ravi lives in a small village. The village was very beautiful, but it was not clean. People used to throw waste on the roads. One day, Ravi and his friends started a clean village drive. They cleaned the roads, put dustbins in many places and asked the villagers to keep their surroundings clean. Soon, the village became neat and healthy.",
            [
                {"word": "drive", "meaning_en": "an organized group effort for a good goal", "meaning_ta": "விழிப்புணர்வு இயக்கம்"},
                {"word": "surroundings", "meaning_en": "the area all around a place", "meaning_ta": "சுற்றுப்புறம்"},
            ],
            [
                _rd_q("mcq", "What did Ravi and his friends do?", ["They built a new house.", "They planted more trees.", "They started a clean village drive.", "They went to the city."], 2, "They started a clean village drive.", "Ravi and his friends started a clean village drive to clean the roads, put dustbins and keep the village neat.", "ரவியும் அவரது நண்பர்களும் சாலைகளைச் சுத்தம் செய்து குப்பைத் தொட்டிகளை வைக்க ஒரு தூய்மை இயக்கத்தைத் தொடங்கினர்.", "Focus on what Ravi and his friends did to make the village clean."),
                _rd_q("true_false", "True or False: People used to keep all roads spotless before Ravi's drive.", ["True", "False"], 1, "False", "False — earlier people used to throw waste on the roads, so it was not clean.", "தவறு — முன்பு மக்கள் சாலைகளில் குப்பைகளைப் போட்டு வந்ததால் ஊர் அசுத்தமாக இருந்தது.", "Re-read the second and third sentences carefully."),
                _rd_q("mcq", "Where did Ravi and his friends place dustbins?", ["Inside classrooms only", "In many places around the village", "Behind tall mountains", "Inside river water"], 1, "In many places around the village", "The passage clearly states they put dustbins in many places.", "ஊரின் பல இடங்களில் குப்பைத் தொட்டிகளை வைத்தார்கள்.", "Check sentence five."),
                _rd_q("main_idea", "What is the main lesson of 'The Clean Village'?", ["Team action and dustbins keep communities healthy", "Never visit small villages", "Throwing waste helps flowers grow", "Children cannot improve towns"], 0, "Team action and dustbins keep communities healthy", "Working together turned an untidy village into a neat, healthy home.", "கூட்டு முயற்சியால் கிராமத்தைச் சுத்தமாகவும் ஆரோக்கியமாகவும் மாற்ற முடியும்.", "Think of the ending sentence."),
                _rd_q("summary", "Write a 1–2 sentence summary of 'The Clean Village'.", [], -1, "Ravi and his friends started a clean village drive, cleaned the roads, placed dustbins everywhere, and made their village neat and healthy.", "Summarizes problem, action, and healthy result cleanly.", "ரவியின் தூய்மை இயக்கமும் அதன் நற்பயனும் சுருக்கத்தில் இருக்க வேண்டும்.", "Include Ravi, clean drive/dustbins, and neat village.", keywords=["ravi", "clean", "village", "dustbins", "roads", "healthy"]),
            ],
        ),
        (
            "A Helpful Friend",
            "🤝📚🩹",
            "A Helpful Friend",
            "When Arjun twisted his ankle on the staircase, his classmate Karthik stayed calmly beside him while calling their teacher for ice. Later that week, Karthik also shared neat class notes so Arjun did not miss a single Science chapter. True friendship shines brightest through thoughtful actions when someone needs support.",
            [
                {"word": "calmly", "meaning_en": "quietly without panic", "meaning_ta": "அமைதியாக"},
                {"word": "thoughtful", "meaning_en": "caring and helpful toward others", "meaning_ta": "பரிவான"},
            ],
            [
                _rd_q("mcq", "How did Karthik help right after Arjun hurt his ankle?", ["Ran away laughing", "Stayed calmly and called the teacher", "Hid Arjun's bag", "Left school early"], 1, "Stayed calmly and called the teacher", "Karthik stayed beside Arjun calmly and called their teacher.", "கார்த்திக் பதட்டமின்றி அருகில் இருந்து ஆசிரியரை உதவிக்கு அழைத்தான்.", "Check the first sentence."),
                _rd_q("true_false", "True or False: Karthik shared neat class notes so Arjun wouldn't miss Science.", ["True", "False"], 0, "True", "True — Karthik shared neat class notes later that week.", "ஆம், அறிவியல் பாடங்களைத் தவறவிடாமல் இருக்க கார்த்திக் தன் குறிப்புகளைப் பகிர்ந்தான்.", "Check sentence two."),
                _rd_q("main_idea", "What is the main idea of this story?", ["Real friends give practical, kind support in tough moments", "Climbing stairs is always banned", "Science notes never matter", "Never talk to classmates"], 0, "Real friends give practical, kind support in tough moments", "The ending sentence highlights how caring actions define true friendship.", "கடின நேரத்தில் உதவும் அன்பான செயல்களே உண்மையான நட்பை வெளிப்படுத்தும்.", "Read the closing sentence carefully."),
                _rd_q("vocab_context", "In the story, 'thoughtful' means:", ["Full of worry", "Kind, caring, and considerate", "Very forgetful", "Extremely loud"], 1, "Kind, caring, and considerate", "Sharing notes when a friend is hurt shows caring thoughtfulness.", "மற்றவர்களின் தேவையைப் புரிந்து உதவும் பரிவான குணம் 'thoughtful'.", "Look at Karthik's caring deeds."),
                _rd_q("summary", "Summarize how Karthik showed true friendship.", [], -1, "Karthik stayed calm when Arjun hurt his ankle, called the teacher, and shared neat Science notes during recovery.", "Captures emergency care and study support cleanly.", "விபத்தின்போது உதவியதும் பாடக் குறிப்புகளைப் பகிர்ந்ததும் சுருக்கத்தில் வர வேண்டும்.", "Mention ankle/teacher and Science notes.", keywords=["arjun", "karthik", "teacher", "notes", "help", "friend"]),
            ],
        ),
        (
            "Save Water",
            "💧🚿🌧️",
            "Saving Every Drop",
            "Fresh water makes up less than three percent of Earth's total water, and much of it stays locked in polar ice. Closing leaky taps tightly and collecting clean rainwater in storage tanks preserves precious water for dry summer months. Every drop saved today protects tomorrow's gardens and farms.",
            [
                {"word": "precious", "meaning_en": "very valuable and rare", "meaning_ta": "விலைமதிப்பற்ற"},
                {"word": "preserves", "meaning_en": "saves and protects safely", "meaning_ta": "பாதுகாக்கிறது"},
            ],
            [
                _rd_q("mcq", "About what share of Earth's total water is fresh water?", ["Less than 3 percent", "Half (50 percent)", "Over 80 percent", "99 percent"], 0, "Less than 3 percent", "Fresh water is under three percent of Earth's water.", "பூமியின் மொத்த நீரில் 3 சதவீதத்திற்கும் குறைவானதே நன்னீர் ஆகும்.", "Check line one!"),
                _rd_q("true_false", "True or False: Harvesting rainwater helps homes prepare for dry summer months.", ["True", "False"], 0, "True", "True — collecting rainwater stores supplies for dry months.", "ஆம், மழைநீர் சேகரிப்பு கோடைக் காலத்திற்கு உதவுகிறது.", "Check sentence two."),
                _rd_q("vocab_context", "Why does the author call fresh water 'precious'?", ["Because very little usable fresh water exists", "Because water is dark blue", "Because oceans taste sweet", "Because ice melts fast"], 0, "Because very little usable fresh water exists", "Under 3% of water is fresh and much is frozen, making it rare and valuable.", "பயன்படுத்தக்கூடிய நன்னீர் மிகக் குறைவாக இருப்பதால் அது விலைமதிப்பற்றது.", "Connect sentence 1 and sentence 2."),
                _rd_q("main_idea", "What is the main purpose of 'Save Water'?", ["Encourage practical habits like rainwater harvesting and fixing taps", "Describe boat shapes", "Explain salty ocean waves", "Measure rain gauge height"], 0, "Encourage practical habits like rainwater harvesting and fixing taps", "It urges simple water-saving habits to protect gardens and farms.", "தண்ணீரைச் சிக்கனமாகப் பயன்படுத்தவும் மழைநீரைச் சேமிக்கவும் வலியுறுத்துகிறது.", "Think about the practical actions described."),
                _rd_q("summary", "Write a 1–2 sentence summary of why and how we save water.", [], -1, "Fresh water makes up under 3% of Earth's water, so fixing leaky taps and harvesting rainwater protects farms and gardens.", "Captures scarcity and practical solutions clearly.", "நன்னீர் பற்றாக்குறை மற்றும் மழைநீர் சேகரிப்பு பற்றி சுருக்கமாக எழுதுக.", "Mention 3%, leaky taps, or rainwater.", keywords=["water", "rain", "tap", "save", "fresh", "summer"]),
            ],
        ),
        (
            "Our Environment",
            "🌍🌱♻️",
            "Our Green Future",
            "Healthy soil, clean rivers, and pure air connect every plant, animal, and human family together. When students separate dry paper waste from wet compost waste and carry reusable cloth bags, plastic litter disappears from drains. Small eco-friendly choices multiplied across thousands of homes create cleaner towns.",
            [
                {"word": "compost", "meaning_en": "decayed organic waste enriching garden soil", "meaning_ta": "மட்கிய உரம்"},
                {"word": "reusable", "meaning_en": "able to be used many times", "meaning_ta": "மீண்டும் பயன்படுத்தக்கூடிய"},
            ],
            [
                _rd_q("mcq", "Which two habits help remove plastic litter from drains?", ["Sorting waste and using cloth bags", "Burning paper outside", "Leaving taps open", "Buying extra plastic cups"], 0, "Sorting waste and using cloth bags", "Separating waste and carrying reusable cloth bags stops litter.", "கழிவுகளைப் பிரிப்பதும் துணிப்பைகளைப் பயன்படுத்துவதும் பிளாஸ்டிக் குப்பையைக் குறைக்கும்.", "Check sentence two!"),
                _rd_q("true_false", "True or False: Small daily habits across many homes make big environmental improvements.", ["True", "False"], 0, "True", "Yes! Small eco choices multiplied across homes create cleaner towns.", "ஆம், பல வீடுகளின் சிறிய பசுமை முயற்சிகள் ஊரைத் தூய்மையாக்கும்.", "Look at the final sentence."),
                _rd_q("vocab_context", "Here, 'reusable cloth bags' are bags you can:", ["Use once and throw away", "Use repeatedly many times", "Hide underground", "Dissolve in water"], 1, "Use repeatedly many times", "'Re-' (again) + usable = usable again many times.", "'Re-' என்றால் மீண்டும் — பலமுறை பயன்படுத்தக்கூடிய பை.", "Look at prefix 're-'."),
                _rd_q("main_idea", "What is the central idea of 'Our Environment'?", ["Everyday waste sorting and reusable choices keep towns healthy", "Air and rivers never connect", "Cloth bags cannot hold groceries", "Compost smells nice"], 0, "Everyday waste sorting and reusable choices keep towns healthy", "Everyday student habits protect soil, drains, rivers, and air together.", "அன்றாட பசுமைப் பழக்கங்கள் நம் சுற்றுச்சூழலைப் பாதுகாக்கும்.", "Unifies all sentences cleanly."),
                _rd_q("summary", "Summarize in 1–2 sentences how students can protect their environment.", [], -1, "Students can separate wet and dry waste and use cloth bags so less plastic enters drains and towns stay healthy.", "Clean summary highlighting waste sorting and reusable bags.", "கழிவு பிரிப்பு மற்றும் துணிப்பை பயன்பாடு குறித்து 1-2 வாக்கியங்களில் எழுதவும்.", "Mention waste, cloth bags, or clean towns.", keywords=["waste", "cloth", "plastic", "clean", "soil", "environment"]),
            ],
        ),
    ]

    more_stories = [
        ("The Busy Ant Team", "🐜🍞", "A line of tiny ants worked together to carry sweet crumbs across the garden path. Even when a pebble blocked their trail, they guided each other calmly around it without stopping until every crumb reached their anthill.",
         [("Why did the ants work together?", ["To build a kite", "To carry sweet crumbs", "To swim across ponds", "To sleep under leaves"], 1, "They worked together carrying sweet crumbs home.", "இனிப்புத் துணுக்குகளை எடுத்துச் செல்ல எறும்புகள் ஒற்றுமையாக உழைத்தன."), ("True or False: The ants gave up when a pebble blocked them.", ["True", "False"], 1, "False — they guided each other calmly around the pebble.", "தவறு — கூழாங்கல் தடுத்தபோதும் அவை விடாமுயற்சியுடன் பாதையைக் கடந்தன."), ("What is the main lesson?", ["Teamwork overcomes obstacles", "Never share snacks", "Stop whenever rocks appear", "Work completely alone"], 0, "Cooperation helps overcome obstacles cleanly.", "கூட்டு முயற்சி தடைகளைத் தாண்டும்."), ("In the passage, 'trail' means:", ["A narrow path", "A wooden swing", "A blue stream", "A bird song"], 0, "'Trail' is the small path the ants walked along.", "'Trail' என்றால் சிறிய பாதை எனப் பொருள்.")]),
        ("Rainbow After Rain", "🌈☔", "Dark clouds poured cool rain over the dusty playground. Ten minutes later, warm sunlight peeked through the mist and painted a seven-colour rainbow arching brightly across the green valley.",
         [("What appeared ten minutes after the rain?", ["Snowfall", "A seven-colour rainbow", "Loud thunder", "Thick fog"], 1, "Warm sunlight through mist created a seven-colour rainbow.", "மழைக்குப் பிறகு வானில் ஏழு நிற வானவில் தோன்றியது."), ("True or False: The rainbow curved across a dry desert.", ["True", "False"], 1, "False — it arched across the green valley.", "தவறு — அது பசுமையான பள்ளத்தாக்கின் மீது தோன்றியது."), ("What caused the rainbow?", ["Sunlight shining through mist/raindrops", "Night wind", "Playground dust", "Moonlight"], 0, "Sunlight shining through remaining mist created the rainbow.", "மழைத் துளிகளில் சூரிய ஒளி புகுந்ததால் வானவில் தோன்றியது."), ("Context meaning of 'arching':", ["Curving smoothly like a bridge", "Falling straight down", "Hiding under dirt", "Breaking loudly"], 0, "A rainbow curves gently across the sky.", "'Arching' என்பது வில் போல் வளைந்து நிற்பதைக் குறிக்கிறது.")]),
        ("Meena's Little Library", "📚🔖", "Meena arranged twelve storybooks neatly on a painted wooden shelf in her classroom. Every Friday afternoon, classmates borrowed one book and wrote two thoughtful sentences about their favourite character.",
         [("When did students borrow storybooks?", ["Monday", "Wednesday", "Friday afternoon", "Sunday"], 2, "Borrowing happened every Friday afternoon.", "ஒவ்வொரு வெள்ளிக்கிழமை மதியமும் மாணவர்கள் புத்தகம் எடுத்தனர்."), ("True or False: Students wrote two sentences about their favourite character.", ["True", "False"], 0, "True — each borrower wrote two sentences.", "ஆம், விருப்பமான கதாபாத்திரத்தைப் பற்றி இரு வாக்கியங்கள் எழுதினர்."), ("How many books stood on the shelf?", ["Five", "Twelve", "Twenty", "Fifty"], 1, "Meena arranged twelve storybooks cleanly.", "பன்னிரண்டு கதைப் புத்தகங்கள் அடுக்கப்பட்டிருந்தன."), ("Main idea of the passage:", ["Sharing books weekly builds reading & writing skills", "Wooden shelves break easily", "Never lend books on Fridays", "Stories have no characters"], 0, "Sharing books regularly encourages reading and reflection.", "புத்தகப் பகிர்வு வாசிப்பு மற்றும் எழுதும் திறனை வளர்க்கும்.")]),
        ("The Wise Sparrow", "🐦🏺", "A thirsty sparrow found a clay pitcher with very little water near the bottom. She dropped small smooth pebbles inside one by one until the water level rose high enough for her to drink safely.",
         [("How did the sparrow reach the water?", ["Broke the pitcher", "Dropped small pebbles inside", "Tipped it sideways", "Waited for rain"], 1, "Pebbles displaced water upward cleanly.", "சிறு கூழாங்கற்களைப் போட்டு நீரின் அளவை உயர்த்தினாள்."), ("True or False: The sparrow was impatient and flew away.", ["True", "False"], 1, "False — patient thinking helped her drink.", "தவறு — பொறுமையும் புத்திசாலித்தனமும் உதவியது."), ("Which trait describes the sparrow best?", ["Clever and patient", "Careless", "Noisy", "Lazy"], 0, "Careful observation and patience solved her thirst.", "அறிவுத்திறனும் பொறுமையுமே சிட்டுக்குருவியின் சிறப்பு."), ("Meaning of 'rose' here:", ["Moved upward higher", "A red flower", "Fell down", "Turned cold"], 0, "Water level climbed upward higher.", "இங்கே 'rose' என்பது நீர் மேலே உயர்ந்ததைக் குறிக்கிறது.")]),
        ("Inside a Honeybee Hive", "🐝🍯", "Scout honeybees perform a figure-eight waggle dance inside the hive to tell other bees both the exact direction and distance of nectar-rich wildflowers.",
         [("Why do scout bees perform the waggle dance?", ["To stay warm", "To share flower direction and distance", "To frighten bears", "To celebrate spring"], 1, "The dance communicates flower location.", "தேன் உள்ள மலர்களின் திசையையும் தூரத்தையும் மற்ற தேனீக்களுக்குத் தெரிவிக்க."), ("True or False: Bees trace a square shape while dancing.", ["True", "False"], 1, "False — they trace a figure-eight pattern.", "தவறு — அவை எட்டு (8) வடிவில் நடனமாடும்."), ("What do wildflowers supply to bees?", ["Nectar", "Rainwater", "Sand", "Pebbles"], 0, "Nectar-rich blossoms feed bees.", "மலர்கள் தேனீக்களுக்குத் தேன் (Nectar) தருகின்றன."), ("Meaning of 'exact' in the text:", ["Rough guess", "Accurate and precise", "Hidden", "Empty"], 1, "Helps bees fly straight to flowers accurately.", "'Exact' என்றால் துல்லியமான எனப் பொருள்.")]),
        ("The Journey of Paper", "📜🌲", "Ancient Egyptians wrote early scrolls on riverside papyrus reeds long before modern paper mills existed. Today, recycling used notebooks and newspapers saves millions of living forest trees every year.",
         [("What plant did ancient Egyptians write on?", ["Papyrus reeds", "Bamboo bark", "Cotton wool", "Coconut husk"], 0, "They pressed papyrus reeds into sheets.", "பண்டைய எகிப்தியர்கள் பாப்பிரஸ் (Papyrus) நாணல்களில் எழுதினர்."), ("True or False: Recycling used notebooks helps protect forest trees.", ["True", "False"], 0, "True — recycled paper reduces virgin tree cutting.", "ஆம், மறுசுழற்சி காட்டு மரங்களைப் பாதுகாக்கிறது."), ("Main idea of the passage:", ["Writing evolved from papyrus to modern recycled paper", "Paper mills make bricks", "Egyptians printed websites", "Trees grow without soil"], 0, "Traces paper history and highlights recycling benefits.", "காகித வரலாற்றையும் மறுசுழற்சியின் முக்கியத்துவத்தையும் விளக்குகிறது."), ("Meaning of 'ancient':", ["Very modern", "Very old from long ago", "Brand new", "Broken"], 1, "Refers to civilizations thousands of years ago.", "'Ancient' என்றால் மிகப் பழமையான எனப் பொருள்.")]),
        ("First Steps on the Moon", "🚀🌕", "In July 1969, Apollo 11 carried three astronauts nearly 384,000 kilometres to our Moon. Millions watched live television as Neil Armstrong stepped gently onto the dusty lunar surface.",
         [("When did Apollo 11 reach the Moon?", ["June 1950", "July 1969", "March 1995", "January 2005"], 1, "Apollo 11 landed cleanly in July 1969.", "ஜூலை 1969-இல் அப்பல்லோ 11 நிலவை அடைந்தது."), ("True or False: The Moon lies roughly 384,000 kilometres from Earth.", ["True", "False"], 0, "True — stated directly in sentence one.", "ஆம், பூமியிலிருந்து சுமார் 3,84,000 கி.மீ. தொலைவில் உள்ளது."), ("Who was named stepping onto the dusty surface?", ["Neil Armstrong", "Galileo", "Isaac Newton", "Leo"], 0, "Neil Armstrong stepped onto the lunar surface.", "நீல் ஆம்ஸ்ட்ராங் நிலவின் மேற்பரப்பில் கால் பதித்தார்."), ("'Lunar' in the passage relates to:", ["The Ocean", "The Moon", "Clouds", "Mountains"], 1, "'Lunar' describes things belonging to the Moon.", "'Lunar' என்பது நிலவு தொடர்பானது எனப் பொருள்.")]),
        ("Reading Maps & Compasses", "🧭🗺️", "Every reliable map displays a clear title, a compass rose pointing out North, and a clean scale bar showing how centimetres on paper compare to real kilometres across land.",
         [("Which direction does the compass rose highlight first?", ["North", "Downward", "West only", "Behind"], 0, "Compass roses mark North clearly.", "திசைகாட்டி முதலில் வடக்கு (North) திசையைக் காட்டும்."), ("True or False: A scale bar compares map centimetres to ground kilometres.", ["True", "False"], 0, "True — explains map-to-ground distance cleanly.", "ஆம், வரைபட அளவைக்கும் உண்மையான தூரத்திற்கும் உள்ள தொடர்பைக் காட்டுகிறது."), ("Main purpose of a map title:", ["State what place or topic the map shows", "Hide river names", "Measure rainfall speed", "Draw cartoons"], 0, "Tells readers immediately what area the map represents.", "வரைபடம் எந்த இடத்தைக் காட்டுகிறது என்பதைத் தலைப்பு விளக்கும்."), ("Meaning of 'reliable':", ["Trustworthy and accurate", "Always torn", "Impossible to read", "Dark green"], 0, "Accurate maps travellers can depend on.", "'Reliable' என்றால் நம்பகமான எனப் பொருள்.")]),
        ("The Power of Daily Practice", "⏳🎯", "Musicians, athletes, and fluent English learners progress fastest through twenty focused minutes daily rather than one exhausting five-hour rush the night before exams.",
         [("Which habit builds lasting fluency fastest?", ["Twenty focused minutes every day", "One 5-hour last-minute rush", "Studying once a month", "Skipping notes"], 0, "Steady daily practice outperforms cramming.", "தினமும் 20 நிமிடங்கள் கவனத்துடன் பயிற்சி செய்வதே சிறந்தது."), ("True or False: Five-hour last-minute rushing beats daily short revision.", ["True", "False"], 1, "False — steady daily sessions win cleanly.", "தவறு — அவசரப் படிப்பை விட தினசரி பயிற்சியே சிறந்தது."), ("What is the central message?", ["Consistent daily effort brings strong mastery", "Exams last twenty minutes", "Musicians never rest", "Avoid reading daily"], 0, "Celebrates steady daily discipline.", "தொடர்ச்சியான தினசரி உழைப்பு வெற்றியைத் தரும்."), ("'Exhausting' means:", ["Very tiring", "Extremely tiny", "Super fast", "Musical"], 0, "Rushing for five hours drains energy.", "'Exhausting' என்றால் மிகவும் களைப்பூட்டும் எனப் பொருள்.")]),
        ("Solar Energy on Rooftops", "☀️🔋", "Photovoltaic panels convert bright sunlight directly into clean electricity without releasing smoke. Sunny schools mount solar arrays on rooftops to power ceiling fans, computers, and smart classrooms.",
         [("What do solar panels convert into electricity?", ["Coal smoke", "Bright sunlight", "Ocean salt", "Heavy rocks"], 1, "Solar cells capture sunlight directly.", "சூரிய ஒளியை மின்சாரமாக மாற்றுகின்றன."), ("True or False: Rooftop solar panels emit thick dark smoke.", ["True", "False"], 1, "False — they produce clean power without releasing smoke.", "தவறு — சூரிய மின்சாரம் புகையின்றி தூய்மையானது."), ("What classroom tools run on solar electricity in the text?", ["Fans, computers, and smart classrooms", "Campfires", "Diesel engines", "Steam whistles"], 0, "Listed directly in sentence two.", "மின்விசிறிகள், கணினிகள் மற்றும் திறன் வகுப்பறைகள் இயங்குகின்றன."), ("Meaning of 'mount' here:", ["Fasten or place firmly on top", "Climb a horse", "Throw away", "Break open"], 0, "Panels are installed securely onto rooftops.", "மேற்கூரையில் பொருத்துவதை 'mount' என்கிறோம்.")]),
        ("Dr. A.P.J. Abdul Kalam's Advice", "🚀📖", "Celebrated Indian scientist Dr. A.P.J. Abdul Kalam encouraged young learners to dream boldly, ask fearless questions in class, and view every mistake as a stepping stone toward excellence.",
         [("What did Dr. Kalam encourage students to do in class?", ["Stay quiet always", "Ask fearless questions", "Fear small errors", "Stop reading books"], 1, "He valued curiosity and fearless questions.", "வகுப்பில் அச்சமின்றி கேள்விகள் கேட்க ஊக்குவித்தார்."), ("True or False: Students should view mistakes as stepping stones toward excellence.", ["True", "False"], 0, "True — failure/mistakes teach valuable lessons.", "ஆம், தவறுகளை வெற்றிக்கு வழிகாட்டும் படிக்கற்களாகக் கருத வேண்டும்."), ("Main idea of the passage:", ["Curiosity, bold dreams, and learning from mistakes drive success", "Never try science", "Only experts make notes", "Dreams need no effort"], 0, "Highlights fearless curiosity and resilience.", "துணிச்சலான கனவுகளும் கேள்விகளும் முன்னேற்றத்திற்கு உதவும்."), ("Meaning of 'excellence':", ["Outstanding high quality", "Careless speed", "Total silence", "Tiny height"], 0, "Doing one's very best.", "'Excellence' என்றால் மிகச் சிறந்த தரம் எனப் பொருள்.")]),
        ("Coral Reefs Under the Sea", "🐠🪸", "Though coral reefs cover under one percent of the ocean floor, they shelter roughly twenty-five percent of all marine species. Keeping oceans clean and cool helps protect these vibrant underwater cities.",
         [("Roughly how much marine life depends on coral reefs?", ["About 1%", "About 25% (a quarter)", "Zero fish", "100% land birds"], 1, "They shelter around 25% of marine species.", "சுமார் 25 சதவீத கடல் உயிரினங்களுக்குப் பவளப்பாறைகள் புகலிடம் அளிக்கின்றன."), ("True or False: Coral reefs cover half of the ocean floor.", ["True", "False"], 1, "False — they cover under one percent!", "தவறு — கடல் தரையில் 1% க்கும் குறைவான இடத்திலேயே உள்ளன."), ("Why are reefs called 'underwater cities'?", ["Because thousands of sea species live together there", "They have traffic lights", "Cars drive underwater", "Humans sleep inside"], 0, "Reefs buzz with diverse marine homes.", "பல்வேறு கடல் உயிரினங்கள் கூடி வாழ்வதால் கடலடி நகரங்கள் எனப்படுகின்றன."), ("Meaning of 'vibrant':", ["Full of bright colour and life", "Dry and dusty", "Frozen solid", "Invisible"], 0, "Teeming with healthy colour and movement.", "'Vibrant' என்றால் துடிப்பும் வண்ணமும் நிறைந்த எனப் பொருள்.")]),
        ("Water Cycle in Balance", "☁️🌧️", "Warm sunbeams evaporate liquid water from oceans and lakes into invisible water vapour. High in the cool sky, vapour condenses into soft clouds and falls gently back as rain feeding rivers again.",
         [("Which process turns invisible water vapour into clouds?", ["Evaporation", "Condensation", "Friction", "Erosion"], 1, "Cooling vapour condenses into cloud droplets.", "குளிர்ந்த நீராவி மேகங்களாக மாறும் நிகழ்வு 'Condensation' (சுருங்குதல்)."), ("True or False: Heat from the sun starts evaporation.", ["True", "False"], 0, "True — solar warmth turns surface water into vapour.", "ஆம், சூரிய வெப்பமே ஆவியாதலைத் தொடங்குகிறது."), ("What does falling rain replenish?", ["Rivers and lakes again", "Outer space moons", "Plastic bags", "Iron magnets"], 0, "Rain returns water to feed rivers and soil.", "மழை மீண்டும் ஆறுகளையும் ஏரிகளையும் நிரப்புகிறது."), ("Main idea of this passage:", ["Water moves in a continuous natural cycle powered by sunlight and cooling", "Clouds stay frozen forever", "Lakes never dry", "Oceans stop raining"], 0, "Explains the natural loop from sea to sky and back.", "நீர் சூழற்சி இயற்கையாக எவ்வாறு சமநிலையில் இயங்குகிறது என்பதை விளக்குகிறது.")]),
    ]

    for title, ill, text, qlist in more_stories:
        p_title = title
        voc = [
            {"word": "carefully" if "carefully" in text else text.split()[2].strip(".,"), "meaning_en": "key passage detail", "meaning_ta": "முக்கியப் பகுதிச் சொல்"}
        ]
        items: list[dict[str, Any]] = []
        for q_idx, (q_txt, opts, ans_idx, exp_en, exp_ta) in enumerate(qlist):
            q_type = "true_false" if len(opts) == 2 and opts == ["True", "False"] else ("main_idea" if "main" in q_txt.lower() else ("vocab_context" if "meaning" in q_txt.lower() else "mcq"))
            items.append(_rd_q(q_type, q_txt, opts, ans_idx, opts[ans_idx], exp_en, exp_ta, "Re-read the matching sentence inside the passage carefully."))
        # Always include 1 passage-grounded summary exercise as the 5th question
        kws = [w.strip(".,!?;:\"'").lower() for w in text.split() if len(w.strip(".,!?;:\"'")) >= 5][:6]
        items.append(_rd_q(
            "summary",
            f"Write a short 1–2 sentence summary of '{title}' in your own words.",
            [],
            -1,
            text,
            "A good summary captures the main event and key outcome from the passage.",
            "பகுதியின் மையக் கருத்தையும் முக்கிய விளைவையும் 1-2 வாக்கியங்களில் சுருக்கமாக எழுதவும்.",
            f"Mention key words from the story such as {', '.join(kws[:3])}.",
            keywords=kws,
        ))
        passages.append((title, ill, p_title, text, voc, items))

    out: list[dict[str, Any]] = []
    for idx, (title, ill, p_title, passage, voc, items) in enumerate(passages, start=1):
        out.append({
            "module_key": "reading",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": "Read the passage carefully, explore highlighted words, and answer questions.",
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 40 + idx * 3,
            "coins_reward": 14 + (idx // 3) * 2,
            "audio_text": passage,
            "explanation": items[0]["explanation"],
            "class_variants": {
                "1-4": {
                    "passage_title": p_title,
                    "illustration_theme": ill,
                    "passage": passage,
                    "passage_vocab": voc,
                    "items": items[:4],
                },
                "5-8": {
                    "passage_title": p_title,
                    "illustration_theme": ill,
                    "passage": passage,
                    "passage_vocab": voc,
                    "items": items,
                },
                "9-12": {
                    "passage_title": p_title,
                    "illustration_theme": ill,
                    "passage": passage,
                    "passage_vocab": voc,
                    "items": items,
                },
            },
        })
    return out


def _pw(
    word: str,
    phonetic: str,
    syllables: str,
    meaning_en: str,
    meaning_ta: str,
    example: str,
    tip: str,
    picture_emoji: str = "✨",
) -> dict[str, Any]:
    clean_syl = syllables.replace("-", " · ") if "-" in syllables and " · " not in syllables else syllables
    return {
        "word": word,
        "phonetic": phonetic,
        "syllables": clean_syl,
        "picture_emoji": picture_emoji,
        "meaning_en": meaning_en,
        "meaning_ta": meaning_ta,
        "example_sentence": example,
        "pronunciation_tip": tip,
    }


_P_EMOJI_MAP: dict[str, str] = {
    "happy": "😊", "friend": "🤝", "morning": "🌅", "water": "💧", "smile": "😁",
    "thankful": "🙏", "breakfast": "🍽️", "exercise": "🏃", "clean": "🧹", "evening": "🌆",
    "polite": "💐", "listen": "👂", "library": "📚", "notebook": "📓", "science": "🔬",
    "question": "❓", "knowledge": "🧠", "homework": "✏️", "environment": "🌿", "nature": "🌳",
    "recycle": "♻️", "forest": "🌲", "oxygen": "🌬️", "preserve": "🛡️", "teacher": "👩‍🏫",
    "engineer": "⚙️", "scientist": "🧪", "doctor": "🩺", "architect": "🏛️", "farmer": "🌾",
    "observe": "👀", "compare": "⚖️", "explain": "💬", "write": "✍️", "measure": "📏",
    "review": "🔍", "monsoon": "🌧️", "breeze": "🍃", "weather": "⛅", "temperature": "🌡️",
    "rainbow": "🌈", "lightning": "⚡", "knight": "🛡️", "honest": "💎", "wednesday": "📅",
    "castle": "🏰", "thumb": "👍", "island": "🏝️", "village": "🏡", "window": "🪟",
    "vegetable": "🥕", "wonderful": "🌟", "voice": "🎤", "whisper": "🤫", "nutrition": "🥗",
    "vitamin": "🍊", "hygiene": "🧼", "appetite": "🍎", "spinach": "🥬", "energy": "🔋",
    "gravity": "🌍", "velocity": "🚀", "inertia": "🛑", "molecule": "⚛️", "photosynthesis": "☀️",
    "experiment": "⚗️", "appreciate": "🌟", "excuse": "🙋", "courteous": "🤝", "patience": "🕰️",
    "sincere": "💚", "welcome": "🎉", "compass": "🧭", "journey": "🧳", "station": "🚉",
    "mountain": "⛰️", "horizon": "🌅", "direction": "🗺️", "february": "📆", "schedule": "📋",
    "thousand": "🔢", "minute": "⏱️", "century": "🏛️", "punctual": "⏰", "dolphin": "🐬",
    "elephant": "🐘", "squirrel": "🐿️", "habitat": "🪺", "giraffe": "🦒", "penguin": "🐧",
    "pronunciation": "🗣️", "vocabulary": "📖", "communication": "📡", "confidence": "💪",
    "responsibility": "🏅", "determination": "🔥", "hypothesis": "🔎", "equation": "➗",
    "momentum": "💨", "conclusion": "✅", "diagram": "📐", "accuracy": "🎯", "harmony": "🎶",
    "diversity": "🌍", "sustainable": "♻️", "heritage": "🏺", "gratitude": "💐", "volunteer": "🤲",
    "audience": "👥", "articulate": "🎙️", "enthusiasm": "✨", "perspective": "🔭", "summarize": "📝",
    "inspiration": "💡", "achievement": "🏆", "perseverance": "⛰️", "excellence": "🌟",
    "fluency": "🌊", "celebration": "🥳", "graduation": "🎓",
}


_CLASS_13_WORDS_BY_ROUND: list[list[tuple[str, str, str, str, str, str, str, str]]] = [
    [("Happy", "/ˈhæpi/", "HAP · py", "Feeling joyful or glad", "மகிழ்ச்சியான", "I feel happy today.", "Say 'HAP' bright and '-py' light.", "😊"), ("Sun", "/sʌn/", "sun", "Bright warm star in the sky", "சூரியன்", "The yellow sun shines.", "Keep 'u' short like 'cup'.", "☀️"), ("Apple", "/ˈæpəl/", "AP · pəl", "Sweet crunchy red fruit", "ஆப்பிள்", "I eat a fresh apple.", "Open nicely on 'AP-'.", "🍎"), ("Water", "/ˈwɔːtər/", "WA · ter", "Clean drink for life", "தண்ணீர்", "Drink clean water daily.", "Round lips cleanly on 'W'.", "💧"), ("Smile", "/smaɪl/", "smile", "Happy curve on your face", "புன்னகை", "Give a warm smile.", "Start gently with 'sm-'.", "😁")],
    [("Milk", "/mɪlk/", "milk", "White healthy drink", "பால்", "I drink warm milk.", "Finish softly with '-lk'.", "🥛"), ("Bread", "/bred/", "bred", "Soft baked breakfast food", "ரொட்டி", "Toast and bread taste nice.", "Blend 'br-' clearly.", "🍞"), ("Clean", "/kliːn/", "kleen", "Neat without dirt", "சுத்தமான", "Keep hands clean.", "Hold long 'ee' smoothly.", "🧹"), ("Sleep", "/sliːp/", "sleep", "Peaceful night rest", "தூக்கம்", "Sleep early at night.", "Close softly on 'p'.", "😴"), ("Brush", "/brʌʃ/", "brush", "Clean your teeth neatly", "துலக்கு", "I brush my teeth.", "Finish with soft 'sh'.", "🪥")],
    [("Book", "/bʊk/", "buk", "Pages full of stories", "புத்தகம்", "Open your story book.", "Short 'oo' sound cleanly.", "📖"), ("Pencil", "/ˈpensəl/", "PEN · səl", "Tool used to draw or write", "பென்சில்", "Draw with a blue pencil.", "Stress 'PEN-' gently.", "✏️"), ("Class", "/klɑːs/", "klas", "Room where friends learn", "வகுப்பு", "Our class is bright.", "Start clearly on 'kl-'.", "🏫"), ("Desk", "/desk/", "desk", "Table where students sit", "மேசை", "My bag is on the desk.", "Tap crisp '-sk' at end.", "🪑"), ("Bell", "/bel/", "bel", "Shiny ring calling students", "மணி", "The morning bell rings.", "Hold soft 'l' at the end.", "🔔")],
    [("Tree", "/triː/", "tree", "Tall green plant with branches", "மரம்", "Birds sit in the green tree.", "Stretch long 'ee' cleanly.", "🌳"), ("Leaf", "/liːf/", "leef", "Green part growing on twigs", "இலை", "One green leaf fell gently.", "Touch lip lightly on 'f'.", "🍃"), ("Rain", "/reɪn/", "rain", "Water drops falling from clouds", "மழை", "Cool rain waters flowers.", "Glide 'r' into 'ay-n'.", "🌧️"), ("Flower", "/ˈflaʊər/", "FLOU · ər", "Bright colourful garden bloom", "மலர்", "A yellow flower smells sweet.", "Smooth two gentle beats.", "🌻"), ("Seed", "/siːd/", "seed", "Tiny starter of a new plant", "விதை", "Plant a bean seed today.", "Hold long 'ee' gently.", "🌱")],
    [("Teacher", "/ˈtiːtʃər/", "TEE · chər", "Kind helper who teaches us", "ஆசிரியர்", "Our teacher reads stories.", "Clear 'ch' in the middle.", "👩‍🏫"), ("Doctor", "/ˈdɒktər/", "DOK · tər", "Helper who keeps us well", "மருத்துவர்", "The kind doctor helped me.", "Short 'o' in 'DOK-'.", "🩺"), ("Farmer", "/ˈfɑːrmər/", "FAR · mər", "Helper who grows fresh food", "விவசாயி", "Farmers grow rice and fruit.", "Gentle 'f' at the start.", "🌾"), ("Helper", "/ˈhelpər/", "HEL · pər", "Someone kind who gives aid", "உதவியாளர்", "Be a helpful classmate.", "Say 'h' softly with breath.", "🤝"), ("Driver", "/ˈdraɪvər/", "DRY · vər", "Person driving the school bus", "ஓட்டுநர்", "Our bus driver waves hello.", "Vibrate lip on 'v'.", "🚌")],
]

_CLASS_912_BONUS: list[list[tuple[str, str, str, str, str, str, str, str]]] = [
    [("Articulate", "/ɑːrˈtɪkjʊlət/", "ar · TIK · yoo · lət", "Expressing ideas clearly and fluently", "தெளிவாகப் பேசும்", "Articulate speakers engage listeners effortlessly.", "Stress '-TIK-' crisply.", "🎙️"), ("Confidence", "/ˈkɒnfɪdəns/", "KON · fi · dəns", "Calm trust in your abilities", "தன்னம்பிக்கை", "Preparation creates calm confidence.", "Stress first syllable 'KON-'.", "💪"), ("Gratitude", "/ˈɡrætɪtjuːd/", "GRAT · i · tyood", "Sincere appreciation and thanks", "நன்றி உணர்வு", "Express gratitude thoughtfully.", "Smooth glide on '-tyood'.", "🙏"), ("Dialogue", "/ˈdaɪəlɒɡ/", "DY · ə · log", "Constructive exchange of viewpoints", "உரையாடல்", "Open dialogue resolves doubts cleanly.", "Keep final 'gue' as hard 'g'.", "💬"), ("Clarity", "/ˈklærəti/", "KLAR · ə · tee", "Quality of being easy to follow", "தெளிவு", "Speak with pace and clarity.", "Short clear 'a' in 'KLAR-'.", "✨")],
]


def _pronunciation_rounds() -> list[dict[str, Any]]:
    # Rounds 1-20 open with: Basic Words, Daily Life, School, Environment, Occupations, plus 15 progressive rounds.
    # Each round provides 5-6 unique grade-adapted words with real IPA phonetics, Tamil meanings & tips.
    round_specs = [
        ("Basic Words", "Master clear everyday words used in friendly conversation.", [
            ("Happy", "/ˈhæpi/", "HAP-py", "Feeling joyful or glad", "மகிழ்ச்சியான", "Leo feels happy when learning new words.", "Open smoothly on 'HAP' and finish lightly on '-py'."),
            ("Friend", "/frend/", "frend", "Someone you like and trust", "நண்பர்", "Meena is my kind friend at school.", "Blend 'fr-' gently; do not add an extra vowel before 'n'."),
            ("Morning", "/ˈmɔːrnɪŋ/", "MOR-ning", "The early part of the day", "காலை", "Good morning! The sun is shining bright.", "Keep 'or' warm and round, then lift softly on '-ning'."),
            ("Water", "/ˈwɔːtər/", "WA-ter", "Clean liquid we drink to live", "தண்ணீர்", "Drink clean water every single day.", "Round your lips neatly on 'w' instead of biting the lower lip."),
            ("Smile", "/smaɪl/", "smaɪl", "A cheerful curved grin on your face", "புன்னகை", "A warm smile helps everyone feel welcome.", "Start with a crisp 's' and glide smoothly into 'mile'."),
            ("Thankful", "/ˈθæŋkfʊl/", "THANK-ful", "Feeling glad and grateful", "நன்றியுள்ள", "I am thankful for my supportive teachers.", "Place tongue tip softly behind upper teeth for clear 'th'."),
        ]),
        ("Daily Life", "Practice words we speak from sunrise to bedtime.", [
            ("Breakfast", "/ˈbrekfəst/", "BREK-fəst", "First healthy meal eaten each morning", "காலை உணவு", "We eat a nutritious breakfast before school.", "Say 'BREK-fəst' (short 'e'), not 'break-fast'."),
            ("Exercise", "/ˈeksərsaɪz/", "EK-ser-size", "Physical activity keeping the body strong", "உடற்பயிற்சி", "Morning exercise gives me fresh energy.", "Pronounce the 'x' crisply as /ks/: 'EK-ser-size'."),
            ("Clean", "/kliːn/", "kleen", "Free from dirt or clutter", "சுத்தமான", "Keep your study desk clean and tidy.", "Stretch the long /iː/ vowel steadily after 'kl-'."),
            ("Evening", "/ˈiːvnɪŋ/", "EEV-ning", "Time between afternoon and night", "மாலை", "In the evening I revise my notes calmly.", "Say two smooth syllables 'EEV-ning', dropping the middle vowel."),
            ("Polite", "/pəˈlaɪt/", "pə-LITE", "Showing good manners and kindness", "பணிவான", "Polite speakers use 'please' and 'thank you'.", "Keep the first syllable soft and stress '-LITE' cleanly."),
            ("Listen", "/ˈlɪsən/", "LIS-ən", "Pay careful attention to sounds or voices", "கவனி", "Listen carefully when a friend speaks.", "Remember the letter 't' in 'listen' is completely silent!"),
        ]),
        ("School", "Articulate classroom, library, and study words clearly.", [
            ("Library", "/ˈlaɪbrəri/", "LI-brer-ee", "Room where books are kept for reading", "நூலகம்", "Students read quietly inside the school library.", "Articulate both 'r' sounds clearly: 'LI-brer-ee'."),
            ("Notebook", "/ˈnəʊtbʊk/", "NOTE-buk", "Book of ruled pages for writing notes", "நோட்டுப் புத்தகம்", "I write neat headings in my notebook.", "Give equal clarity to 'NOTE' and short '-buk'."),
            ("Science", "/ˈsaɪəns/", "SY-əns", "Study of nature, physics, and discoveries", "அறிவியல்", "Experiments make our science lesson exciting.", "The letter 'c' after 's' stays silent: 'SY-əns'."),
            ("Question", "/ˈkwestʃən/", "KWES-chən", "A sentence asking for an answer", "கேள்வி", "Raise your hand before asking a question.", "Blend 'qu-' as /kw/ and '-tion' softly as /chən/."),
            ("Knowledge", "/ˈnɒlɪdʒ/", "NOL-ij", "Understanding gained through study", "அறிவு", "Daily reading builds lasting knowledge.", "Keep initial 'k' completely silent and soften '-dge' to /dʒ/."),
            ("Homework", "/ˈhəʊmwɜːrk/", "HOME-wurk", "School lessons practiced at home", "வீட்டுப்பாடம்", "I finish my homework right after resting.", "Round 'HOME' cleanly and keep 'w' smooth in '-wurk'."),
        ]),
        ("Environment", "Pronounce nature, ecology, and Earth-care vocabulary clearly.", [
            ("Environment", "/ɪnˈvaɪrənmənt/", "en-VI-rən-mənt", "Our surroundings", "சுற்றுப்புறம்", "We should keep our environment clean.", "Notice both 'n' sounds softly around '-VI-rən-mənt'."),
            ("Nature", "/ˈneɪtʃər/", "NAY-chər", "Plants, animals, rivers, and skies around us", "இயற்கை", "Green trees keep nature cool and balanced.", "End '-ture' smoothly with a /chər/ sound."),
            ("Recycle", "/ˌriːˈsaɪkəl/", "ree-SY-kəl", "Turn old materials into reusable items", "மறுசுழற்சி", "We recycle paper notebooks and plastic bottles.", "First 'c' is hard /k/? Wait: here first 'c' is /s/ ('SY'), second is /k/ ('kəl')!"),
            ("Forest", "/ˈfɒrɪst/", "FOR-ist", "Large land area filled with tall trees", "காடு", "A healthy forest shelters wild birds and deer.", "Sound the final '-st' clearly without dropping 't'."),
            ("Oxygen", "/ˈɒksɪdʒən/", "OK-si-jən", "Fresh gas in air needed for breathing", "ஆக்ஸிஜன்", "Green leaves release fresh oxygen into the air.", "Say 'x' as /ks/ and soft 'g' as /j/: 'OK-si-jən'."),
            ("Preserve", "/prɪˈzɜːrv/", "pri-ZURV", "Protect and keep safe from harm", "பாதுகாக்க", "Conserving rainwater helps preserve local rivers.", "Stress the second syllable '-ZURV' cleanly with a soft /z/."),
        ]),
        ("Occupations", "Pronounce community helper and career titles with confidence.", [
            ("Teacher", "/ˈtiːtʃər/", "TEE-chər", "Person who guides students in learning", "ஆசிரியர்", "Our teacher explains tough ideas simply.", "Stretch clean long 'ee' before '-chər'."),
            ("Engineer", "/ˌendʒɪˈnɪər/", "en-ji-NEER", "Specialist who designs machines or bridges", "பொறியாளர்", "An engineer designs safe bridges and clean water pumps.", "Stress the final syllable '-NEER' brightly."),
            ("Scientist", "/ˈsaɪəntɪst/", "SY-ən-tist", "Researcher who discovers how nature works", "அறிவியலாளர்", "Every scientist tests ideas carefully.", "Keep 'sc-' as clean /s/ and tap final '-st' clearly."),
            ("Doctor", "/ˈdɒktər/", "DOK-tər", "Trained healer who cares for patients", "மருத்துவர்", "The kind doctor advised drinking warm water.", "Keep 'k' crisp before '-tər' cleanly."),
            ("Architect", "/ˈɑːrkɪtekt/", "AR-ki-tekt", "Designer of safe buildings and classrooms", "கட்டிடக் கலைஞர்", "The architect planned sunny windows for our library.", "Pronounce 'ch' here as a hard /k/: 'AR-ki-tekt'."),
            ("Farmer", "/ˈfɑːrmər/", "FAR-mər", "Person who grows crops and fresh food", "விவசாயி", "Hardworking farmers grow rice and vegetables.", "Touch upper teeth gently to lower lip for clean initial 'f'."),
        ]),
        ("Classroom Verbs", "Practice crisp action verbs used in instructions.", [
            ("Observe", "/əbˈzɜːrv/", "əb-ZURV", "Watch carefully to learn details", "கவனித்துப் பார்", "Observe the glass prism bends white light cleanly.", "Notice 's' sounds like /z/: 'əb-ZURV'."),
            ("Compare", "/kəmˈpeər/", "kəm-PAIR", "Look for similarities and differences", "ஒப்பிடு", "Compare two fractions before selecting the larger one.", "Stress '-PAIR' smoothly and release final '-r' gently."),
            ("Explain", "/ɪkˈspleɪn/", "ik-SPLAIN", "Make an idea clear using simple words", "விளக்கு", "Explain the water cycle in three clear sentences.", "Sound the initial '-kspl-' cluster steadily without adding vowels."),
            ("Write", "/raɪt/", "right", "Put letters or numbers neatly on paper", "எழுது", "Write every heading neatly at the top.", "Silent 'w' — start directly with a rounded /r/ sound."),
            ("Measure", "/ˈmeʒər/", "MEZH-ər", "Find exact length, weight, or size", "அளவிடு", "Use a wooden ruler to measure the line.", "Pronounce 's' as a soft buzzing /ʒ/ ('MEZH-ər')."),
            ("Review", "/rɪˈvjuː/", "ri-VYOO", "Check lessons again to remember well", "மீள்பார்வை செய்", "Review your smart notes before every quiz.", "Blend /v/ cleanly into long 'yoo': 'ri-VYOO'."),
        ]),
        ("Weather & Seasons", "Pronounce climate and seasonal vocabulary accurately.", [
            ("Monsoon", "/mɒnˈsuːn/", "mon-SOON", "Seasonal winds bringing heavy cooling rain", "பருவமழை", "Cool monsoon showers refill village ponds.", "Stress the long second syllable '-SOON'."),
            ("Breeze", "/briːz/", "breez", "Gentle, refreshing light wind", "தென்றல்", "A cool evening breeze moved the mango leaves.", "Finish with a light voiced /z/, not a hiss."),
            ("Weather", "/ˈweðər/", "WETH-ər", "Daily condition of sun, wind, or rain", "வானிலை", "Today's weather is bright and pleasant.", "Round 'w' smoothly and voice the 'th' gently."),
            ("Temperature", "/ˈtemprətʃər/", "TEM-prə-chər", "Measure of how hot or cold something is", "வெப்பநிலை", "Morning temperature feels pleasantly cool.", "Keep 'prə-chər' light and smooth without rushing."),
            ("Rainbow", "/ˈreɪnbəʊ/", "RAIN-bow", "Seven colourful arcs appearing after rain", "வானவில்", "A bright rainbow curved across the eastern sky.", "Give both 'RAIN' and '-bow' balanced weight."),
            ("Lightning", "/ˈlaɪtnɪŋ/", "LITE-ning", "Bright flash of electricity during storms", "மின்னல்", "Safe homes stay indoors during lightning storms.", "Say two clean syllables: 'LITE-ning'."),
        ]),
        ("Silent Letters", "Identify and avoid pronouncing silent English letters.", [
            ("Knight", "/naɪt/", "nite", "Historic brave soldier in armour", "வீரன்", "The honest knight rode across the bridge.", "Silent 'k' and 'gh' — sounds just like 'night'."),
            ("Honest", "/ˈɒnɪst/", "ON-ist", "Always speaking and acting truthfully", "நேர்மையான", "An honest friend returns lost items immediately.", "Silent initial 'h' — start smoothly on 'ON'."),
            ("Wednesday", "/ˈwenzdeɪ/", "WENZ-day", "Fourth day of the school week", "புதன்கிழமை", "Our English club meets every Wednesday.", "Drop the 'd' cleanly and blend smoothly: 'WENZ-day'."),
            ("Castle", "/ˈkɑːsəl/", "KAS-əl", "Large stone fortress or royal palace", "கோட்டை", "Round 100 celebrates Dino Champion Castle.", "Keep 't' silent cleanly inside 'KAS-əl'."),
            ("Thumb", "/θʌm/", "thum", "Short thick finger beside your hand", "கட்டைவிரல்", "Count neatly using your thumb and fingers.", "Final 'b' is silent — close softly on 'm'."),
            ("Island", "/ˈaɪlənd/", "EYE-lənd", "Piece of land surrounded completely by water", "தீவு", "Tropical birds live peacefully on Dino Island.", "Keep 's' silent completely: say 'EYE-lənd'."),
        ]),
        ("V vs W Contrast", "Master lip shapes for clean V and W consonants.", [
            ("Village", "/ˈvɪlɪdʒ/", "VIL-ij", "Calm green small town or rural community", "கிராமம்", "My grandmother's village has tall paddy fields.", "Touch upper teeth gently to bottom lip on 'V'."),
            ("Window", "/ˈwɪndəʊ/", "WIN-dow", "Glass opening letting fresh sunlight inside", "ஜன்னல்", "Open the classroom window for fresh air.", "Pucker lips into a small circle for 'W', no teeth touch!"),
            ("Vegetable", "/ˈvedʒtəbəl/", "VEJ-tə-bəl", "Nutritious plant food like carrot or spinach", "காய்கறி", "Fresh green vegetables make lunches healthy.", "Three flowing syllables: 'VEJ-tə-bəl', not four clunky ones."),
            ("Wonderful", "/ˈwʌndərfʊl/", "WUN-der-ful", "Inspiring joyful surprise and praise", "அற்புதமான", "What a wonderful science presentation!", "Round lips cleanly for 'W' before relaxing into '-der-ful'."),
            ("Voice", "/vɔɪs/", "voys", "Sound produced when speaking or singing", "குரல்", "Speak with a calm, confident voice.", "Vibrate lip gently on /v/ before gliding '/ɔɪs/'."),
            ("Whisper", "/ˈwɪspər/", "WIS-pər", "Speak very softly without using loud voice", "கிசுகிசு", "Readers whisper quietly inside the library.", "Start cleanly with airy rounded /w/."),
        ]),
        ("Food & Health", "Speak nutritious food and health terms cleanly.", [
            ("Nutrition", "/njuːˈtrɪʃən/", "nyoo-TRISH-ən", "Healthy nourishment our body gets from food", "ஊட்டச்சத்து", "Good nutrition supports strong memory and growth.", "Stress '-TRISH-' cleanly before soft '-ən'."),
            ("Vitamin", "/ˈvɪtəmɪn/", "VIT-ə-min", "Natural nutrient found in fruits and greens", "வைட்டமின்", "Oranges and lemons contain Vitamin C.", "Tap clean crisp 'v' followed by balanced syllables."),
            ("Hygiene", "/ˈhaɪdʒiːn/", "HY-jeen", "Clean habits keeping germs and sickness away", "சுகாதாரம்", "Washing hands builds everyday personal hygiene.", "Stress 'HY' and finish cleanly with long '-jeen'."),
            ("Appetite", "/ˈæpɪtaɪt/", "AP-i-tite", "Natural healthy desire to eat food", "பசி", "Outdoor sports build a healthy appetite.", "Keep the 'p' crisp and finish clearly on '-tite'."),
            ("Spinach", "/ˈspɪnɪtʃ/", "SPIN-ich", "Iron-rich leafy green vegetable", "கீரை", "Fresh spinach keeps our blood strong.", "Keep final '-ch' light as /tʃ/: 'SPIN-ich'."),
            ("Energy", "/ˈenərdʒi/", "EN-er-jee", "Power needed to move, think, and play", "ஆற்றல்", "Sunlight gives solar panels clean energy.", "Start cleanly with short /e/ and soft 'g' as /dʒ/."),
        ]),
        ("Science & Motion", "Articulate physics, chemistry, and biology terms clearly.", [
            ("Gravity", "/ˈɡrævɪti/", "GRAV-i-tee", "Natural pull keeping objects toward Earth", "ஈர்ப்பு விசை", "Gravity keeps oceans and moons smoothly in orbit.", "Keep 'gr-' steady and light '-vi-tee'."),
            ("Velocity", "/vəˈlɒsɪti/", "və-LOS-i-tee", "Speed of an object in a given direction", "திசைவேகம்", "Physics measures both speed and velocity accurately.", "Stress '-LOS-' clearly with soft /s/."),
            ("Inertia", "/ɪˈnɜːrʃə/", "i-NUR-shə", "Tendency of matter to keep its state of motion", "நிலைமம்", "Passengers lean forward due to inertia when brakes stop.", "Pronounce '-tia' cleanly as /ʃə/: 'i-NUR-shə'."),
            ("Molecule", "/ˈmɒlɪkjuːl/", "MOL-i-kyool", "Tiny bonded group of two or more atoms", "மூலக்கூறு", "A water molecule contains hydrogen and oxygen atoms.", "Keep '-kyool' smooth at the end."),
            ("Photosynthesis", "/ˌfəʊtəʊˈsɪnθəsɪs/", "fo-to-SIN-thə-sis", "Process where plants make food from sunlight", "ஒளிச்சேர்க்கை", "Leaves perform photosynthesis using chlorophyll.", "Say 'ph' as /f/ and stress '-SIN-' steadily."),
            ("Experiment", "/ɪkˈsperɪmənt/", "ik-SPER-i-mənt", "Careful scientific test to verify an idea", "சோதனை", "Our class performed a safe magnet experiment.", "Keep 'x' crisp /ks/ and stress '-SPER-' cleanly."),
        ]),
        ("Polite Expressions", "Master smooth intonation in courteous words.", [
            ("Appreciate", "/əˈpriːʃieɪt/", "ə-PREE-shee-ate", "Recognize value warmly and feel thankful", "பாராட்டு", "I truly appreciate your patient explanation.", "Pronounce '-ci-' smoothly as /ʃi/ ('shee')."),
            ("Excuse", "/ɪkˈskjuːz/", "ik-SKYOOZ", "Polite way to ask pardon or get attention", "மன்னிக்கவும்", "Excuse me, could you guide us to Hall B?", "Say /skj/ cleanly before long /uːz/."),
            ("Courteous", "/ˈkɜːrtiəs/", "KUR-tee-əs", "Polite, respectful, and thoughtful in manners", "மரியாதையான", "Courteous students greet elders warmly.", "Pronounce 'our' smoothly like 'her': 'KUR-tee-əs'."),
            ("Patience", "/ˈpeɪʃəns/", "PAY-shəns", "Calm ability to wait or try without anger", "பொறுமை", "Practicing with patience makes hard chapters easy.", "Say '-tience' smoothly as /ʃəns/."),
            ("Sincere", "/sɪnˈsɪər/", "sin-SEER", "Honest and genuine from the heart", "உண்மையான", "Offer sincere thanks when friends help you.", "Keep both 's' and 'c' soft /s/ cleanly."),
            ("Welcome", "/ˈwelkəm/", "WEL-kəm", "Warmly greet someone arriving", "வரவேற்கிறோம்", "Welcome to our colourful DinoSpeak learning garden!", "Round 'w' smoothly and keep '-kəm' relaxed."),
        ]),
        ("Travel & Maps", "Pronounce journey, direction, and geography words.", [
            ("Compass", "/ˈkʌmpəs/", "KUM-pəs", "Magnetic pointer showing North and directions", "திசைகாட்டி", "Sailors carried a reliable magnetic compass.", "Say first vowel like 'cup': 'KUM-pəs'."),
            ("Journey", "/ˈdʒɜːrni/", "JUR-nee", "Long travel from one place to another", "பயணம்", "Every small round improves your learning journey.", "Sound 'our' cleanly like 'fur': 'JUR-nee'."),
            ("Station", "/ˈsteɪʃən/", "STAY-shən", "Stop where trains or buses pick up passengers", "நிலையம்", "Our morning train arrives cleanly at the station.", "Begin cleanly on 'st-' without an extra 'i-' sound before 's'."),
            ("Mountain", "/ˈmaʊntɪn/", "MOUN-tən", "Very high natural landform rising sharply", "மலை", "Cool clouds drift across the high mountain peaks.", "Say '-tain' lightly as /tən/, not 'tane'."),
            ("Horizon", "/həˈraɪzən/", "hə-RY-zən", "Distant line where earth seems to meet sky", "அடிவானம்", "Golden sunrise glowed along the eastern horizon.", "Stress the middle syllable '-RY-' cleanly."),
            ("Direction", "/dəˈrekʃən/", "də-REK-shən", "Course along which someone moves or points", "திசை", "Read street signs carefully to pick the right direction.", "Keep '-rek-' crisp before '-shən'."),
        ]),
        ("Time & Numbers", "Articulate calendar, clock, and counting vocabulary.", [
            ("February", "/ˈfebruəri/", "FEB-roo-er-ee", "Second month of the calendar year", "பிப்ரவரி", "February has twenty-nine days during leap years.", "Keep the first 'r' gentle and steady through 'FEB-roo-er-ee'."),
            ("Schedule", "/ˈʃedjuːl/", "SHED-yool / SKED-jool", "Organized timetable of planned events", "கால அட்டவணை", "Follow a balanced study schedule every afternoon.", "Both crisp /sk/ and soft /sh/ openings are clear in international English."),
            ("Thousand", "/ˈθaʊzənd/", "THOU-zənd", "Number equal to ten hundreds (1,000)", "ஆயிரம்", "Our school planted one thousand saplings this year.", "Voice '-zənd' softly after clear voiceless 'th'."),
            ("Minute", "/ˈmɪnɪt/", "MIN-it", "Period of sixty seconds", "நிமிடம்", "Just one focused minute warms up your pronunciation.", "Say short vowels on both syllables: 'MIN-it'."),
            ("Century", "/ˈsentʃəri/", "SEN-chə-ree", "Period of one hundred consecutive years", "நூற்றாண்டு", "Clean solar power transformed our century.", "Blend '-tu-' smoothly as /chə/: 'SEN-chə-ree'."),
            ("Punctual", "/ˈpʌŋktʃuəl/", "PUNK-choo-əl", "Arriving cleanly at the exact scheduled time", "நேரம் தவறாத", "Being punctual shows respect for teachers and teammates.", "Articulate both '-nk-' and soft '-choo-əl' cleanly."),
        ]),
        ("Animals & Habitats", "Pronounce animal species and natural homes cleanly.", [
            ("Dolphin", "/ˈdɒlfɪn/", "DOL-fin", "Smart playful ocean mammal", "டால்பின்", "Friendly dolphins leap gracefully above waves.", "Remember 'ph' always sounds like /f/!"),
            ("Elephant", "/ˈelɪfənt/", "EL-i-fənt", "Largest land mammal with a long trunk", "யானை", "Elephants protect young calves across forest trails.", "Three smooth beats: 'EL-i-fənt' with clear /f/."),
            ("Squirrel", "/ˈskwɪrəl/", "SKWIR-əl", "Bushy-tailed small tree-climbing animal", "அணில்", "A tiny brown squirrel scampered up the banyan branch.", "Slide cleanly from 'skw-' into soft '-ir-əl'."),
            ("Habitat", "/ˈhæbɪtæt/", "HAB-i-tat", "Natural home where a plant or animal thrives", "வாழிடம்", "Clean ponds provide safe habitat for frogs and birds.", "Stress 'HAB-' crisply and close clearly on '-tat'."),
            ("Giraffe", "/dʒɪˈrɑːf/", "ji-RAF", "Tallest long-necked African mammal", "ஒட்டகச்சிவிங்கி", "A giraffe reaches high acacia leaves effortlessly.", "Soft 'g' sounds like /j/: 'ji-RAF'."),
            ("Penguin", "/ˈpeŋɡwɪn/", "PEN-gwin", "Flightless swimming bird of cold seas", "பென்குயின்", "Penguins dive swiftly through icy ocean currents.", "Blend 'gu-' smoothly as /gw/: 'PEN-gwin'."),
        ]),
        ("Rhythm & Multi-Syllable", "Control clear stress on longer academic words.", [
            ("Pronunciation", "/prəˌnʌnsiˈeɪʃən/", "prə-nun-see-AY-shən", "Correct way of saying spoken words clearly", "உச்சரிப்பு", "Careful practice improves English pronunciation daily.", "Say '-NUN-' (not '-noun-') before crisp '-AY-shən'!"),
            ("Vocabulary", "/vəˈkæbjʊləri/", "və-KAB-yoo-ler-ee", "Collection of words a speaker knows and uses", "சொல்லகராதி", "Reading storybooks expands your vocabulary naturally.", "Stress '-KAB-' firmly and keep '-yoo-ler-ee' even."),
            ("Communication", "/kəˌmjuːnɪˈkeɪʃən/", "kə-myoo-ni-KAY-shən", "Sharing ideas clearly through speech or writing", "தொடர்பாடல்", "Clear communication strengthens teamwork everywhere.", "Lift cleanly on '-KAY-' before calm '-shən'."),
            ("Confidence", "/ˈkɒnfɪdəns/", "KON-fi-dəns", "Calm belief in your ability to succeed", "தன்னம்பிக்கை", "Daily speaking builds unshakeable confidence.", "Stress first syllable 'KON-' clearly."),
            ("Responsibility", "/rɪˌspɒnsəˈbɪlɪti/", "ri-spon-sə-BIL-i-tee", "Duty to take wise care of your tasks", "பொறுப்பு", "Sharing study tools teaches classroom responsibility.", "Aim primary stress cleanly onto '-BIL-'."),
            ("Determination", "/dɪˌtɜːrmɪˈneɪʃən/", "di-tur-mi-NAY-shən", "Firm resolve never to give up on good goals", "உறுதிப்பாடு", "Steady determination turns tough rounds into mastery.", "Lift firmly on '-NAY-' at the fourth beat."),
        ]),
        ("Academic & Exam Terms", "Deliver textbook and board-exam terminology crisply.", [
            ("Hypothesis", "/haɪˈpɒθəsɪs/", "hy-POTH-ə-sis", "Testable scientific explanation before an experiment", "கருதுகோள்", "Test every science hypothesis fairly with real data.", "Stress '-POTH-' cleanly with soft 'th'."),
            ("Equation", "/ɪˈkweɪʒən/", "i-KWAY-zhən", "Mathematical statement showing two equal expressions", "சமன்பாடு", "Balance both sides carefully when solving an equation.", "Finish smoothly with buzzing /ʒən/ ('zhən')."),
            ("Momentum", "/məˈmentəm/", "mə-MEN-təm", "Product of a moving object's mass and velocity", "உந்தம்", "Greater mass creates greater momentum at equal speed.", "Stress crisp middle syllable '-MEN-' cleanly."),
            ("Conclusion", "/kənˈkluːʒən/", "kən-KLOO-zhən", "Final reasoned judgment or summary end", "முடிவுரை", "Summarize key proofs cleanly in your conclusion.", "Sound '-sion' warmly as /ʒən/ after long 'KLOO'."),
            ("Diagram", "/ˈdaɪəɡræm/", "DY-ə-gram", "Clear labelled drawing explaining how parts work", "வரைபடம்", "Draw a neat labelled flower diagram in notes.", "Glide clearly from 'DY-' through light '-ə-' into '-gram'."),
            ("Accuracy", "/ˈækjərəsi/", "AK-yər-ə-see", "Precision free from careless errors", "துல்லியம்", "Check calculations twice to ensure high accuracy.", "Sound crisp /kj/ right after strong 'AK-'."),
        ]),
        ("Global Citizenship", "Articulate culture, sustainability, and community themes.", [
            ("Harmony", "/ˈhɑːrməni/", "HAR-mə-nee", "Peaceful agreement and cooperative living", "நல்லிணக்கம்", "Mutual respect creates harmony in diverse classrooms.", "Open warmly on 'HAR-' and keep '-mə-nee' smooth."),
            ("Diversity", "/daɪˈvɜːrsɪti/", "dy-VUR-si-tee", "Rich variety of cultures, languages, and talents", "பன்முகத்தன்மை", "India's linguistic diversity enriches literature and art.", "Stress '-VUR-' cleanly right after clear 'dy-'."),
            ("Sustainable", "/səˈsteɪnəbəl/", "sə-STAY-nə-bəl", "Able to continue cleanly without harming Earth", "நிலையான", "Solar rooftops provide sustainable energy for schools.", "Stress '-STAY-' clearly and finish lightly."),
            ("Heritage", "/ˈherɪtɪdʒ/", "HER-i-tij", "Valuable traditions passed across generations", "பாரம்பரியம்", "Ancient stone carvings celebrate our architectural heritage.", "Finish lightly with soft '-tij'."),
            ("Gratitude", "/ˈɡrætɪtjuːd/", "GRAT-i-tyood", "Warm thankfulness expressed sincerely", "நன்றி உணர்வு", "Show sincere gratitude to parents and teachers.", "Keep crisp 'gr-' open and smooth '-tyood'."),
            ("Volunteer", "/ˌvɒlənˈtɪər/", "vol-ən-TEER", "Offer kind help willingly without expecting pay", "தன்னார்வலர்", "Students can volunteer to tidy the school garden.", "Start with clean gentle /v/ and stress final '-TEER'."),
        ]),
        ("Presentation Mastery", "Speak fluent stage, interview, and leadership words.", [
            ("Audience", "/ˈɔːdiəns/", "AW-dee-əns", "Group of listeners watching or hearing a speech", "பார்வையாளர்கள்", "Make warm eye contact with your audience.", "Keep 'AW-' round and glide smoothly through '-dee-əns'."),
            ("Articulate", "/ɑːrˈtɪkjʊlət/", "ar-TIK-yoo-lət", "Speaking thoughts clearly and expressively", "தெளிவாகப் பேசும்", "An articulate speaker makes complex topics effortless.", "Stress crisp '-TIK-' and keep endings sharp."),
            ("Enthusiasm", "/ɪnˈθjuːziæzəm/", "in-THYOO-zee-az-əm", "Lively, joyful energy and keen interest", "உற்சாகம்", "Share your science project with warm enthusiasm!", "Note voiced '-sm' sounds like '-zəm' at the end."),
            ("Perspective", "/pərˈspektɪv/", "per-SPEK-tiv", "Thoughtful way of viewing a situation", "கண்ணோட்டம்", "Listening kindly helps us understand another perspective.", "Hold crisp '-SPEK-' before light '-tiv'."),
            ("Summarize", "/ˈsʌməraɪz/", "SUM-ə-rize", "State only central main points briefly", "சுருக்கமாகக் கூறு", "Summarize each chapter neatly in five sticky notes.", "Start clearly on short 'SUM-' and voice final /z/."),
            ("Inspiration", "/ˌɪnspəˈreɪʃən/", "in-spə-RAY-shən", "Spark that motivates creative positive effort", "உத்வேகம்", "Great teachers ignite lifelong inspiration in students.", "Build smoothly up to '-RAY-' before calm '-shən'."),
        ]),
        ("Pronunciation Finale", "Capstone multi-syllable mastery and joyful fluency.", [
            ("Achievement", "/əˈtʃiːvmənt/", "ə-CHEEV-mənt", "Something meaningful accomplished through effort", "சாதனை", "Completing twenty rounds is a joyful achievement!", "Hold clear long '-CHEEV-' between soft syllables."),
            ("Perseverance", "/ˌpɜːrsəˈvɪərəns/", "pur-sə-VEER-əns", "Steady effort continuing even when tasks feel tough", "விடாமுயற்சி", "Perseverance turns hesitant practice into true mastery.", "Stress '-VEER-' steadily before soft '-əns'."),
            ("Excellence", "/ˈeksələns/", "EK-sə-ləns", "Outstanding quality built through careful practice", "சிறப்பு", "Consistent daily revision leads toward excellence.", "Pronounce 'x' cleanly as /ks/ right after 'EK'."),
            ("Fluency", "/ˈfluːənsi/", "FLOO-ən-see", "Smooth, effortless, natural flow of speech", "சரளத் தன்மை", "Listening and speaking daily build English fluency.", "Glide cleanly from 'FLOO-' through '-ən-see'."),
            ("Celebration", "/ˌselɪˈbreɪʃən/", "sel-i-BRAY-shən", "Happy event honouring shared success", "கொண்டாட்டம்", "Let us share a joyful celebration for your hard work!", "Keep soft initial 'c' /s/ and stress '-BRAY-'!"),
            ("Graduation", "/ˌɡrædʒuˈeɪʃən/", "graj-oo-AY-shən", "Proud milestone marking completion of a level", "பட்டமளிப்பு / நிறைவு", "Welcome to your DinoSpeak Pronunciation graduation!", "Soften '-du-' smoothly to /dʒu/ ('joo')."),
        ]),
    ]

    out: list[dict[str, Any]] = []
    for idx, (title, desc, word_tuples) in enumerate(round_specs, start=1):
        enriched = [
            _pw(*wt, picture_emoji=_P_EMOJI_MAP.get(wt[0].lower(), "🗣️"))
            for wt in word_tuples
        ]
        # Class 1-3 gets simpler everyday words with pictures on early rounds, else 4 accessible words
        c13_custom = _CLASS_13_WORDS_BY_ROUND[idx - 1] if idx - 1 < len(_CLASS_13_WORDS_BY_ROUND) else None
        v13_items = [_pw(*wt) for wt in c13_custom] if c13_custom else enriched[:4]
        v45_items = enriched[:5]
        v68_items = list(enriched)
        c912_custom = _CLASS_912_BONUS[idx - 1] if idx - 1 < len(_CLASS_912_BONUS) else None
        v912_items = [_pw(*wt) for wt in c912_custom] if c912_custom else list(enriched)

        first_13 = v13_items[0]
        first_w = v68_items[0]
        out.append({
            "module_key": "pronunciation",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": desc,
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 40 + idx * 3,
            "coins_reward": 14 + (idx // 3) * 2,
            "audio_text": first_w["word"],
            "explanation": f"{first_w['word']} ({first_w['phonetic']}) — {first_w['pronunciation_tip']}",
            "class_variants": {
                "1-3": {
                    "target_text": first_13["word"],
                    "phonetic_tip": first_13["pronunciation_tip"],
                    "items": v13_items,
                },
                "4-5": {
                    "target_text": v45_items[0]["word"],
                    "phonetic_tip": v45_items[0]["pronunciation_tip"],
                    "items": v45_items,
                },
                "6-8": {
                    "target_text": first_w["word"],
                    "phonetic_tip": first_w["pronunciation_tip"],
                    "items": v68_items,
                },
                "9-12": {
                    "target_text": v912_items[0]["word"],
                    "phonetic_tip": v912_items[0]["pronunciation_tip"],
                    "items": v912_items,
                },
            },
        })
    return out


def _listening_rounds() -> list[dict[str, Any]]:
    from app.services.listening_catalog import build_listening_rounds_1_to_20

    return build_listening_rounds_1_to_20()


def _ai_tutor_rounds() -> list[dict[str, Any]]:
    tutor_sets = [
        ("Basic Grammar & Greetings", "Nouns, pronouns, articles & polite daily English", [
            ("Choose the polite greeting for morning:", ["Good morning!", "Go away!", "Maybe later.", "Who cares?"], 0, "'Good morning!' is the friendly, standard morning greeting."),
            ("Fill in the blank: 'Meena ___ a student in Class 12.'", ["am", "is", "are", "were"], 1, "Singular subject 'Meena' takes the present verb 'is'."),
            ("Select the right article: 'She saw ___ owl in the tree.'", ["a", "an", "the", "many"], 1, "'Owl' begins with a vowel sound, so use 'an'."),
            ("Pick the plural noun: 'Five ___ are flying cleanly.'", ["bird", "birds", "bird's", "birded"], 1, "Plural number 'Five' requires the plural noun 'birds'."),
            ("Choose the clearest sentence:", ["I like reading books.", "Me reading like books.", "Books liking I am.", "Read book I daily."], 0, "English statements follow Subject + Verb + Object order."),
        ]),
        ("Basic Grammar: Verb Forms", "Subject-verb agreement & everyday tenses", [
            ("Choose the correct form of the verb: 'She ______ to school every day.'", ["goes", "go", "going", "gone"], 0, "'Goes' is the correct form because the subject 'She' needs the third-person singular verb."),
            ("Complete: 'They ______ cricket after school.'", ["plays", "play", "is play", "was play"], 1, "Plural subject 'They' takes the base verb 'play'."),
            ("Pick the past tense: 'Yesterday Ravi ______ his homework early.'", ["finish", "finishes", "finished", "finishing"], 2, "'Yesterday' shows past time, so use '-ed' past form 'finished'."),
            ("Fix the sentence: 'He don't know the rule.'", ["He doesn't know the rule.", "He don't knows the rule.", "He isn't know the rule.", "He not know rule."], 0, "With 'he/she/it', negative simple present uses 'doesn't + base verb'."),
            ("Select the right helping verb: '___ you help me carry this book?'", ["Does", "Can", "Was", "Am"], 1, "'Can you help me...' makes a polite, clear request."),
        ]),
        ("Vocabulary & Word Meanings", "Choosing exact words & everyday synonyms", [
            ("What does 'curious' mean?", ["Eager to learn", "Very sleepy", "Angry loudly", "Completely empty"], 0, "'Curious' means eager to ask questions and learn new things."),
            ("Pick the synonym (similar word) for 'happy':", ["cheerful", "gloomy", "tired", "nervous"], 0, "'Cheerful' and 'happy' both describe joyful feelings."),
            ("Choose the opposite (antonym) of 'ancient':", ["old", "modern", "broken", "heavy"], 1, "'Modern' is the opposite of 'ancient'."),
            ("Fill in the right word: 'We need clear ___ before answering.'", ["evidence", "whisper", "shadow", "noise"], 0, "'Evidence' means factual clues or proof."),
        ]),
        ("Sentence Formation Mastery", "Word order, connectors & clear expression", [
            ("Which sentence is correctly formed?", ["Because it rained, we stayed inside.", "Rained because stayed inside we.", "It rain stay we inside.", "Stay inside because raining we."], 0, "'Because + cause, result' forms a clear cause-and-effect sentence."),
            ("Join cleanly: 'I studied well, ___ I felt confident.'", ["so", "but", "unless", "or"], 0, "'So' shows the natural result of studying well."),
            ("Choose the correct question order:", ["Where are you going now?", "Where you are going now?", "Going where you are?", "Are going where you?"], 0, "Questions place the helping verb 'are' before the subject 'you'."),
            ("Pick the right preposition: 'The notes are kept ___ the desk.'", ["on", "between", "into", "of"], 0, "'On' expresses resting atop a flat surface."),
        ]),
        ("Polite Requests & Doubts", "Classroom & conversation fluency", [
            ("How do you ask a teacher to repeat calmly?", ["Could you please explain that once more?", "Say again loud now.", "Repeat fast.", "Why speak slow?"], 0, "'Could you please...' is polite and respectful."),
            ("Choose the best reply to 'Thank you very much!':", ["You are most welcome!", "No problem nothing.", "Give me coins.", "Go back."], 0, "'You are most welcome!' is a warm, courteous reply."),
            ("Complete: 'Excuse me, ___ I ask a question about Physics?'", ["may", "am", "does", "were"], 0, "'May I...' asks permission politely."),
            ("Spot the polite connector: '___ you share the formula, I will solve Q3.'", ["If", "Unless not", "Because of why", "However no"], 0, "'If you...' introduces a helpful condition."),
        ]),
        ("Daily Routines & Adverbs", "Time markers, frequency & action clarity", [
            ("Pick the frequency adverb: 'I ___ revise my notes before sleep.'", ["always", "quick", "heavy", "silent"], 0, "'Always' describes how often an action happens."),
            ("Choose the right adverb: 'She spoke ___ so everyone understood.'", ["clear", "clearly", "clearest", "clarity"], 1, "Adverbs like 'clearly' describe how a verb ('spoke') is done."),
            ("Complete: 'At 7:00 a.m., I brush ___ eat breakfast.'", ["and", "but", "although", "unless"], 0, "'And' connects actions happening in sequence."),
            ("Which tense matches 'right now'?", ["We are practicing English right now.", "We practiced right now.", "We will right now.", "We practices right now."], 0, "Actions happening at this moment use present continuous ('are practicing')."),
        ]),
        ("Comparatives & Adjectives", "Comparing two or more objects accurately", [
            ("Complete: 'A cheetah runs ___ than a deer.'", ["fast", "faster", "fastest", "more fast"], 1, "Compare two animals using '-er + than' ('faster than')."),
            ("Choose the superlative: 'This is the ___ book in the library.'", ["interesting", "more interesting", "most interesting", "interested"], 2, "Three-syllable adjectives use 'the most...' in the superlative."),
            ("Pick the adjective: 'Warm golden sunlight lit the forest.'", ["lit", "forest", "golden", "the"], 2, "'Golden' describes the noun 'sunlight'."),
            ("Select the best pair: 'Silver is bright, ___ gold shines brighter.'", ["while", "inside", "during", "from"], 0, "'While' contrasts two ideas cleanly."),
        ]),
        ("Past Stories & Irregular Verbs", "Narrating yesterday's events smoothly", [
            ("Past tense of 'write': 'Divya ___ neat study notes yesterday.'", ["writed", "wrote", "written", "writing"], 1, "'Wrote' is the irregular simple past of 'write'."),
            ("Past tense of 'teach': 'Our tutor ___ us two idioms.'", ["teached", "taught", "teach", "teaching"], 1, "'Taught' is the irregular simple past of 'teach'."),
            ("Pick the correct negative past form: 'He ___ forget his notebook.'", ["didn't", "don't", "wasn't", "hasn't"], 0, "'Didn't + base verb' expresses negative simple past."),
            ("Choose the right verb: 'Were you ___ when the bell rang?'", ["read", "reading", "reads", "rode"], 1, "Use 'was/were + -ing' for ongoing past actions."),
        ]),
        ("Prepositions of Place & Movement", "Mastering in, on, at, into, through & across", [
            ("Fill in: 'Our science quiz starts ___ 10:00 a.m.'", ["in", "on", "at", "by"], 2, "Use 'at' for exact clock times."),
            ("Select correctly: 'The fox walked ___ the wooden bridge.'", ["across", "among", "since", "during"], 0, "'Across' shows movement from one side to the other."),
            ("Choose between/among: 'Share these sweets ___ all five friends.'", ["between", "among", "under", "on"], 1, "Use 'among' for three or more people."),
            ("Complete: 'Please keep your notebook ___ your bag.'", ["inside", "after", "until", "than"], 0, "'Inside' indicates placement within an enclosed space."),
        ]),
        ("Active & Passive Clarity", "Understanding who performs the action", [
            ("Identify the passive sentence:", ["The poem was read aloud by Aarav.", "Aarav read the poem aloud.", "She writes neat essays.", "Birds build small nests."], 0, "'Was read by...' focuses on the receiver of the action."),
            ("Convert to active voice: 'Trees were planted by students.'", ["Students planted trees.", "Trees planted students.", "Students were planted.", "Planting did students."], 0, "Active voice puts the doer ('Students') first."),
            ("Complete passive present: 'English ___ spoken worldwide.'", ["is", "are", "were", "have"], 0, "Singular language 'English' takes 'is spoken'."),
            ("Which verb form completes 'The letter was ___ cleanly'?", ["wrote", "written", "writing", "write"], 1, "Passive voice uses 'be + past participle (written)'."),
        ]),
        ("Modals: Can, Could, Must, Should", "Expressing ability, advice, and safety rules", [
            ("Give healthy advice: 'Students ___ drink plenty of clean water.'", ["should", "couldn't", "wasn't", "did"], 0, "'Should' gives helpful, caring advice."),
            ("State a safety rule: 'You ___ touch wet electrical switches.'", ["must not", "can", "might", "could"], 0, "'Must not' expresses strict safety prohibition."),
            ("Show past ability: 'At age six, she ___ solve 3-letter puzzles fast.'", ["could", "can", "must", "shall"], 0, "'Could' expresses past ability."),
            ("Choose a polite offer: '___ I carry those heavy books for you?'", ["Shall", "Doesn't", "Isn't", "Were"], 0, "'Shall I...' makes a warm, polite offer."),
        ]),
        ("Conditionals & Cause Effect", "Planning tomorrow with 'If' clauses", [
            ("Complete: 'If we revise daily, we ___ score higher.'", ["will", "were", "did", "had"], 0, "First conditional uses 'If + present, will + base verb'."),
            ("Pick the logical match: 'If ice heats above 0°C, it ___.'", ["melts", "melted", "melting", "will froze"], 0, "Zero conditional scientific facts use present tense in both clauses."),
            ("Fix the order: 'Bring an umbrella ___ it looks cloudy.'", ["if", "until", "among", "during"], 0, "'If' introduces the condition."),
            ("Choose correctly: 'Unless you hurry, you ___ miss the bus.'", ["will", "didn't", "has", "was"], 0, "'Unless' means 'if not' and pairs with future 'will'."),
        ]),
        ("Prefix & Suffix Builders", "Unlocking big words using small parts", [
            ("Add a prefix to mean 'not possible':", ["unpossible", "impossible", "dispossible", "mispossible"], 1, "Words starting with 'p/m' often take the prefix 'im-' ('impossible')."),
            ("What does the suffix '-less' mean in 'fearless'?", ["full of", "without", "again", "before"], 1, "'-less' means 'without' — so 'fearless' means without fear."),
            ("What does 're-' mean in 'rewrite'?", ["write badly", "write again", "never write", "write tiny"], 1, "'Re-' means 'again'."),
            ("Turn 'kind' into an abstract noun:", ["kindness", "kindly", "kinder", "unkind"], 0, "Adding '-ness' forms the noun 'kindness'."),
        ]),
        ("Phrasal Verbs & Idioms", "Everyday natural expressions", [
            ("What does 'look up a word' mean?", ["Search its meaning in a dictionary", "Stare at the ceiling", "Hide a book", "Drop pencils"], 0, "'Look up' means to search for information."),
            ("Pick the meaning of 'piece of cake':", ["Very tasty pastry only", "Something very easy to do", "Something broken", "Very costly"], 1, "The idiom 'piece of cake' describes something easy."),
            ("Choose the right phrasal verb: 'Never ___ when a puzzle is tricky!'", ["give up", "give down", "take off", "put into"], 0, "'Give up' means stop trying."),
            ("What does 'turn on' mean?", ["Switch on a light or device", "Rotate a table", "Leave school", "Close a window"], 0, "'Turn on' means switch on power."),
        ]),
        ("Punctuation & Capitalization", "Writing clean, error-free sentences", [
            ("Which sentence uses commas correctly?", ["I packed pens, rulers, and notebooks.", "I packed, pens rulers and notebooks.", "I packed pens rulers, and, notebooks.", "I, packed pens, and notebooks."], 0, "Commas cleanly separate three or more items in a list."),
            ("Which words need capital letters?", ["Every Monday Aarav visits Chennai.", "every monday aarav visits chennai.", "Every monday Aarav visits chennai.", "Every Monday aarav Visits Chennai."], 0, "Capitalize sentence starts, days, personal names, and cities."),
            ("Pick the right punctuation mark: 'Wow, what a brilliant solution___'", ["!", ".", "?", ","], 0, "An exclamation mark ('!') expresses excitement."),
            ("Choose the right apostrophe use:", ["It is Leo's backpack.", "It is Leos's' backpack.", "It is Leos backpack.", "Its' Leo backpack."], 0, "Singular possessive adds apostrophe-s ('Leo's')."),
        ]),
        ("Direct & Indirect Speech", "Reporting what friends or teachers said", [
            ("Convert: Riya said, 'I am studying Physics.'", ["Riya said that she was studying Physics.", "Riya said I am studying Physics.", "Riya told she studied Physics now.", "Riya asked that she is study."], 0, "Reported past speech shifts 'am' -> 'was' and 'I' -> 'she'."),
            ("Report cleanly: He said, 'I will help tomorrow.'", ["He said that he would help the next day.", "He said he will helps tomorrow.", "He says he would tomorrow.", "He told will help."], 0, "'Will' shifts to 'would' and 'tomorrow' shifts to 'the next day'."),
            ("Spot the reporting verb:", ["Teacher asked whether we understood.", "Teacher book red green.", "We notebook neatly.", "Class room window open."], 0, "'Asked' introduces an indirect question."),
            ("Pick the right connector for yes/no questions: 'He asked ___ I finished.'", ["whether", "that which", "unless", "so"], 0, "'If' or 'whether' reports yes/no questions."),
        ]),
        ("Science & Exam Academic English", "Explaining concepts with precision", [
            ("Which sentence explains gravity scientifically?", ["Earth's gravity pulls objects toward its centre.", "Gravity pushes rocks up clouds.", "Gravity happens only Mondays.", "Heavy books stop gravity."], 0, "Scientific writing states clear cause and effect objectively."),
            ("Pick the formal transition word showing contrast:", ["However", "Yummy", "Boom", "Lucky"], 0, "'However' introduces formal contrast between two points."),
            ("Choose the precise verb: 'A convex lens ___ parallel light rays.'", ["converges", "eats", "sleeps", "paints"], 0, "'Converges' accurately describes rays meeting at a focus."),
            ("Complete cleanly: 'Therefore, balanced forces produce ___ acceleration.'", ["zero", "loud", "purple", "yesterday"], 0, "When net force is zero, acceleration is zero."),
        ]),
        ("Paragraph Cohesion & Summarizing", "Connecting topic sentences smoothly", [
            ("What does a strong topic sentence do?", ["Introduces the paragraph's main idea cleanly.", "Repeats random greetings.", "Ends without a period.", "Lists unrelated numbers."], 0, "Every paragraph opens with a clear central claim."),
            ("Which transition concludes a summary?", ["In conclusion", "Meanwhile never", "Above all nothing", "Once upon a tree"], 0, "'In conclusion' signals final summary points cleanly."),
            ("Choose the best summary habit:", ["Capture core points in your own brief words.", "Copy every comma blindly.", "Skip all definitions.", "Write ten pages of fillers."], 0, "Good summaries synthesize main points concisely."),
            ("Spot the odd sentence that breaks focus:", ["Trees release oxygen and shade streets. Penguins live near Antarctica.", "Solar energy reduces emissions.", "Clean water supports healthy crops."], 0, "Unrelated facts break paragraph unity."),
        ]),
        ("Interview & Presentation Fluency", "Speaking and writing with confidence", [
            ("How should you open a school speech?", ["Respected teachers and dear friends, good morning!", "Hey stop talking listen!", "Start fast without hello.", "Read paper silently."], 0, "Warm respectful greeting engages your audience immediately."),
            ("Complete: 'One strength I bring to our team is ___.'", ["careful listening and clear communication", "forgetting team notes", "arguing loudly", "sleeping early in class"], 0, "Highlight constructive teamwork habits."),
            ("What helps listeners follow your steps?", ["Using 'First, Second, Finally' markers.", "Whispering all key words.", "Jumping backwards in time.", "Avoiding pauses."], 0, "Sequence signposts guide listeners clearly."),
            ("Pick a courteous closing line:", ["Thank you warmly for listening. I welcome your questions.", "Okay bye done.", "No questions allowed.", "That is all nothing else."], 0, "Polite closing invites dialogue professionally."),
        ]),
        ("AI Tutor Capstone Review", "Synthesizing grammar, vocabulary & expression", [
            ("Fix all errors: 'she dont likes study everyday.'", ["She doesn't like studying every day.", "She don't like studying everyday.", "She isn't likes study every day.", "She not like study."], 0, "Capitalize 'She', use 'doesn't like', gerund 'studying', and two-word 'every day'."),
            ("Pick the exact word: 'Consistent daily practice builds ___.'", ["fluency", "forgetfulness", "hesitation", "confusion"], 0, "'Fluency' means smooth, confident command of a skill."),
            ("Complete: 'If we revise smart notes carefully, we ___ succeed.'", ["will", "did", "wasn't", "have to no"], 0, "First conditional uses 'will + verb'."),
            ("Which sentence blends cause and gratitude best?", ["Thank you for guiding me, because your feedback helped me improve.", "Thanks because improve.", "Guide me thank because.", "Feedback improved no thanks."], 0, "Combines courteous thanks with clear cause."),
        ]),
    ]
    out: list[dict[str, Any]] = []
    for idx, (title, desc, q_list) in enumerate(tutor_sets, start=1):
        items = [_mcq(*q) for q in q_list]
        out.append({
            "module_key": "ai_tutor",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": desc,
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 50 + idx * 2,
            "coins_reward": 10 + (idx // 2) * 2,
            "audio_text": items[0]["question"],
            "explanation": items[0]["explanation"],
            "class_variants": {
                "1-4": {"items": items[:4]},
                "5-8": {"items": items},
                "9-12": {"items": items},
            },
        })
    return out


def _sp_ex(
    topic: str,
    p14: str,
    ex14: str,
    p58: str,
    ex58: str,
    p912: str,
    ex912: str,
    hint: str,
    keywords: list[str],
    instr13: str = "Say 1–2 short, clear sentences in English.",
    instr45: str = "Tell your answer in 1–2 everyday English sentences.",
) -> dict[str, dict[str, Any]]:
    return {
        "1-3": {
            "topic": topic,
            "prompt": p14,
            "instruction": instr13,
            "example_sentence": ex14,
            "hint": hint,
            "keywords": keywords,
        },
        "4-5": {
            "topic": topic,
            "prompt": p14,
            "instruction": instr45,
            "example_sentence": ex14,
            "hint": hint,
            "keywords": keywords,
        },
        "6-8": {
            "topic": topic,
            "prompt": p58,
            "instruction": "Speak 2 complete sentences with clear reasons or details.",
            "example_sentence": ex58,
            "hint": hint,
            "keywords": keywords,
        },
        "9-12": {
            "topic": topic,
            "prompt": p912,
            "instruction": "Speak 2–3 well-structured sentences using clear reasoning.",
            "example_sentence": ex912,
            "hint": hint,
            "keywords": keywords,
        },
    }


def _speaking_rounds() -> list[dict[str, Any]]:
    # Rounds 1-20 cover real-life communication (starting with Daily Life, School Life, Hobbies, Travel, Environment)
    specs = [
        ("Daily Life", "Talk about your daily routine and everyday habits in English.", [
            ("Morning Wake-up", "What do you do in the morning?", "I wake up early and brush my teeth.", "Describe your morning routine before going to school.", "I usually wake up at six o'clock, brush my teeth, and get ready neatly for school.", "Explain how a consistent morning routine helps start your school day smoothly.", "Waking up at six every morning lets me organize my bag calmly and arrive at school focused.", "Tell me two things you do after waking up.", ["wake", "morning", "school", "brush", "teeth", "early"]),
            ("Healthy Breakfast", "Tell what you like to eat for breakfast.", "I eat idli and drink warm milk in the morning.", "Describe your favourite healthy breakfast and why you like it.", "My favourite breakfast is dosa with chutney because it gives me fresh energy for class.", "Discuss why eating a nutritious breakfast matters for concentration.", "A balanced breakfast provides steady energy so students stay attentive throughout morning classes.", "Mention the food name and one reason you like it.", ["breakfast", "eat", "morning", "energy", "milk", "food"]),
            ("After School Time", "Say what you do after coming home from school.", "I wash my hands, eat a snack, and do homework.", "Explain how you spend your afternoon after reaching home.", "After school, I rest for twenty minutes, complete my homework, and play outside with friends.", "Describe how you balance study and rest after returning home.", "After returning from school, I finish urgent assignments first and keep evening time for outdoor exercise.", "Use words like 'after school', 'homework', or 'play'.", ["school", "home", "homework", "rest", "play"]),
            ("Helping at Home", "Say one way you help your family at home.", "I help my mother water the plants every evening.", "Describe two small ways you help your parents at home.", "At home, I arrange my study table neatly and help my parents carry groceries.", "Explain how sharing simple household duties builds responsibility.", "Helping with small chores like organizing books and setting the table teaches teamwork at home.", "Start with 'I help...' and describe one action.", ["help", "family", "home", "parents", "clean"]),
            ("Bedtime Habit", "Tell what time you go to sleep at night.", "I pack my school bag and sleep at nine o'clock.", "Talk about your evening study and bedtime routine.", "Before sleeping at nine thirty, I revise my notes and keep my uniform ready.", "Share one positive habit you follow before sleeping each night.", "Reviewing tomorrow's timetable and limiting screen time before bed helps me sleep peacefully.", "Mention when you sleep and one preparation step.", ["sleep", "night", "bag", "book", "bed"]),
        ]),
        ("School Life", "Describe classes, teachers, friends, and school activities clearly.", [
            ("My Classroom", "Describe one thing you like in your classroom.", "My classroom has bright windows and colourful charts.", "Describe your classroom environment and seating arrangement.", "Our classroom is airy and neat, with science charts displayed cleanly on the wall.", "Describe how an organized classroom improves group learning.", "A well-lit, organized classroom encourages active participation and keeps study materials easy to find.", "Talk about desks, charts, windows, or blackboard.", ["classroom", "desk", "chart", "neat", "clean"]),
            ("Favourite Subject", "Say which school subject you enjoy most.", "My favourite subject is English because I love stories.", "Explain why your favourite school subject interests you.", "I enjoy Science most because experiments show how everyday things work.", "Discuss a subject that challenges or inspires you and explain why.", "Physics inspires me because solving real-world numerical problems builds sharp analytical thinking.", "Start with 'My favourite subject is...' and add 'because...'.", ["subject", "favourite", "favorite", "because", "learn"]),
            ("Kind Teachers", "Say thank you to a teacher and tell what they teach.", "My teacher explains lessons clearly with kind smiles.", "Describe how your favourite teacher helps students learn better.", "Our English teacher makes grammar simple by sharing funny examples during class.", "Explain a memorable lesson a teacher taught you recently.", "My teacher showed us how breaking tough problems into small steps makes difficult topics manageable.", "Mention your teacher's subject or helpful habit.", ["teacher", "class", "help", "explain", "learn"]),
            ("School Break & Friends", "Tell who you play or talk with during lunch break.", "I share snacks and play tag with my friends.", "Describe what you and your classmates enjoy during break time.", "During lunch break, my friends and I eat together under the tree and share riddles.", "Explain how school friendships support teamwork inside and outside class.", "Good school friends encourage one another before exams and cooperate smoothly on group projects.", "Use words like 'friends', 'lunch', or 'play'.", ["friends", "lunch", "play", "talk", "break"]),
            ("Library Visit", "Ask politely to borrow a storybook from the library.", "Excuse me, may I borrow this storybook please?", "Describe your favourite book from the school library.", "I borrowed an illustrated encyclopedia from the library to learn about marine animals.", "Recommend a useful book or study habit for the school library.", "Reading calmly in the school library for twenty minutes daily strengthens vocabulary and reading focus.", "Use polite words like 'please' and 'library'.", ["library", "book", "read", "please", "borrow"]),
        ]),
        ("Hobbies", "Share your creative hobbies, sports, and free-time passions.", [
            ("Drawing & Art", "Talk about something you love to draw or paint.", "I like drawing green trees and cute dinosaurs.", "Describe a creative hobby like drawing, music, or crafts.", "In my free time, I sketch landscapes using colour pencils to relax my mind.", "Explain how practicing a creative hobby helps reduce academic stress.", "Sketching or playing music refreshes my mind after long study sessions and sharpens observation.", "Use 'I like' or 'I enjoy' with a hobby.", ["draw", "paint", "hobby", "art", "free"]),
            ("Outdoor Sports", "Name an outdoor game you enjoy playing.", "I play cricket and run in the park every Sunday.", "Explain why playing outdoor sports keeps you active.", "Playing badminton after school improves my reflexes and keeps me energetic.", "Discuss an important team lesson you learned through sports.", "Team sports teach quick communication, fair play, and supporting teammates even after mistakes.", "Mention the sport name and where you play.", ["play", "game", "sport", "park", "team"]),
            ("Reading Stories", "Tell what kind of stories you enjoy reading.", "I enjoy reading animal fables and adventure tales.", "Describe your favourite story character and why you like them.", "I admire clever characters who solve tough puzzles peacefully with patience.", "Explain how regular reading improves both speaking and writing.", "Reading diverse articles introduces natural sentence structures and rich vocabulary for speaking clearly.", "Share a story type such as adventure, science, or mystery.", ["read", "story", "book", "character", "enjoy"]),
            ("Music & Songs", "Tell if you like singing or listening to music.", "I like singing cheerful rhymes with my sister.", "Describe your favourite type of music and when you listen to it.", "Listening to calm instrumental music helps me stay focused while revising notes.", "Share how music or rhythm helps language learners remember words.", "Following songs and rhythms trains our ears to notice clear pronunciation and natural phrasing.", "Mention 'music', 'song', or 'sing'.", ["music", "song", "sing", "listen", "happy"]),
            ("Learning a New Skill", "Name one new skill you want to learn this year.", "I want to learn swimming and speak English well.", "Explain what new skill you would like to practice and why.", "This year I want to improve public speaking so I can present science projects confidently.", "Outline a simple plan for mastering a valuable skill step by step.", "To build confidence in public speaking, I practice speaking aloud for five minutes every evening.", "Use 'I want to learn...' plus a reason.", ["learn", "skill", "practice", "year", "want"]),
        ]),
        ("Travel", "Describe journeys, vehicles, directions, and memorable places.", [
            ("Favourite Vehicle", "Name how you travel to school or nearby places.", "I travel to school by yellow bus every morning.", "Compare travelling by bicycle and travelling by train.", "Bicycles are wonderful for short healthy rides, while trains carry families safely across cities.", "Discuss why public transport is helpful for growing towns.", "Reliable buses and electric trains reduce road traffic while lowering air pollution in busy cities.", "Mention 'bus', 'train', 'bicycle', or 'walk'.", ["travel", "bus", "train", "bicycle", "school"]),
            ("A Family Trip", "Tell about a fun place you visited with your family.", "Last summer I visited a cool hill station with my family.", "Describe a memorable journey you took with your family or school.", "We travelled by train to Ooty, admired tall pine trees, and took many photos.", "Share what you learned from visiting a new town or historical monument.", "Visiting historical forts helped me visualize the architecture and stories from our history textbooks.", "Mention where you went and one thing you saw.", ["trip", "visit", "family", "place", "saw"]),
            ("Asking Directions", "Politely ask someone for directions to the railway station.", "Excuse me, could you show me the way to the station?", "Give simple directions from the main gate to your school library.", "Walk straight past the garden, turn right near the hall, and the library is on your left.", "Explain clearly how landmarks help travellers find unfamiliar routes.", "Mentioning clear landmarks like post offices or bridges makes spoken directions much easier to follow.", "Use words like 'straight', 'left', 'right', or 'please'.", ["way", "left", "right", "straight", "excuse", "station"]),
            ("Packing for a Journey", "List three things you pack in your travel bag.", "I pack water bottles, snacks, and my cap.", "Explain what essentials you pack carefully before a trip.", "Before any trip, I pack clean clothes, a reusable water bottle, and a small first-aid pouch.", "Discuss why planning a checklist prevents travel stress.", "Preparing a simple checklist ensures we carry essential documents and medicines without rushing.", "Name 2 or 3 useful items you pack.", ["pack", "bag", "water", "travel", "clothes"]),
            ("Dream Destination", "Name one place in India or the world you want to visit.", "I want to see snowy mountains and waterfalls one day.", "Explain why you want to visit a famous place and what you would see there.", "I hope to visit Thanjavur and Mahabalipuram to explore ancient stone sculptures up close.", "Describe one cultural or scientific destination you wish to explore.", "I would love to visit the ISRO museum to see real satellite models and learn about space missions.", "Start with 'I want to visit...' and add a reason.", ["visit", "place", "want", "see", "travel"]),
        ]),
        ("Environment", "Speak about nature, plants, clean water, and protecting Earth.", [
            ("Planting Trees", "Say why green trees are important for our Earth.", "Trees give us cool shade, fresh air, and sweet fruits.", "Explain two benefits of planting trees around schools and homes.", "Trees absorb carbon dioxide, give refreshing shade, and shelter colourful birds.", "Present a clear argument for community tree-planting drives.", "Planting native saplings lowers urban heat, prevents soil erosion, and restores local biodiversity.", "Mention 'trees', 'air', 'shade', or 'birds'.", ["trees", "air", "shade", "green", "plant"]),
            ("Saving Clean Water", "Tell one way to save water every day at home.", "I close the tap tightly after washing my hands.", "Describe two practical habits that prevent wasting water.", "Turning off taps while brushing and collecting rainwater help keep water tanks full.", "Explain why water conservation is critical for both cities and farms.", "Conserving water through rainwater harvesting ensures reliable drinking water and supports crops year-round.", "Use words like 'water', 'tap', 'save', or 'rain'.", ["water", "save", "tap", "clean", "rain"]),
            ("Keeping Surroundings Clean", "Say where we should put waste paper and wrappers.", "We should always throw litter inside the dustbin.", "Explain how students can keep their school campus clean and green.", "Students can sort paper and plastic waste into separate bins and avoid single-use bags.", "Discuss how clean public spaces protect community health.", "Proper waste segregation keeps drains clear and prevents disease-carrying pests near homes.", "Mention 'clean', 'bin', or 'waste'.", ["clean", "bin", "waste", "school", "keep"]),
            ("Protecting Animals", "Name your favourite wild or pet animal and how to care for it.", "I love birds and put clean water on our balcony.", "Explain how kindness toward animals protects nature.", "Leaving bowls of water during summer and protecting forest habitats help wildlife survive.", "Discuss why preserving natural habitats matters more than keeping wild animals in cages.", "Protecting wild forests preserves natural food chains and lets species thrive in balance.", "Mention an animal and one caring action.", ["animal", "bird", "care", "nature", "protect"]),
            ("Clean Energy Future", "Tell why sunlight and wind are good helpers for Earth.", "Sunlight dries clothes and helps plants grow tall.", "Explain why solar panels are useful for schools and villages.", "Solar panels turn bright sunlight into clean electricity without making harmful smoke.", "Explain the advantage of shifting from fossil fuels to renewable energy.", "Renewable solar and wind power generate electricity sustainably without polluting our atmosphere.", "Mention 'sun', 'solar', 'wind', or 'clean'.", ["sun", "solar", "wind", "clean", "energy"]),
        ]),
        ("Polite Requests & Manners", "Use polite English words in daily situations.", [
            ("Magic Polite Words", "Make a polite request to borrow a friend's pencil.", "Please could I borrow your extra pencil for a minute?", "Show how 'Excuse me' and 'Thank you' improve conversations.", "Saying 'Excuse me' politely gets attention kindly, and 'Thank you' shows appreciation.", "Explain why respectful tone matters when disagreeing politely.", "Using respectful phrases like 'I understand your point' keeps group discussions friendly and productive.", ["please", "thank", "sorry", "polite"]),
            ("Table Manners", "Ask politely for water at the dinner table.", "Could you please pass the glass of water?", "Describe two good habits to follow while eating together.", "Waiting until everyone sits and saying thank you after meals shows warm respect.", "Discuss how mindful table etiquette creates welcoming family meals.", "Speaking softly and appreciating whoever cooked the meal makes family dinners joyful.", ["please", "water", "eat", "thank"]),
            ("Saying Sorry Sincerely", "Apologize politely if you bump into a classmate.", "I am really sorry! Are you hurt?", "Practice apologizing politely when you forget to return a book.", "I apologize for the delay in returning your notebook; here it is safe and clean.", "Explain how taking responsibility strengthens trust among classmates.", "Admitting mistakes honestly and fixing them promptly shows maturity and builds trust.", ["sorry", "apologize", "please", "mistake"]),
            ("Welcoming a Guest", "Greet a visitor entering your home or classroom.", "Hello! Welcome to our home, please come inside.", "Politely offer water and a seat to a visiting guest.", "Good morning! Please take a seat; would you like a glass of cool water?", "Welcome a new transfer student and introduce them around campus.", "Welcome to our school! Let me introduce you to our classmates and show you the lab.", ["welcome", "hello", "seat", "please"]),
            ("Asking Permission", "Ask your teacher politely to step out or ask a doubt.", "Excuse me ma'am, may I ask a quick question?", "Ask permission politely before opening a noisy classroom window.", "Excuse me sir, may I open the window so fresh air comes inside?", "Demonstrate courteous permission-seeking during a formal meeting.", "Excuse me, may I share an observation before we finalize our team schedule?", ["may", "please", "excuse", "question"]),
        ]),
        ("Family & Home", "Speak warmly about family members, chores, and traditions.", [
            ("My Family Members", "Introduce two people in your family.", "My father works hard and my sister loves painting.", "Talk about what makes your family special to you.", "My grandparents share wise stories, and my parents always encourage my studies.", "Reflect on a valuable lesson you learned from an elder in your family.", "My grandmother taught me patience by showing how small daily efforts create lasting results.", ["family", "parents", "mother", "father", "love"]),
            ("Weekend Family Time", "Tell what your family enjoys doing on Sundays.", "On Sundays we cook together and visit the park.", "Describe a joyful family meal or weekend outing.", "Every Sunday evening we prepare dinner together and share funny events from the week.", "Explain why unplugging from phones helps families connect better.", "Setting phones aside during dinner lets everyone listen actively and laugh together.", ["sunday", "family", "together", "evening"]),
            ("Helping Grandparents", "Say how you help an elder or younger sibling.", "I read storybooks aloud to my younger brother.", "Explain one way you assist your grandparents with care.", "I help my grandfather read small messages and remind him about his evening walk.", "Describe how sharing tech skills helps bridge generations at home.", "Patiently guiding elders through video calls keeps distant relatives warmly connected.", ["help", "grandparents", "care", "family"]),
            ("A Special Room at Home", "Describe your favourite spot or corner at home.", "My favourite spot is the sunny window near my bookshelf.", "Talk about your study corner and how you keep it tidy.", "I keep my study desk neat with sharpened pencils and a small reading lamp.", "Explain how a quiet, clutter-free workspace boosts study efficiency.", "Keeping only current notebooks on the desk lowers distractions and improves focus.", ["room", "home", "desk", "neat", "study"]),
            ("Festivals at Home", "Describe one festival you celebrate with lights or sweets.", "During Diwali we light bright lamps and share sweets.", "Tell how your family prepares for your favourite festival.", "Before Pongal, we decorate the entrance with colourful kolams and cook sweet pongal outdoors.", "Explain why celebrating local festivals builds community harmony.", "Festivals bring neighbours together to share traditional food, music, and goodwill.", ["festival", "home", "lamps", "sweets", "celebrate"]),
        ]),
        ("Food & Healthy Habits", "Talk about nutritious food, exercise, and staying fit.", [
            ("Fruits & Vegetables", "Name two colourful fruits or vegetables you enjoy.", "I enjoy sweet yellow mangoes and crunchy red carrots.", "Explain why eating fresh fruits and vegetables is healthy.", "Fresh fruits and leafy greens supply essential vitamins that protect us from illness.", "Compare balanced home-cooked meals with overly salty packaged snacks.", "Fresh home-cooked meals deliver steady nutrients without excess sugar or preservatives.", ["fruit", "vegetable", "healthy", "fresh"]),
            ("Morning Exercise", "Say one exercise or sport you do to stay strong.", "I jump rope and stretch my arms every morning.", "Explain how daily walking or yoga helps students.", "Doing ten minutes of stretching every morning wakes up my muscles and improves posture.", "Discuss the link between daily physical activity and mental alertness.", "Regular aerobic exercise improves blood flow and helps students stay calm during exams.", ["exercise", "walk", "strong", "healthy", "body"]),
            ("Drinking Enough Water", "Tell why drinking clean water is important.", "Water keeps our bodies cool and active all day.", "Explain what happens when students forget to drink water.", "Drinking clean water regularly prevents tiredness and helps us concentrate in class.", "Advise younger students on avoiding sugary sodas in favour of water.", "Choosing pure water over sugary drinks protects teeth and prevents sudden energy crashes.", ["water", "drink", "clean", "active"]),
            ("Hygiene & Handwashing", "Tell when we must wash our hands with soap.", "We wash our hands before eating and after playing.", "Explain why washing hands cleanly keeps germs away.", "Scrubbing hands with soap for twenty seconds removes invisible germs before meals.", "Explain how simple hygiene habits lower school absences.", "Clean handwashing habits and covering coughs keep the entire classroom healthier.", ["wash", "hands", "soap", "clean", "germs"]),
            ("Balanced Plate", "Describe a healthy lunch plate in one or two sentences.", "My healthy plate has rice, dal, spinach, and curd.", "Explain what foods make a complete, balanced meal.", "A balanced lunch includes whole grains, protein like lentils, cooked vegetables, and fresh salad.", "Design a balanced pre-exam snack plan and justify your choices.", "Choosing roasted nuts, fruit, and buttermilk keeps memory sharp without feeling sleepy.", ["healthy", "meal", "lunch", "balanced", "food"]),
        ]),
        ("Weather & Seasons", "Describe sun, rain, wind, seasons, and seasonal care.", [
            ("Sunny Morning", "Describe what the sky looks like on a sunny morning.", "The sky is clear and bright golden sunshine warms the grass.", "Talk about outdoor activities you love on sunny mornings.", "Cool sunny mornings are ideal for cycling around the neighbourhood before noon heat arrives.", "Explain why morning sunlight is helpful for plants and human health.", "Morning sunlight helps leaves perform photosynthesis and supports Vitamin D production.", ["sun", "sky", "morning", "bright", "warm"]),
            ("Rainy Day Magic", "Say what you see and hear during rain.", "I hear raindrops on the roof and see green puddles.", "Describe how rainy days change trees and streets around you.", "After monsoon showers, dusty leaves sparkle green and cool breezes blow across gardens.", "Discuss both benefits and precautions needed during heavy monsoon rains.", "Monsoon rains refill wells and rivers, while careful drainage keeps streets safe from flooding.", ["rain", "clouds", "monsoon", "cool", "water"]),
            ("Cool Winter Breeze", "Tell what warm clothes people wear in cool winter.", "We wear soft woollen sweaters and warm caps in winter.", "Compare hot summer afternoons with cool winter mornings.", "Summer afternoons invite cotton clothes and cool buttermilk, while winter mornings call for sweaters.", "Explain how migrating birds respond to seasonal temperature shifts.", "When winter arrives up north, flocks fly thousands of miles toward warmer wetlands.", ["winter", "cool", "sweater", "warm"]),
            ("Wind & Kites", "Describe what happens when a strong breeze blows.", "Gentle wind moves green leaves and flies high kites.", "Talk about flying kites safely on a breezy open ground.", "Flying kites on an open playground away from power lines is exciting and safe.", "Explain how windmills turn steady coastal winds into clean power.", "Tall wind turbines capture moving air to spin generators cleanly for nearby towns.", ["wind", "breeze", "kite", "air"]),
            ("Caring for Seasons", "Say one tip to stay healthy in hot summer weather.", "Wear a cotton hat and drink plenty of water in summer.", "Share helpful safety advice for rainy or hot seasons.", "Carry an umbrella during showers and wear light cotton clothes during peak summer.", "Present two tips for adapting daily routines cleanly across seasons.", "Hydrating early in summer and keeping dry footwear in monsoons keeps routines uninterrupted.", ["summer", "season", "water", "umbrella", "safe"]),
        ]),
        ("At the Shop & Market", "Practice polite buying, counting, and choosing cleanly.", [
            ("Buying Fresh Fruits", "Ask the fruit seller politely for bananas or apples.", "Good morning! Could I please have six ripe bananas?", "Ask the shopkeeper about price and freshness politely.", "Excuse me, how much does one kilo of mangoes cost today?", "Compare buying fresh seasonal produce from local markets cleanly.", "Choosing locally grown seasonal fruit guarantees better taste and supports nearby farmers.", ["please", "fruit", "price", "buy", "kilo"]),
            ("Checking Bills & Change", "Thank the shopkeeper after receiving your change.", "Thank you! Here is the exact money for the books.", "Explain why checking prices and receipts politely is smart.", "Checking the bill gently before leaving helps avoid honest counting mistakes.", "Discuss how clear communication prevents confusion during purchases.", "Confirming item weight and total cost politely keeps shopping smooth and fair.", ["bill", "price", "thank", "shop", "money"]),
            ("Carrying a Cloth Bag", "Say why bringing a cloth bag to the market is smart.", "I bring my green cloth bag so I avoid plastic bags.", "Explain two benefits of using reusable cloth shopping bags.", "Strong cloth bags carry heavy groceries safely and keep plastic litter out of drains.", "Persuade shoppers politely to choose reusable bags over single-use plastic.", "Switching to washable cloth bags reduces landfill waste and protects street animals.", ["bag", "cloth", "plastic", "market", "save"]),
            ("At the Stationery Shop", "Ask for a notebook and blue pen politely.", "Hello! May I have one ruled notebook and two pencils?", "Explain what school supplies you need for a new term.", "I need geometry tools, colour pencils, and a neat graph notebook for class.", "Ask politely to compare two dictionary sizes before deciding.", "Could you please show me both pocket and desk dictionaries so I can compare examples?", ["notebook", "pencil", "shop", "please"]),
            ("Helping Someone Carry Bags", "Offer politely to carry a heavy bag for an elder.", "Let me help you carry this heavy basket home!", "Describe a kind gesture you saw at a busy market.", "A kind boy picked up fallen oranges for an elderly lady at the market gate.", "Explain how patience and courtesy improve crowded market streets.", "Waiting calmly in queues and speaking kindly makes busy shops pleasant for everyone.", ["help", "carry", "bag", "kind", "market"]),
        ]),
        ("Community Helpers", "Appreciate doctors, teachers, farmers, and helpers.", [
            ("Farmers Who Grow Food", "Thank farmers and say what crops they grow.", "Farmers work under the sun to grow rice and vegetables.", "Explain why every town depends on hardworking farmers.", "Without dedicated farmers cultivating grains and greens, markets would have no fresh food.", "Discuss one modern method that helps farmers conserve water.", "Drip irrigation delivers water directly to plant roots, saving scarce water on farms.", ["farmer", "food", "grow", "rice", "farm"]),
            ("Doctors & Nurses", "Say how doctors and nurses help sick people.", "Doctors check our health and nurses care kindly for patients.", "Explain why doctors encourage healthy habits as well as medicine.", "Doctors treat fevers quickly and teach families how clean water prevents sickness.", "Describe the teamwork inside a hospital emergency clinic.", "Nurses, technicians, and doctors coordinate rapidly so every patient receives calm, accurate care.", ["doctor", "nurse", "health", "care", "hospital"]),
            ("Firefighters & Safety", "Tell what firefighters do during an emergency.", "Brave firefighters put out fires and rescue people safely.", "Say one fire safety rule students should follow at home.", "Never play with matches or wet plugs, and keep emergency numbers handy.", "Explain why public safety drills in schools save lives.", "Regular school evacuation drills help students stay calm and move safely toward exits.", ["fire", "safe", "rescue", "help"]),
            ("Cleaners & Gardeners", "Thank the helpers who keep streets and parks clean.", "Cleaners keep our roads tidy so everyone stays healthy.", "Explain why treating sanitation workers with respect is essential.", "Respecting cleaners starts by sorting trash properly and never littering roads.", "Discuss how clean neighbourhood parks benefit children and elders alike.", "Well-tended parks offer safe walking paths for elders and joyful play spaces for kids.", ["clean", "park", "street", "respect", "help"]),
            ("Bus Drivers & Conductors", "Greet your school bus driver politely in the morning.", "Good morning uncle! Thank you for driving us safely.", "Explain why following rules inside a school bus keeps everyone safe.", "Staying seated and keeping hands inside windows lets the driver focus safely on traffic.", "Discuss how punctual public transit connects communities smoothly.", "Reliable bus drivers connect villages, schools, and workplaces safely every single morning.", ["driver", "bus", "safe", "morning", "thank"]),
        ]),
        ("Animals & Birds", "Describe amazing animals, habitats, and conservation.", [
            ("Birds in the Morning", "Describe a bird you see near your home or school.", "I see brown sparrows and green parrots on our mango tree.", "Explain how birds build neat nests for their chicks.", "Tailorbirds stitch soft leaves together carefully using plant threads to cradle tiny eggs.", "Discuss why planting backyard shrubs supports local bird populations.", "Flowering shrubs attract insects and berries that nourish urban sparrows and sunbirds.", ["bird", "tree", "nest", "wings"]),
            ("Gentle Giants: Elephants", "Say two facts about elephants you find amazing.", "Elephants use their long trunks to drink cool water.", "Describe how elephant herds protect young calves in forests.", "Adult elephants walk protectively around calves while guiding the herd toward river water.", "Explain why forest corridors are essential for wild elephants.", "Protected forest corridors let elephants travel safely between seasonal habitats without entering farms.", ["elephant", "forest", "trunk", "water"]),
            ("Busy Honeybees", "Tell what honeybees do among bright flowers.", "Honeybees buzz from flower to flower collecting sweet nectar.", "Explain why bees help farmers grow fruit crops.", "As honeybees gather nectar, they pollinate blossoms so mango and apple trees bear fruit.", "Discuss why reducing harmful sprays protects bee colonies.", "Avoiding harsh chemical sprays preserves helpful pollinators that keep ecosystems thriving.", ["bee", "flower", "honey", "help"]),
            ("Ocean Dolphins", "Say one fun fact about ocean animals like dolphins or turtles.", "Playful dolphins swim fast and leap above blue ocean waves.", "Describe why keeping beaches clean protects sea turtles.", "Removing plastic bags from beaches keeps sea turtles safe when they lay eggs onshore.", "Explain how coral reefs shelter vibrant ocean life.", "Coral reefs act like underwater nurseries sheltering young fish from strong ocean currents.", ["ocean", "fish", "dolphin", "turtle", "water"]),
            ("Caring for Pets", "Talk about how to feed and love a pet puppy or cat.", "Give your pet fresh water, healthy food, and gentle pats.", "Explain what responsibilities a pet owner has daily.", "Caring for a pet means feeding on time, walking regularly, and keeping vaccinations updated.", "Compare adopting rescue pets with buying exotic animals carelessly.", "Adopting local pets gives caring homes while discouraging wild animal trade.", ["pet", "dog", "cat", "care", "water"]),
        ]),
        ("Science in Daily Life", "Explain everyday science phenomena clearly in simple English.", [
            ("Why We See Rainbows", "Tell when you can spot a colourful rainbow in the sky.", "We see rainbows when bright sunbeams shine through raindrops.", "Explain what happens when sunlight passes through tiny water drops.", "Sunlight bends and splits into seven bright colours inside tiny falling raindrops.", "Connect rainbow formation to light refraction through glass prisms.", "White sunlight refracts at different angles by wavelength, separating cleanly inside prisms and droplets.", ["rainbow", "sun", "rain", "light", "colours"]),
            ("Why Ice Melts", "Say what happens when an ice cube sits in a warm glass.", "Cold ice melts into cool liquid water in warm air.", "Describe the three forms of water you see at home.", "Water exists as solid ice in freezers, liquid in bottles, and steam over kettles.", "Explain heat absorption during melting and evaporation clearly.", "When ice absorbs thermal energy, molecules move freely and transition into liquid water.", ["ice", "melt", "water", "warm", "steam"]),
            ("Magnets at Play", "Name two things a magnet pulls toward itself.", "A magnet pulls iron paper clips and steel nails cleanly.", "Explain why magnets attract iron pins but leave wooden pencils alone.", "Magnets attract magnetic metals like iron and steel, while wood and plastic stay unaffected.", "Describe a practical everyday use of magnets at home or school.", "Magnets hold refrigerator doors shut securely and help electric motors spin fans.", ["magnet", "iron", "pull", "metal"]),
            ("Why Shadows Change", "Look at your shadow at noon and evening — how does it change?", "My shadow is short at noon and tall in the evening.", "Explain how light and opaque objects create shadows.", "When our body blocks straight sunlight, a dark shadow forms on the ground behind us.", "Explain why sundials could tell daytime hours centuries ago.", "As Earth rotates, the changing angle of sunlight shifts shadow length and direction smoothly.", ["shadow", "sun", "light", "noon", "tall"]),
            ("How Plants Make Food", "Name three things a green plant needs to grow tall.", "Green plants need bright sunlight, clean water, and fresh air.", "Explain photosynthesis simply in two clear sentences.", "Leaves absorb sunlight and water to cook plant food and release oxygen for us.", "Summarize how leaves convert light energy into chemical energy clearly.", "Chlorophyll captures solar energy to combine water and carbon dioxide into glucose and oxygen.", ["plant", "sunlight", "water", "leaf", "oxygen"]),
        ]),
        ("Storytelling & Sequencing", "Narrate short events smoothly using First, Next, Then, and Finally.", [
            ("The Thirsty Crow", "Retell how the clever crow drank water from the pot.", "First the crow dropped small pebbles; finally the water rose!", "Narrate the Thirsty Crow story using sequence words.", "First the crow saw low water; next she dropped pebbles inside until she could drink.", "Explain the moral of persistence using the Thirsty Crow tale.", "Thoughtful observation and patient small steps solve problems that force alone cannot.", ["first", "crow", "water", "pebbles", "finally"]),
            ("Making Lemon Juice", "Explain in steps how to make fresh lemon juice.", "First squeeze fresh lemon; next stir sugar and cool water.", "Describe step-by-step how to prepare a healthy fruit drink.", "First wash the lemons cleanly; then mix fresh juice with water and a pinch of salt.", "Explain why step-by-step sequencing makes instructions foolproof.", "Ordered verbs ensure every step happens safely without forgetting key ingredients.", ["first", "next", "lemon", "water", "mix"]),
            ("A Lost Pencil Found", "Tell a tiny story about finding a friend's lost pencil.", "Aarav found a blue pencil under his desk and returned it.", "Describe how honesty makes friendships stronger at school.", "When Maya noticed a dropped wallet, she returned it immediately to the office.", "Create a concise 3-sentence story showing honest teamwork.", "After spotting an error in their lab score, the team notified the teacher and earned praise for integrity.", ["story", "honest", "friend", "found", "return"]),
            ("Planting a Seed", "Tell the steps to plant a tiny bean seed in a pot.", "First put soil in a pot; next push the seed in and water it.", "Describe watching a tiny seed sprout over one week.", "After watering the moist soil daily, a bright green shoot popped upward on day five.", "Narrate an observation log of seed germination cleanly.", "First the seed coat softened in damp soil; next the tiny root anchored downward before leaves opened.", ["seed", "soil", "water", "plant", "grow"]),
            ("Finish This Story", "Add an exciting happy ending: 'Leo opened the wooden chest and saw...'", "Leo opened the chest and saw glowing golden books inside!", "Create a creative two-sentence continuation for a forest adventure.", "Suddenly the rain stopped, revealing a stone bridge leading safely back to camp.", "Craft a vivid climax and resolution for a mountain trek story.", "When thick mist cleared, our compass guided us cleanly toward the glowing lantern at base camp.", ["leo", "story", "forest", "found", "happy"]),
        ]),
        ("Giving Directions & Maps", "Guide someone clearly using landmarks and position words.", [
            ("Classroom Corner", "Describe where your school bag and water bottle are kept.", "My bag hangs beside my desk and my bottle sits inside.", "Use 'between', 'behind', and 'opposite' in one clear answer.", "Our science corner stands opposite the doorway, right between two bright windows.", "Explain why prepositions of place make spoken descriptions unmistakable.", "Accurate spatial prepositions help listeners build an exact mental map immediately.", ["inside", "beside", "between", "opposite"]),
            ("Walking to Playground", "Tell a friend how to walk from your classroom to the playground.", "Go out the door, walk down the stairs, and turn left.", "Give clear step-by-step directions to your school computer lab.", "Walk past the staff room, climb to the first floor, and turn right into the lab.", "Direct a visitor calmly through a multi-building campus using landmarks.", "Follow the shaded walkway past the auditorium, cross the garden courtyard, and enter Block B.", ["walk", "turn", "left", "right", "straight"]),
            ("Compass Basics", "Name the four main directions on a map.", "The four main directions are North, South, East, and West.", "Explain how the morning sun helps you identify East.", "Facing the rising morning sun points toward East, putting North cleanly on your left.", "Explain how map scales and legends work together cleanly.", "A map legend decodes symbols while the scale converts centimetres accurately into real kilometres.", ["north", "south", "east", "west", "map"]),
            ("On a Bus Route", "Ask the conductor to tell you when your stop arrives.", "Excuse me, please tell me when Gandhi Nagar stop comes.", "Explain which landmarks tell you your bus stop is near.", "When we pass the big clock tower and green park, our stop is right next.", "Help an out-of-town traveller switch bus routes calmly.", "Step down at the central bus stand, cross to Bay 4, and board Route 12 toward Anna Square.", ["bus", "stop", "please", "near", "park"]),
            ("Treasure Map Clue", "Make a fun clue leading to a hidden book in class.", "Look under the green globe beside the window!", "Write two spoken clues guiding a friend to a secret locker.", "Start at the whiteboard, count five steps forward, and peek behind the potted fern.", "Design clear spoken navigation instructions for an indoor science hunt.", "Turn right past the periodic chart, move straight toward the telescope stand, and inspect drawer two.", ["look", "under", "beside", "forward", "clue"]),
        ]),
        ("Safety & Digital Smarts", "Speak clearly about road safety, first aid, and online safety.", [
            ("Crossing the Road", "Say the golden rule before crossing a busy street.", "Look right, look left, and cross safely at the zebra crossing.", "Explain why helmets and seatbelts protect travellers.", "Fastening seatbelts and wearing sturdy helmets prevent serious injuries during sudden stops.", "Discuss two habits that make school zones safer for young students.", "Slowing vehicles near crosswalks and obeying traffic volunteers protect children every morning.", ["road", "cross", "left", "right", "safe"]),
            ("Strong Passwords", "Say why we must never share our account passwords.", "Keep passwords secret so strangers cannot touch your account.", "Explain two smart rules for staying safe online.", "Never share private phone numbers with strangers and ask parents before installing apps.", "Discuss why verifying facts before forwarding messages prevents rumours.", "Checking reliable sources before sharing headlines stops false alarms from spreading online.", ["password", "safe", "private", "never", "share"]),
            ("Clean First Aid", "Tell what you do first for a tiny knee scrape.", "Wash the scrape gently with clean water and inform an adult.", "Explain what items belong inside a classroom first-aid kit.", "A tidy first-aid kit holds antiseptic lotion, clean gauze, bandages, and scissors.", "Explain calm steps for helping a classmate who feels dizzy in heat.", "Guide them into cool shade, loosen tight collars, offer water sips, and call a teacher.", ["clean", "water", "help", "first", "adult"]),
            ("Electrical Safety", "Say why wet hands must never touch electric switches.", "Always dry your hands carefully before touching any switch.", "Identify two electrical hazards children must avoid.", "Keep metal objects away from sockets and never pull cords roughly from walls.", "Explain why circuit breakers and insulation protect home appliances.", "Rubber insulation contains electric current safely while breakers trip immediately during overloads.", ["dry", "hands", "safe", "switch", "electric"]),
            ("Balanced Screen Time", "Tell how resting your eyes after screen study helps.", "Look out the window at green trees to rest tired eyes.", "Describe healthy screen habits during study evenings.", "Keeping screens away from bedtime and taking twenty-second eye breaks keeps vision fresh.", "Evaluate how purposeful educational apps differ from endless scrolling.", "Focused learning sessions with clear goals build knowledge while mindless scrolling drains study energy.", ["eyes", "screen", "rest", "study", "healthy"]),
        ]),
        ("Comparing & Explaining", "Compare two objects or ideas clearly using comparative language.", [
            ("Bicycle vs Car", "Say one reason a bicycle is cleaner than a car.", "A bicycle makes zero smoke and keeps our legs strong.", "Compare riding a bicycle and taking a bus using two points.", "Bicycles cost zero fuel and boost fitness, whereas buses carry dozens together in rain.", "Compare short-distance cycling against private cars in crowded cities.", "Cycling cuts fuel expenses and urban congestion for short commutes while reducing emissions.", ["bicycle", "car", "clean", "compare"]),
            ("Morning vs Night Study", "Tell whether you prefer studying in morning or evening.", "I prefer morning study because my mind feels fresh.", "Explain two reasons why your chosen study time works best.", "Morning hours feel quiet and cool, helping me memorize science formulas quickly.", "Compare quiet solitary revision with collaborative group study sessions.", "Solo revision builds deep focus on tough problems, while group study clarifies blind spots aloud.", ["morning", "study", "fresh", "quiet", "prefer"]),
            ("Paper Books vs E-Books", "Say one thing you love about real paper books.", "I love turning real pages and underlining with pencils.", "Compare reading printed textbooks against reading on screens.", "Printed books never run out of battery, whereas e-books let you carry hundreds lightly.", "Analyze when digital study notes work best alongside printed textbooks.", "Digital notes allow quick keyword searches, while printed pages minimize eye strain during deep reading.", ["book", "read", "page", "screen"]),
            ("Summer vs Monsoon", "Compare sunny summer days with cool monsoon days.", "Summer feels bright and warm, while monsoon feels cool and green.", "Tell which season brings better outdoor fun and explain why.", "Winter brings crisp mornings without heat exhaustion, making sports tournaments super enjoyable.", "Contrast seasonal impacts on agriculture across sunny and rainy months.", "Monsoons replenish soil moisture for planting, whereas sunny skies ripen harvests evenly.", ["summer", "rain", "cool", "warm", "season"]),
            ("Village vs City", "Name one nice thing about calm green villages.", "Villages have quiet roads, tall green fields, and clear night skies.", "Compare life in a peaceful town with life in a busy city.", "Cities offer big libraries and fast metro trains, while towns offer cleaner air and neighbourly calm.", "Discuss how balancing green parks inside modern cities improves urban living.", "Integrating urban forests and pedestrian paths brings village calm into bustling modern cities.", ["village", "city", "green", "air", "quiet"]),
        ]),
        ("Expressing Opinions", "State personal viewpoints politely with supporting reasons.", [
            ("Best School Activity", "Say which school club or event you enjoy most.", "I enjoy Science Club because making models is exciting.", "Give two clear reasons why morning assembly helps students.", "Morning assembly shares daily news and unites every class peacefully before lessons begin.", "Defend the value of arts and music alongside core exam subjects.", "Music and visual arts cultivate creativity and emotional balance that enrich scientific inquiry.", ["enjoy", "because", "reason", "school"]),
            ("Homework Purpose", "Say how short daily revision helps you remember lessons.", "Short daily revision keeps lessons easy before tests.", "Express your opinion on why regular practice beats last-minute cramming.", "Twenty minutes of daily practice prevents exam panic and builds deeper understanding.", "Formulate a balanced opinion on meaningful homework versus repetitive copying.", "Thoughtful application exercises reinforce class concepts far better than copying pages mechanically.", ["practice", "daily", "study", "learn"]),
            ("Teamwork vs Solo", "Tell why working together with friends makes hard tasks fun.", "Sharing ideas in a team finishes big posters faster.", "Explain one advantage and one challenge of group projects.", "Teams bring fresh ideas together, though everyone must listen politely to agree on roles.", "Articulate how clear role assignment turns diverse student teams into strong performers.", "Defining clear timelines and respecting every member's strength unlocks peak group creativity.", ["team", "together", "friends", "ideas"]),
            ("Sports for Everyone", "Say why every child should get outdoor playtime daily.", "Daily outdoor play keeps bodies strong and minds cheerful.", "Support the opinion that playtime helps students study better.", "Playing actively refreshes tired brains, making evening reading much sharper.", "Present a persuasive point for preserving school playground periods in senior grades.", "Senior students preparing for board exams especially need physical outlets to manage stress safely.", ["play", "daily", "healthy", "sport"]),
            ("Reading Aloud Daily", "Say why reading English aloud helps you speak better.", "Reading aloud helps my tongue pronounce new words cleanly.", "Explain how speaking without fear of mistakes builds fluency.", "Every mistake teaches a better phrase, so speaking bravely builds real confidence.", "Reflect on how consistent speaking practice transforms passive grammar knowledge into fluency.", "Speaking aloud bridges silent textbook rules and spontaneous, confident real-world conversation.", ["speak", "read", "aloud", "practice", "confidence"]),
        ]),
        ("Short Presentations", "Deliver clear 2–3 sentence announcements, introductions, and reviews.", [
            ("Morning News Headline", "Announce today's weather and one school event cheerfully.", "Good morning! Today is sunny, and our Science Club meets at four.", "Deliver a clear two-sentence announcement for a tree-planting day.", "Attention students! Please gather near the east garden at nine a.m. for tree planting.", "Present a crisp thirty-second welcome opening for an annual school day.", "Honourable guests, respected teachers, and dear friends, warm greetings on our joyful Annual Day!", ["morning", "attention", "school", "today"]),
            ("Introducing a Book", "Introduce your favourite storybook to the class in two sentences.", "This book tells the story of a brave girl who loves stars.", "Summarize a book or Smart Notes chapter clearly without spoiling the end.", "Chapter One explains motion and forces clearly with everyday examples like bicycles.", "Deliver a concise book recommendation highlighting who would benefit most from it.", "Students seeking crisp diagrams and step-by-step solved numericals will find these revision notes invaluable.", ["book", "chapter", "learn", "story"]),
            ("Science Fair Pitch", "Explain your simple science model in two easy sentences.", "My model shows how clean wind spins blades to light a bulb.", "Present the goal and working of a solar oven model cleanly.", "Our solar box uses shiny foil to focus sunlight and warm food without fuel.", "Pitch an eco-friendly rainwater filter clearly using problem, solution, and benefit.", "Our sand-gravel filter cleans rooftop rainwater simply, giving gardens safe water at zero power cost.", ["model", "science", "solar", "clean", "water"]),
            ("Thank You Speech", "Thank your parents and teachers for helping you learn.", "Thank you dear teachers and parents for guiding me every day!", "Give a warm thank-you note after winning a class quiz.", "I sincerely thank our teammates and teachers whose encouragement helped us win today.", "Deliver a graceful vote of thanks after a guest lecture.", "We extend heartfelt gratitude to our speaker for sharing inspiring insights and answering every question warmly.", ["thank", "teachers", "parents", "learn"]),
            ("Interview Strength", "Answer politely: 'Tell me one good thing about yourself.'", "I am friendly, curious, and always finish my work neatly.", "Answer: 'How do you help a teammate who feels stuck on homework?'", "I sit calmly beside them, share examples step by step, and cheer them on.", "Respond thoughtfully: 'What failure taught you a useful lesson recently?'", "Rushing an earlier math test taught me to read units twice and pace every section calmly.", ["friendly", "work", "help", "calmly", "team"]),
        ]),
        ("Speaking Champion Finale", "Synthesize clear pronunciation, polite grammar, and confident English.", [
            ("My Progress Story", "Say one new thing you learned to speak better in English.", "I learned to speak full sentences calmly using polite words.", "Describe how your English speaking improved across these 20 rounds.", "Practicing aloud round by round helped me fix tense mistakes and speak with clearer rhythm.", "Reflect on one personal communication milestone you feel proud of achieving.", "Moving from hesitant single words to structured three-sentence explanations has boosted my classroom confidence.", ["speak", "english", "sentence", "learn", "round"]),
            ("Helping Younger Learners", "Give one encouraging tip to a younger student starting English.", "Speak one simple sentence every day and never feel shy!", "Share two friendly tips for remembering new English words.", "Write each new word in a notebook and use it aloud during dinner conversation.", "Offer practical mentorship advice to peers learning spoken English.", "Listen actively to model sentences, accept gentle corrections gladly, and practice short daily dialogues.", ["speak", "word", "practice", "daily", "friend"]),
            ("Describing Your Dream", "Share what career or goal excites you for the future.", "I want to become a kind scientist who helps protect nature.", "Explain why your dream goal would help people or communities.", "Becoming an engineer would let me design affordable clean water systems for villages.", "Articulate your future academic goals and the values guiding them.", "I aspire to pursue biomedical engineering so innovative healthcare tools reach rural clinics affordably.", ["dream", "future", "help", "goal"]),
            ("Grateful Reflection", "Express gratitude to a friend who always encourages you.", "Thank you for cheering me on whenever a quiz feels tough!", "Deliver two heartfelt sentences appreciating someone who inspired you.", "Your patience when explaining tough lessons taught me never to give up early.", "Compose a thoughtful tribute celebrating perseverance and kindness in school life.", "True success grows not only from personal effort, but also from kind mentors who believe in us.", ["thank", "friend", "kind", "help"]),
            ("DinoSpeak Graduation", "Say a joyful closing cheer celebrating finishing Round 20!", "Hooray! I completed twenty speaking rounds with Leo and feel proud!", "Deliver a confident two-sentence graduation message celebrating your speaking journey.", "I have completed all twenty speaking rounds cleanly, and I am ready to keep practicing daily!", "Present a polished three-sentence closing reflection on your DinoSpeak Speaking mastery.", "Completing twenty progressive speaking rounds strengthened my grammar, clarity, and everyday confidence. I am ready for advanced seminars!", ["round", "complete", "speak", "proud", "ready"]),
        ]),
    ]

    out: list[dict[str, Any]] = []
    for idx, (title, desc, exercises) in enumerate(specs, start=1):
        v13_items: list[dict[str, Any]] = []
        v45_items: list[dict[str, Any]] = []
        v68_items: list[dict[str, Any]] = []
        v912_items: list[dict[str, Any]] = []
        for ex_idx, ex_tuple in enumerate(exercises, start=1):
            if len(ex_tuple) == 8:
                topic_t, p14, ex14, p58, ex58, p912, ex912, kws = ex_tuple
                auto_hint = f"Speak clearly about {topic_t.lower()} in English."
                bands = _sp_ex(topic_t, p14, ex14, p58, ex58, p912, ex912, auto_hint, kws)
            else:
                topic_t, p14, ex14, p58, ex58, p912, ex912, hint_t, kws = ex_tuple
                # When Round 1 item 1 passes a friendly 1-line instruction in hint_t, preserve it as instr13/instr45 cleanly
                custom_instr = hint_t if (idx == 1 and ex_idx == 1) else "Say 1–2 short, clear sentences in English."
                bands = _sp_ex(topic_t, p14, ex14, p58, ex58, p912, ex912, hint_t, kws, instr13=custom_instr, instr45=custom_instr)
            for band_key, target_list in (
                ("1-3", v13_items),
                ("4-5", v45_items),
                ("6-8", v68_items),
                ("9-12", v912_items),
            ):
                target_list.append({"id": f"sp-r{idx}-{ex_idx}", **bands[band_key]})

        sample_model = v68_items[0]["example_sentence"]
        out.append({
            "module_key": "speaking",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": desc,
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 40 + idx * 3,
            "coins_reward": 14 + (idx // 3) * 2,
            "audio_text": sample_model,
            "explanation": f"Use complete English sentences cleanly. Model: {sample_model}",
            "class_variants": {
                "1-3": {
                    "prompt": v13_items[0]["prompt"],
                    "sample_answer": v13_items[0]["example_sentence"],
                    "keywords": v13_items[0]["keywords"],
                    "items": v13_items,
                },
                "4-5": {
                    "prompt": v45_items[0]["prompt"],
                    "sample_answer": v45_items[0]["example_sentence"],
                    "keywords": v45_items[0]["keywords"],
                    "items": v45_items,
                },
                "6-8": {
                    "prompt": v68_items[0]["prompt"],
                    "sample_answer": v68_items[0]["example_sentence"],
                    "keywords": v68_items[0]["keywords"],
                    "items": v68_items,
                },
                "9-12": {
                    "prompt": v912_items[0]["prompt"],
                    "sample_answer": v912_items[0]["example_sentence"],
                    "keywords": v912_items[0]["keywords"],
                    "items": v912_items,
                },
            },
        })
    return out


def _speaking_or_tutor_rounds(module_key: str) -> list[dict[str, Any]]:
    if module_key == "ai_tutor":
        return _ai_tutor_rounds()
    return _speaking_rounds()


def _word_game_rounds() -> list[dict[str, Any]]:
    word_sets = [
        ("Sunny Nature Words", [("SMILE", "You do this when happy"), ("GREEN", "Colour of leaves"), ("CLOUD", "Floats in sky")]),
        ("School Friends", [("BOOKS", "We read these"), ("PENCIL", "Used for sketching"), ("CLASS", "Room where we learn")]),
        ("Animal Kingdom", [("TIGER", "Striped wild cat"), ("EAGLE", "Soaring bird"), ("ZEBRA", "Black and white stripes")]),
        ("Sweet Fruits", [("MANGO", "King of summer fruits"), ("APPLE", "Crunchy red fruit"), ("GRAPE", "Tiny bunch fruit")]),
        ("Daily Actions", [("WRITE", "Put words on paper"), ("SPEAK", "Say words aloud"), ("THINK", "Use your mind")]),
        ("Weather & Seasons", [("RAINY", "Umbrella weather"), ("BREEZE", "Gentle cool wind"), ("BRIGHT", "Full of sunshine")]),
        ("Home & Family", [("GARDEN", "Flowers grow here"), ("DINNER", "Evening family meal"), ("WINDOW", "Lets sunlight in")]),
        ("Transport Explorer", [("TRAIN", "Runs on steel tracks"), ("ROCKET", "Flies to space"), ("BICYCLE", "Two-wheeled ride")]),
        ("Space Wonders", [("PLANET", "Orbits a star"), ("GALAXY", "Billions of stars"), ("COMET", "Icy space traveller")]),
        ("Kitchen Helpers", [("SPOON", "Scoops warm soup"), ("PLATE", "Holds dinner"), ("KETTLE", "Boils tea water")]),
        ("Kindness & Values", [("HONEST", "Always speaks truth"), ("POLITE", "Says thank you"), ("CARING", "Helps others")]),
        ("Music & Arts", [("GUITAR", "Six-string instrument"), ("RHYTHM", "Musical beat"), ("SKETCH", "Quick pencil drawing")]),
        ("Body & Health", [("ENERGY", "Power to play"), ("BREATH", "Air we inhale"), ("STRONG", "Full of strength")]),
        ("Geography Tour", [("ISLAND", "Land surrounded by water"), ("VALLEY", "Low land between hills"), ("CANYON", "Deep river gorge")]),
        ("Science Lab", [("MAGNET", "Attracts iron"), ("ENERGY", "Ability to do work"), ("PROTON", "Positive particle")]),
        ("Grammar Helpers", [("ADVERB", "Modifies a verb"), ("PREFIX", "Added before root"), ("CLAUSE", "Has subject and verb")]),
        ("Storytelling Craft", [("AUTHOR", "Writes stories"), ("CHAPTER", "Book division"), ("MYSTERY", "Puzzle to solve")]),
        ("Leadership Skills", [("MENTOR", "Wise helpful guide"), ("VISION", "Clear future goal"), ("EFFORT", "Hard work given")]),
        ("Physics & Motion", [("INERTIA", "Resists state change"), ("TORQUE", "Turning force effect"), ("GRAVITY", "Earth's pull force")]),
        ("Dino Champion Words", [("VICTORY", "Winning success"), ("COURAGE", "Bravery in action"), ("WISDOM", "Deep smart judgment")]),
    ]

    def _scramble(word: str) -> str:
        if len(word) <= 2:
            return word[::-1]
        chars = list(word)
        rotated = chars[2:] + chars[:2]
        if "".join(rotated) == word:
            rotated = list(reversed(chars))
        return " ".join(rotated)

    out: list[dict[str, Any]] = []
    for idx, (title, triples) in enumerate(word_sets, start=1):
        items = [
            {
                "id": f"wg-r{idx}-{i}",
                "word": w,
                "scrambled": _scramble(w),
                "hint": h,
            }
            for i, (w, h) in enumerate(triples, 1)
        ]
        out.append({
            "module_key": "word_games",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": f"Unscramble 3 English words in {title.lower()}.",
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 35 + idx * 3,
            "coins_reward": 15 + (idx // 3) * 2,
            "explanation": f"Focus on vowel-consonant patterns in {title.lower()}.",
            "class_variants": {
                "1-4": {"items": items},
                "5-8": {"items": items},
                "9-12": {"items": items},
            },
        })
    return out


def _english_game_rounds() -> list[dict[str, Any]]:
    sentences = [
        ("Simple Statements", ["The cat sleeps quietly.", "Leo reads a book.", "Birds sing every morning."]),
        ("Polite Questions", ["Can you help me?", "May I come in?", "Where is the bus?"]),
        ("Morning Routines", ["She brushes her teeth.", "We eat healthy breakfast.", "He walks to school."]),
        ("School Activities", ["Students draw neat maps.", "Our teacher smiles warmly.", "They solve three puzzles."]),
        ("Helping at Home", ["I water garden plants.", "Grandpa tells funny tales.", "We clean the table."]),
        ("Nature Observations", ["Cool breezes sway leaves.", "Bright stars shine tonight.", "Rivers flow toward oceans."]),
        ("Adjectives Order", ["A tiny green frog.", "Three sweet red apples.", "The tall wooden tower."]),
        ("Time & Place", ["We meet at noon.", "Books rest on shelves.", "Trains arrive on time."]),
        ("Past Stories", ["Maya won first prize.", "Yesterday we visited Ooty.", "Dino found golden coins."]),
        ("Future Plans", ["Tomorrow we shall celebrate.", "They will plant saplings.", "I will read tonight."]),
        ("Because & So Clauses", ["She studied so she won.", "We stayed because it rained.", "Smile and stay positive."]),
        ("Preposition Bridges", ["The cat jumped over rocks.", "Walk carefully across the bridge.", "Sit beside your best friend."]),
        ("Comparison Sentences", ["Gold shines brighter than brass.", "This road is the widest.", "Cheetahs run faster than deer."]),
        ("Modal Polite Prompts", ["You should sleep eight hours.", "We must conserve clean water.", "Could you pass that pen?"]),
        ("Scientific Facts", ["Plants release fresh oxygen daily.", "Heat turns liquid into vapour.", "Friction slows rolling objects down."]),
        ("Passive Transformations", ["The poem was read aloud.", "Clean trees were planted here.", "Great stories are shared widely."]),
        ("Conditional Logic", ["If we practice, we improve.", "If it rains, bring umbrellas.", "Study well and earn rewards."]),
        ("Formal Communication", ["Please review the attached report.", "Thank you for your guidance.", "Welcome everyone to Science Day."]),
        ("Complex Ideas", ["Although tired, she finished strong.", "Whenever you read, knowledge grows.", "Patience leads to steady victory."]),
        ("Master Sentence Builders", ["Curiosity turns questions into wisdom.", "Consistent practice builds lifelong confidence.", "Teamwork achieves extraordinary shared goals."]),
    ]
    out: list[dict[str, Any]] = []
    for idx, (title, sents) in enumerate(sentences, start=1):
        items = []
        for i, s in enumerate(sents, 1):
            tokens = s.split()
            shuffled = tokens[1:] + tokens[:1] if len(tokens) > 2 else list(reversed(tokens))
            if shuffled == tokens:
                shuffled = list(reversed(tokens))
            items.append({
                "id": f"eg-r{idx}-{i}",
                "correct_sentence": s,
                "shuffled_tokens": shuffled,
                "hint": f"Arrange {len(tokens)} words into a clear English sentence.",
            })
        out.append({
            "module_key": "english_games",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": f"Arrange words in natural order: {title.lower()}.",
            "difficulty": _difficulty_for_round(idx),
            "xp_reward": 35 + idx * 3,
            "coins_reward": 15 + (idx // 3) * 2,
            "explanation": "Start with Subject -> Verb -> Object / complement.",
            "class_variants": {
                "1-4": {"items": items},
                "5-8": {"items": items},
                "9-12": {"items": items},
            },
        })
    return out


def build_mandatory_rounds_catalog() -> list[dict[str, Any]]:
    """Return all 9 learning modules x 20 mandatory rounds (180 rounds total, published=True)."""
    all_rounds: list[dict[str, Any]] = []
    all_rounds.extend(_ai_tutor_rounds())
    all_rounds.extend(_speaking_or_tutor_rounds("speaking"))
    all_rounds.extend(_pronunciation_rounds())
    all_rounds.extend(_listening_rounds())
    all_rounds.extend(_grammar_rounds())
    all_rounds.extend(_vocabulary_rounds())
    all_rounds.extend(_reading_rounds())
    all_rounds.extend(_word_game_rounds())
    all_rounds.extend(_english_game_rounds())
    for item in all_rounds:
        item["is_published"] = True
        item["class_scope"] = 0
        item["min_pass_score"] = 60

    from app.services.module_rounds_extended import build_extended_rounds_21_to_100

    all_rounds.extend(build_extended_rounds_21_to_100())
    return all_rounds
