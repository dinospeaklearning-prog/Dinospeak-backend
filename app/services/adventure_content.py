"""10-World, 100-Round Dino Adventure catalog + Class 1-12 adaptive playable Rounds 1-20."""

from typing import Any

WORLD_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "world_number": 1,
        "world_name": "Dino Forest",
        "world_theme": "forest",
        "start_round": 1,
        "end_round": 10,
        "badge_code": "FOREST_CHAMPION",
    },
    {
        "world_number": 2,
        "world_name": "Magic Waterfall",
        "world_theme": "waterfall",
        "start_round": 11,
        "end_round": 20,
        "badge_code": "WATERFALL_CHAMPION",
    },
    {
        "world_number": 3,
        "world_name": "Crystal Cave",
        "world_theme": "crystal",
        "start_round": 21,
        "end_round": 30,
        "badge_code": "CRYSTAL_CHAMPION",
    },
    {
        "world_number": 4,
        "world_name": "Rainbow Valley",
        "world_theme": "rainbow",
        "start_round": 31,
        "end_round": 40,
        "badge_code": None,
    },
    {
        "world_number": 5,
        "world_name": "Dino Island",
        "world_theme": "island",
        "start_round": 41,
        "end_round": 50,
        "badge_code": "DINO_WORLD_CHAMPION",
    },
    {
        "world_number": 6,
        "world_name": "Golden Desert",
        "world_theme": "desert",
        "start_round": 51,
        "end_round": 60,
        "badge_code": None,
    },
    {
        "world_number": 7,
        "world_name": "Snow Kingdom",
        "world_theme": "snow",
        "start_round": 61,
        "end_round": 70,
        "badge_code": None,
    },
    {
        "world_number": 8,
        "world_name": "Volcano Adventure",
        "world_theme": "volcano",
        "start_round": 71,
        "end_round": 80,
        "badge_code": None,
    },
    {
        "world_number": 9,
        "world_name": "Sky Kingdom",
        "world_theme": "sky",
        "start_round": 81,
        "end_round": 90,
        "badge_code": None,
    },
    {
        "world_number": 10,
        "world_name": "Dino Champion Castle",
        "world_theme": "castle",
        "start_round": 91,
        "end_round": 100,
        "badge_code": "ULTIMATE_DINO_LEGEND",
    },
)


def world_for_round(round_number: int) -> dict[str, Any]:
    for w in WORLD_DEFINITIONS:
        if w["start_round"] <= round_number <= w["end_round"]:
            return w
    # Expand cleanly beyond Round 100
    w_num = ((round_number - 1) // 10) + 1
    return {
        "world_number": w_num,
        "world_name": f"Dino Beyond World {w_num}",
        "world_theme": "castle",
        "start_round": (w_num - 1) * 10 + 1,
        "end_round": w_num * 10,
        "badge_code": None,
    }


def grade_band_for_class(class_level: int) -> str:
    if class_level <= 4:
        return "1-4"
    if class_level <= 8:
        return "5-8"
    return "9-12"


def _q_choice(
    qid: str,
    prompt: str,
    options: list[str],
    answer: str,
    explanation: str,
    *,
    hint: str = "",
    emoji: str = "🦕",
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "choice",
        "prompt": prompt,
        "hint": hint,
        "options": options,
        "correct_answer": answer,
        "explanation": explanation,
        "visual_emoji": emoji,
    }


def _q_missing(
    qid: str,
    prompt: str,
    masked_word: str,
    options: list[str],
    answer: str,
    explanation: str,
    *,
    hint: str = "",
    emoji: str = "🧩",
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "missing_letters",
        "prompt": prompt,
        "masked_word": masked_word,
        "options": options,
        "correct_answer": answer,
        "explanation": explanation,
        "hint": hint,
        "visual_emoji": emoji,
    }


def _q_spell(
    qid: str,
    prompt: str,
    word: str,
    tiles: list[str],
    hint: str,
    explanation: str,
    *,
    emoji: str = "🔤",
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "spelling",
        "prompt": prompt,
        "masked_word": "_" * len(word),
        "letter_tiles": tiles,
        "correct_answer": word.upper(),
        "hint": hint,
        "explanation": explanation,
        "visual_emoji": emoji,
    }


def _q_sentence(
    qid: str,
    prompt: str,
    tokens: list[str],
    answer_sentence: str,
    hint: str,
    explanation: str,
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "sentence",
        "prompt": prompt,
        "shuffled_tokens": tokens,
        "correct_answer": answer_sentence,
        "hint": hint,
        "explanation": explanation,
        "visual_emoji": "📝",
    }


def _q_listening(
    qid: str,
    prompt: str,
    audio_text: str,
    options: list[str],
    answer: str,
    explanation: str,
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "listening",
        "prompt": prompt,
        "audio_text": audio_text,
        "options": options,
        "correct_answer": answer,
        "explanation": explanation,
        "hint": "Tap Listen to hear Leo speak clearly!",
        "visual_emoji": "🎧",
    }


def _q_speaking(
    qid: str,
    prompt: str,
    target_sentence: str,
    hint: str,
    explanation: str,
) -> dict[str, Any]:
    return {
        "id": qid,
        "kind": "speaking",
        "prompt": prompt,
        "target_sentence": target_sentence,
        "correct_answer": target_sentence,
        "hint": hint,
        "explanation": explanation,
        "visual_emoji": "🎙️",
    }


# Complete Class-Adaptive Playable Content for Rounds 1 to 20
PLAYABLE_ROUNDS_1_TO_20: tuple[dict[str, Any], ...] = (
    # Round 1: Alphabet and letter recognition
    {
        "round_number": 1,
        "title": "Alphabet & Letter Recognition",
        "description": "Spot starting sounds, vowels, and letter patterns in Dino Forest!",
        "activity_type": "alphabet",
        "xp_reward": 50,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r1-e1", "Which letter starts the word APPLE?", ["A", "B", "D", "M"], "A", "Apple begins with the vowel 'A'!", emoji="🍎"),
                _q_choice("r1-e2", "Which one is a vowel letter?", ["E", "K", "T", "R"], "E", "A, E, I, O, U are the 5 English vowels.", emoji="🔤"),
                _q_choice("r1-e3", "What comes right after letter 'G' in the alphabet?", ["F", "H", "J", "K"], "H", "The order is F, G, H, I!", emoji="🌿"),
            ],
            "5-8": [
                _q_choice("r1-m1", "In which word is the letter 'K' silent?", ["Kite", "Knife", "Keep", "Kind"], "Knife", "'K' before 'n' at the start of a word (like knife, knee) is silent.", emoji="🔪"),
                _q_choice("r1-m2", "Which word begins with a soft 'C' (/s/ sound)?", ["Cat", "City", "Cup", "Corn"], "City", "'C' followed by i, e, or y usually makes a soft /s/ sound.", emoji="🏙️"),
                _q_choice("r1-m3", "Which pair contains ONLY consonants?", ["P and U", "M and T", "O and R", "E and L"], "M and T", "M and T are consonants; U, O, E are vowels.", emoji="🔤"),
            ],
            "9-12": [
                _q_choice("r1-h1", "Which word contains a silent digraph 'GH'?", ["Ghost", "Thorough", "Laugh", "Cough"], "Thorough", "'gh' is completely silent in 'thorough', whereas it sounds like /f/ in laugh/cough and /g/ in ghost.", emoji="📚"),
                _q_choice("r1-h2", "Select the word where 'CH' produces a /k/ phonetic sound:", ["Chair", "Chemistry", "Machine", "Chest"], "Chemistry", "Greek-derived scientific words like 'chemistry' pronounce 'ch' as /k/.", emoji="⚛️"),
                _q_choice("r1-h3", "Which syllable count matches 'unbelievable'?", ["3 syllables", "4 syllables", "5 syllables", "6 syllables"], "5 syllables", "un-be-liev-a-ble has 5 distinct vowel syllables.", emoji="🗣️"),
            ],
        },
    },
    # Round 2: Basic vocabulary
    {
        "round_number": 2,
        "title": "Basic Vocabulary",
        "description": "Grow your forest word basket with clear meanings!",
        "activity_type": "vocab_match",
        "xp_reward": 50,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r2-e1", "What does 'Happy' mean?", ["Feeling sad", "Feeling joyful", "Feeling sleepy", "Feeling cold"], "Feeling joyful", "Happy means cheerful and joyful!", emoji="😊"),
                _q_choice("r2-e2", "What is the opposite of 'Big'?", ["Tall", "Small", "Fast", "Heavy"], "Small", "Small is the antonym (opposite) of big.", emoji="🐘"),
                _q_choice("r2-e3", "Which word names an animal?", ["Chair", "Tiger", "Pencil", "Cloud"], "Tiger", "A tiger is a wild animal; the others are objects or sky.", emoji="🐯"),
            ],
            "5-8": [
                _q_choice("r2-m1", "What does 'Curious' mean?", ["Eager to learn", "Very tired", "Always angry", "Afraid to try"], "Eager to learn", "A curious explorer loves asking questions and discovering facts.", emoji="🔍"),
                _q_choice("r2-m2", "Choose the best synonym for 'Brave':", ["Courageous", "Timid", "Silent", "Careless"], "Courageous", "Brave and courageous both describe facing challenges boldly.", emoji="🦁"),
                _q_choice("r2-m3", "What does 'Preserve' mean?", ["To throw away", "To keep safe", "To forget", "To break"], "To keep safe", "Preserve means to protect and keep something in good condition.", emoji="🌲"),
            ],
            "9-12": [
                _q_choice("r2-h1", "Select the accurate meaning of 'Meticulous':", ["Showing great care for detail", "Done in a rush", "Uncertain and vague", "Loudly outspoken"], "Showing great care for detail", "'Meticulous' means extremely careful and precise about every detail.", emoji="🔬"),
                _q_choice("r2-h2", "Choose the antonym of 'Abundant':", ["Plentiful", "Scarce", "Generous", "Frequent"], "Scarce", "Abundant means plentiful, so its opposite is scarce (rare/limited).", emoji="📊"),
                _q_choice("r2-h3", "What does 'Resilient' describe?", ["Recovering quickly from difficulty", "Refusing to listen", "Giving up easily", "Always remaining silent"], "Recovering quickly from difficulty", "Resilience is the capacity to adapt and bounce back after setbacks.", emoji="🛡️"),
            ],
        },
    },
    # Round 3: Picture and word matching
    {
        "round_number": 3,
        "title": "Picture & Word Matching",
        "description": "Match jungle icons and visual clues to the right English words!",
        "activity_type": "picture_word",
        "xp_reward": 50,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r3-e1", "Which word matches this picture? 🌈", ["Rainbow", "River", "Rock", "Rabbit"], "Rainbow", "The colourful arch across the sky is a rainbow!", emoji="🌈"),
                _q_choice("r3-e2", "Which word matches this picture? 🦋", ["Butterfly", "Beetle", "Parrot", "Frog"], "Butterfly", "That fluttering wing insect is a butterfly.", emoji="🦋"),
                _q_choice("r3-e3", "Which word matches this picture? 📚", ["Books", "Shoes", "Balloons", "Plates"], "Books", "That stack is a pile of study books!", emoji="📚"),
            ],
            "5-8": [
                _q_choice("r3-m1", "Which scientific tool matches this icon? 🧭", ["Compass", "Microscope", "Thermometer", "Telescope"], "Compass", "A compass shows North, South, East, and West directions.", emoji="🧭"),
                _q_choice("r3-m2", "Which geography feature matches? 🌋", ["Volcano", "Glacier", "Canyon", "Oasis"], "Volcano", "A volcano is a mountain opening through which magma erupts.", emoji="🌋"),
                _q_choice("r3-m3", "Which laboratory symbol matches? 🧪", ["Test tube", "Magnet", "Prism", "Barometer"], "Test tube", "Glass test tubes hold liquid samples in experiments.", emoji="🧪"),
            ],
            "9-12": [
                _q_choice("r3-h1", "Which physics/chemistry instrument fits this symbol? 🔬", ["Optical Microscope", "Galvanometer", "Calorimeter", "Spectrometer"], "Optical Microscope", "A microscope magnifies tiny biological cells and specimens.", emoji="🔬"),
                _q_choice("r3-h2", "Which meteorological symbol matches? 🌀", ["Cyclone", "Precipitation", "Humidity", "Refraction"], "Cyclone", "A spiral low-pressure storm system is called a cyclone.", emoji="🌀"),
                _q_choice("r3-h3", "Which academic visual matches? 🧬", ["DNA Double Helix", "Ionic Lattice", "Circuit Node", "Wave Interference"], "DNA Double Helix", "DNA forms a twisted double-helix molecular structure.", emoji="🧬"),
            ],
        },
    },
    # Round 4: Missing letters
    {
        "round_number": 4,
        "title": "Missing Letters",
        "description": "Fill the missing letters cleanly to bridge the Dino creek!",
        "activity_type": "missing_letters",
        "xp_reward": 55,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_missing("r4-e1", "Complete the forest animal: M _ N K E Y", "M _ N K E Y", ["O", "A", "E", "U"], "O", "M-O-N-K-E-Y spells Monkey!", emoji="🐒"),
                _q_missing("r4-e2", "Complete the nature word: F L _ W E R", "F L _ W E R", ["O", "I", "U", "A"], "O", "F-L-O-W-E-R spells Flower.", emoji="🌸"),
                _q_missing("r4-e3", "Complete the colour word: G R _ _ N", "G R _ _ N", ["EE", "EA", "AA", "OO"], "EE", "G-R-E-E-N uses double 'e'!", emoji="💚"),
            ],
            "5-8": [
                _q_missing("r4-m1", "Complete the word meaning 'a trip': J O _ R N E Y", "J O _ R N E Y", ["U", "A", "E", "I"], "U", "J-O-U-R-N-E-Y spells Journey.", emoji="🗺️"),
                _q_missing("r4-m2", "Fill the silent letter: K N _ W L E D G E", "K N _ W L E D G E", ["O", "A", "U", "I"], "O", "K-N-O-W-L-E-D-G-E spells Knowledge.", emoji="📖"),
                _q_missing("r4-m3", "Complete the science word: E N V I R _ N M E N T", "E N V I R _ N M E N T", ["O", "A", "E", "U"], "O", "E-N-V-I-R-O-N-M-E-N-T includes 'O' after 'R'.", emoji="🌍"),
            ],
            "9-12": [
                _q_missing("r4-h1", "Complete the formal word: P E R S E V E R _ N C E", "P E R S E V E R _ N C E", ["A", "E", "I", "O"], "A", "Perseverance ends in -ance (P-E-R-S-E-V-E-R-A-N-C-E).", emoji="🏆"),
                _q_missing("r4-h2", "Complete the academic noun: P H E N O M _ N O N", "P H E N O M _ N O N", ["E", "A", "I", "O"], "E", "Singular form is 'phenomenon' with 'E'.", emoji="✨"),
                _q_missing("r4-h3", "Fill the missing pair: C O M M I _ _ E E", "C O M M I _ _ E E", ["TT", "TD", "DT", "SS"], "TT", "Committee has double m, double t, and double e.", emoji="🏛️"),
            ],
        },
    },
    # Round 5: Word spelling (Interactive Tile Scramble + Milestone 1 Chest!)
    {
        "round_number": 5,
        "title": "Word Spelling & Milestone Chest",
        "description": "Tap colourful letter tiles to spell words & unlock your Round 5 Treasure Chest!",
        "activity_type": "word_scramble",
        "xp_reward": 65,
        "points_reward": 25,
        "class_variants": {
            "1-4": [
                _q_spell("r5-e1", "Spell the green fruit:", "APPLE", ["P", "A", "L", "E", "P"], "Crunchy red or green fruit", "A-P-P-L-E spells Apple!", emoji="🍎"),
                _q_spell("r5-e2", "Spell our animal friend:", "TIGER", ["G", "T", "R", "I", "E"], "Big striped jungle cat", "T-I-G-E-R spells Tiger!", emoji="🐯"),
                _q_spell("r5-e3", "Spell where Leo lives:", "FOREST", ["S", "F", "T", "R", "O", "E"], "Lots of tall green trees", "F-O-R-E-S-T spells Forest!", emoji="🌲"),
            ],
            "5-8": [
                _q_spell("r5-m1", "Spell this shining object:", "PLANET", ["L", "P", "T", "A", "E", "N"], "Earth is one in our solar system", "P-L-A-N-E-T spells Planet!", emoji="🪐"),
                _q_spell("r5-m2", "Spell the English word:", "GALAXY", ["A", "G", "Y", "L", "X", "A"], "Millions of stars together", "G-A-L-A-X-Y spells Galaxy!", emoji="🌌"),
                _q_spell("r5-m3", "Spell this jungle water sight:", "STREAM", ["M", "S", "E", "T", "A", "R"], "A small flowing river", "S-T-R-E-A-M spells Stream!", emoji="💧"),
            ],
            "9-12": [
                _q_spell("r5-h1", "Unscramble this key science word:", "KINETIC", ["I", "K", "T", "N", "C", "E", "I"], "Energy of motion", "K-I-N-E-T-I-C means energy of motion!", emoji="⚡"),
                _q_spell("r5-h2", "Unscramble this academic noun:", "THEOREM", ["M", "T", "O", "H", "E", "R", "E"], "A mathematical statement proven true", "T-H-E-O-R-E-M spells Theorem!", emoji="📐"),
                _q_spell("r5-h3", "Unscramble this chemistry term:", "ISOTOPE", ["P", "I", "T", "O", "S", "E", "O"], "Same protons, different neutrons", "I-S-O-T-O-P-E spells Isotope!", emoji="⚛️"),
            ],
        },
    },
    # Round 6: Everyday English words
    {
        "round_number": 6,
        "title": "Everyday English Words",
        "description": "Practice polite, useful daily phrases and expressions.",
        "activity_type": "vocab_match",
        "xp_reward": 55,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r6-e1", "What should you say when someone gives you a gift?", ["Thank you", "Go away", "Never mind", "No thanks"], "Thank you", "Always say 'Thank you!' to show kindness.", emoji="🎁"),
                _q_choice("r6-e2", "What do you say before entering a room politely?", ["May I come in?", "Open fast!", "Move now!", "Give it!"], "May I come in?", "'May I come in?' is the polite classroom phrase.", emoji="🚪"),
                _q_choice("r6-e3", "Which greeting fits 8:00 AM?", ["Good night", "Good morning", "Goodbye", "Good afternoon"], "Good morning", "Before noon we greet others with 'Good morning!'.", emoji="☀️"),
            ],
            "5-8": [
                _q_choice("r6-m1", "Choose the most polite way to borrow a pen:", ["Give me your pen.", "Could I please borrow your pen?", "I took your pen.", "Pen now!"], "Could I please borrow your pen?", "Using 'Could I please...' sounds respectful and clear.", emoji="✏️"),
                _q_choice("r6-m2", "What does 'Take care' mean when parting?", ["Stay safe and well", "Hurry up", "Look down", "Wait outside"], "Stay safe and well", "'Take care' is a warm farewell wishing someone well.", emoji="👋"),
                _q_choice("r6-m3", "What does 'By the way' introduce?", ["A related extra thought", "An angry refusal", "The final summary only", "A math proof"], "A related extra thought", "'By the way' gently introduces an additional topic.", emoji="💬"),
            ],
            "9-12": [
                _q_choice("r6-h1", "Which phrase politely asks for clarification in a seminar?", ["You spoke poorly.", "Could you elaborate on that point?", "Explain faster.", "Skip that slide."], "Could you elaborate on that point?", "'Could you elaborate...' is courteous academic English.", emoji="🎓"),
                _q_choice("r6-h2", "What does the idiom 'Once in a blue moon' mean?", ["Very rarely", "Every night", "Under moonlight", "Without warning"], "Very rarely", "Once in a blue moon means an event happens very rarely.", emoji="🌕"),
                _q_choice("r6-h3", "What does 'In accordance with' mean in formal writing?", ["Following or matching rules", "Against all odds", "Before sunrise", "By pure luck"], "Following or matching rules", "'In accordance with' means in agreement with a rule or standard.", emoji="📜"),
            ],
        },
    },
    # Round 7: Sentence formation
    {
        "round_number": 7,
        "title": "Sentence Formation",
        "description": "Arrange the word stones into smooth English sentences!",
        "activity_type": "sentence_builder",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_sentence("r7-e1", "Build a friendly sentence:", ["reads", "Leo", "books."], "Leo reads books.", "Start with Leo.", "Subject 'Leo' + verb 'reads' + object 'books.'!"),
                _q_sentence("r7-e2", "Build the morning sentence:", ["shines", "brightly.", "The", "sun"], "The sun shines brightly.", "Begin with 'The sun'.", "Subject + verb + adverb forms a clear sentence."),
                _q_sentence("r7-e3", "Build the school sentence:", ["like", "I", "English."], "I like English.", "Start with 'I'.", "'I like English.' follows Subject-Verb-Object order."),
            ],
            "5-8": [
                _q_sentence("r7-m1", "Arrange the sentence cleanly:", ["daily.", "practice", "makes", "speaking", "clear"], "Daily practice makes speaking clear.", "Wait: start with 'Daily' -> capitalized!", "Wait let's match exact token case: check capitalization cleanly!"),
                _q_sentence("r7-m2", "Order this nature sentence:", ["absorb", "Green", "leaves", "sunlight."], "Green leaves absorb sunlight.", "Subject is 'Green leaves'.", "'Green leaves absorb sunlight.' has plural subject + plural verb."),
                _q_sentence("r7-m3", "Order this polite request:", ["help", "me", "Please", "today."], "Please help me today.", "Start with 'Please'.", "'Please help me today.' is a polite imperative sentence."),
            ],
            "9-12": [
                _q_sentence("r7-h1", "Arrange the scientific clause:", ["energy", "conserves", "Every", "system", "closed"], "Every closed system conserves energy.", "Subject is 'Every closed system'.", "'Every closed system conserves energy.' states a core conservation principle."),
                _q_sentence("r7-h2", "Order the formal sentence:", ["sharpens", "analysis", "Critical", "reasoning."], "Critical analysis sharpens reasoning.", "Begin with 'Critical analysis'.", "'Critical analysis sharpens reasoning.' pairs noun phrase + verb + object."),
                _q_sentence("r7-h3", "Arrange this study tip:", ["steady", "Success", "requires", "focus."], "Success requires steady focus.", "Begin with 'Success'.", "'Success requires steady focus.' uses Subject-Verb-Adjective-Noun."),
            ],
        },
    },
    # Round 8: Listening challenges
    {
        "round_number": 8,
        "title": "Listening Challenge",
        "description": "Listen carefully to Leo's story and answer every clue!",
        "activity_type": "listening_mcq",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_listening("r8-e1", "Where did Leo go this morning?", "Leo packed two red apples and walked into the sunny park with his puppy.", ["To the sunny park", "To the icy moon", "To the noisy train", "To the deep sea"], "To the sunny park", "Leo walked into the sunny park with his puppy."),
                _q_listening("r8-e2", "What snack did Leo bring?", "Leo packed two red apples and walked into the sunny park with his puppy.", ["Two red apples", "Four yellow bananas", "One cold ice cream", "Green grapes"], "Two red apples", "He packed two red apples in his purple backpack!"),
                _q_listening("r8-e3", "Who went with Leo?", "Leo packed two red apples and walked into the sunny park with his puppy.", ["His puppy", "An elephant", "A parrot", "A whale"], "His puppy", "Leo walked with his playful puppy."),
            ],
            "5-8": [
                _q_listening("r8-m1", "What time does the school library open?", "Attention students: the reading hall opens at 8:30 AM, and science fair books are on shelf four.", ["8:30 AM", "9:45 AM", "7:00 AM", "10:15 AM"], "8:30 AM", "The announcement said the reading hall opens at 8:30 AM."),
                _q_listening("r8-m2", "Where are the science fair books placed?", "Attention students: the reading hall opens at 8:30 AM, and science fair books are on shelf four.", ["Shelf four", "Shelf one", "Shelf nine", "Front desk"], "Shelf four", "Science fair books are placed on shelf four."),
                _q_listening("r8-m3", "Which books are mentioned on shelf four?", "Attention students: the reading hall opens at 8:30 AM, and science fair books are on shelf four.", ["Science fair books", "Music sheets", "Sports magazines", "Comic albums"], "Science fair books", "Listen closely for the exact noun phrase: 'science fair books'."),
            ],
            "9-12": [
                _q_listening("r8-h1", "What drives the daytime coastal sea breeze?", "During warm afternoons, land warms faster than the ocean, causing rising warm air over land and cool marine air flowing onshore.", ["Land warming faster than ocean", "Ocean freezing at noon", "High tide waves", "Moonlight pull"], "Land warming faster than ocean", "Differential heating causes warm air to rise over land and cool sea air to blow inland."),
                _q_listening("r8-h2", "Which direction does the cool air move?", "During warm afternoons, land warms faster than the ocean, causing rising warm air over land and cool marine air flowing onshore.", ["From sea toward land (onshore)", "Directly underground", "From desert to space", "Backwards to sea at noon"], "From sea toward land (onshore)", "Cool marine air flows onshore to replace rising warm land air."),
                _q_listening("r8-h3", "When does this phenomenon happen?", "During warm afternoons, land warms faster than the ocean, causing rising warm air over land and cool marine air flowing onshore.", ["During warm afternoons", "Only at midnight", "During blizzards", "Every eclipse"], "During warm afternoons", "Solar heating peaks during warm afternoons."),
            ],
        },
    },
    # Round 9: Pronunciation challenges
    {
        "round_number": 9,
        "title": "Pronunciation Challenge",
        "description": "Speak or type clearly so Leo hears every crisp English word!",
        "activity_type": "pronunciation",
        "xp_reward": 65,
        "points_reward": 25,
        "class_variants": {
            "1-4": [
                _q_speaking("r9-e1", "Speak clearly:", "Good morning, I love learning English.", "Speak slowly: Good mor-ning, I love learn-ing Eng-lish.", "Saying every word smoothly builds confidence!"),
                _q_speaking("r9-e2", "Speak cleanly:", "The green dinosaur reads a bright book.", "Pronounce 'di-no-saur' and 'bright' clearly.", "Great pacing makes each consonant easy to hear."),
                _q_speaking("r9-e3", "Speak brightly:", "We share kind words every single day.", "Stress 'kind' and 'sin-gle' gently.", "Clear vowels help listeners understand you effortlessly."),
            ],
            "5-8": [
                _q_speaking("r9-m1", "Practice clear classroom speech:", "Excuse me, could you help me find the science textbook?", "Pause gently after 'Excuse me'.", "Polite rising intonation sounds natural in questions."),
                _q_speaking("r9-m2", "Practice nature pronunciation:", "Green leaves absorb sunlight to prepare fresh food.", "Say 'ab-sorb' and 'pre-pare' cleanly.", "Articulating prefixes like ab- and pre- sharpens clarity."),
                _q_speaking("r9-m3", "Speak this library sentence:", "Careful reading strengthens vocabulary and clear expression.", "Keep steady rhythm across 'vo-cab-u-lar-y'.", "Balanced syllable stress makes longer words sound fluent."),
            ],
            "9-12": [
                _q_speaking("r9-h1", "Speak this academic sentence:", "Consistent practice transforms complex concepts into clear understanding.", "Articulate 'con-sis-tent' and 'con-cepts' crisply.", "Final consonant clusters like '-pts' deserve clear emphasis."),
                _q_speaking("r9-h2", "Practice scientific clarity:", "Accurate experimental observations validate sound theoretical predictions.", "Break 'ex-per-i-men-tal' and 'the-o-ret-i-cal' steadily.", "Maintaining even tempo prevents rushing multi-syllable terms."),
                _q_speaking("r9-h3", "Deliver this presentation opener:", "Effective communication connects diverse ideas with precision and clarity.", "End cleanly on 'pre-ci-sion' and 'clar-i-ty'.", "Confident pacing elevates formal presentations."),
            ],
        },
    },
    # Round 10: Vocabulary treasure hunt (World 1 Completion!)
    {
        "round_number": 10,
        "title": "Vocabulary Treasure Hunt (World 1 Finale!)",
        "description": "Solve treasure clues across Dino Forest to claim your Forest Champion Chest!",
        "activity_type": "vocab_hunt",
        "xp_reward": 80,
        "points_reward": 35,
        "class_variants": {
            "1-4": [
                _q_choice("r10-e1", "Treasure Clue 1: A golden box filled with gems is a ____.", ["Treasure chest", "School bus", "Pencil box", "Raincoat"], "Treasure chest", "Gems and gold coins are kept in a treasure chest!", emoji="💎"),
                _q_choice("r10-e2", "Treasure Clue 2: Which word means 'clever and quick to learn'?", ["Smart", "Slow", "Sleepy", "Loud"], "Smart", "Smart means bright and quick to understand.", emoji="🌟"),
                _q_spell("r10-e3", "Treasure Key Word: Spell the light in the sky at night:", "STAR", ["R", "S", "A", "T"], "Shines high in the night sky", "S-T-A-R unlocks the Forest Gate!", emoji="⭐"),
            ],
            "5-8": [
                _q_choice("r10-m1", "Clue 1: A drawing showing roads, rivers, and mountains is a ____.", ["Atlas / Map", "Dictionary", "Calendar", "Receipt"], "Atlas / Map", "Maps guide explorers across forests and valleys.", emoji="🗺️"),
                _q_choice("r10-m2", "Clue 2: What does 'Diligent' mean?", ["Hardworking and careful", "Lazy and hurried", "Easily scared", "Always joking"], "Hardworking and careful", "Diligent learners work steadily with care.", emoji="🏆"),
                _q_spell("r10-m3", "Treasure Key Word: Spell a sparkling precious stone:", "CRYSTAL", ["Y", "C", "L", "R", "A", "S", "T"], "Glowing gem found inside World 3", "C-R-Y-S-T-A-L opens the Magic Waterfall bridge!", emoji="💎"),
            ],
            "9-12": [
                _q_choice("r10-h1", "Clue 1: A hypothesis supported by repeated experiments becomes a ____.", ["Scientific theory", "Wild rumor", "Metaphor", "Footnote"], "Scientific theory", "Well-tested, broadly supported explanations form a scientific theory.", emoji="🔬"),
                _q_choice("r10-h2", "Clue 2: Choose the word closest in meaning to 'Ubiquitous':", ["Present everywhere", "Completely vanished", "Dangerously unstable", "Strictly private"], "Present everywhere", "Ubiquitous means found everywhere at once.", emoji="🌍"),
                _q_spell("r10-h3", "Treasure Key Word: Spell the power to combine ideas:", "SYNTHESIS", ["S", "H", "Y", "I", "N", "E", "T", "S", "S"], "Combining parts to form a coherent whole", "S-Y-N-T-H-E-S-I-S completes Dino Forest!", emoji="✨"),
            ],
        },
    },
    # Round 11: Grammar fundamentals (World 2 Start: Magic Waterfall!)
    {
        "round_number": 11,
        "title": "Grammar Fundamentals",
        "description": "Master nouns, verbs, adjectives, and sentence structure by the Magic Waterfall!",
        "activity_type": "grammar_quest",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r11-e1", "Which word is an action verb?", ["Jump", "Blue", "Chair", "Apple"], "Jump", "'Jump' shows an action, so it is a verb.", emoji="🦘"),
                _q_choice("r11-e2", "Which word is a naming word (noun)?", ["Run", "Teacher", "Softly", "Quick"], "Teacher", "'Teacher' names a person, making it a noun.", emoji="👩‍🏫"),
                _q_choice("r11-e3", "Which word describes a noun (adjective)?", ["Tall", "Sleep", "Laugh", "Walk"], "Tall", "Adjectives describe nouns—like a 'tall' tree.", emoji="🌲"),
            ],
            "5-8": [
                _q_choice("r11-m1", "Identify the adverb in: 'Leo answered politely.'", ["Leo", "answered", "politely", "None"], "politely", "Adverbs describe how an action is done and often end in '-ly'.", emoji="📘"),
                _q_choice("r11-m2", "Which conjunction joins contrasting ideas?", ["and", "but", "so", "for"], "but", "'But' connects two contrasting clauses cleanly.", emoji="⚖️"),
                _q_choice("r11-m3", "What type of pronoun is 'ourselves'?", ["Reflexive pronoun", "Interrogative pronoun", "Proper noun", "Helping verb"], "Reflexive pronoun", "Pronouns ending in -self/-selves referring back to the subject are reflexive.", emoji="🔎"),
            ],
            "9-12": [
                _q_choice("r11-h1", "Identify the gerund in: 'Reading daily sharpens intellect.'", ["Reading", "daily", "sharpens", "intellect"], "Reading", "A verb ending in -ing acting as a subject noun is a gerund.", emoji="📖"),
                _q_choice("r11-h2", "Which sentence uses a transitive verb?", ["The baby slept peacefully.", "She solved the equation quickly.", "They arrived early.", "Birds fly south."], "She solved the equation quickly.", "'Solved' takes a direct object ('the equation'), making it transitive.", emoji="✏️"),
                _q_choice("r11-h3", "Classify the clause: 'Although it rained, they continued.'", ["Adverbial clause of concession", "Relative noun clause", "Independent imperative", "Gerundial phrase"], "Adverbial clause of concession", "Introduced by 'Although', it expresses concession.", emoji="🌧️"),
            ],
        },
    },
    # Round 12: Singular and plural
    {
        "round_number": 12,
        "title": "Singular & Plural",
        "description": "Transform one into many cleanly without stepping on slippery river stones!",
        "activity_type": "grammar_quest",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r12-e1", "What is the plural of 'cat'?", ["cats", "cates", "caties", "cat"], "cats", "Most regular nouns add -s in the plural: cats.", emoji="🐱"),
                _q_choice("r12-e2", "What is the plural of 'box'?", ["boxs", "boxes", "boxies", "boxen"], "boxes", "Nouns ending in -x, -s, -sh, -ch take '-es': boxes.", emoji="📦"),
                _q_choice("r12-e3", "What is the plural of 'child'?", ["childs", "children", "childes", "child"], "children", "'Children' is an irregular plural of 'child'.", emoji="👧"),
            ],
            "5-8": [
                _q_choice("r12-m1", "Choose the correct plural of 'leaf':", ["leafs", "leaves", "leavs", "leafes"], "leaves", "Many nouns ending in -f/-fe change to -ves: leaves.", emoji="🍃"),
                _q_choice("r12-m2", "Which noun stays the SAME in singular and plural?", ["Tooth", "Sheep", "Foot", "Mouse"], "Sheep", "'One sheep, five sheep' stays identical in both forms.", emoji="🐑"),
                _q_choice("r12-m3", "What is the plural of 'tooth'?", ["tooths", "toothes", "teeth", "teethes"], "teeth", "'Teeth' is the irregular vowel-changing plural of 'tooth'.", emoji="🦷"),
            ],
            "9-12": [
                _q_choice("r12-h1", "Choose the correct plural of 'phenomenon':", ["phenomenons", "phenomena", "phenomenas", "phenomeni"], "phenomena", "Greek-origin -on nouns take '-a' in the plural: phenomena.", emoji="✨"),
                _q_choice("r12-h2", "Which is the plural of 'criterion'?", ["criterions", "criteria", "criterias", "criterium"], "criteria", "'Criterion' (singular) becomes 'criteria' (plural).", emoji="📏"),
                _q_choice("r12-h3", "Select the sentence with correct compound pluralization:", ["My brother-in-laws arrived.", "My brothers-in-law arrived.", "My brother-ins-law arrived.", "My brothers-in-laws arrived."], "My brothers-in-law arrived.", "Pluralize the principal noun ('brothers') in hyphenated compounds.", emoji="👨‍👩‍👦"),
            ],
        },
    },
    # Round 13: Articles
    {
        "round_number": 13,
        "title": "Articles (A, An, The)",
        "description": "Pick the exact article for vowel sounds, specific nouns, and exceptions!",
        "activity_type": "grammar_quest",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r13-e1", "Leo ate ____ orange after school.", ["a", "an", "the", "no article"], "an", "'Orange' begins with a vowel sound /ɒ/, so we use 'an'.", emoji="🍊"),
                _q_choice("r13-e2", "She carries ____ purple backpack.", ["a", "an", "these", "those"], "a", "'Purple' starts with a consonant sound /p/, so use 'a'.", emoji="🎒"),
                _q_choice("r13-e3", "____ sun shines brightly in the sky.", ["A", "An", "The", "Some"], "The", "We use 'The' before unique celestial objects like the sun.", emoji="☀️"),
            ],
            "5-8": [
                _q_choice("r13-m1", "He waited for ____ hour near the waterfall.", ["a", "an", "the", "many"], "an", "'Hour' has a silent 'h' and starts with a vowel sound -> 'an hour'.", emoji="⏱️"),
                _q_choice("r13-m2", "She studies at ____ university in Chennai.", ["a", "an", "many", "few"], "a", "'University' begins with a /juː/ consonant 'y' sound -> 'a university'.", emoji="🏫"),
                _q_choice("r13-m3", "____ Pacific Ocean is the largest ocean.", ["A", "An", "The", "No article"], "The", "Names of oceans, seas, and mountain ranges take 'The'.", emoji="🌊"),
            ],
            "9-12": [
                _q_choice("r13-h1", "Identify the correct article usage:", ["Gold is a precious metal.", "The gold is a precious metal.", "A gold is precious metal.", "An gold is precious metal."], "Gold is a precious metal.", "Uncountable material nouns used generally take zero article.", emoji="🥇"),
                _q_choice("r13-h2", "She plays ____ violin in the orchestra.", ["a", "an", "the", "zero article"], "the", "Musical instruments played as an art form typically take 'the'.", emoji="🎻"),
                _q_choice("r13-h3", "He submitted ____ M.Sc. thesis yesterday.", ["a", "an", "the", "no article"], "an", "'M.Sc.' begins phonetically with the vowel sound /ɛm/, so 'an M.Sc.' is correct.", emoji="🎓"),
            ],
        },
    },
    # Round 14: Prepositions
    {
        "round_number": 14,
        "title": "Prepositions",
        "description": "Cross the wooden bridge using exact place, time, and movement prepositions!",
        "activity_type": "grammar_quest",
        "xp_reward": 60,
        "points_reward": 20,
        "class_variants": {
            "1-4": [
                _q_choice("r14-e1", "The cat is sleeping ____ the chair.", ["under", "into", "between", "since"], "under", "'Under' tells us the cat is below the chair.", emoji="🐱"),
                _q_choice("r14-e2", "My books are ____ the school bag.", ["in", "above", "through", "until"], "in", "Objects inside a bag are 'in' the bag.", emoji="🎒"),
                _q_choice("r14-e3", "Leo walked ____ the wooden bridge.", ["across", "inside", "during", "between"], "across", "You walk 'across' from one side of a bridge to the other.", emoji="🌉"),
            ],
            "5-8": [
                _q_choice("r14-m1", "Our exam starts ____ 9:30 AM.", ["on", "in", "at", "from"], "at", "Specific clock times always use 'at' (at 9:30 AM).", emoji="🕘"),
                _q_choice("r14-m2", "They have lived here ____ 2021.", ["for", "since", "during", "within"], "since", "'Since' marks a specific starting point in time like a year.", emoji="📅"),
                _q_choice("r14-m3", "Share the mangoes equally ____ the two friends.", ["among", "between", "against", "across"], "between", "Use 'between' for two items/people and 'among' for three or more.", emoji="🥭"),
            ],
            "9-12": [
                _q_choice("r14-h1", "She insisted ____ verifying every experimental calculation.", ["at", "on", "for", "with"], "on", "The verb 'insist' collocates strictly with the preposition 'on'.", emoji="📐"),
                _q_choice("r14-h2", "This theorem is analogous ____ the conservation of momentum.", ["with", "to", "from", "upon"], "to", "'Analogous' always pairs with 'to'.", emoji="⚖️"),
                _q_choice("r14-h3", "Choose the correct prepositional phrase:", ["Despite of the delay, we finished.", "In spite of the delay, we finished.", "Despite with the delay, we finished.", "Although of the delay, we finished."], "In spite of the delay, we finished.", "Never write 'Despite of'; use 'Despite' or 'In spite of'.", emoji="📝"),
            ],
        },
    },
    # Round 15: Tenses (Milestone 3 Chest!)
    {
        "round_number": 15,
        "title": "Tenses Mastery & Milestone Chest",
        "description": "Navigate past, present, and future timelines to unlock your Round 15 Chest!",
        "activity_type": "grammar_quest",
        "xp_reward": 70,
        "points_reward": 30,
        "class_variants": {
            "1-4": [
                _q_choice("r15-e1", "Yesterday, Leo ____ a shiny crystal.", ["finds", "found", "will find", "finding"], "found", "'Yesterday' signals simple past tense -> 'found'.", emoji="💎"),
                _q_choice("r15-e2", "Right now, the bird ____ loudly.", ["sings", "is singing", "sang", "will sing"], "is singing", "'Right now' uses present continuous tense -> 'is singing'.", emoji="🐦"),
                _q_choice("r15-e3", "Tomorrow, we ____ our new project.", ["showed", "will show", "showing", "shows"], "will show", "'Tomorrow' expresses future action -> 'will show'.", emoji="🚀"),
            ],
            "5-8": [
                _q_choice("r15-m1", "By the time we arrived, the train ____ already ____.", ["has / left", "had / left", "will / leave", "was / leaving"], "had / left", "An earlier past action before another past event uses past perfect ('had left').", emoji="🚆"),
                _q_choice("r15-m2", "Water ____ at 100 degrees Celsius at sea level.", ["boiled", "is boiling", "boils", "will boil"], "boils", "Universal scientific facts always use simple present tense.", emoji="💧"),
                _q_choice("r15-m3", "She ____ English since Class 1.", ["learns", "has been learning", "learned", "is learn"], "has been learning", "An action started in the past and continuing now uses present perfect continuous.", emoji="📘"),
            ],
            "9-12": [
                _q_choice("r15-h1", "Choose the correct third conditional sentence:", ["If she studied harder, she would have passed.", "If she had studied harder, she would have passed.", "If she studies harder, she would have passed.", "If she had studied harder, she will pass."], "If she had studied harder, she would have passed.", "Third conditional pattern: If + had + past participle, ... would have + past participle.", emoji="⏳"),
                _q_choice("r15-h2", "By next June, the team ____ the prototype for two years.", ["will be developing", "will have been developing", "developed", "develops"], "will have been developing", "Duration continuing up to a future reference point uses future perfect continuous.", emoji="🔬"),
                _q_choice("r15-h3", "Identify the subjunctive mood usage:", ["I suggest that he revises the chapter.", "I suggest that he revise the chapter.", "I suggest that he will revise.", "I suggest him revised."], "I suggest that he revise the chapter.", "After 'suggest that', formal English uses the bare subjunctive verb ('revise').", emoji="🎓"),
            ],
        },
    },
    # Round 16: Sentence correction
    {
        "round_number": 16,
        "title": "Sentence Correction",
        "description": "Spot and fix hidden grammar errors to repair the rainbow path!",
        "activity_type": "sentence_correction",
        "xp_reward": 65,
        "points_reward": 25,
        "class_variants": {
            "1-4": [
                _q_choice("r16-e1", "Choose the CORRECT sentence:", ["She go to school.", "She goes to school.", "She going to school.", "She to go school."], "She goes to school.", "Singular 'She' takes '-es' in simple present ('goes').", emoji="🏫"),
                _q_choice("r16-e2", "Fix the mistake: 'They was happy.'", ["They is happy.", "They were happy.", "They am happy.", "They be happy."], "They were happy.", "Plural 'They' pairs with 'were', not 'was'.", emoji="😄"),
                _q_choice("r16-e3", "Pick the right sentence:", ["I didn't ate lunch.", "I didn't eat lunch.", "I didn't eating lunch.", "I no eat lunch."], "I didn't eat lunch.", "After 'didn't', always use the base verb ('eat').", emoji="🍽️"),
            ],
            "5-8": [
                _q_choice("r16-m1", "Pick the grammatically correct sentence:", ["Each of the boys have a book.", "Each of the boys has a book.", "Each of the boy has book.", "Each boys have a book."], "Each of the boys has a book.", "'Each' is singular, so the verb must be singular ('has').", emoji="📖"),
                _q_choice("r16-m2", "Correct the error: 'He is senior than me.'", ["He is senior from me.", "He is senior to me.", "He is more senior than me.", "He senior to me."], "He is senior to me.", "Adjectives ending in -ior (senior, junior, superior) take 'to', not 'than'.", emoji="📏"),
                _q_choice("r16-m3", "Choose the right sentence:", ["Neither Priya nor her friends was late.", "Neither Priya nor her friends were late.", "Neither Priya or her friends was late.", "Neither Priya nor friends is late."], "Neither Priya nor her friends were late.", "With 'Neither...nor', the verb agrees with the nearer subject ('friends' -> 'were').", emoji="✅"),
            ],
            "9-12": [
                _q_choice("r16-h1", "Spot the correctly balanced sentence:", ["No sooner had the bell rang than students left.", "No sooner had the bell rung than students left.", "No sooner did the bell rung when students left.", "No sooner the bell had rung than students left."], "No sooner had the bell rung than students left.", "'No sooner had + subject + V3 (rung)... than' uses inverted past perfect.", emoji="🔔"),
                _q_choice("r16-h2", "Pick the error-free sentence:", ["The committee are divided on its decision.", "The number of applicants has risen sharply.", "A number of students was absent.", "One of my friend live in Madurai."], "The number of applicants has risen sharply.", "'The number of...' takes a singular verb ('has'), while 'A number of...' takes plural.", emoji="📈"),
                _q_choice("r16-h3", "Fix the dangling modifier:", ["Walking down the road, a tree fell near us.", "While we were walking down the road, a tree fell near us.", "Walking down the road, the tree fell quickly.", "Walking road, a tree fell near us."], "While we were walking down the road, a tree fell near us.", "Match the subject of the clause to the person performing 'walking'.", emoji="🌳"),
            ],
        },
    },
    # Round 17: Reading comprehension
    {
        "round_number": 17,
        "title": "Reading Comprehension",
        "description": "Read a short Dino passage carefully and infer exact answers!",
        "activity_type": "reading_comprehension",
        "xp_reward": 70,
        "points_reward": 25,
        "class_variants": {
            "1-4": [
                _q_choice("r17-e1", "Passage: 'Maya plants tiny seeds in brown soil and waters them every morning. After one week, green sprouts appear.' -> What does Maya plant?", ["Tiny seeds", "Red balloons", "Smooth stones", "Paper boats"], "Tiny seeds", "The passage states Maya plants tiny seeds in brown soil.", emoji="🌱"),
                _q_choice("r17-e2", "When does Maya water her seeds?", ["Every morning", "Only on Sundays", "At midnight", "Once a year"], "Every morning", "She waters them every morning.", emoji="🚿"),
                _q_choice("r17-e3", "What happens after one week?", ["Green sprouts appear", "Snow falls down", "Seeds fly away", "Rainbows vanish"], "Green sprouts appear", "Careful watering helped green sprouts grow in one week.", emoji="🌿"),
            ],
            "5-8": [
                _q_choice("r17-m1", "Passage: 'Solar panels convert sunlight directly into clean electricity without burning coal, helping villages lower pollution.' -> What do solar panels convert into electricity?", ["Sunlight", "Coal smoke", "Ocean salt", "Wind dust"], "Sunlight", "Solar panels convert sunlight directly into electricity.", emoji="☀️"),
                _q_choice("r17-m2", "How do solar panels help villages?", ["By lowering pollution", "By burning more coal", "By blocking rivers", "By increasing noise"], "By lowering pollution", "Using clean solar electricity avoids coal smoke and reduces pollution.", emoji="🌍"),
                _q_choice("r17-m3", "What fuel do solar panels avoid burning?", ["Coal", "Sunlight", "Clean air", "Water"], "Coal", "The text explicitly contrasts solar energy against burning coal.", emoji="⚡"),
            ],
            "9-12": [
                _q_choice("r17-h1", "Passage: 'Active recall—testing yourself without peeking at notes—strengthens neural pathways far more durably than passive rereading.' -> Why is active recall superior to passive rereading?", ["It forces memory retrieval and strengthens neural pathways.", "It skips difficult topics.", "It requires zero mental effort.", "It shortens textbooks physically."], "It forces memory retrieval and strengthens neural pathways.", "Active retrieval reinforces long-term memory traces better than passive review.", emoji="🧠"),
                _q_choice("r17-h2", "What does 'durably' imply in the passage?", ["Long-lasting retention", "Temporary memorization", "Loud repetition", "Visual decoration"], "Long-lasting retention", "'Durably' means lasting over a longer period without rapid forgetting.", emoji="📚"),
                _q_choice("r17-h3", "Which study habit illustrates active recall?", ["Quizzing yourself on formulas before checking the answer key", "Highlighting an entire chapter blindly", "Reading the same page four times passively", "Listening to music while copying text"], "Quizzing yourself on formulas before checking the answer key", "Self-testing without looking first directly applies active recall.", emoji="✅"),
            ],
        },
    },
    # Round 18: Speaking challenges
    {
        "round_number": 18,
        "title": "Speaking Challenge",
        "description": "Use your voice (or keyboard fallback) to speak fluent waterfall English!",
        "activity_type": "speaking_prompt",
        "xp_reward": 75,
        "points_reward": 25,
        "class_variants": {
            "1-4": [
                _q_speaking("r18-e1", "Speak this cheerful sentence:", "I protect trees and keep the forest clean.", "Speak clearly: 'pro-tect' and 'for-est'.", "Speaking full sentences builds real fluency!"),
                _q_speaking("r18-e2", "Speak politely:", "Please share the colourful story book with me.", "Say 'col-our-ful' smoothly.", "Courteous English shines everywhere."),
                _q_speaking("r18-e3", "Speak proudly:", "Practice helps me speak English every day.", "Stress 'prac-tice' and 'Eng-lish'.", "Daily speaking builds lifelong confidence!"),
            ],
            "5-8": [
                _q_speaking("r18-m1", "Speak this science reflection:", "Clean rivers support healthy ecosystems and communities.", "Pronounce 'e-co-sys-tems' evenly.", "Steady pacing makes multi-syllable words crisp."),
                _q_speaking("r18-m2", "Speak this teamwork sentence:", "Listening patiently helps teams solve problems faster.", "Articulate 'pa-tient-ly' clearly.", "Clear enunciation keeps listeners engaged."),
                _q_speaking("r18-m3", "Speak your daily goal:", "My goal is to read carefully and speak with confidence.", "Emphasize 'con-fi-dence' cleanly.", "Great vocal rhythm!"),
            ],
            "9-12": [
                _q_speaking("r18-h1", "Speak this structured argument:", "Renewable energy reduces carbon emissions while sustaining modern growth.", "Stress 're-new-a-ble' and 'e-mis-sions' cleanly.", "Strong academic articulation aids debates and interviews."),
                _q_speaking("r18-h2", "Speak clearly:", "Empirical evidence should always guide objective scientific conclusions.", "Keep clean pauses after 'evi-dence' and 'ob-jec-tive'.", "Precision in speech mirrors precision in writing."),
                _q_speaking("r18-h3", "Deliver this summary:", "Consistent revision turns challenging concepts into lasting mastery.", "End clearly on 'mas-ter-y'.", "Confident, measured delivery!"),
            ],
        },
    },
    # Round 19: Mixed English challenges
    {
        "round_number": 19,
        "title": "Mixed English Challenge",
        "description": "Combine vocabulary, spelling, grammar, and comprehension before the finale!",
        "activity_type": "mixed_challenge",
        "xp_reward": 75,
        "points_reward": 30,
        "class_variants": {
            "1-4": [
                _q_choice("r19-e1", "Choose the right article: 'Leo saw ____ elephant near the lake.'", ["a", "an", "two", "are"], "an", "'Elephant' starts with vowel sound /ɛ/, so use 'an'.", emoji="🐘"),
                _q_missing("r19-e2", "Fill the missing letters: W A T E R _ _ L L", "W A T E R _ _ L L", ["FA", "FE", "FO", "FI"], "FA", "W-A-T-E-R-F-A-L-L!", emoji="🌊"),
                _q_sentence("r19-e3", "Order the words:", ["blue.", "sky", "is", "The"], "The sky is blue.", "Start with 'The sky'.", "'The sky is blue.' is a clear descriptive sentence."),
            ],
            "5-8": [
                _q_choice("r19-m1", "Pick the right preposition: 'He has waited ____ twenty minutes.'", ["since", "for", "at", "between"], "for", "Use 'for' with a duration like twenty minutes.", emoji="⏳"),
                _q_choice("r19-m2", "Plural of 'hero':", ["heros", "heroes", "heros'", "heroe"], "heroes", "Many nouns ending in consonant + o add '-es': heroes.", emoji="🦸"),
                _q_spell("r19-m3", "Unscramble this speaking word:", "FLUENT", ["T", "F", "E", "L", "N", "U"], "Able to speak smoothly and effortlessly", "F-L-U-E-N-T spells Fluent!", emoji="🗣️"),
            ],
            "9-12": [
                _q_choice("r19-h1", "Pick the accurate verb: 'Scarcely ____ we entered when it began raining.'", ["had", "have", "was", "did had"], "had", "'Scarcely had + subject + past participle ... when' follows strict inversion.", emoji="🌧️"),
                _q_choice("r19-h2", "Synonym of 'Concise':", ["Brief yet clear", "Overly verbose", "Ambiguous", "Irrelevant"], "Brief yet clear", "'Concise' means expressing much clearly in few words.", emoji="📝"),
                _q_spell("r19-h3", "Unscramble this grammar term:", "SYNTAX", ["X", "S", "T", "Y", "A", "N"], "Rules governing sentence structure", "S-Y-N-T-A-X governs sentence structure!", emoji="📚"),
            ],
        },
    },
    # Round 20: Dino Master Challenge (World 2 Finale & Major Treasure Chest!)
    {
        "round_number": 20,
        "title": "Dino Master Challenge (World 2 Finale!)",
        "description": "Conquer the Magic Waterfall Gate Boss across grammar, vocab, spelling & listening!",
        "activity_type": "master_challenge",
        "xp_reward": 100,
        "points_reward": 50,
        "class_variants": {
            "1-4": [
                _q_listening("r20-e1", "What did Leo find behind the waterfall?", "Behind the sparkling Magic Waterfall, Leo discovered a glowing map leading toward the Crystal Cave.", ["A glowing map", "A broken umbrella", "A cold sandwich", "A tiny bicycle"], "A glowing map", "He discovered a glowing map pointing toward World 3!"),
                _q_choice("r20-e2", "Fix the sentence: 'Leo have three stars.'", ["Leo has three stars.", "Leo are three stars.", "Leo am three stars.", "Leo having stars."], "Leo has three stars.", "Singular third-person subject 'Leo' uses 'has'.", emoji="⭐"),
                _q_spell("r20-e3", "Final Gate Key: Spell our champion title:", "WINNER", ["N", "W", "R", "I", "N", "E"], "Someone who completes every challenge!", "W-I-N-N-E-R! You conquered Rounds 1–20!", emoji="🏆"),
            ],
            "5-8": [
                _q_listening("r20-m1", "What does the Magic Waterfall Gate reward?", "Students who master grammar, listening, and spelling unlock the Magic Waterfall Gate and earn the Waterfall Champion Chest.", ["Waterfall Champion Chest", "Empty stone", "Broken lock", "Snow key"], "Waterfall Champion Chest", "Mastering Round 20 unlocks the Waterfall Champion Treasure Chest!"),
                _q_choice("r20-m2", "Pick the right tense: 'By noon, Maya ____ all twenty rounds.'", ["completes", "had completed", "completing", "is complete"], "had completed", "'By noon' + past milestone uses past perfect ('had completed').", emoji="🏆"),
                _q_spell("r20-m3", "Final Gate Key: Spell a skilled traveler:", "EXPLORER", ["E", "R", "X", "O", "P", "R", "L", "E"], "Someone who travels across DinoSpeak worlds", "E-X-P-L-O-R-E-R! Waterfall Champion unlocked!", emoji="🧭"),
            ],
            "9-12": [
                _q_listening("r20-h1", "According to the briefing, what awaits beyond Round 20?", "Once the Magic Waterfall Gate is mastered, Crystal Cave challenges await future publication by your academic mentor.", ["Crystal Cave challenges published by mentor", "Immediate downgrade to Class 1", "Permanent lockout", "Reset to Round 1"], "Crystal Cave challenges published by mentor", "Rounds 21–30 in Crystal Cave unlock seamlessly once published by admin!"),
                _q_choice("r20-h2", "Choose the flawless academic sentence:", ["Neither the data nor the conclusion were compromised.", "Neither the data nor the conclusion was compromised.", "Neither the data or the conclusion was compromised.", "Neither data nor conclusion were compromised cleanly."], "Neither the data nor the conclusion was compromised.", "Singular nearer noun ('the conclusion') takes singular verb ('was').", emoji="🎓"),
                _q_spell("r20-h3", "Final Gate Key: Spell complete command of a subject:", "MASTERY", ["Y", "M", "R", "S", "T", "E", "A"], "Comprehensive knowledge and skill", "M-A-S-T-E-R-Y! You are the Waterfall Champion!", emoji="👑"),
            ],
        },
    },
)


FUTURE_ROUND_TITLES: dict[int, tuple[str, str]] = {
    21: ("Crystal Word Forge", "vocab_match"),
    22: ("Echoing Syllable Cave", "pronunciation"),
    23: ("Gemstone Grammar Shift", "grammar_quest"),
    24: ("Idioms & Proverbs Vault", "vocab_match"),
    25: ("Crystal Milestone Chest", "mixed_challenge"),
    26: ("Dialogue Bridge", "speaking_prompt"),
    27: ("Passage Decoder", "reading_comprehension"),
    28: ("Listening Lanterns", "listening_mcq"),
    29: ("Sentence Architect Cave", "sentence_builder"),
    30: ("Crystal Cave Boss Gate", "master_challenge"),
}


def build_all_100_round_seeds() -> list[dict[str, Any]]:
    """Build exact 1..100 sequential rounds (1-20 published playable, 21-100 unpublished)."""
    seeds: list[dict[str, Any]] = []
    by_num = {r["round_number"]: r for r in PLAYABLE_ROUNDS_1_TO_20}

    for num in range(1, 101):
        w = world_for_round(num)
        if num in by_num:
            r = by_num[num]
            seeds.append(
                {
                    "round_number": num,
                    "world_number": w["world_number"],
                    "world_name": w["world_name"],
                    "world_theme": w["world_theme"],
                    "title": r["title"],
                    "description": r["description"],
                    "activity_type": r["activity_type"],
                    "min_pass_score": 60,
                    "xp_reward": r["xp_reward"],
                    "points_reward": r["points_reward"],
                    "difficulty_mode": "adaptive",
                    "is_published": True,
                    "class_variants": r["class_variants"],
                }
            )
        else:
            title_tuple = FUTURE_ROUND_TITLES.get(num)
            is_milestone_boss = num % 10 == 0
            default_title = (
                f"{w['world_name']} Champion Challenge"
                if is_milestone_boss
                else (
                    f"{w['world_name']} Treasure Stage"
                    if num % 5 == 0
                    else f"{w['world_name']} Quest #{num}"
                )
            )
            seeds.append(
                {
                    "round_number": num,
                    "world_number": w["world_number"],
                    "world_name": w["world_name"],
                    "world_theme": w["world_theme"],
                    "title": title_tuple[0] if title_tuple else default_title,
                    "description": (
                        f"Coming soon in {w['world_name']}! Admin will publish learning challenges for Round {num}."
                    ),
                    "activity_type": (
                        title_tuple[1]
                        if title_tuple
                        else ("master_challenge" if is_milestone_boss else "mixed_challenge")
                    ),
                    "min_pass_score": 60,
                    "xp_reward": 100 if is_milestone_boss else (70 if num % 5 == 0 else 60),
                    "points_reward": 50 if is_milestone_boss else (30 if num % 5 == 0 else 25),
                    "difficulty_mode": "adaptive",
                    "is_published": False,
                    "class_variants": {"1-4": [], "5-8": [], "9-12": []},
                }
            )
    return seeds


# Note on Round 7 Grade 5-8 fix: ensure token case in shuffled_tokens matches answer_sentence cleanly.
_r7_m1 = PLAYABLE_ROUNDS_1_TO_20[6]["class_variants"]["5-8"][0]
_r7_m1["shuffled_tokens"] = ["makes", "practice", "Daily", "speaking", "clear."]
_r7_m1["correct_answer"] = "Daily practice makes speaking clear."
_r7_m1["explanation"] = "'Daily practice makes speaking clear.' begins cleanly with capitalized 'Daily'."
