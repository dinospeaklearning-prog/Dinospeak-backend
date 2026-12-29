from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re
from typing import Any

from sqlalchemy import func, literal, select, union_all
from sqlalchemy.orm import Session

from app.models.academy import AcademyXpTransaction
from app.models.adventure import (
    AdventureRound,
    StudentAdventureMilestone,
    StudentAdventureRoundRecord,
)
from app.models.fun_zone import (
    FunStudentArtwork,
    FunStudentDrawingProgress,
    FunStudentLessonProgress,
    FunStudentRhymeProgress,
    FunStudentStoryProgress,
    FunStudentTracingProgress,
)
from app.models.learning import LearningTopic, StudentQuizAttempt
from app.models.module_rounds import StudentModuleRoundRecord
from app.models.rewards import GameAttempt, Reward, StudentProgress, StudentReward, StudentShopItem
from app.models.speaking import SpeakingAttempt
from app.models.student import Student
from app.models.study import AIStudyNote, Chapter, Subject
from app.schemas.games import (
    ActivityProgressOut,
    DailyActivityItemOut,
    GameAnswerItem,
    GameChallengeOut,
    GameItemFeedbackOut,
    GameType,
    GrammarQuestionOut,
    RewardBadgeOut,
    ScramblePuzzleOut,
    SentencePuzzleOut,
    UnifiedProgressSummary,
    VocabPairOut,
)


@dataclass(frozen=True)
class RewardDefinition:
    code: str
    title: str
    description: str
    category: str
    points_value: int
    badge_icon_key: str
    color_tone: str


DEFAULT_REWARD_CATALOG: list[RewardDefinition] = [
    RewardDefinition(
        code="FIRST_GAME",
        title="Dino Gamer",
        description="Complete your very first interactive DinoSpeak game.",
        category="games",
        points_value=25,
        badge_icon_key="gamepad",
        color_tone="green",
    ),
    RewardDefinition(
        code="WORD_WIZARD",
        title="Word Wizard",
        description="Score 80% or higher in Word Scramble.",
        category="games",
        points_value=40,
        badge_icon_key="sparkles",
        color_tone="amber",
    ),
    RewardDefinition(
        code="VOCAB_CHAMP",
        title="Vocab Explorer",
        description="Score 80% or higher in Vocabulary Match.",
        category="games",
        points_value=40,
        badge_icon_key="book",
        color_tone="sky",
    ),
    RewardDefinition(
        code="SENTENCE_ARCHITECT",
        title="Sentence Architect",
        description="Build sentences with 80% or higher accuracy.",
        category="games",
        points_value=40,
        badge_icon_key="puzzle",
        color_tone="lavender",
    ),
    RewardDefinition(
        code="GRAMMAR_GUARDIAN",
        title="Grammar Guardian",
        description="Score 80% or higher in Grammar Quest.",
        category="games",
        points_value=50,
        badge_icon_key="shield",
        color_tone="coral",
    ),
    RewardDefinition(
        code="QUIZ_EXPLORER",
        title="Learning Quiz Star",
        description="Complete a quiz in the Grades 1-9 Learning Studio.",
        category="quiz",
        points_value=35,
        badge_icon_key="star",
        color_tone="amber",
    ),
    RewardDefinition(
        code="VOICE_EXPLORER",
        title="Dino Speaker",
        description="Complete a pronunciation, listening, or AI conversation session.",
        category="speaking",
        points_value=35,
        badge_icon_key="mic",
        color_tone="sky",
    ),
    RewardDefinition(
        code="PERFECT_SCORE",
        title="Golden Egg 100%",
        description="Achieve a 100% perfect score in any interactive game.",
        category="milestone",
        points_value=60,
        badge_icon_key="trophy",
        color_tone="amber",
    ),
    RewardDefinition(
        code="DINO_ALL_ROUNDER",
        title="Dino All-Rounder",
        description="Complete at least one Learning Quiz, Speaking session, and Game.",
        category="milestone",
        points_value=100,
        badge_icon_key="crown",
        color_tone="green",
    ),
    RewardDefinition(
        code="FIRST_ADVENTURE",
        title="First Adventure",
        description="Complete Round 1 in Dino Adventure World.",
        category="adventure",
        points_value=30,
        badge_icon_key="sparkles",
        color_tone="green",
    ),
    RewardDefinition(
        code="LISTENING_HERO",
        title="Listening Hero",
        description="Score 80% or higher in a Listening Challenge.",
        category="speaking",
        points_value=45,
        badge_icon_key="headphones",
        color_tone="sky",
    ),
    RewardDefinition(
        code="PRONUNCIATION_CHAMP",
        title="Pronunciation Champion",
        description="Score 80% or higher in Pronunciation Practice.",
        category="speaking",
        points_value=45,
        badge_icon_key="mic",
        color_tone="teal",
    ),
    RewardDefinition(
        code="DINO_EXPLORER",
        title="Dino Explorer",
        description="Complete 5 Adventure Rounds and unlock your first Milestone Chest.",
        category="adventure",
        points_value=50,
        badge_icon_key="compass",
        color_tone="amber",
    ),
    RewardDefinition(
        code="STREAK_CHAMPION",
        title="Streak Champion",
        description="Reach a 2-day learning streak across DinoSpeak activities.",
        category="milestone",
        points_value=50,
        badge_icon_key="flame",
        color_tone="coral",
    ),
    RewardDefinition(
        code="FOREST_CHAMPION",
        title="Forest Champion",
        description="Complete all 10 rounds of World 1: Dino Forest.",
        category="adventure",
        points_value=80,
        badge_icon_key="tree",
        color_tone="green",
    ),
    RewardDefinition(
        code="WATERFALL_CHAMPION",
        title="Waterfall Champion",
        description="Complete Rounds 11–20 of World 2: Magic Waterfall.",
        category="adventure",
        points_value=100,
        badge_icon_key="waterfall",
        color_tone="sky",
    ),
    RewardDefinition(
        code="CRYSTAL_CHAMPION",
        title="Crystal Champion",
        description="Complete Rounds 21–30 of World 3: Crystal Cave.",
        category="adventure",
        points_value=120,
        badge_icon_key="crystal",
        color_tone="lavender",
    ),
    RewardDefinition(
        code="DINO_WORLD_CHAMPION",
        title="Dino World Champion",
        description="Complete 50 Adventure Rounds across the Dino Kingdoms.",
        category="adventure",
        points_value=150,
        badge_icon_key="trophy",
        color_tone="amber",
    ),
    RewardDefinition(
        code="ULTIMATE_DINO_LEGEND",
        title="Ultimate Dino Legend",
        description="Conquer all 100 rounds to reach the Dino Champion Castle.",
        category="adventure",
        points_value=250,
        badge_icon_key="crown",
        color_tone="lavender",
    ),
]


@dataclass(frozen=True)
class ScrambleItem:
    id: str
    answer: str
    scrambled: str
    hint: str
    category: str


@dataclass(frozen=True)
class VocabItem:
    id: str
    word: str
    meaning: str
    options: list[str]
    explanation: str


@dataclass(frozen=True)
class SentenceItem:
    id: str
    prompt_hint: str
    correct_sentence: str
    shuffled_tokens: list[str]
    explanation: str


@dataclass(frozen=True)
class GrammarItem:
    id: str
    question: str
    options: list[str]
    correct_option: str
    grammar_rule: str


@dataclass(frozen=True)
class GameChallengeDefinition:
    id: str
    game_type: GameType
    title: str
    subtitle: str
    min_grade: int
    max_grade: int
    grade_band: str
    points_reward: int
    scramble_items: list[ScrambleItem] = field(default_factory=list)
    vocab_items: list[VocabItem] = field(default_factory=list)
    sentence_items: list[SentenceItem] = field(default_factory=list)
    grammar_items: list[GrammarItem] = field(default_factory=list)


GAME_CHALLENGES: list[GameChallengeDefinition] = [
    # --- Grades 1-3 ---
    GameChallengeDefinition(
        id="ws-g1-3-sunny",
        game_type="word_scramble",
        title="Dino Action & Nature Scramble",
        subtitle="Unscramble everyday English words using Dino clues!",
        min_grade=1,
        max_grade=3,
        grade_band="Grades 1-3",
        points_reward=30,
        scramble_items=[
            ScrambleItem("ws-1", "SMILE", "L I M E S", "You do this when you feel happy!", "Feelings"),
            ScrambleItem("ws-2", "GREEN", "N E R G E", "The color of healthy leaves and baby Dino!", "Colors"),
            ScrambleItem("ws-3", "JUMP", "P M U J", "What frogs and happy kangaroos do!", "Verbs"),
        ],
    ),
    GameChallengeDefinition(
        id="vm-g1-3-friends",
        game_type="vocab_match",
        title="Friendly Words Match",
        subtitle="Match each English word to its clear meaning.",
        min_grade=1,
        max_grade=3,
        grade_band="Grades 1-3",
        points_reward=30,
        vocab_items=[
            VocabItem(
                "vm-1",
                "Brave",
                "Ready to try without giving up",
                [
                    "Ready to try without giving up",
                    "Very sleepy at noon",
                    "Making a loud splash",
                    "Hiding under a blanket",
                ],
                "'Brave' means facing something new with courage.",
            ),
            VocabItem(
                "vm-2",
                "Share",
                "Let someone else use part of what you have",
                [
                    "Hide your toys away",
                    "Let someone else use part of what you have",
                    "Run around the playground",
                    "Draw a purple circle",
                ],
                "'Share' is kindly giving or using something together.",
            ),
            VocabItem(
                "vm-3",
                "Bright",
                "Shining with plenty of light",
                [
                    "Dark like midnight",
                    "Soft like cotton",
                    "Shining with plenty of light",
                    "Cold like ice cream",
                ],
                "Sunlight is 'bright' because it fills the room with light.",
            ),
            VocabItem(
                "vm-4",
                "Listen",
                "Pay careful attention with your ears",
                [
                    "Pay careful attention with your ears",
                    "Count your pencils quickly",
                    "Jump over a puddle",
                    "Paint a wooden bench",
                ],
                "We 'listen' carefully when teachers or friends speak.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="sb-g1-3-story",
        game_type="sentence_builder",
        title="Happy Dino Sentence Builder",
        subtitle="Tap word tiles in the right order to build cheerful English sentences.",
        min_grade=1,
        max_grade=3,
        grade_band="Grades 1-3",
        points_reward=35,
        sentence_items=[
            SentenceItem(
                "sb-1",
                "Who reads every morning?",
                "The little dinosaur reads books",
                ["books", "little", "The", "reads", "dinosaur"],
                "Subject ('The little dinosaur') comes before the verb ('reads') and object ('books').",
            ),
            SentenceItem(
                "sb-2",
                "Express a polite greeting:",
                "Good morning my dear friend",
                ["friend", "morning", "dear", "Good", "my"],
                "Greetings start with 'Good morning' followed by 'my dear friend'.",
            ),
            SentenceItem(
                "sb-3",
                "Describe the sunny sky:",
                "Birds fly in the blue sky",
                ["sky", "Birds", "blue", "in", "fly", "the"],
                "'Birds fly' + prepositional phrase 'in the blue sky'.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="gq-g1-3-basics",
        game_type="grammar_quest",
        title="Articles & Action Verbs Quest",
        subtitle="Pick the best grammar choice to help Dino cross the river!",
        min_grade=1,
        max_grade=3,
        grade_band="Grades 1-3",
        points_reward=35,
        grammar_items=[
            GrammarItem(
                "gq-1",
                "Dino ate ___ orange apple after school.",
                ["a", "an", "two", "are"],
                "an",
                "Use 'an' before singular nouns starting with a vowel sound like 'orange'.",
            ),
            GrammarItem(
                "gq-2",
                "My friends ___ playing in the park right now.",
                ["is", "am", "are", "was"],
                "are",
                "Plural subject 'My friends' takes the plural verb 'are'.",
            ),
            GrammarItem(
                "gq-3",
                "She ___ her English notebook neatly every day.",
                ["keep", "keeps", "keeping", "kept"],
                "keeps",
                "For present habits with 'She', add '-s' to the verb ('keeps').",
            ),
        ],
    ),
    # --- Grades 4-6 ---
    GameChallengeDefinition(
        id="ws-g4-6-quest",
        game_type="word_scramble",
        title="Explorer Vocabulary Scramble",
        subtitle="Decode middle-grade English words from their science & story clues.",
        min_grade=4,
        max_grade=6,
        grade_band="Grades 4-6",
        points_reward=35,
        scramble_items=[
            ScrambleItem("ws-4", "CURIOUS", "U R I C O U S", "Eager to ask questions and learn new things!", "Traits"),
            ScrambleItem("ws-5", "ENERGY", "Y G E R N E", "What sunlight and healthy food give living things.", "Science"),
            ScrambleItem("ws-6", "HABITAT", "B I T A H A T", "The natural home where a plant or animal lives.", "Nature"),
        ],
    ),
    GameChallengeDefinition(
        id="vm-g4-6-power",
        game_type="vocab_match",
        title="Power Synonyms Match",
        subtitle="Match stronger English words with their exact definitions.",
        min_grade=4,
        max_grade=6,
        grade_band="Grades 4-6",
        points_reward=35,
        vocab_items=[
            VocabItem(
                "vm-5",
                "Observe",
                "Watch closely to notice details",
                [
                    "Watch closely to notice details",
                    "Forget an important date",
                    "Whisper softly in class",
                    "Cancel a planned trip",
                ],
                "Scientists 'observe' carefully before writing notes.",
            ),
            VocabItem(
                "vm-6",
                "Generous",
                "Happy to give and help others",
                [
                    "Afraid of loud thunder",
                    "Happy to give and help others",
                    "Always running late",
                    "Careless with homework",
                ],
                "'Generous' describes someone who shares willingly.",
            ),
            VocabItem(
                "vm-7",
                "Discover",
                "Find out something for the first time",
                [
                    "Hide behind a door",
                    "Break an old toy",
                    "Find out something for the first time",
                    "Repeat the same word",
                ],
                "Explorers 'discover' new places, facts, or ideas.",
            ),
            VocabItem(
                "vm-8",
                "Ancient",
                "Belonging to a very distant past time",
                [
                    "Built yesterday afternoon",
                    "Belonging to a very distant past time",
                    "Bright neon orange",
                    "Tiny enough to fit in a pocket",
                ],
                "Dinosaurs lived in 'ancient' times millions of years ago.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="sb-g4-6-clauses",
        game_type="sentence_builder",
        title="Storyteller Sentence Builder",
        subtitle="Arrange descriptive words and time phrases smoothly.",
        min_grade=4,
        max_grade=6,
        grade_band="Grades 4-6",
        points_reward=40,
        sentence_items=[
            SentenceItem(
                "sb-4",
                "How should we speak in a library?",
                "Students read quietly inside the library",
                ["library", "quietly", "Students", "the", "inside", "read"],
                "Subject 'Students' + verb 'read' + adverb 'quietly' + 'inside the library'.",
            ),
            SentenceItem(
                "sb-5",
                "Describe a helpful habit:",
                "Practice makes your English voice stronger",
                ["stronger", "English", "makes", "Practice", "voice", "your"],
                "'Practice makes' + 'your English voice stronger'.",
            ),
            SentenceItem(
                "sb-6",
                "How do plants make food?",
                "Green leaves capture sunlight every day",
                ["day", "sunlight", "leaves", "every", "capture", "Green"],
                "'Green leaves capture sunlight every day.'",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="gq-g4-6-tenses",
        game_type="grammar_quest",
        title="Tenses & Prepositions Adventure",
        subtitle="Master past tense, prepositions, and connectors!",
        min_grade=4,
        max_grade=6,
        grade_band="Grades 4-6",
        points_reward=40,
        grammar_items=[
            GrammarItem(
                "gq-4",
                "Yesterday, our science class ___ a model volcano.",
                ["build", "builds", "built", "building"],
                "built",
                "'Yesterday' signals simple past tense; the irregular past form of 'build' is 'built'.",
            ),
            GrammarItem(
                "gq-5",
                "We will meet at the museum ___ Saturday morning.",
                ["in", "on", "at", "by"],
                "on",
                "Use 'on' before specific days of the week such as Saturday.",
            ),
            GrammarItem(
                "gq-6",
                "I brought an umbrella ___ the sky looked cloudy.",
                ["because", "although", "unless", "or"],
                "because",
                "'because' introduces the reason for an action.",
            ),
        ],
    ),
    # --- Grades 7-9 ---
    GameChallengeDefinition(
        id="ws-g7-9-scholar",
        game_type="word_scramble",
        title="Academic Word Scramble",
        subtitle="Decode key communication & STEM terms for Grades 7-9.",
        min_grade=7,
        max_grade=9,
        grade_band="Grades 7-9",
        points_reward=40,
        scramble_items=[
            ScrambleItem("ws-7", "SYNTHESIS", "N T H E S Y S I S", "Combining parts together to form a new whole.", "Academic"),
            ScrambleItem("ws-8", "EVIDENCE", "D E N C E E V I", "Facts or clues that prove an argument is true.", "Writing"),
            ScrambleItem("ws-9", "FLUENCY", "Y C N E U L F", "Speaking smoothly, clearly, and naturally.", "Speaking"),
        ],
    ),
    GameChallengeDefinition(
        id="vm-g7-9-precision",
        game_type="vocab_match",
        title="Precision Vocabulary Match",
        subtitle="Connect academic words to their exact scholarly meanings.",
        min_grade=7,
        max_grade=9,
        grade_band="Grades 7-9",
        points_reward=40,
        vocab_items=[
            VocabItem(
                "vm-9",
                "Analyze",
                "Examine carefully piece by piece",
                [
                    "Examine carefully piece by piece",
                    "Guess rapidly without reading",
                    "Copy a paragraph word for word",
                    "Delay a decision forever",
                ],
                "To 'analyze' means breaking an idea into parts to understand it.",
            ),
            VocabItem(
                "vm-10",
                "Concise",
                "Clear and brief without extra words",
                [
                    "Confusing and overly long",
                    "Clear and brief without extra words",
                    "Written only in capital letters",
                    "Impossible to translate",
                ],
                "'Concise' writing expresses strong ideas using only necessary words.",
            ),
            VocabItem(
                "vm-11",
                "Persuade",
                "Convince someone using strong reasons",
                [
                    "Ignore someone's question",
                    "Convince someone using strong reasons",
                    "Repeat a rumor loudly",
                    "Measure a triangle's angle",
                ],
                "Good speakers 'persuade' listeners with calm logic and examples.",
            ),
            VocabItem(
                "vm-12",
                "Resilient",
                "Able to recover quickly after difficulty",
                [
                    "Easily broken when dropped",
                    "Reluctant to speak aloud",
                    "Able to recover quickly after difficulty",
                    "Interested only in video games",
                ],
                "'Resilient' learners bounce back from mistakes and keep improving.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="sb-g7-9-fluent",
        game_type="sentence_builder",
        title="Fluent Expression Builder",
        subtitle="Construct clear complex sentences for presentations and essays.",
        min_grade=7,
        max_grade=9,
        grade_band="Grades 7-9",
        points_reward=45,
        sentence_items=[
            SentenceItem(
                "sb-7",
                "Connect cause and positive outcome:",
                "Consistent reading builds stronger communication skills",
                ["skills", "builds", "Consistent", "communication", "stronger", "reading"],
                "'Consistent reading builds stronger communication skills.'",
            ),
            SentenceItem(
                "sb-8",
                "Express a thoughtful contrast:",
                "Although science looks complex examples clarify everything",
                ["everything", "clarify", "Although", "complex", "looks", "examples", "science"],
                "'Although science looks complex, examples clarify everything.'",
            ),
            SentenceItem(
                "sb-9",
                "Share a study tip:",
                "Organize key definitions before revising chapters",
                ["chapters", "definitions", "Organize", "before", "key", "revising"],
                "Imperative verb 'Organize' + 'key definitions before revising chapters'.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="gq-g7-9-mastery",
        game_type="grammar_quest",
        title="Clauses & Voice Mastery Quest",
        subtitle="Sharpen subject-verb agreement, conditionals, and modifiers.",
        min_grade=7,
        max_grade=9,
        grade_band="Grades 7-9",
        points_reward=45,
        grammar_items=[
            GrammarItem(
                "gq-7",
                "Neither the teacher nor the students ___ ready to leave early.",
                ["was", "were", "is", "has"],
                "were",
                "With 'neither...nor', the verb agrees with the closer noun ('students' -> 'were').",
            ),
            GrammarItem(
                "gq-8",
                "If she practices daily, her pronunciation ___ noticeably.",
                ["improve", "will improve", "improved", "improving"],
                "will improve",
                "First conditional sentences use present simple in the 'if' clause and 'will + verb' in the result clause.",
            ),
            GrammarItem(
                "gq-9",
                "The experiment, ___ lasted two hours, proved our hypothesis.",
                ["who", "whom", "which", "where"],
                "which",
                "Use non-defining relative pronoun 'which' for things/events after a comma.",
            ),
        ],
    ),
    # --- Grades 10-12 ---
    GameChallengeDefinition(
        id="ws-g10-12-acad",
        game_type="word_scramble",
        title="Senior Study Concept Scramble",
        subtitle="Unscramble core senior academic & critical reasoning terms.",
        min_grade=10,
        max_grade=12,
        grade_band="Grades 10-12",
        points_reward=45,
        scramble_items=[
            ScrambleItem("ws-10", "HYPOTHESIS", "P O T H E H Y S I S", "A testable scientific prediction.", "Research"),
            ScrambleItem("ws-11", "COHERENCE", "E H E R C O N C E", "Logical flow connecting ideas in an essay.", "Writing"),
            ScrambleItem("ws-12", "EQUILIBRIUM", "B R I U M E Q U I L I", "A balanced state where opposing forces match.", "Science"),
        ],
    ),
    GameChallengeDefinition(
        id="vm-g10-12-rhetoric",
        game_type="vocab_match",
        title="Rhetoric & Logic Vocabulary Match",
        subtitle="Match senior-level academic vocabulary cleanly.",
        min_grade=10,
        max_grade=12,
        grade_band="Grades 10-12",
        points_reward=45,
        vocab_items=[
            VocabItem(
                "vm-13",
                "Ambiguous",
                "Open to more than one interpretation",
                [
                    "Open to more than one interpretation",
                    "Measured to exact millimeters",
                    "Written before the 19th century",
                    "Completely unanimous",
                ],
                "'Ambiguous' statements can mean two different things unless clarified.",
            ),
            VocabItem(
                "vm-14",
                "Substantiate",
                "Provide evidence to support a claim",
                [
                    "Summarize in a single word",
                    "Provide evidence to support a claim",
                    "Reject without discussion",
                    "Decorate a presentation slide",
                ],
                "Academic essays 'substantiate' arguments with verified data or examples.",
            ),
            VocabItem(
                "vm-15",
                "Mitigate",
                "Make less severe or painful",
                [
                    "Multiply rapidly overnight",
                    "Make less severe or painful",
                    "Memorize every footnote",
                    "Argue against every point",
                ],
                "Effective plans 'mitigate' risks before problems grow.",
            ),
            VocabItem(
                "vm-16",
                "Articulate",
                "Express ideas fluently and clearly",
                [
                    "Express ideas fluently and clearly",
                    "Avoid answering direct questions",
                    "Store files alphabetically",
                    "Read silently without blinking",
                ],
                "'Articulate' speakers organize complex points clearly.",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="sb-g10-12-academic",
        game_type="sentence_builder",
        title="Thesis & Argument Builder",
        subtitle="Order precise academic thesis statements.",
        min_grade=10,
        max_grade=12,
        grade_band="Grades 10-12",
        points_reward=50,
        sentence_items=[
            SentenceItem(
                "sb-10",
                "State an evidence-backed conclusion:",
                "Empirical evidence strongly supports this conclusion",
                ["conclusion", "supports", "Empirical", "this", "strongly", "evidence"],
                "'Empirical evidence strongly supports this conclusion.'",
            ),
            SentenceItem(
                "sb-11",
                "Link preparation to success:",
                "Structured revision improves exam performance significantly",
                ["significantly", "exam", "improves", "Structured", "performance", "revision"],
                "'Structured revision improves exam performance significantly.'",
            ),
            SentenceItem(
                "sb-12",
                "Describe balanced writing:",
                "Clear transitions connect every paragraph smoothly",
                ["smoothly", "paragraph", "connect", "Clear", "every", "transitions"],
                "'Clear transitions connect every paragraph smoothly.'",
            ),
        ],
    ),
    GameChallengeDefinition(
        id="gq-g10-12-advanced",
        game_type="grammar_quest",
        title="Precision & Parallelism Quest",
        subtitle="Refine formal English syntax for essays and interviews.",
        min_grade=10,
        max_grade=12,
        grade_band="Grades 10-12",
        points_reward=50,
        grammar_items=[
            GrammarItem(
                "gq-10",
                "Not only did she finish the research early, ___ she also presented it clearly.",
                ["or", "but", "yet", "nor"],
                "but",
                "Correlative conjunctions pair 'Not only' with 'but also'.",
            ),
            GrammarItem(
                "gq-11",
                "The committee requested that every applicant ___ a brief essay.",
                ["submits", "submit", "submitted", "submitting"],
                "submit",
                "Subjunctive mood after 'requested that' uses the base verb ('submit').",
            ),
            GrammarItem(
                "gq-12",
                "Reading critically, taking concise notes, and ___ aloud build mastery.",
                ["speak", "to speak", "speaking", "spoke"],
                "speaking",
                "Parallel structure matches 'Reading...' and 'taking...' with 'speaking'.",
            ),
        ],
    ),
]

CHALLENGES_BY_ID = {c.id: c for c in GAME_CHALLENGES}


def get_challenges_for_class(class_level: int) -> list[GameChallengeDefinition]:
    matched = [c for c in GAME_CHALLENGES if c.min_grade <= class_level <= c.max_grade]
    return matched or GAME_CHALLENGES[:4]


def challenge_to_schema(defn: GameChallengeDefinition) -> GameChallengeOut:
    return GameChallengeOut(
        id=defn.id,
        game_type=defn.game_type,
        title=defn.title,
        subtitle=defn.subtitle,
        grade_band=defn.grade_band,
        points_reward=defn.points_reward,
        scramble_puzzles=[
            ScramblePuzzleOut(
                id=s.id,
                scrambled=s.scrambled,
                hint=s.hint,
                category=s.category,
                letter_count=len(s.answer),
            )
            for s in defn.scramble_items
        ],
        vocab_pairs=[
            VocabPairOut(id=v.id, word=v.word, options=v.options)
            for v in defn.vocab_items
        ],
        sentence_puzzles=[
            SentencePuzzleOut(
                id=s.id,
                prompt_hint=s.prompt_hint,
                shuffled_tokens=s.shuffled_tokens,
            )
            for s in defn.sentence_items
        ],
        grammar_questions=[
            GrammarQuestionOut(
                id=g.id,
                question=g.question,
                options=g.options,
                grammar_rule=g.grammar_rule,
            )
            for g in defn.grammar_items
        ],
    )


def ensure_reward_catalog(db: Session) -> list[Reward]:
    """Idempotently seed default DinoSpeak reward badges into PostgreSQL."""
    existing = {
        r.code: r
        for r in db.execute(select(Reward).order_by(Reward.id.asc())).scalars().all()
    }
    added = False
    for item in DEFAULT_REWARD_CATALOG:
        if item.code not in existing:
            reward = Reward(
                code=item.code,
                title=item.title,
                description=item.description,
                category=item.category,
                points_value=item.points_value,
                badge_icon_key=item.badge_icon_key,
                color_tone=item.color_tone,
                is_active=True,
            )
            db.add(reward)
            existing[item.code] = reward
            added = True
    if added:
        db.flush()
    return sorted(existing.values(), key=lambda r: r.id)


def _normalize_text(value: str) -> str:
    return " ".join(re.sub(r"[^\w\s']", " ", value.strip().lower()).split())


def grade_game_submission(
    defn: GameChallengeDefinition,
    answers: list[GameAnswerItem],
) -> tuple[int, int, int, int, int, list[GameItemFeedbackOut]]:
    answer_map = {a.item_id: a.answer.strip() for a in answers}
    feedback: list[GameItemFeedbackOut] = []
    correct_count = 0

    if defn.game_type == "word_scramble":
        total = len(defn.scramble_items)
        for item in defn.scramble_items:
            submitted = answer_map.get(item.id, "")
            is_ok = _normalize_text(submitted) == _normalize_text(item.answer)
            if is_ok:
                correct_count += 1
            feedback.append(
                GameItemFeedbackOut(
                    item_id=item.id,
                    is_correct=is_ok,
                    submitted_answer=submitted or "(no answer)",
                    expected_answer=item.answer,
                    explanation=f"Hint: {item.hint}",
                )
            )
    elif defn.game_type == "vocab_match":
        total = len(defn.vocab_items)
        for item in defn.vocab_items:
            submitted = answer_map.get(item.id, "")
            is_ok = submitted.strip().lower() == item.meaning.strip().lower()
            if is_ok:
                correct_count += 1
            feedback.append(
                GameItemFeedbackOut(
                    item_id=item.id,
                    is_correct=is_ok,
                    submitted_answer=submitted or "(not selected)",
                    expected_answer=item.meaning,
                    explanation=item.explanation,
                )
            )
    elif defn.game_type == "sentence_builder":
        total = len(defn.sentence_items)
        for item in defn.sentence_items:
            submitted = answer_map.get(item.id, "")
            is_ok = _normalize_text(submitted) == _normalize_text(item.correct_sentence)
            if is_ok:
                correct_count += 1
            feedback.append(
                GameItemFeedbackOut(
                    item_id=item.id,
                    is_correct=is_ok,
                    submitted_answer=submitted or "(empty sentence)",
                    expected_answer=item.correct_sentence,
                    explanation=item.explanation,
                )
            )
    else:
        total = len(defn.grammar_items)
        for item in defn.grammar_items:
            submitted = answer_map.get(item.id, "")
            is_ok = submitted.strip().lower() == item.correct_option.strip().lower()
            if is_ok:
                correct_count += 1
            feedback.append(
                GameItemFeedbackOut(
                    item_id=item.id,
                    is_correct=is_ok,
                    submitted_answer=submitted or "(not selected)",
                    expected_answer=item.correct_option,
                    explanation=item.grammar_rule,
                )
            )

    score_percent = round((correct_count / max(total, 1)) * 100)
    stars = 3 if score_percent >= 85 else (2 if score_percent >= 50 else 1)
    earned_points = max(10, round((score_percent / 100) * defn.points_reward) + stars * 5)
    return score_percent, correct_count, total, stars, earned_points, feedback


def _upsert_progress(
    db: Session,
    student_id: int,
    activity_key: str,
    activity_type: str,
    attempts_count: int,
    best_score_percent: int,
) -> StudentProgress:
    row = db.execute(
        select(StudentProgress).where(
            StudentProgress.student_id == student_id,
            StudentProgress.activity_key == activity_key,
        )
    ).scalar_one_or_none()
    status_val = (
        "completed"
        if attempts_count > 0 and best_score_percent >= 50
        else ("in_progress" if attempts_count > 0 else "not_started")
    )
    if row is None:
        row = StudentProgress(
            student_id=student_id,
            activity_key=activity_key,
            activity_type=activity_type,
            status=status_val,
            best_score_percent=best_score_percent,
            attempts_count=attempts_count,
        )
        db.add(row)
    else:
        row.activity_type = activity_type
        row.status = status_val
        row.best_score_percent = max(row.best_score_percent, best_score_percent)
        row.attempts_count = attempts_count
    return row


def _level_info(total_xp: int) -> tuple[int, str, int, int]:
    level = (total_xp // 100) + 1
    titles = {
        1: "Hatchling Explorer",
        2: "Sunny Velociraptor",
        3: "Clever Stegosaurus",
        4: "Wise Triceratops",
        5: "Star Diplodocus",
    }
    title = titles.get(level, "Golden T-Rex Champion")
    xp_in_level = total_xp % 100
    next_level_xp = 100
    return level, title, xp_in_level, next_level_xp


def sync_student_rewards_and_progress(
    db: Session,
    student_id: int,
    class_level: int,
) -> tuple[UnifiedProgressSummary, list[RewardBadgeOut], list[RewardBadgeOut]]:
    """
    Reconcile student progress across quizzes, speaking, notes, and games,
    award any newly qualified badges in PostgreSQL, and return unified stats.
    """
    db.execute(select(Student.id).where(Student.id == student_id).with_for_update()).scalar_one_or_none()
    catalog = ensure_reward_catalog(db)
    rewards_by_code = {r.code: r for r in catalog}

    quiz_rows = db.execute(
        select(
            StudentQuizAttempt.score_percent,
            StudentQuizAttempt.stars_earned,
            StudentQuizAttempt.submitted_at,
        ).where(StudentQuizAttempt.student_id == student_id)
    ).all()
    quiz_count = len(quiz_rows)
    quiz_best = max((int(r[0]) for r in quiz_rows), default=0)
    quiz_stars = sum(int(r[1]) for r in quiz_rows)

    speaking_rows = db.execute(
        select(SpeakingAttempt).where(SpeakingAttempt.student_id == student_id)
    ).scalars().all()
    speaking_count = len(speaking_rows)
    speaking_best = max((s.accuracy_score for s in speaking_rows), default=0)
    speaking_stars = sum(s.stars_earned for s in speaking_rows)
    listening_best = max(
        (s.accuracy_score for s in speaking_rows if s.activity_type == "listening"),
        default=0,
    )
    pron_best = max(
        (s.accuracy_score for s in speaking_rows if s.activity_type == "pronunciation"),
        default=0,
    )

    game_rows = db.execute(
        select(GameAttempt).where(GameAttempt.student_id == student_id)
    ).scalars().all()
    game_count = len(game_rows)
    game_points = sum(g.points_earned for g in game_rows)
    game_stars = sum(g.stars_earned for g in game_rows)

    adv_records = db.execute(
        select(StudentAdventureRoundRecord).where(
            StudentAdventureRoundRecord.student_id == student_id
        )
    ).scalars().all()
    adv_milestones = db.execute(
        select(StudentAdventureMilestone).where(
            StudentAdventureMilestone.student_id == student_id
        )
    ).scalars().all()
    completed_adv_rounds = {
        r.round_number for r in adv_records if r.status == "completed"
    }
    adv_completed_count = len(completed_adv_rounds)
    adv_xp = sum(r.xp_awarded for r in adv_records) + sum(m.xp_awarded for m in adv_milestones)
    adv_points = sum(r.points_awarded for r in adv_records) + sum(
        m.points_awarded for m in adv_milestones
    )
    adv_stars = sum(r.best_stars for r in adv_records) + sum(
        m.stars_awarded for m in adv_milestones
    )
    adv_best_by_round = {r.round_number: r.best_score_percent for r in adv_records}
    has_perfect_game = any(g.score_percent == 100 for g in game_rows) or any(
        r.best_score_percent == 100 for r in adv_records
    )

    mod_records = db.execute(
        select(StudentModuleRoundRecord).where(
            StudentModuleRoundRecord.student_id == student_id
        )
    ).scalars().all()
    mod_completed_count = sum(1 for r in mod_records if r.status == "completed")
    mod_xp = sum(r.xp_awarded for r in mod_records)
    mod_coins = sum(r.coins_awarded for r in mod_records)
    mod_stars = sum(r.stars_earned for r in mod_records)
    has_perfect_game = has_perfect_game or any(r.best_score_percent == 100 for r in mod_records)

    fun_art_rows = db.execute(
        select(FunStudentArtwork).where(FunStudentArtwork.student_id == student_id)
    ).scalars().all()
    fun_draw_round_rows = db.execute(
        select(FunStudentDrawingProgress).where(FunStudentDrawingProgress.student_id == student_id)
    ).scalars().all()
    fun_lesson_rows = db.execute(
        select(FunStudentLessonProgress).where(FunStudentLessonProgress.student_id == student_id)
    ).scalars().all()
    fun_trace_rows = db.execute(
        select(FunStudentTracingProgress).where(FunStudentTracingProgress.student_id == student_id)
    ).scalars().all()
    fun_story_rows = db.execute(
        select(FunStudentStoryProgress).where(FunStudentStoryProgress.student_id == student_id)
    ).scalars().all()
    fun_rhyme_rows = db.execute(
        select(FunStudentRhymeProgress).where(FunStudentRhymeProgress.student_id == student_id)
    ).scalars().all()

    activity_by_date: Counter[Any] = Counter()

    def _track_dt(dt: datetime | None) -> None:
        if dt is not None:
            utc_dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
            activity_by_date[utc_dt.date()] += 1

    for _, _, dt in quiz_rows:
        _track_dt(dt)
    for s in speaking_rows:
        _track_dt(s.created_at)
    for g in game_rows:
        _track_dt(g.created_at)
    for rec in adv_records:
        _track_dt(rec.last_attempted_at)
    for mrec in mod_records:
        _track_dt(mrec.last_attempted_at)
    for fa in fun_art_rows:
        _track_dt(fa.created_at)
    for fd in fun_draw_round_rows:
        if fd.attempts_count > 0:
            _track_dt(fd.completed_at or fd.updated_at)
    for ft in fun_trace_rows:
        if ft.completed:
            _track_dt(getattr(ft, "updated_at", None) or getattr(ft, "completed_at", None))
    for fs in fun_story_rows:
        if fs.read_completed or fs.quiz_completed:
            _track_dt(getattr(fs, "updated_at", None))
    for fr in fun_rhyme_rows:
        if fr.listened_completed or fr.sing_along_completed:
            _track_dt(getattr(fr, "updated_at", None))

    activity_dates = set(activity_by_date.keys())
    today_utc = datetime.now(timezone.utc).date()
    streak_anchor = today_utc if today_utc in activity_dates else (today_utc - timedelta(days=1))
    streak_days = 0
    cursor_date = streak_anchor
    while cursor_date in activity_dates:
        streak_days += 1
        cursor_date = cursor_date - timedelta(days=1)

    distinct_quiz_topics = int(
        db.execute(
            select(func.count(func.distinct(StudentQuizAttempt.topic_id))).where(
                StudentQuizAttempt.student_id == student_id
            )
        ).scalar_one()
    )

    best_by_game_type: dict[str, tuple[int, int]] = {}
    for gt in ("word_scramble", "vocab_match", "sentence_builder", "grammar_quest"):
        subset = [g for g in game_rows if g.game_type == gt]
        best_by_game_type[gt] = (
            len(subset),
            max((g.score_percent for g in subset), default=0),
        )

    published_notes_count = int(
        db.execute(
            select(func.count(AIStudyNote.id))
            .join(Chapter, AIStudyNote.chapter_id == Chapter.id)
            .join(Subject, Chapter.subject_id == Subject.id)
            .where(Subject.class_level == class_level, AIStudyNote.is_published.is_(True))
        ).scalar_one()
    )

    published_topics_count = int(
        db.execute(
            select(func.count(LearningTopic.id)).where(
                LearningTopic.class_level == class_level,
                LearningTopic.is_published.is_(True),
            )
        ).scalar_one()
    )

    # Sync student_progress milestones
    _upsert_progress(db, student_id, "learning:quizzes", "quiz", quiz_count, quiz_best)
    _upsert_progress(db, student_id, "speaking:practice", "speaking", speaking_count, speaking_best)
    for gt, (cnt, best) in best_by_game_type.items():
        _upsert_progress(db, student_id, f"game:{gt}", "game", cnt, best)

    # Evaluate earned badge criteria
    existing_awards = {
        sr.reward_id: sr
        for sr in db.execute(
            select(StudentReward).where(StudentReward.student_id == student_id)
        ).scalars().all()
    }

    qualifies: list[tuple[str, str]] = []
    if game_count >= 1 or adv_completed_count >= 1 or mod_completed_count >= 1:
        qualifies.append(("FIRST_GAME", "interactive_games"))
    if adv_completed_count >= 1:
        qualifies.append(("FIRST_ADVENTURE", "adventure_world"))
    if best_by_game_type["word_scramble"][1] >= 80 or adv_best_by_round.get(5, 0) >= 80 or any(r.module_key == "word_games" and r.best_score_percent >= 80 for r in mod_records):
        qualifies.append(("WORD_WIZARD", "word_scramble"))
    if best_by_game_type["vocab_match"][1] >= 80 or adv_best_by_round.get(10, 0) >= 80 or any(r.module_key == "vocabulary" and r.best_score_percent >= 80 for r in mod_records):
        qualifies.append(("VOCAB_CHAMP", "vocab_match"))
    if best_by_game_type["sentence_builder"][1] >= 80 or adv_best_by_round.get(7, 0) >= 80 or any(r.module_key == "english_games" and r.best_score_percent >= 80 for r in mod_records):
        qualifies.append(("SENTENCE_ARCHITECT", "sentence_builder"))
    if (
        best_by_game_type["grammar_quest"][1] >= 80
        or max((adv_best_by_round.get(r, 0) for r in range(11, 17)), default=0) >= 80
        or any(r.module_key == "grammar" and r.best_score_percent >= 80 for r in mod_records)
    ):
        qualifies.append(("GRAMMAR_GUARDIAN", "grammar_quest"))
    if quiz_count >= 1 or any(r.module_key == "reading" and r.status == "completed" for r in mod_records):
        qualifies.append(("QUIZ_EXPLORER", "learning_quiz"))
    if speaking_count >= 1 or adv_best_by_round.get(18, 0) >= 60 or any(r.module_key in {"speaking", "ai_tutor"} and r.status == "completed" for r in mod_records):
        qualifies.append(("VOICE_EXPLORER", "ai_speaking"))
    if listening_best >= 80 or adv_best_by_round.get(8, 0) >= 80 or any(r.module_key == "listening" and r.best_score_percent >= 80 for r in mod_records):
        qualifies.append(("LISTENING_HERO", "listening_challenge"))
    if pron_best >= 80 or adv_best_by_round.get(9, 0) >= 80 or any(r.module_key == "pronunciation" and r.best_score_percent >= 80 for r in mod_records):
        qualifies.append(("PRONUNCIATION_CHAMP", "pronunciation_challenge"))
    if adv_completed_count >= 5:
        qualifies.append(("DINO_EXPLORER", "adventure_milestone_5"))
    if streak_days >= 2:
        qualifies.append(("STREAK_CHAMPION", "daily_streak"))
    if all(r in completed_adv_rounds for r in range(1, 11)):
        qualifies.append(("FOREST_CHAMPION", "world_1_complete"))
    if all(r in completed_adv_rounds for r in range(11, 21)):
        qualifies.append(("WATERFALL_CHAMPION", "world_2_complete"))
    if all(r in completed_adv_rounds for r in range(21, 31)):
        qualifies.append(("CRYSTAL_CHAMPION", "world_3_complete"))
    if adv_completed_count >= 50:
        qualifies.append(("DINO_WORLD_CHAMPION", "world_5_complete"))
    if adv_completed_count >= 100:
        qualifies.append(("ULTIMATE_DINO_LEGEND", "all_100_complete"))
    if has_perfect_game:
        qualifies.append(("PERFECT_SCORE", "perfect_game"))
    if quiz_count >= 1 and speaking_count >= 1 and (game_count >= 1 or adv_completed_count >= 1):
        qualifies.append(("DINO_ALL_ROUNDER", "all_modules"))

    newly_unlocked_codes: set[str] = set()
    for code, source in qualifies:
        reward_obj = rewards_by_code.get(code)
        if reward_obj and reward_obj.id not in existing_awards:
            sr = StudentReward(
                student_id=student_id,
                reward_id=reward_obj.id,
                earned_via=source,
            )
            db.add(sr)
            existing_awards[reward_obj.id] = sr
            newly_unlocked_codes.add(code)

    db.flush()

    badge_out_list: list[RewardBadgeOut] = []
    newly_unlocked_out: list[RewardBadgeOut] = []
    earned_badge_points = 0
    for r in catalog:
        if not r.is_active:
            continue
        award = existing_awards.get(r.id)
        is_unlocked = award is not None
        if is_unlocked:
            earned_badge_points += r.points_value
        item = RewardBadgeOut(
            id=r.id,
            code=r.code,
            title=r.title,
            description=r.description,
            category=r.category,
            points_value=r.points_value,
            badge_icon_key=r.badge_icon_key,
            color_tone=r.color_tone,
            unlocked=is_unlocked,
            awarded_at=award.awarded_at if award else None,
            earned_via=award.earned_via if award else None,
        )
        badge_out_list.append(item)
        if r.code in newly_unlocked_codes:
            newly_unlocked_out.append(item)

    total_stars = quiz_stars + speaking_stars + game_stars + adv_stars + mod_stars

    fun_xp = (
        sum(r.xp_awarded for r in fun_art_rows)
        + sum(r.xp_awarded for r in fun_draw_round_rows)
        + sum(r.xp_awarded for r in fun_lesson_rows)
        + sum(r.xp_awarded for r in fun_trace_rows)
        + sum(r.xp_awarded for r in fun_story_rows)
        + sum(r.xp_awarded for r in fun_rhyme_rows)
    )
    fun_coins = (
        sum(r.coins_awarded for r in fun_art_rows)
        + sum(r.coins_awarded for r in fun_draw_round_rows)
        + sum(r.coins_awarded for r in fun_lesson_rows)
        + sum(r.coins_awarded for r in fun_trace_rows)
        + sum(r.coins_awarded for r in fun_story_rows)
        + sum(r.coins_awarded for r in fun_rhyme_rows)
    )
    fun_trace_completed = sum(1 for r in fun_trace_rows if r.completed)
    fun_stories_completed = sum(1 for r in fun_story_rows if r.read_completed or r.quiz_completed)
    fun_rhymes_completed = sum(1 for r in fun_rhyme_rows if r.listened_completed or r.sing_along_completed)

    acad_txs = db.execute(
        select(AcademyXpTransaction).where(AcademyXpTransaction.student_id == student_id)
    ).scalars().all()
    acad_reward_xp = sum(tx.amount for tx in acad_txs if tx.tx_type == "reward")
    acad_spend_refund_delta = sum(tx.amount for tx in acad_txs if tx.tx_type in ("unlock", "refund"))

    base_xp = game_points + (quiz_stars * 10) + (speaking_stars * 10) + earned_badge_points
    total_xp = base_xp + adv_xp + mod_xp + fun_xp + acad_reward_xp
    available_xp = max(0, total_xp + acad_spend_refund_delta)
    spent_coins = int(
        db.execute(
            select(func.coalesce(func.sum(StudentShopItem.coins_spent), 0)).where(
                StudentShopItem.student_id == student_id
            )
        ).scalar_one()
    )
    coins_balance = max(0, base_xp + adv_points + mod_coins + fun_coins - spent_coins)
    level, level_title, xp_in_level, next_level_xp = _level_info(total_xp)

    activities = [
        ActivityProgressOut(
            activity_key="learning:quizzes",
            label=f"Grades 1-9 Learning Quizzes ({published_topics_count} class topics)",
            activity_type="quiz",
            status="completed" if quiz_count > 0 else "not_started",
            attempts_count=quiz_count,
            best_score_percent=quiz_best,
        ),
        ActivityProgressOut(
            activity_key="speaking:practice",
            label="AI Speaking, Listening & Chat",
            activity_type="speaking",
            status="completed" if speaking_count > 0 else "not_started",
            attempts_count=speaking_count,
            best_score_percent=speaking_best,
        ),
        ActivityProgressOut(
            activity_key="game:word_scramble",
            label="Word Scramble Game",
            activity_type="game",
            status="completed" if best_by_game_type["word_scramble"][0] > 0 else "not_started",
            attempts_count=best_by_game_type["word_scramble"][0],
            best_score_percent=best_by_game_type["word_scramble"][1],
        ),
        ActivityProgressOut(
            activity_key="game:vocab_match",
            label="Vocabulary Match Game",
            activity_type="game",
            status="completed" if best_by_game_type["vocab_match"][0] > 0 else "not_started",
            attempts_count=best_by_game_type["vocab_match"][0],
            best_score_percent=best_by_game_type["vocab_match"][1],
        ),
        ActivityProgressOut(
            activity_key="game:sentence_builder",
            label="Sentence Builder Game",
            activity_type="game",
            status="completed" if best_by_game_type["sentence_builder"][0] > 0 else "not_started",
            attempts_count=best_by_game_type["sentence_builder"][0],
            best_score_percent=best_by_game_type["sentence_builder"][1],
        ),
        ActivityProgressOut(
            activity_key="game:grammar_quest",
            label="Grammar Quest Game",
            activity_type="game",
            status="completed" if best_by_game_type["grammar_quest"][0] > 0 else "not_started",
            attempts_count=best_by_game_type["grammar_quest"][0],
            best_score_percent=best_by_game_type["grammar_quest"][1],
        ),
        ActivityProgressOut(
            activity_key="fun:drawing",
            label="Dino Drawing & Colouring",
            activity_type="fun_zone",
            status="completed" if (len(fun_art_rows) + len(fun_lesson_rows)) > 0 else "not_started",
            attempts_count=len(fun_art_rows) + len(fun_lesson_rows),
            best_score_percent=100 if (len(fun_art_rows) + len(fun_lesson_rows)) > 0 else 0,
        ),
        ActivityProgressOut(
            activity_key="fun:tracing",
            label="Trace with Dino",
            activity_type="fun_zone",
            status="completed" if fun_trace_completed > 0 else "not_started",
            attempts_count=fun_trace_completed,
            best_score_percent=max((r.best_coverage for r in fun_trace_rows), default=0),
        ),
        ActivityProgressOut(
            activity_key="fun:storytelling",
            label="Dino Storytelling",
            activity_type="fun_zone",
            status="completed" if fun_stories_completed > 0 else "not_started",
            attempts_count=fun_stories_completed,
            best_score_percent=max((r.quiz_score_percent for r in fun_story_rows), default=0),
        ),
        ActivityProgressOut(
            activity_key="fun:rhymes",
            label="Dino Rhymes",
            activity_type="fun_zone",
            status="completed" if fun_rhymes_completed > 0 else "not_started",
            attempts_count=fun_rhymes_completed,
            best_score_percent=100 if fun_rhymes_completed > 0 else 0,
        ),
    ]

    lessons_total = published_topics_count if class_level <= 9 else published_notes_count
    lessons_completed = (
        min(distinct_quiz_topics, lessons_total)
        if lessons_total > 0
        else 0
    )
    practice_completed = speaking_count + game_count + mod_completed_count
    practice_target = max(10, practice_completed if practice_completed > 10 else 10)

    # Genuine Accuracy & Mastery computed exclusively from actual assessed scores
    assessed_scores: list[int] = [
        *[int(r[0]) for r in quiz_rows],
        *[int(s.accuracy_score) for s in speaking_rows],
        *[int(g.score_percent) for g in game_rows],
        *[int(r.best_score_percent) for r in adv_records if r.attempts_count > 0],
        *[int(r.best_score_percent) for r in mod_records if r.attempts_count > 0],
        *[int(r.best_score) for r in fun_draw_round_rows if r.attempts_count > 0 and r.best_score > 0],
        *[int(r.quiz_score_percent) for r in fun_story_rows if r.quiz_completed],
    ]
    assessed_count = len(assessed_scores)
    accuracy_percent = round(sum(assessed_scores) / assessed_count) if assessed_count > 0 else 0

    daily_goal_completed = int(activity_by_date.get(today_utc, 0))
    daily_goal_target = 5
    weekly_activity: list[DailyActivityItemOut] = []
    for offset in range(6, -1, -1):
        day_d = today_utc - timedelta(days=offset)
        weekly_activity.append(
            DailyActivityItemOut(
                date=day_d.isoformat(),
                day_label=day_d.strftime("%a"),
                count=int(activity_by_date.get(day_d, 0)),
            )
        )

    summary = UnifiedProgressSummary(
        total_xp=total_xp,
        available_xp=available_xp,
        coins_balance=coins_balance,
        level=level,
        level_title=level_title,
        next_level_xp=next_level_xp,
        xp_in_current_level=xp_in_level,
        total_stars=total_stars,
        quiz_attempts_count=quiz_count,
        speaking_attempts_count=speaking_count,
        game_attempts_count=game_count,
        published_notes_count=published_notes_count,
        unlocked_badges_count=sum(1 for b in badge_out_list if b.unlocked),
        total_badges_count=len(badge_out_list),
        streak_days=streak_days,
        lessons_completed=lessons_completed,
        lessons_total=lessons_total,
        practice_completed=practice_completed,
        practice_target=practice_target,
        accuracy_percent=accuracy_percent,
        assessed_count=assessed_count,
        daily_goal_completed=daily_goal_completed,
        daily_goal_target=daily_goal_target,
        weekly_activity=weekly_activity,
        activities=activities,
    )
    return summary, badge_out_list, newly_unlocked_out


def get_students_total_xp_batch(db: Session, student_ids: list[int]) -> dict[int, int]:
    """
    Compute exact authoritative total earned XP for a batch of students in ONE grouped SQL query,
    matching sync_student_rewards_and_progress totals cleanly without N+1 DB round trips.
    """
    unique_ids = sorted({int(s) for s in student_ids if s is not None})
    if not unique_ids:
        return {}

    sources = union_all(
        select(
            GameAttempt.student_id.label("sid"),
            func.coalesce(GameAttempt.points_earned, 0).label("xp"),
        ).where(GameAttempt.student_id.in_(unique_ids)),
        select(
            StudentQuizAttempt.student_id.label("sid"),
            (func.coalesce(StudentQuizAttempt.stars_earned, 0) * 10).label("xp"),
        ).where(StudentQuizAttempt.student_id.in_(unique_ids)),
        select(
            SpeakingAttempt.student_id.label("sid"),
            (func.coalesce(SpeakingAttempt.stars_earned, 0) * 10).label("xp"),
        ).where(SpeakingAttempt.student_id.in_(unique_ids)),
        select(
            StudentReward.student_id.label("sid"),
            func.coalesce(Reward.points_value, 0).label("xp"),
        )
        .join(Reward, StudentReward.reward_id == Reward.id)
        .where(StudentReward.student_id.in_(unique_ids), Reward.is_active.is_(True)),
        select(
            StudentAdventureRoundRecord.student_id.label("sid"),
            func.coalesce(StudentAdventureRoundRecord.xp_awarded, 0).label("xp"),
        ).where(StudentAdventureRoundRecord.student_id.in_(unique_ids)),
        select(
            StudentAdventureMilestone.student_id.label("sid"),
            func.coalesce(StudentAdventureMilestone.xp_awarded, 0).label("xp"),
        ).where(StudentAdventureMilestone.student_id.in_(unique_ids)),
        select(
            StudentModuleRoundRecord.student_id.label("sid"),
            func.coalesce(StudentModuleRoundRecord.xp_awarded, 0).label("xp"),
        ).where(StudentModuleRoundRecord.student_id.in_(unique_ids)),
        select(
            FunStudentArtwork.student_id.label("sid"),
            func.coalesce(FunStudentArtwork.xp_awarded, 0).label("xp"),
        ).where(FunStudentArtwork.student_id.in_(unique_ids)),
        select(
            FunStudentDrawingProgress.student_id.label("sid"),
            func.coalesce(FunStudentDrawingProgress.xp_awarded, 0).label("xp"),
        ).where(FunStudentDrawingProgress.student_id.in_(unique_ids)),
        select(
            FunStudentLessonProgress.student_id.label("sid"),
            func.coalesce(FunStudentLessonProgress.xp_awarded, 0).label("xp"),
        ).where(FunStudentLessonProgress.student_id.in_(unique_ids)),
        select(
            FunStudentTracingProgress.student_id.label("sid"),
            func.coalesce(FunStudentTracingProgress.xp_awarded, 0).label("xp"),
        ).where(FunStudentTracingProgress.student_id.in_(unique_ids)),
        select(
            FunStudentStoryProgress.student_id.label("sid"),
            func.coalesce(FunStudentStoryProgress.xp_awarded, 0).label("xp"),
        ).where(FunStudentStoryProgress.student_id.in_(unique_ids)),
        select(
            FunStudentRhymeProgress.student_id.label("sid"),
            func.coalesce(FunStudentRhymeProgress.xp_awarded, 0).label("xp"),
        ).where(FunStudentRhymeProgress.student_id.in_(unique_ids)),
        select(
            AcademyXpTransaction.student_id.label("sid"),
            func.coalesce(AcademyXpTransaction.amount, 0).label("xp"),
        ).where(
            AcademyXpTransaction.student_id.in_(unique_ids),
            AcademyXpTransaction.tx_type == "reward",
        ),
    ).subquery()

    rows = db.execute(
        select(sources.c.sid, func.coalesce(func.sum(sources.c.xp), 0))
        .group_by(sources.c.sid)
    ).all()
    out = {sid: 0 for sid in unique_ids}
    for sid, val in rows:
        out[int(sid)] = int(val or 0)
    return out


def get_student_fast_adventure_totals(db: Session, student_id: int) -> dict[str, Any]:
    """
    Single-round-trip scalar-subquery aggregate for Adventure World map rendering.
    Avoids row locking and 20+ sequential queries on read-only map loads.
    """
    row = db.execute(
        select(
            select(func.coalesce(func.sum(GameAttempt.points_earned), 0))
            .where(GameAttempt.student_id == student_id)
            .scalar_subquery()
            .label("game_points"),
            select(func.coalesce(func.sum(GameAttempt.stars_earned), 0))
            .where(GameAttempt.student_id == student_id)
            .scalar_subquery()
            .label("game_stars"),
            select(func.coalesce(func.sum(StudentQuizAttempt.stars_earned), 0))
            .where(StudentQuizAttempt.student_id == student_id)
            .scalar_subquery()
            .label("quiz_stars"),
            select(func.coalesce(func.sum(SpeakingAttempt.stars_earned), 0))
            .where(SpeakingAttempt.student_id == student_id)
            .scalar_subquery()
            .label("speaking_stars"),
            select(func.count(SpeakingAttempt.id))
            .where(SpeakingAttempt.student_id == student_id)
            .scalar_subquery()
            .label("speaking_count"),
            select(func.coalesce(func.sum(Reward.points_value), 0))
            .select_from(StudentReward)
            .join(Reward, StudentReward.reward_id == Reward.id)
            .where(StudentReward.student_id == student_id, Reward.is_active.is_(True))
            .scalar_subquery()
            .label("badge_points"),
            select(func.coalesce(func.sum(StudentAdventureRoundRecord.xp_awarded), 0))
            .where(StudentAdventureRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("adv_xp"),
            select(func.coalesce(func.sum(StudentAdventureRoundRecord.points_awarded), 0))
            .where(StudentAdventureRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("adv_points"),
            select(func.coalesce(func.sum(StudentAdventureRoundRecord.best_stars), 0))
            .where(StudentAdventureRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("adv_stars"),
            select(func.coalesce(func.sum(StudentAdventureMilestone.xp_awarded), 0))
            .where(StudentAdventureMilestone.student_id == student_id)
            .scalar_subquery()
            .label("ms_xp"),
            select(func.coalesce(func.sum(StudentAdventureMilestone.points_awarded), 0))
            .where(StudentAdventureMilestone.student_id == student_id)
            .scalar_subquery()
            .label("ms_points"),
            select(func.coalesce(func.sum(StudentAdventureMilestone.stars_awarded), 0))
            .where(StudentAdventureMilestone.student_id == student_id)
            .scalar_subquery()
            .label("ms_stars"),
            select(func.coalesce(func.sum(StudentModuleRoundRecord.xp_awarded), 0))
            .where(StudentModuleRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("mod_xp"),
            select(func.coalesce(func.sum(StudentModuleRoundRecord.coins_awarded), 0))
            .where(StudentModuleRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("mod_coins"),
            select(func.coalesce(func.sum(StudentModuleRoundRecord.stars_earned), 0))
            .where(StudentModuleRoundRecord.student_id == student_id)
            .scalar_subquery()
            .label("mod_stars"),
            select(
                func.coalesce(
                    (select(func.coalesce(func.sum(FunStudentArtwork.xp_awarded), 0)).where(FunStudentArtwork.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentDrawingProgress.xp_awarded), 0)).where(FunStudentDrawingProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentLessonProgress.xp_awarded), 0)).where(FunStudentLessonProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentTracingProgress.xp_awarded), 0)).where(FunStudentTracingProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentStoryProgress.xp_awarded), 0)).where(FunStudentStoryProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentRhymeProgress.xp_awarded), 0)).where(FunStudentRhymeProgress.student_id == student_id).scalar_subquery()),
                    0,
                )
            )
            .scalar_subquery()
            .label("fun_xp"),
            select(
                func.coalesce(
                    (select(func.coalesce(func.sum(FunStudentArtwork.coins_awarded), 0)).where(FunStudentArtwork.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentDrawingProgress.coins_awarded), 0)).where(FunStudentDrawingProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentLessonProgress.coins_awarded), 0)).where(FunStudentLessonProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentTracingProgress.coins_awarded), 0)).where(FunStudentTracingProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentStoryProgress.coins_awarded), 0)).where(FunStudentStoryProgress.student_id == student_id).scalar_subquery())
                    + (select(func.coalesce(func.sum(FunStudentRhymeProgress.coins_awarded), 0)).where(FunStudentRhymeProgress.student_id == student_id).scalar_subquery()),
                    0,
                )
            )
            .scalar_subquery()
            .label("fun_coins"),
            select(func.coalesce(func.sum(AcademyXpTransaction.amount), 0))
            .where(AcademyXpTransaction.student_id == student_id, AcademyXpTransaction.tx_type == "reward")
            .scalar_subquery()
            .label("acad_reward_xp"),
            select(func.coalesce(func.sum(StudentShopItem.coins_spent), 0))
            .where(StudentShopItem.student_id == student_id)
            .scalar_subquery()
            .label("spent_coins"),
        )
    ).one()

    base_xp = (
        int(row.game_points or 0)
        + (int(row.quiz_stars or 0) * 10)
        + (int(row.speaking_stars or 0) * 10)
        + int(row.badge_points or 0)
    )
    adv_xp = int(row.adv_xp or 0) + int(row.ms_xp or 0)
    adv_points = int(row.adv_points or 0) + int(row.ms_points or 0)
    total_xp = base_xp + adv_xp + int(row.mod_xp or 0) + int(row.fun_xp or 0) + int(row.acad_reward_xp or 0)
    coins_balance = max(
        0,
        base_xp + adv_points + int(row.mod_coins or 0) + int(row.fun_coins or 0) - int(row.spent_coins or 0),
    )
    total_stars = (
        int(row.quiz_stars or 0)
        + int(row.speaking_stars or 0)
        + int(row.game_stars or 0)
        + int(row.adv_stars or 0)
        + int(row.ms_stars or 0)
        + int(row.mod_stars or 0)
    )
    level, level_title, _, _ = _level_info(total_xp)
    return {
        "total_xp": total_xp,
        "coins_balance": coins_balance,
        "total_stars": total_stars,
        "level": level,
        "level_title": level_title,
        "speaking_count": int(row.speaking_count or 0),
    }
