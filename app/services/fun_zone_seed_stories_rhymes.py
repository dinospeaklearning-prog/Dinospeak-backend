"""Seed catalog for 21 bilingual Dino Storytelling books and 22 timed English & Tamil rhymes."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fun_zone import (
    FunRhyme,
    FunStory,
    FunStoryPage,
    FunStoryQuizQuestion,
)
from app.services.melody_generator import ensure_rhyme_melody_wav

# 21 completely unique stories (3 per category across moral, animal, adventure, friendship, bedtime, habits, educational)
STORIES_CATALOG: list[dict[str, Any]] = [
    # 1-3: Moral Stories
    {
        "code": "story_kind_dinosaur",
        "category": "moral",
        "title_en": "The Kind Dinosaur",
        "title_ta": "அன்புள்ள டைனோசர்",
        "cover_key": "kind_dino",
        "moral_en": "Be kind and always help others.",
        "moral_ta": "அன்புடன் இருங்கள்; எப்போதும் பிறருக்கு உதவுங்கள்.",
        "pages": [
            ("One bright morning, little Dino walked along the sunny jungle trail. He carried his purple backpack full of fresh berries.", "ஒரு இனிய காலையில், சிறிய டைனோசர் காட்டுப் பாதையில் நடந்து சென்றான். அவன் பையில் இனிப்புப் பழங்கள் இருந்தன.", "forest_walk"),
            ("Suddenly he heard a soft sniffle near a smooth rock. A baby rabbit had tripped over a twisted root and dropped his carrots.", "திடீரென்று ஒரு பாறையருகே சத்தம் கேட்டது. ஒரு குட்டி முயல் தடுமாறி விழுந்து தன் கேரட்டுகளைக் கீழே போட்டிருந்தது.", "kind_dino"),
            ("Dino gently lifted the rabbit up and gathered every orange carrot carefully. The rabbit smiled widely and said, 'Thank you, Dino!'", "டைனோ மென்மையாக முயலைத் தூக்கி அனைத்து கேரட்டுகளையும் எடுத்துக் கொடுத்தான். முயல் மகிழ்ச்சியுடன் நன்றி கூறியது.", "rabbit_help"),
            ("From that day on, Dino and the rabbit shared berries, stories, and laughter under the mango tree.", "அன்று முதல் டைனோசரும் முயலும் மாமரத்தடியில் பழங்களைப் பகிர்ந்து மகிழ்ச்சியாக இருந்தனர்.", "tree_friends"),
        ],
        "quiz": [
            ("Who fell near the smooth rock?", "பாறையருகே தடுமாறி விழுந்தது யார்?", ["A baby rabbit", "A tall giraffe", "A flying crow"], ["ஒரு குட்டி முயல்", "ஒரு ஒட்டகச்சிவிங்கி", "ஒரு காகம்"], 0, "The baby rabbit tripped near the rock."),
            ("How did Dino help the rabbit?", "டைனோ முயலுக்கு எப்படி உதவினான்?", ["Lifted it up and gathered carrots", "Ran away quickly", "Hid behind a tree"], ["முயலைத் தூக்கி கேரட்டுகளை எடுத்தான்", "ஓடிவிட்டான்", "மறைந்து கொண்டான்"], 0, "Dino lifted the rabbit and collected the dropped carrots."),
            ("What lesson does this story teach?", "இந்தக் கதை கற்பிக்கும் நீதி என்ன?", ["Be kind and help others", "Never walk outdoors", "Keep all snacks alone"], ["அன்புடன் பிறருக்கு உதவ வேண்டும்", "வெளியே நடக்கக் கூடாது", "பகிர்ந்து கொள்ளக் கூடாது"], 0, "Kindness makes lasting friends."),
        ],
    },
    {
        "code": "story_helpful_ant",
        "category": "moral",
        "title_en": "The Helpful Ant",
        "title_ta": "உதவும் சிறிய எறும்பு",
        "cover_key": "helpful_ant",
        "moral_en": "Even the smallest helper can save a big friend.",
        "moral_ta": "சிறியவர்களின் உதவிகூட பெரிய நண்பர்களைக் காப்பாற்றும்.",
        "pages": [
            ("Beside a sparkling blue brook, a tiny red ant spotted a thirsty dove sitting on a mossy branch.", "ஒரு தெளிந்த நீரோடை அருகே சிறிய எறும்பு ஒரு புறாவைப் பார்த்தது.", "river_brook"),
            ("Suddenly, the ant slipped on a wet pebble and tumbled straight into the swirling stream!", "திடீரென்று எறும்பு ஈரமான கல்லில் வழுக்கி நீரில் விழுந்துவிட்டது.", "ant_water"),
            ("The observant dove plucked a wide green leaf and dropped it gently right beside the struggling ant.", "புறா ஒரு பெரிய பச்சை இலையைப் பறித்து எறும்பின் அருகே போட்டது.", "leaf_boat"),
            ("Later that week, the ant spotted a net trap and warned the dove in time. True kindness always returns!", "சில நாட்கள் கழித்து எறும்பு வேடனின் வலையிலிருந்து புறாவைக் காப்பாற்றியது.", "bird_free"),
        ],
        "quiz": [
            ("Where did the little ant fall?", "சிறிய எறும்பு எங்கே விழுந்தது?", ["Into the blue stream", "Into a honey jar", "Onto a sand dune"], ["நீரோடையில் விழுந்தது", "தேன் ஜாடியில்", "மணலில்"], 0, "The ant slipped from a pebble into the stream."),
            ("What did the dove drop to save the ant?", "எறும்பைக் காப்பாற்ற புறா என்ன போட்டது?", ["A green leaf", "A heavy stone", "A wooden stick"], ["ஒரு பச்சை இலை", "ஒரு கனமான கல்", "ஒரு கம்பு"], 0, "The leaf floated like a little boat for the ant."),
            ("What does this fable show?", "இந்தக் கதையின் கருத்து என்ன?", ["Small acts of help come back to us", "Ants should swim daily", "Birds cannot see insects"], ["சிறிய உதவியும் நமக்குத் திரும்பி வரும்", "எறும்புகள் நீந்தும்", "பறவைகள் பார்க்காது"], 0, "Helping others creates mutual care."),
        ],
    },
    {
        "code": "story_honest_woodcutter",
        "category": "moral",
        "title_en": "The Honest Woodcutter",
        "title_ta": "நேர்மையான விறகுவெட்டி",
        "cover_key": "honest_axe",
        "moral_en": "Honesty is always rewarded with trust.",
        "moral_ta": "நேர்மை எப்போதும் உயர்ந்த வெகுமதியைப் பெற்றுத் தரும்.",
        "pages": [
            ("A poor woodcutter worked beside a quiet river. One afternoon, his old iron axe slipped and splashed into deep water.", "ஒரு ஏழை விறகுவெட்டியின் பழைய இரும்பு கோடரி ஆற்றில் விழுந்துவிட்டது.", "river_brook"),
            ("A gentle river fairy rose from the mist holding a shining gold axe. 'Is this yours?' she asked. 'No,' he replied truthfully.", "நீர்த்தேவதை தங்கக் கோடரியைக் காட்டி கேட்டபோது, 'அது என்னுடையதல்ல' என உண்மையைக் கூறினார்.", "magic_sparkle"),
            ("Next she lifted a gleaming silver axe. Again he shook his head. Finally she brought his worn iron axe. 'Yes, that is mine!' he beamed.", "வெள்ளி கோடரியையும் மறுத்து, தன் இரும்பு கோடரியை மட்டுமே மகிழ்ச்சியுடன் ஏற்றார்.", "forest_walk"),
            ("Delighted by his honesty, the fairy gifted him all three axes so his family would never worry again.", "அவரது நேர்மையைப் பாராட்டி தேவதை மூன்று கோடரிகளையும் பரிசாக வழங்கியது.", "rainbow_valley"),
        ],
        "quiz": [
            ("Which axe belonged to the woodcutter?", "விறகுவெட்டியின் சொந்த கோடரி எது?", ["The old iron axe", "The gold axe", "The silver axe"], ["பழைய இரும்பு கோடரி", "தங்கக் கோடரி", "வெள்ளி கோடரி"], 0, "His own tool was made of plain iron."),
            ("Why did he refuse the gold and silver axes?", "தங்க மற்றும் வெள்ளி கோடரிகளை அவர் ஏன் மறுத்தார்?", ["Because they were not his", "Because they were too light", "Because he wanted a hammer"], ["அவை அவருடையதல்ல என்பதால்", "எடை குறைவாக இருந்ததால்", "சுத்தியல் கேட்டதால்"], 0, "He chose honesty over greed."),
            ("What is the moral of the story?", "கதையின் நீதி என்ன?", ["Honesty brings true rewards", "Never chop branches near water", "Carry spare ropes"], ["நேர்மை எப்போதும் நன்மையைத் தரும்", "ஆற்றருகே செல்லாதே", "கயிறு எடுத்துச் செல்"], 0, "Truthfulness earns lasting respect."),
        ],
    },
    # 4-6: Animal Stories
    {
        "code": "story_clever_fox",
        "category": "animal",
        "title_en": "The Clever Fox",
        "title_ta": "புத்திசாலி நரி",
        "cover_key": "clever_fox",
        "moral_en": "Think calmly when facing a tricky problem.",
        "moral_ta": "சிக்கலான நேரத்தில் அமைதியாகச் சிந்தித்தால் வெற்றி கிடைக்கும்.",
        "pages": [
            ("Red Fox loved exploring shady meadows. One morning he spotted sweet purple grapes hanging high on a sunlit trellis.", "செந்நரி தோட்டத்தில் உயரமாகத் தொங்கிய இனிப்புத் திராட்சைகளைப் பார்த்தது.", "forest_walk"),
            ("He leaped once and leaped twice, yet the vine stood too high for a solo jump.", "நரி பலமுறை குதித்தும் உயரத்திலிருந்த கொடியை எட்ட முடியவில்லை.", "clever_fox"),
            ("Instead of giving up or scowling, Fox paused to look around. He noticed sturdy fallen logs and flat stepping stones nearby.", "சோர்ந்து போகாமல் சுற்றும் முற்றும் பார்த்து அங்கிருந்த மரக்கட்டைகளையும் கற்களையும் கவனித்தது.", "stone_bridge"),
            ("He stacked two wide stones safely, climbed up calmly, and shared the juicy grapes with Bunny and Squirrel!", "கற்களை அடுக்கி ஏறிப் பழங்களைப் பறித்து அணில், முயலுடன் பகிர்ந்து உண்டது.", "tree_friends"),
        ],
        "quiz": [
            ("What fruit did Red Fox spot?", "நரி என்ன பழத்தைப் பார்த்தது?", ["Purple grapes", "Yellow lemons", "Green melons"], ["ஊதா திராட்சை", "எலுமிச்சை", "தர்பூசணி"], 0, "Sweet purple grapes hung overhead."),
            ("How did the fox reach the high vine?", "நரி உயரத்தை எப்படி எட்டியது?", ["Stacked flat stones calmly", "Built wings from leaves", "Waited for rain"], ["தட்டையான கற்களை அடுக்கி", "இறக்கை செய்து", "மழைக்காகக் காத்து"], 0, "Calm thinking solved the problem."),
            ("What did the fox do after picking the grapes?", "பழங்களைப் பறித்ததும் நரி என்ன செய்தது?", ["Shared with forest friends", "Hid inside a burrow", "Threw them in the pond"], ["நண்பர்களுடன் பகிர்ந்தது", "மறைத்து வைத்தது", "குளத்தில் போட்டது"], 0, "Sharing made the treat happier."),
        ],
    },
    {
        "code": "story_brave_lion",
        "category": "animal",
        "title_en": "The Brave Lion",
        "title_ta": "தைரியமான சிங்கம்",
        "cover_key": "brave_lion",
        "moral_en": "True bravery means protecting smaller friends gently.",
        "moral_ta": "உண்மையான வீரம் என்பது சிறியவர்களை அன்புடன் காப்பதாகும்.",
        "pages": [
            ("Leo the Lion King had a golden mane and a gentle heart. All the savanna creatures trusted his warm voice.", "தங்கப் பிடரி கொண்ட சிங்கம் காட்டில் உள்ள எல்லா விலங்குகளிடமும் அன்பாக இருந்தது.", "brave_lion"),
            ("One windy evening, a thunderstorm rolled over the hills, startling little Zebra and Baby Elephant near the cliff.", "ஒரு மாலைப் புயலில் குட்டி வரிக்குதிரையும் யானைக் குட்டியும் பயந்துவிட்டன.", "storm_hills"),
            ("Despite fierce gusts, Leo walked calmly across the grass, guided the young animals into a dry cave, and told funny riddles.", "புயலிலும் சிங்கம் பயப்படாமல் குட்டிகளை பாதுகாப்பான குகைக்குள் அழைத்துச் சென்று கதை சொல்லி சிரிக்க வைத்தது.", "cave_shelter"),
            ("When the dawn rainbow appeared, every family cheered for Leo's steady courage and care.", "காலை வானவில் தோன்றியதும் எல்லோரும் சிங்கத்தின் துணிச்சலைப் பாராட்டினர்.", "rainbow_valley"),
        ],
        "quiz": [
            ("Why were the young animals scared?", "குட்டி விலங்குகள் ஏன் பயந்தன?", ["A windy thunderstorm arrived", "They forgot lunch", "The moon disappeared"], ["புயலும் இடியும் வந்ததால்", "உணவு மறந்ததால்", "நிலவு மறைந்ததால்"], 0, "Thunder and wind frightened them."),
            ("Where did Lion lead them for safety?", "பாதுகாப்புக்காக சிங்கம் எங்கே அழைத்துச் சென்றது?", ["Into a dry cave", "Up a tall palm tree", "Across the deep sea"], ["பாதுகாப்பான குகைக்குள்", "பனை மரத்தின் மீது", "கடல் மேல்"], 0, "A warm dry cave kept everyone safe."),
            ("How did Lion help calm their fear?", "அவற்றின் பயத்தைப் போக்க சிங்கம் என்ன செய்தது?", ["Guided them and told riddles", "Roared loudly at them", "Left them alone"], ["வழிகாட்டி புதிர்கள் கூறியது", "கர்ஜித்தது", "தனியே விட்டது"], 0, "Gentle encouragement comforted them."),
        ],
    },
    {
        "code": "story_slow_steady_turtle",
        "category": "animal",
        "title_en": "The Slow and Steady Turtle",
        "title_ta": "பொறுமையான ஆமை",
        "cover_key": "turtle_race",
        "moral_en": "Slow and steady focus wins every big goal.",
        "moral_ta": "விடாமுயற்சியும் பொறுமையும் எந்த இலக்கையும் வெல்ல உதவும்.",
        "pages": [
            ("Fast Hare boasted around Meadow Park that nobody could ever match his speedy paws.", "வேகமான முயல் காட்டில் தன்னை யாராலும் வெல்ல முடியாது எனப் பெருமை பேசியது.", "forest_walk"),
            ("Patient Turtle smiled and invited Hare to a friendly race down to the sunlit Clover Flag.", "பொறுமையான ஆமை முயலை நட்புப் போட்டிக்கு அழைத்தது.", "turtle_race"),
            ("Hare sprinted halfway in seconds, yawned, and curled under a shady bush for a long nap. Meanwhile, Turtle marched step by step without stopping.", "முயல் பாதி வழியில் தூங்கிவிட, ஆமை நிற்காமல் மெதுவாக முன்னேறிச் சென்றது.", "stone_bridge"),
            ("When Hare woke up, gentle Turtle was already tapping the finish banner as friends clapped happily!", "முயல் கண்விழித்தபோது ஆமை வெற்றிக் கோட்டைத் தொட்டுவிட்டது.", "rainbow_valley"),
        ],
        "quiz": [
            ("Why did Hare lose his lead?", "முயல் ஏன் முன்னிலையை இழந்தது?", ["He stopped for a long nap", "He lost his shoes", "He took a wrong boat"], ["வழியில் தூங்கிவிட்டதால்", "காலணியைத் தொலைத்ததால்", "படகில் சென்றதால்"], 0, "Overconfidence made Hare fall asleep."),
            ("How did Turtle reach the Clover Flag?", "ஆமை எப்படி இலக்கை அடைந்தது?", ["By walking step by step steadily", "By riding a bicycle", "By skipping half the road"], ["விடாமல் படிப்படியாக நடந்து", "மிதிவண்டியில்", "குறுக்கு வழியில்"], 0, "Consistent effort never stops."),
            ("What lesson do we learn?", "நாம் கற்கும் பாடம் என்ன?", ["Steady focus beats rushing", "Speed is everything", "Never race outdoors"], ["பொறுமையான முயற்சியே வெற்றி தரும்", "வேகம் மட்டுமே முக்கியம்", "வெளியே ஓடக்கூடாது"], 0, "Consistency beats carelessness."),
        ],
    },
    # 7-9: Adventure Stories
    {
        "code": "story_magic_tree",
        "category": "adventure",
        "title_en": "The Magic Tree",
        "title_ta": "மந்திர மரம்",
        "cover_key": "magic_tree",
        "moral_en": "Polite magic words open doors of wonder.",
        "moral_ta": "மரியாதையான சொற்கள் அற்புதக் கதவுகளைத் திறக்கும்.",
        "pages": [
            ("During a walk in Whispering Woods, Dino found a tall shimmering oak tree with a carved sign: 'I am a Magic Tree.'", "காட்டில் நடந்தபோது டைனோ 'நான் ஒரு மந்திர மரம்' என்ற அறிவிப்புடன் இருந்த அழகான மரத்தைப் பார்த்தான்.", "magic_tree"),
            ("Dino tried saying 'Open now!' and 'Hocus Pocus!' Nothing moved in the golden bark.", "டைனோ பல வார்த்தைகள் சொல்லியும் மரத்தின் கதவு திறக்கவில்லை.", "forest_walk"),
            ("Remembering his grandmother's advice, Dino smiled politely and whispered, 'Please open, kind tree!'", "பாட்டியின் அறிவுரையை நினைத்து 'தயவுசெய்து திறக்கவும்' என அன்புடன் கேட்டான்.", "magic_sparkle"),
            ("Creak! A glowing door opened to books, paintbrushes, and warm lantern light! Dino always said 'Thank you!' before stepping home.", "கதவு திறந்து உள்ளே புத்தகங்களும் வண்ணங்களும் ஒளிர்ந்தன. டைனோ 'நன்றி' கூற மறக்கவே இல்லை.", "tree_friends"),
        ],
        "quiz": [
            ("Which words unlocked the Magic Tree?", "மந்திர மரத்தைத் திறந்த சொற்கள் எவை?", ["Please open, kind tree", "Open right now", "Shout loudly"], ["தயவுசெய்து திறக்கவும்", "உடனே திற", "சத்தமாகக் கத்து"], 0, "Saying 'Please' respectfully unlocked it."),
            ("What did Dino find inside the tree?", "மரத்தின் உள்ளே டைனோ என்ன பார்த்தான்?", ["Books and paintbrushes", "Empty cold mud", "Broken bicycles"], ["புத்தகங்களும் ஓவியத் தூரிகைகளும்", "வெறும் மண்", "உடைந்த சைக்கிள்"], 0, "Wonder awaits polite explorers."),
            ("What magic word did Dino say before leaving?", "திரும்பும் முன் டைனோ கூறிய சொல் எது?", ["Thank you", "Goodbye never", "Hurray"], ["நன்றி", "பிரியாவிடை", "வாழ்க"], 0, "'Please' and 'Thank you' spread kindness."),
        ],
    },
    {
        "code": "story_waterfall_map",
        "category": "adventure",
        "title_en": "The Hidden Waterfall Map",
        "title_ta": "மறைந்த நீர்வீழ்ச்சி வரைபடம்",
        "cover_key": "waterfall_map",
        "moral_en": "Curiosity paired with planning creates great adventures.",
        "moral_ta": "ஆர்வமும் திட்டமிடலும் சிறந்த சாகசங்களை உருவாக்கும்.",
        "pages": [
            ("Inside an old library book, Maya and Dino discovered a hand-drawn map showing a crystal waterfall behind Moss Hill.", "ஒரு பழைய புத்தகத்தில் பளிங்கு நீர்வீழ்ச்சிக்கான வரைபடத்தை மாயாவும் டைனோவும் கண்டனர்.", "waterfall_map"),
            ("Before setting out, they packed water flasks, a magnifying glass, and healthy fruit snacks in Dino's purple bag.", "புறப்படுவதற்கு முன் குடிநீர், பூதக்கண்ணாடி மற்றும் பழங்களைப் பையில் எடுத்துக்கொண்டனர்.", "forest_walk"),
            ("Following mossy compass arrows past singing bluebirds, they counted twelve stepping stones across Crystal Brook.", "திசைகாட்டி அம்புகளைப் பின்பற்றி நீலப் பறவைகளின் பாடலுடன் 12 கற்களைத் தாண்டிச் சென்றனர்.", "stone_bridge"),
            ("Behind silver mist stood a glittering waterfall painting rainbows across the leaves. They sketched it proudly!", "பனிமூட்டத்தின் பின்னால் வானவில் வீசும் அழகான நீர்வீழ்ச்சியைப் பார்த்து ஓவியம் வரைந்தனர்.", "rainbow_valley"),
        ],
        "quiz": [
            ("Where did Maya and Dino find the map?", "வரைபடத்தை எங்கே கண்டார்கள்?", ["Inside a library book", "Under a kitchen table", "On top of a bus"], ["நூலகப் புத்தகத்திற்குள்", "மேசையடியில்", "பேருந்து மேல்"], 0, "A dusty library book held the adventure clue."),
            ("How many stepping stones did they cross?", "எத்தனை கற்களைத் தாண்டிச் சென்றனர்?", ["Twelve", "Two", "Fifty"], ["பன்னிரண்டு", "இரண்டு", "ஐம்பது"], 0, "They counted 12 stepping stones."),
            ("What did they do at the waterfall?", "நீர்வீழ்ச்சியருகே என்ன செய்தனர்?", ["Sketched the rainbow scene", "Threw trash in water", "Fell asleep in mud"], ["அதை ஓவியமாக வரைந்தனர்", "குப்பை போட்டனர்", "சேற்றில் தூங்கினர்"], 0, "They preserved the memory with art."),
        ],
    },
    {
        "code": "story_cloud_kite",
        "category": "adventure",
        "title_en": "The Sky Kite Journey",
        "title_ta": "வானக் காற்றாடி பயணம்",
        "cover_key": "sky_kite",
        "moral_en": "Creativity helps dreams soar high.",
        "moral_ta": "படைப்பாற்றல் நம் கனவுகளை வானளாவ உயர்த்தும்.",
        "pages": [
            ("On a breezy Saturday, Ravi and Leo crafted a bright star-shaped kite using bamboo sticks and recycled paper.", "சனிக்கிழமை காற்றில் ரவியும் லியோவும் நட்சத்திர வடிவக் காற்றாடி செய்தனர்.", "sky_kite"),
            ("When the wind lifted their kite above tamarind treetops, birds darted alongside the fluttering ribbons.", "புளியமர உச்சியைத் தாண்டிப் பறந்த காற்றாடியுடன் பறவைகளும் சேர்ந்து பறந்தன.", "bird_free"),
            ("Suddenly a cheeky breeze spun the kite toward an old rooftop. Ravi carefully eased the spool string inch by inch.", "திடீர் காற்றில் காற்றாடி சிக்க இருந்தபோது, ரவி பொறுமையாக நூலைச் சுற்றி மீட்டான்.", "magic_sparkle"),
            ("Together they guided the kite safely down and celebrated with cool lemon juice on the veranda!", "காற்றாடியைப் பத்திரமாக இறக்கி எலுமிச்சை சாறு அருந்தி மகிழ்ந்தனர்.", "rainbow_valley"),
        ],
        "quiz": [
            ("What shape was their handmade kite?", "அவர்கள் செய்த காற்றாடி என்ன வடிவம்?", ["A bright star", "A heavy brick", "A round wheel"], ["நட்சத்திர வடிவம்", "செங்கல்", "சக்கரம்"], 0, "They built a bright star-shaped kite."),
            ("How did Ravi rescue the kite?", "காற்றாடியை ரவி எப்படிப் பத்திரமாக மீட்டான்?", ["Carefully eased the string", "Cut the string right away", "Climbed with closed eyes"], ["பொறுமையாக நூலைச் சுற்றி", "நூலை வெட்டி", "கண் மூடி ஏறி"], 0, "Patience brought the kite home safely."),
            ("What drink did they enjoy afterwards?", "பிறகு என்ன பானம் அருந்தினர்?", ["Cool lemon juice", "Hot chili soup", "Salty seawater"], ["எலுமிச்சை சாறு", "மிளகாய் சூப்", "கடல் நீர்"], 0, "Refreshing lemon juice capped their day."),
        ],
    },
    # 10-12: Friendship Stories
    {
        "code": "story_friends_forever",
        "category": "friendship",
        "title_en": "Friends Forever",
        "title_ta": "என்றென்றும் நண்பர்கள்",
        "cover_key": "tree_friends",
        "moral_en": "True friends encourage each other's unique talents.",
        "moral_ta": "உண்மையான நண்பர்கள் ஒருவரின் தனித்திறமையை ஊக்குவிப்பார்கள்.",
        "pages": [
            ("Chintu Sparrow sang sweet morning melodies, while Pintu Tortoise painted colourful pebbles along the creek.", "சிண்டு குருவி இனிமையாகப் பாடும்; பிண்டு ஆமை கூழாங்கற்களில் வண்ணம் தீட்டும்.", "bird_free"),
            ("One day, big kids teased Tortoise for being shy during the Forest Talent Show.", "காட்டுத் திறமைப் போட்டியில் கூச்ச சுபாவமுள்ள ஆமையை சிலர் கேலி செய்தனர்.", "turtle_race"),
            ("Sparrow flew onto Tortoise's shoulder and sang loudly while displaying Pintu's rainbow painted stones on stage.", "சிண்டு ஆமையின் தோளில் அமர்ந்து பாட, பிண்டு தன் வண்ணக் கற்களை மேடையில் காட்டியது.", "tree_friends"),
            ("Everyone applauded the musical art team! The friends hugged proudly — together they shone brighter.", "இசையும் ஓவியமும் இணைந்த அந்த நட்பை அனைவரும் கைதட்டிப் பாராட்டினர்.", "rainbow_valley"),
        ],
        "quiz": [
            ("What was Pintu Tortoise's special talent?", "பிண்டு ஆமையின் சிறப்புத் திறமை என்ன?", ["Painting colourful pebbles", "Swimming across oceans", "Jumping over clouds"], ["கற்களில் வண்ணம் தீட்டுவது", "கடலில் நீந்துவது", "மேகம் தாண்டுவது"], 0, "Pintu was a wonderful painter."),
            ("How did Sparrow stand up for Pintu?", "ஆமைக்காகக் குருவி என்ன செய்தது?", ["Teamed up on stage to shine together", "Laughed at Pintu", "Flew to another forest"], ["மேடையில் இணைந்து திறமையைக் காட்டியது", "சிரித்தது", "பறந்து போனது"], 0, "Sparrow's song highlighted Pintu's paintings."),
            ("What does 'Friends Forever' show?", "'என்றென்றும் நண்பர்கள்' உணர்த்துவது என்ன?", ["Friends support each other's gifts", "Everyone must do identical art", "Never try talent shows"], ["நண்பர்கள் ஒருவருக்கு ஒருவர் உதவுவார்கள்", "ஒரே மாதிரி செய்ய வேண்டும்", "போட்டியில் பங்கேற்காதே"], 0, "Teamwork turns shyness into confidence."),
        ],
    },
    {
        "code": "story_lost_crayon_box",
        "category": "friendship",
        "title_en": "The Shared Crayon Box",
        "title_ta": "பகிர்ந்த வண்ணப் பெட்டி",
        "cover_key": "crayon_box",
        "moral_en": "Sharing tools doubles the joy of learning.",
        "moral_ta": "பொருட்களைப் பகிர்வது கற்றலின் மகிழ்ச்சியை இரட்டிப்பாக்கும்.",
        "pages": [
            ("In Class 2 Art Hour, Ananya accidentally left her pencil pouch on the kitchen shelf at home.", "இரண்டாம் வகுப்பு ஓவியப் பாடத்தில் அனன்யா தன் வண்ணப் பெட்டியை வீட்டில் மறந்துவிட்டாள்.", "crayon_box"),
            ("Her benchmate Kabir noticed Ananya quietly staring at her blank drawing sheet.", "அவள் வெற்றுத் தாளைப் பார்த்து வருந்துவதை நண்பன் கபீர் கவனித்தான்.", "kind_dino"),
            ("Immediately, Kabir slid his 24-crayon box between their desks. 'Let us paint a joint jungle mural!' he cheered.", "கபீர் தன் வண்ணப் பெட்டியைப் பகிர்ந்து, 'இருவரும் சேர்ந்து காட்டு ஓவியம் வரைவோம்!' என்றான்.", "tree_friends"),
            ("They painted leafy parrots and bright flowers together. Their shared artwork hung on the classroom wall all term!", "இருவரும் இணைந்து வரைந்த அழகிய ஓவியம் வகுப்பறைச் சுவரில் அலங்கரித்தது.", "rainbow_valley"),
        ],
        "quiz": [
            ("Why was Ananya sad in Art Hour?", "அனன்யா ஏன் சோகமாக இருந்தாள்?", ["She forgot her crayon pouch at home", "She spilled water", "Her chair broke"], ["வண்ணப் பெட்டியை வீட்டில் மறந்ததால்", "தண்ணீர் கொட்டியதால்", "நாற்காலி உடைந்ததால்"], 0, "She left her pouch on the kitchen shelf."),
            ("How did Kabir show friendship?", "கபீர் நட்பை எவ்வாறு காட்டினான்?", ["Shared his crayon box happily", "Hid his box away", "Complained to the bus driver"], ["தன் வண்ணப் பெட்டியைப் பகிர்ந்தான்", "மறைத்து வைத்தான்", "புகார் செய்தான்"], 0, "He shared all 24 crayons with a smile."),
            ("Where was their finished artwork placed?", "அவர்கள் வரைந்த ஓவியம் எங்கே வைக்கப்பட்டது?", ["On the classroom wall", "Inside a trash bin", "Under a rug"], ["வகுப்பறைச் சுவரில்", "குப்பைத் தொட்டியில்", "பாயடியில்"], 0, "Their teamwork created something special."),
        ],
    },
    {
        "code": "story_new_student_welcome",
        "category": "friendship",
        "title_en": "Welcome to Dino School",
        "title_ta": "புதிய நண்பனுக்கு வரவேற்பு",
        "cover_key": "kind_dino",
        "moral_en": "A warm welcome makes anyone feel at home.",
        "moral_ta": "அன்பான வரவேற்பு புதியவர்களுக்குப் புது நம்பிக்கை தரும்.",
        "pages": [
            ("Monday morning brought a nervous new student, Meera, to Class 3. Everything looked unfamiliar at first.", "திங்கள் காலை மூன்றாம் வகுப்பிற்குப் புதிய மாணவி மீரா தயக்கத்துடன் வந்தாள்.", "forest_walk"),
            ("During recess, Leo the mascot friend and Arjun walked over with a big welcoming smile.", "இடைவேளையில் அர்ஜுனும் லியோவும் சிரித்த முகத்துடன் மீராவிடம் பேசினர்.", "kind_dino"),
            ("They showed Meera the library corner, the drinking fountain, and invited her to join their word-puzzle team.", "நூலகம், குடிநீர் இடங்களைக் காட்டி சொல் விளையாட்டில் சேர்த்துக் கொண்டனர்.", "tree_friends"),
            ("By afternoon, Meera was laughing brightly and helping spell new English words with her new friends!", "மதியத்திற்குள் மீரா மகிழ்ச்சியுடன் புதிய நண்பர்களுடன் ஆங்கிலச் சொற்களைக் கற்றாள்.", "rainbow_valley"),
        ],
        "quiz": [
            ("How did Meera feel on Monday morning?", "திங்கள் காலை மீரா எப்படி உணர்ந்தாள்?", ["Nervous in a new school", "Angry at rain", "Sleepy from winter"], ["புதிய பள்ளியில் தயக்கமாக இருந்தாள்", "கோபமாக இருந்தாள்", "தூக்கமாக இருந்தாள்"], 0, "New environments feel shy until someone greets you."),
            ("Who welcomed Meera at recess?", "மீராவை யார் வரவேற்றார்கள்?", ["Arjun and Leo", "Only the clock", "Nobody"], ["அர்ஜுனும் லியோவும்", "கடிகாரம்", "யாரும் இல்லை"], 0, "A friendly hello turns strangers into classmates."),
            ("What helped Meera smile by afternoon?", "மதியம் மீரா சிரிக்கக் காரணம் என்ன?", ["Warm welcome and word games", "Loud sirens", "Extra homework"], ["அன்பான வரவேற்பும் விளையாட்டும்", "அலாரம்", "கூடுதல் பாடம்"], 0, "Inclusion builds happy classrooms."),
        ],
    },
    # 13-15: Bedtime Stories
    {
        "code": "story_sleepy_moon",
        "category": "bedtime",
        "title_en": "The Sleepy Silver Moon",
        "title_ta": "தூங்கும் வெள்ளி நிலா",
        "cover_key": "sleepy_moon",
        "moral_en": "Restful sleep refreshes our minds for tomorrow.",
        "moral_ta": "நல்ல உறக்கம் நாளைப் புது ஆற்றலோடு எழ உதவும்.",
        "pages": [
            ("As purple twilight draped over Coconut Grove, golden fireflies softly switched on their tiny meadow lanterns.", "மாலைப் பொழுதில் மின்மினிப் பூச்சிகள் தோட்டத்தில் ஒளி விளக்குகளை ஏற்றின.", "sleepy_moon"),
            ("Baby Dino tucked his toys neatly away, brushed his teeth cleanly, and climbed beneath his cozy star quilt.", "குட்டி டைனோ பொம்மைகளை அடுக்கி, பல் துலக்கி, நட்சத்திரப் போர்வையைப் போர்த்திக்கொண்டான்.", "bedtime_dino"),
            ("Silver Moon peeked gently through the window, singing lullabies with the swaying coconut leaves.", "வெள்ளி நிலவு ஜன்னல் வழியே எட்டிப் பார்த்து இனிமையான தாலாட்டுப் பாடியது.", "sleepy_moon"),
            ("Baby Dino closed his eyes peacefully, dreaming of gentle rainbows and tomorrow's adventures.", "குட்டி டைனோ அமைதியாகக் கண்மூடி இனிய கனவுகளுடன் தூங்கினான்.", "rainbow_valley"),
        ],
        "quiz": [
            ("What did Baby Dino do before getting into bed?", "படுக்கச் செல்லும் முன் டைனோ என்ன செய்தான்?", ["Tucked toys away and brushed teeth", "Ate sticky candy", "Turned on loud drums"], ["பொம்மைகளை அடுக்கி பல் துலக்கினான்", "மிட்டாய் சாப்பிட்டான்", "மேளம் அடித்தான்"], 0, "A calm bedtime routine invites deep sleep."),
            ("Who sang a soft lullaby near the window?", "ஜன்னல் அருகே மென்மையாகப் பாடியது யார்?", ["Silver Moon", "Traffic horn", "Thunder"], ["வெள்ளி நிலா", "வாகன ஒலி", "இடி"], 0, "Moonlight brings tranquil bedtime magic."),
            ("Why is restful sleep helpful?", "நல்ல தூக்கம் ஏன் அவசியம்?", ["It refreshes energy for tomorrow", "It shrinks books", "It hides stars"], ["நாளைய ஆற்றலைத் தருவதால்", "புத்தகம் சிறியதாகும்", "நட்சத்திரம் மறையும்"], 0, "Good sleep keeps minds bright and cheerful."),
        ],
    },
    {
        "code": "story_star_lantern",
        "category": "bedtime",
        "title_en": "Lina's Starlight Blanket",
        "title_ta": "லீனாவின் நட்சத்திரப் போர்வை",
        "cover_key": "sleepy_moon",
        "moral_en": "Gratitude before sleep makes every night peaceful.",
        "moral_ta": "தூங்கும் முன் நன்றி நினைப்பது மனத்திற்கு அமைதி தரும்.",
        "pages": [
            ("Every evening, little owl Lina counted three happy moments from her day before going to sleep.", "சிறிய ஆந்தை லீனா தினமும் தூங்கும் முன் மூன்று மகிழ்ச்சியான நிகழ்வுகளை எண்ணிப் பார்க்கும்.", "bird_free"),
            ("First she thanked the warm sunshine for drying morning dew. Second she remembered sharing berries with Robin.", "முதலில் சூரிய ஒளிக்கு நன்றி சொன்னாள்; அடுத்து நண்பனுக்குப் பழம் பகிர்ந்ததை நினைத்தாள்.", "forest_walk"),
            ("Third she felt thankful for learning two new English words cleanly in class today.", "மூன்றாவதாக, இன்று வகுப்பில் கற்ற புதிய ஆங்கிலச் சொற்களுக்காக மகிழ்ந்தாள்.", "book"),
            ("Wrapped in peace, Lina drifted softly into sweet dreams beneath twinkling stars.", "அமைதியான மனதுடன் நட்சத்திர ஒளியில் லீனா ஆழ்ந்த உறக்கத்தில் ஆழ்ந்தாள்.", "sleepy_moon"),
        ],
        "quiz": [
            ("What habit did Lina practice every night?", "லீனா தினமும் இரவு செய்த நல்ல பழக்கம் எது?", ["Counting three happy moments", "Jumping on pillows", "Drinking cold soda"], ["மூன்று மகிழ்ச்சியான நிகழ்வுகளை நினைத்தல்", "தலையணையில் குதித்தல்", "சோடா குடித்தல்"], 0, "Practicing gratitude calms the mind."),
            ("What was Lina grateful for learning?", "லீனா கற்றதற்காக நன்றி சொன்னது எது?", ["Two new English words", "A video password", "Loud shouting"], ["இரண்டு புதிய ஆங்கிலச் சொற்கள்", "கடவுச்சொல்", "சத்தமிடுதல்"], 0, "Daily learning brings joy."),
            ("How did gratitude help Lina sleep?", "நன்றியுணர்வு லீனாவுக்கு எப்படி உதவியது?", ["It gave peaceful sweet dreams", "It kept her awake", "It scared the moon"], ["அமைதியான தூக்கத்தைத் தந்தது", "விழித்திருக்க வைத்தது", "நிலாவைப் பயமுறுத்தியது"], 0, "A thankful heart sleeps peacefully."),
        ],
    },
    {
        "code": "story_dream_train",
        "category": "bedtime",
        "title_en": "The Pajama Cloud Train",
        "title_ta": "மேகப் புகைவண்டி கனவு",
        "cover_key": "bedtime_dino",
        "moral_en": "Imagination paints magical adventures while we rest.",
        "moral_ta": "கற்பனைத் திறன் இரவு நேரத்தை அழகான கனவுலகமாக மாற்றும்.",
        "pages": [
            ("Choo-choo went the soft silver cloud train inside Aarav's gentle bedtime story.", "ஆரவின் இரவுக் கதையில் மெல்லிய மேகப் புகைவண்டி சத்தமின்றிப் புறப்பட்டது.", "sky_kite"),
            ("Each pillow carriage carried friendly teddy bears, storybooks, and twinkling paper moons.", "ஒவ்வொரு பெட்டியிலும் டெடி கரடிகள், கதைப் புத்தகங்கள் மற்றும் காகித நிலாக்கள் இருந்தன.", "bedtime_dino"),
            ("When the train stopped at Lavender Station, Dino waved a star wand whispering 'Sweet dreams!'", "நிலையத்தில் நின்றபோது டைனோ நட்சத்திரக் கோலை அசைத்து இனிய கனவுகள் என்றான்.", "magic_sparkle"),
            ("With a soft yawn, the train glided cleanly into morning sunlight waiting outside.", "காலை சூரிய ஒளி வரும் வரை புகைவண்டி அமைதியாகக் கனவுலகில் பயணித்தது.", "sleepy_moon"),
        ],
        "quiz": [
            ("Who rode in the pillow carriages?", "மேகப் புகைவண்டியில் யார் பயணம் செய்தார்கள்?", ["Teddy bears and storybooks", "Noisy motorcycles", "Heavy boulders"], ["டெடி கரடிகளும் புத்தகங்களும்", "பைக்", "பெரிய கற்கள்"], 0, "Cozy companions filled the dream train."),
            ("What did Dino whisper at Lavender Station?", "டைனோ என்ன வாழ்த்தினான்?", ["Sweet dreams!", "Wake up now!", "Run faster!"], ["இனிய கனவுகள்!", "உடனே எழு!", "வேகமாக ஓடு!"], 0, "Bedtime wishes invite calm rest."),
            ("When did the dream train finish its ride?", "கனவுப் பயணம் எப்போது முடிந்தது?", ["At morning sunlight", "Before dinner", "At noon"], ["காலை சூரிய ஒளியில்", "இரவு உணவிற்கு முன்", "மதியம்"], 0, "Rest carries safely through morning."),
        ],
    },
    # 16-18: Good Habits
    {
        "code": "story_clean_hands",
        "category": "habits",
        "title_en": "Clean Hands, Happy Dino",
        "title_ta": "சுத்தமான கைகள், மகிழ்ச்சி டைனோ",
        "cover_key": "clean_habits",
        "moral_en": "Washing hands with soap keeps germs away and bodies strong.",
        "moral_ta": "சோப்பு போட்டு கை கழுவுவது நம்மை நோயின்றி ஆரோக்கியமாக வைத்திருக்கும்.",
        "pages": [
            ("Before lunch, Dino ran straight from playing in mud toward the delicious mango bowl.", "மதிய உணவிற்கு முன் சேற்றில் விளையாடிய டைனோ நேராக மாம்பழத்தை எடுக்கச் சென்றான்.", "forest_walk"),
            ("'Wait a second, Dino!' smiled Mom. 'Tiny invisible germs love dusty paws. Soap bubbles wash them clean!'", "அம்மா சிரித்துக்கொண்டே 'கண்களுக்குத் தெரியாத கிருமிகளைச் சோப்பு நுரை விரட்டும்!' என்றார்.", "clean_habits"),
            ("Dino hummed the Happy Tune for twenty seconds while scrubbing palms, fingers, and nails in foamy water.", "டைனோ 20 வினாடிகள் பாடல் பாடிக்கொண்டே கை, விரல் நகங்களைச் சுத்தமாகக் கழுவினான்.", "river_brook"),
            ("His hands sparkled fresh and clean! Lunch tasted twice as good knowing he stayed healthy.", "பளபளக்கும் சுத்தமான கைகளுடன் ஆரோக்கியமாக மதிய உணவு உண்டான்.", "kind_dino"),
        ],
        "quiz": [
            ("Why should we wash hands before eating?", "சாப்பிடும் முன் கை கழுவ வேண்டியதன் காரணம் என்ன?", ["Soap removes invisible germs", "Water makes food salty", "Mud tastes sweet"], ["சோப்பு கண்ணுக்குத் தெரியாத கிருமிகளை நீக்கும்", "உணவு உப்பாகும்", "சேறு இனிக்கும்"], 0, "Clean hands prevent illness."),
            ("How long did Dino wash with soap bubbles?", "டைனோ எவ்வளவு நேரம் கை கழுவினான்?", ["Twenty seconds while humming", "One quick tap", "Zero seconds"], ["பாடல் பாடி 20 வினாடிகள்", "ஒரு நொடி", "இல்லை"], 0, "Thorough 20-second washing cleans properly."),
            ("What healthy habit did Dino build?", "டைனோ வளர்த்துக்கொண்ட நல்ல பழக்கம் எது?", ["Always wash hands before meals", "Skip breakfast", "Play indoors forever"], ["உணவிற்கு முன் எப்போதும் கை கழுவுதல்", "காலை உணவு தவிர்த்தல்", "விளையாடாமல் இருத்தல்"], 0, "Clean habits build healthy kids."),
        ],
    },
    {
        "code": "story_save_water",
        "category": "habits",
        "title_en": "Every Drop Counts",
        "title_ta": "ஒவ்வொரு துளி நீரும் மதிப்புமிக்கது",
        "cover_key": "river_brook",
        "moral_en": "Closing taps tightly saves precious water for earth.",
        "moral_ta": "குழாய்களை முறையாக மூடி நீரைச் சேமிப்பது பூமியைப் பாதுகாக்கும்.",
        "pages": [
            ("Drip... drip... sounded the garden tap after someone hurried indoors without turning it fully off.", "தோட்டக் குழாய் சரியாக மூடப்படாததால் சொட்டு சொட்டாக நீர் வீணானது.", "river_brook"),
            ("Meenu spotted the puddle beneath the jasmine bush and gently twisted the tap until every drop stopped.", "மல்லிகைச் செடியருகே நீர் வீணாவதைக் கண்ட மீனு குழாயை இறுக்கமாக மூடினாள்.", "clean_habits"),
            ("She also placed a small tray to water thirsty sparrows with the cool water already inside her watering can.", "தன்னிடமிருந்த நீரில் தாகத்துடன் இருந்த குருவிகளுக்கும் சிறிய பாத்திரத்தில் நீர் வைத்தாள்.", "bird_free"),
            ("The garden bloomed joyfully because Meenu cared for every single drop of nature's gift.", "நீரைச் சேமித்ததால் தோட்டம் பூத்து குலுங்கியது.", "rainbow_valley"),
        ],
        "quiz": [
            ("What sound did Meenu notice in the garden?", "தோட்டத்தில் மீனு என்ன சத்தம் கேட்டாள்?", ["Drip drip from an open tap", "A train whistle", "A trumpet"], ["குழாயிலிருந்து நீர் சொட்டும் சத்தம்", "ரயில் விசில்", "ஊதல்"], 0, "A dripping tap wastes litres daily."),
            ("How did Meenu help both plants and birds?", "செடிகளுக்கும் பறவைகளுக்கும் மீனு எப்படி உதவினாள்?", ["Closed the tap and gave sparrows water", "Broke the hose", "Poured sand in pots"], ["குழாயை மூடி குருவிகளுக்கு நீர் வைத்தாள்", "குழாயை உடைத்தாள்", "மணல் கொட்டினாள்"], 0, "Careful use helps all creatures."),
            ("What habit should we follow daily?", "தினமும் நாம் கடைப்பிடிக்க வேண்டிய பழக்கம் எது?", ["Close water taps tightly after use", "Leave showers running", "Waste drinking water"], ["பயன்பாட்டிற்குப் பின் குழாயை நன்கு மூட வேண்டும்", "திறந்து விட வேண்டும்", "வீணடிக்க வேண்டும்"], 0, "Saving water protects our planet."),
        ],
    },
    {
        "code": "story_tidy_desk",
        "category": "habits",
        "title_en": "The Neat Backpack Secret",
        "title_ta": "ஒழுங்கான பள்ளிப் பையின் ரகசியம்",
        "cover_key": "crayon_box",
        "moral_en": "Keeping things tidy saves time and keeps minds calm.",
        "moral_ta": "பொருட்களை ஒழுங்காக வைத்தால் நேரமும் சேமிக்கப்படும், மனமும் அமைதியாகும்.",
        "pages": [
            ("Every Monday morning, Sam used to search frantically under beds for his missing ruler and blue notebook.", "ஒவ்வொரு திங்கட்கிழமையும் சாம் அளவுகோலையும் நோட்டுப் புத்தகத்தையும் தேடித் தவிப்பான்.", "book"),
            ("Dino showed him a clever trick: five minutes of 'Put-Away Time' every evening after homework!", "தினமும் மாலை 5 நிமிடம் பொருட்களை அடுக்கும் பழக்கத்தை டைனோ சொல்லிக் கொடுத்தான்.", "kind_dino"),
            ("Notebooks stood neatly upright, crayons sat inside their case, and shoes waited beside the front door.", "புத்தகங்கள் நேராகவும், பென்சில்கள் பெட்டியிலும், காலணிகள் வாசலிலும் அழகாக இருந்தன.", "crayon_box"),
            ("Next morning, Sam strolled happily to the school bus with zero hurry and a big relaxed smile!", "மறுநாள் சாம் அவசரமே இல்லாமல் சிரிப்புடன் பள்ளிப் பேருந்திற்குச் சென்றான்.", "rainbow_valley"),
        ],
        "quiz": [
            ("What problem did Sam face before?", "முன்பு சாம் என்ன சிக்கலைச் சந்தித்தான்?", ["Lost ruler and notebook every morning", "No breakfast juice", "Too tall shoes"], ["புத்தகங்களைத் தேடித் தவித்தான்", "பழச்சாறு இல்லை", "பெரிய காலணி"], 0, "Messy desks hide study tools."),
            ("What five-minute habit solved it?", "எந்த 5 நிமிடப் பழக்கம் உதவியது?", ["Evening Put-Away Time", "Hiding books under rugs", "Throwing pens outdoors"], ["மாலை நேர ஒழுங்குபடுத்தும் நேரம்", "மறைத்து வைத்தல்", "பேனாவை வீசுதல்"], 0, "Tidiness before bed simplifies mornings."),
            ("How did Sam feel the next morning?", "மறுநாள் காலை சாம் எப்படி உணர்ந்தான்?", ["Happy and relaxed", "Late and confused", "Sleepy"], ["மகிழ்ச்சியாகவும் நிம்மதியாகவும்", "தாமதமாக", "சோர்வாக"], 0, "Organized habits reduce stress."),
        ],
    },
    # 19-21: Educational Stories
    {
        "code": "story_water_cycle",
        "category": "educational",
        "title_en": "The Little Raindrop's Journey",
        "title_ta": "மழைத்துளியின் பயணம்",
        "cover_key": "waterfall_map",
        "moral_en": "Nature recycles water cleanly through the water cycle.",
        "moral_ta": "இயற்கை நீர்ச்சுழற்சி மூலம் நமக்குத் தூய மழையை மீண்டும் தருகிறது.",
        "pages": [
            ("Pip was a sparkling droplet resting on the calm blue ocean under the warm morning sun.", "சூரிய வெப்பத்தில் கடலில் இருந்த சிறிய நீர்த்துளி நீராவியாக மேலே உயரத் தொடங்கியது.", "river_brook"),
            ("Warm sunlight lifted Pip upward as invisible water vapor! Cool high winds turned vapor into a fluffy white cloud.", "உயரே குளிர்ந்த காற்றில் நீர்த்துளிகள் சேர்ந்து மென்மையான வெண் மேகமாக மாறின.", "sky_kite"),
            ("Soon hundreds of droplets huddled together until the cloud grew heavy. Down splashed joyful raindrops onto thirsty paddy fields!", "மேகம் கனமானதும் பசுமை வயல்களில் இனிய மழையாகப் பொழிந்தது.", "waterfall_map"),
            ("Rivers carried Pip happily home to the sea again, ready to start the amazing water cycle once more!", "ஆறுகள் வழியே நீர்த்துளி மீண்டும் கடலுக்குத் திரும்பி சுழற்சியைத் தொடர்ந்தது.", "rainbow_valley"),
        ],
        "quiz": [
            ("What turns ocean water into rising vapor?", "கடல் நீரை நீராவியாக மேலே அனுப்புவது எது?", ["Warm sunlight", "Dark snow", "Heavy rocks"], ["சூரிய வெப்பம்", "பனி", "கற்கள்"], 0, "Evaporation starts with sun heat."),
            ("What do tiny cooled droplets form high in the sky?", "குளிர்ந்த நீர்த்துளிகள் வானில் எதை உருவாக்குகின்றன?", ["Fluffy clouds", "Brick houses", "Sand castles"], ["மேகங்கள்", "செங்கல் வீடுகள்", "மணல் கோட்டை"], 0, "Condensation creates clouds."),
            ("What happens when clouds grow too heavy?", "மேகங்கள் கனமாகும்போது என்ன நிகழ்கிறது?", ["Raindrops fall to earth", "Clouds turn into trees", "The ocean freezes"], ["மழை பொழிகிறது", "மரமாகும்", "கடல் உறைகிறது"], 0, "Precipitation waters farms and rivers."),
        ],
    },
    {
        "code": "story_tiny_seed",
        "category": "educational",
        "title_en": "How a Tiny Seed Grows",
        "title_ta": "சிறிய விதை வளரும் கதை",
        "cover_key": "magic_tree",
        "moral_en": "Soil, water, air, and sunlight help seeds become leafy trees.",
        "moral_ta": "மண், நீர், காற்று மற்றும் சூரிய ஒளி ஆகியவை விதையை மரமாக வளர்க்கின்றன.",
        "pages": [
            ("Inside soft damp garden soil slept a tiny brown seed no bigger than a fingernail.", "ஈரமான தோட்ட மண்ணில் நகமளவே உள்ள சிறிய விதை உறங்கிக்கொண்டிருந்தது.", "forest_walk"),
            ("After spring rain soaked the soil, the seed cracked open gently. First, little white roots reached downward to drink.", "மழை பெய்ததும் விதை வெடித்து முதலில் வேர்கள் கீழ்நோக்கி நீரை உறிஞ்சின.", "clean_habits"),
            ("Next, a brave green stem pushed upward toward warm golden sunlight, unfolding two fresh baby leaves.", "அடுத்ததாகப் பச்சைத் தண்டு சூரிய ஒளியை நோக்கி வளர்ந்து இரு இலைகளை விரித்தது.", "magic_tree"),
            ("Month after month, with water, clean air, and sun, the tiny seed stood tall offering cool shade and flowers!", "மாதங்கள் செல்ல செல்ல அந்தச் சிறிய விதை நிழலும் பூக்களும் தரும் உயர்ந்த மரமானது.", "tree_friends"),
        ],
        "quiz": [
            ("Which part of the seed grows downward first?", "விதையிலிருந்து முதலில் கீழ்நோக்கி வளரும் பகுதி எது?", ["Roots", "Flowers", "Fruits"], ["வேர்கள்", "மலர்கள்", "பழங்கள்"], 0, "Roots anchor the plant and absorb water."),
            ("What reaches upward toward the sun?", "சூரிய ஒளியை நோக்கி மேல்நோக்கி வளர்வது எது?", ["The green stem and leaves", "A stone", "Dry pebbles"], ["தண்டும் இலைகளும்", "கல்", "கூழாங்கல்"], 0, "Leaves capture sunlight to make food."),
            ("What four things help plants grow strong?", "செடி வளர உதவும் நான்கு முக்கிய காரணிகள் எவை?", ["Soil, water, air, and sunlight", "Paint, glue, plastic, chalk", "Music only"], ["மண், நீர், காற்று, சூரிய ஒளி", "பசை, பிளாஸ்டிக்", "இசை மட்டும்"], 0, "Healthy growth needs natural nourishment."),
        ],
    },
    {
        "code": "story_solar_friends",
        "category": "educational",
        "title_en": "Planets Around the Sun",
        "title_ta": "சூரிய குடும்பக் கோள்கள்",
        "cover_key": "sky_kite",
        "moral_en": "Our Earth is a special home orbiting a warm shining star.",
        "moral_ta": "நம் பூமி சூரியனைச் சுற்றி வரும் தனித்துவமான அழகிய கோளாகும்.",
        "pages": [
            ("Looking through a telescope at dusk, Dino saw our glowing Sun shining like a giant golden lantern in space.", "மாலை தொலைநோக்கியில் டைனோ விண்வெளியில் ஒளிரும் பிரம்மாண்ட சூரியனைக் கண்டான்.", "sleepy_moon"),
            ("Around the Sun danced eight planets: speedy Mercury, bright Venus, blue Earth with oceans, and rusty red Mars.", "சூரியனைச் சுற்றி புதன், வெள்ளி, நீலப் பூமி, செவ்வாய் ஆகிய கோள்கள் சுழல்கின்றன.", "sky_kite"),
            ("Further out twirled giant Jupiter, ringed Saturn wearing icy hoops, pale teal Uranus, and deep blue Neptune.", "வெளியில் வியாழன், வளையம் அணிந்த சனி, யுரேனஸ், நெப்டியூன் ஆகிய கோள்கள் உள்ளன.", "magic_sparkle"),
            ("Dino waved proudly at our blue-green Earth — the only home full of trees, air, water, and life!", "மரங்களும் நீரும் உயிர்களும் நிறைந்த நம் அழகிய பூமியைப் பார்த்து டைனோ மகிழ்ந்தான்.", "rainbow_valley"),
        ],
        "quiz": [
            ("What star sits at the center of our solar system?", "சூரிய குடும்பத்தின் மையத்தில் உள்ள விண்மீன் எது?", ["The Sun", "The Moon", "Mars"], ["சூரியன்", "நிலவு", "செவ்வாய்"], 0, "All planets orbit around the Sun."),
            ("Which planet is famous for its icy bright rings?", "வளையங்களுக்குப் புகழ்பெற்ற கோள் எது?", ["Saturn", "Mercury", "Mars"], ["சனி", "புதன்", "செவ்வாய்"], 0, "Saturn has dazzling rings around it."),
            ("Which planet has trees, oceans, and life?", "உயிரினங்களும் கடல்களும் மரங்களும் உள்ள கோள் எது?", ["Planet Earth", "Venus", "Neptune"], ["பூமி", "வெள்ளி", "நெப்டியூன்"], 0, "Earth sustains life cleanly."),
        ],
    },
]

# 22 original / public-domain friendly timed rhymes across Alphabet, Numbers, Colours, Animals, Nature, Good Habits (EN + TA)
RHYMES_CATALOG: list[dict[str, Any]] = [
    # English Rhymes (14)
    ("rhyme_abc_song", "alphabet", "en", "A B C Alphabet Song", "A B C எழுத்துப் பாடல்", "abc_song", "abc", [
        ("A B C D E F G,", 0.0, 3.2),
        ("H I J K L M N O P,", 3.2, 6.4),
        ("Q R S and T U V,", 6.4, 9.6),
        ("W X, Y and Z!", 9.6, 12.8),
        ("Now I know my A B C,", 12.8, 16.0),
        ("Next time won't you sing with me?", 16.0, 19.8),
        ("Smile and clap for A to Z,", 19.8, 23.0),
        ("Learning words with Dino glee!", 23.0, 26.8),
    ]),
    ("rhyme_phonics_hop", "alphabet", "en", "Phonics Hop Song", "ஒலியியல் பாடல்", "phonics_song", "bounce", [
        ("A says /a/ like Apple red,", 0.0, 3.5),
        ("B says /b/ bounce Ball ahead!", 3.5, 7.0),
        ("C says /c/ for Cat so sweet,", 7.0, 10.5),
        ("D says /d/ for Dino's feet!", 10.5, 14.0),
        ("E for Elephant, F for Fish,", 14.0, 17.5),
        ("Sound each letter just as you wish!", 17.5, 21.0),
        ("Singing phonics bright and clear,", 21.0, 24.5),
        ("Reading magic starts right here!", 24.5, 28.0),
    ]),
    ("rhyme_vowel_cheer", "alphabet", "en", "A E I O U Vowels", "உயிர் எழுத்துப் பாடல்", "vowels_song", "abc", [
        ("Five bright letters lead the band,", 0.0, 3.6),
        ("Vowels join every word so grand!", 3.6, 7.2),
        ("A - E - I - O - U we sing,", 7.2, 10.8),
        ("Hear the happy echoes ring!", 10.8, 14.4),
        ("Cat has A, and Pen has E,", 14.4, 18.0),
        ("Pig has I, as you can see,", 18.0, 21.6),
        ("Dog has O, and Sun has U,", 21.6, 25.0),
    ]),
    ("rhyme_one_two_buckle", "numbers", "en", "One Two Count With Dino", "ஒன்று இரண்டு எண்ணிக்கை", "counting_song", "march", [
        ("One, two, lace your bright green shoe,", 0.0, 3.5),
        ("Three, four, open the jungle door!", 3.5, 7.0),
        ("Five, six, pick up tiny sticks,", 7.0, 10.5),
        ("Seven, eight, line them nice and straight!", 10.5, 14.0),
        ("Nine, ten, count it all again!", 14.0, 17.5),
        ("Ten cheerful dinos marching tall,", 17.5, 21.0),
        ("Counting numbers helps us all!", 21.0, 25.0),
    ]),
    ("rhyme_ten_little_dinos", "numbers", "en", "Ten Little Dinosaurs", "பத்து குட்டி டைனோசர்கள்", "ten_dinos", "bounce", [
        ("One little, two little, three little dinos,", 0.0, 3.8),
        ("Four little, five little, six little dinos,", 3.8, 7.6),
        ("Seven little, eight little, nine little dinos,", 7.6, 11.4),
        ("Ten happy dinosaurs dancing in a row!", 11.4, 15.4),
        ("Jump up high and count right back,", 15.4, 19.0),
        ("Ten to one along the sunny track!", 19.0, 23.0),
    ]),
    ("rhyme_rainbow_colours", "colours", "en", "Rainbow Colours Everywhere", "வானவில் வண்ணப் பாடல்", "rainbow_colours", "abc", [
        ("Red like apples crisp and sweet,", 0.0, 3.5),
        ("Orange pumpkins at our feet!", 3.5, 7.0),
        ("Yellow sunbeams warm and bright,", 7.0, 10.5),
        ("Green like forests full of light!", 10.5, 14.0),
        ("Blue above the ocean wide,", 14.0, 17.5),
        ("Purple flowers side by side!", 17.5, 21.0),
        ("All together make the bow,", 21.0, 24.5),
        ("Paint your happy world below!", 24.5, 28.0),
    ]),
    ("rhyme_paintbox_song", "colours", "en", "Sunny Paintbox Beat", "வண்ணப் பெட்டிப் பாடல்", "paintbox", "bounce", [
        ("Dip the brush in sunshine gold,", 0.0, 3.8),
        ("Watch each pretty hue unfold!", 3.8, 7.6),
        ("Pink flamingos, white soft clouds,", 7.6, 11.4),
        ("Skies of cobalt, grassy mounds!", 11.4, 15.2),
        ("Mix red and yellow to get orange glow,", 15.2, 19.0),
        ("Blue and yellow make green trees grow!", 19.0, 23.0),
    ]),
    ("rhyme_jungle_animals", "animals", "en", "Jungle Friends Parade", "காட்டு நண்பர்கள் பாடல்", "animals_song", "march", [
        ("Lions roar with golden manes,", 0.0, 3.6),
        ("Elephants trumpeting down the lanes!", 3.6, 7.2),
        ("Monkeys swinging vine to tree,", 7.2, 10.8),
        ("Hummingbirds zipping happily!", 10.8, 14.4),
        ("Turtles paddling down the creek,", 14.4, 18.0),
        ("Join the parade at DinoSpeak!", 18.0, 22.0),
    ]),
    ("rhyme_baa_black_sheep", "animals", "en", "Baa Baa Gentle Sheep", "வெள்ளை ஆட்டுக்குட்டி", "sheep_song", "abc", [
        ("Baa, baa, fluffy sheep, have you any wool?", 0.0, 4.2),
        ("Yes sir, yes sir, three bags full!", 4.2, 8.2),
        ("One for a sweater soft and neat,", 8.2, 12.2),
        ("One for warm socks on chilly feet,", 12.2, 16.2),
        ("And one for our little friend down the lane,", 16.2, 20.4),
        ("Sharing keeps kindness warm in rain!", 20.4, 24.6),
    ]),
    ("rhyme_twinkle_stars", "nature", "en", "Twinkle Twinkle Little Star", "மின்னும் நட்சத்திரப் பாடல்", "twinkle_star", "abc", [
        ("Twinkle, twinkle, little star,", 0.0, 3.6),
        ("How I wonder what you are!", 3.6, 7.2),
        ("Up above the world so high,", 7.2, 10.8),
        ("Like a diamond in the sky!", 10.8, 14.4),
        ("When the evening breeze blows sweet,", 14.4, 18.0),
        ("Stars shine down where dreams all meet.", 18.0, 22.0),
    ]),
    ("rhyme_rain_song", "nature", "en", "Pitter Patter Raindrops", "மழைத்துளிப் பாடல்", "rain_song", "bounce", [
        ("Pitter patter raindrops fall,", 0.0, 3.6),
        ("Dancing gently one and all!", 3.6, 7.2),
        ("Drinking deep, the thirsty trees,", 7.2, 10.8),
        ("Wave green leaves in cooling breeze!", 10.8, 14.4),
        ("Frogs sing ribbit by the pond,", 14.4, 18.0),
        ("Soon a rainbow shines beyond!", 18.0, 22.0),
    ]),
    ("rhyme_brush_teeth", "habits", "en", "Brush Brush Every Day", "பல் துலக்கும் பாடல்", "habits_song", "march", [
        ("Morning wakes with sunlit beam,", 0.0, 3.5),
        ("Brush those teeth so white and clean!", 3.5, 7.0),
        ("Up and down and round and round,", 7.0, 10.5),
        ("Hear the happy brushing sound!", 10.5, 14.0),
        ("Rinse with water, smile so wide,", 14.0, 17.5),
        ("Healthy habits glow with pride!", 17.5, 21.0),
    ]),
    ("rhyme_wash_hands", "habits", "en", "Soap Bubbles Wash Song", "கை கழுவும் பாடல்", "wash_hands", "bounce", [
        ("Rub your palms and scrub each thumb,", 0.0, 3.5),
        ("Wash the germs away, hum hum!", 3.5, 7.0),
        ("Between the fingers twist and spin,", 7.0, 10.5),
        ("Make those sparkling hands grin!", 10.5, 14.0),
        ("Count to twenty, rinse clean clear,", 14.0, 17.5),
        ("Fresh and healthy all through the year!", 17.5, 21.0),
    ]),
    ("rhyme_thank_you_song", "habits", "en", "Magic Polite Words", "நல்ல பண்புப் பாடல்", "polite_song", "abc", [
        ("Say 'Please' when asking for a hand,", 0.0, 3.8),
        ("It sounds so kind across the land!", 3.8, 7.6),
        ("Say 'Thank you!' with a joyful smile,", 7.6, 11.4),
        ("Warm polite words go a mile!", 11.4, 15.2),
        ("Excuse me softly when we pass,", 15.2, 19.0),
        ("Kindness shines in every class!", 19.0, 23.0),
    ]),
    # Tamil Rhymes (8)
    ("rhyme_tamil_uyir", "alphabet", "ta", "தமிழ் உயிர் எழுத்துப் பாடல்", "தமிழ் உயிர் எழுத்துப் பாடல்", "abc_song", "pentatonic", [
        ("அ - அம்மா என்றழைப்போம் அன்புடன்,", 0.0, 4.0),
        ("ஆ - ஆடு துள்ளி ஓடும் புல்லுடன்!", 4.0, 8.0),
        ("இ - இலை பச்சையாக மின்னுதே,", 8.0, 12.0),
        ("ஈ - ஈசல் சிறகு விரித்துப் பறக்குதே!", 12.0, 16.0),
        ("உ, ஊ, எ, ஏ சேர்த்துப் பாடுவோம்,", 16.0, 20.0),
        ("தமிழ் மொழியின் இனிமை காணுவோம்!", 20.0, 24.5),
    ]),
    ("rhyme_tamil_numbers", "numbers", "ta", "ஒன்று முதல் பத்து பாடல்", "ஒன்று முதல் பத்து பாடல்", "counting_song", "pentatonic", [
        ("ஒன்று - வானில் ஒரு சூரியன்,", 0.0, 3.8),
        ("இரண்டு - நம் கண்கள் இரண்டு!", 3.8, 7.6),
        ("மூன்று - அழகிய வண்ணக் கொடி,", 7.6, 11.4),
        ("நான்கு - நாற்காலிக் கால்கள் நான்கு!", 11.4, 15.2),
        ("ஐந்து முதல் பத்து வரை எண்ணுவோம்,", 15.2, 19.0),
        ("கணக்கை விளையாட்டாய் கற்போம்!", 19.0, 23.5),
    ]),
    ("rhyme_tamil_colours", "colours", "ta", "வானவில் வண்ணத் தமிழ் பாடல்", "வானவில் வண்ணத் தமிழ் பாடல்", "rainbow_colours", "pentatonic", [
        ("சிவப்பு ரோஜா பூத்துச் சிரிக்குதே,", 0.0, 4.0),
        ("மஞ்சள் சூரியன் ஒளி வீசுதே!", 4.0, 8.0),
        ("பச்சை மரங்கள் காற்றில் ஆடுதே,", 8.0, 12.0),
        ("நீலக் கடல் அலை பாடுதே!", 12.0, 16.0),
        ("ஏழு வண்ணம் சேர்ந்து வானவில்,", 16.0, 20.0),
        ("அழகு சேர்க்கும் இந்தப் பூமியில்!", 20.0, 24.0),
    ]),
    ("rhyme_tamil_elephant", "animals", "ta", "குட்டி யானைப் பாடல்", "குட்டி யானைப் பாடல்", "animals_song", "march", [
        ("தோப்பிலே நடந்து வரும் குட்டி யானை,", 0.0, 4.2),
        ("நீண்ட தும்பிக்கையால் தூக்கும் வாழைத் தோகை!", 4.2, 8.4),
        ("டம் டம் என அடி வைத்து ஆடுதே,", 8.4, 12.6),
        ("நண்பர்களுடன் ஆற்றில் நீராடுதே!", 12.6, 16.8),
        ("அன்பான யானைக்குப் பழம் கொடுப்போம்,", 16.8, 21.0),
        ("மகிழ்ந்து பாடி கை தட்டிச் சிரிப்போம்!", 21.0, 25.0),
    ]),
    ("rhyme_tamil_moon", "nature", "ta", "நிலா நிலா ஓடி வா", "நிலா நிலா ஓடி வா", "twinkle_star", "pentatonic", [
        ("நிலா நிலா ஓடி வா,", 0.0, 3.6),
        ("நில்லாமல் ஓடி வா!", 3.6, 7.2),
        ("மலை மீது ஏறி வா,", 7.2, 10.8),
        ("மல்லிகைப் பூ கொண்டு வா!", 10.8, 14.4),
        ("வட்ட வட்டத் தட்டிலே,", 14.4, 18.0),
        ("வண்ணச் சோறு தின்ன வா!", 18.0, 22.0),
    ]),
    ("rhyme_tamil_rain", "nature", "ta", "சின்ன மழைத் துளிப் பாடல்", "சின்ன மழைத் துளிப் பாடல்", "rain_song", "bounce", [
        ("சல சல என மழை பெய்யுதே,", 0.0, 4.0),
        ("பசுமை வயல்கள் மகிழ்ந்து சிரிக்குதே!", 4.0, 8.0),
        ("காகிதக் கப்பல் செய்து விடுவோம்,", 8.0, 12.0),
        ("நீரோடையில் மிதக்க விட்டு ஆடுவோம்!", 12.0, 16.0),
        ("இயற்கை தரும் தூய நீரினை,", 16.0, 20.0),
        ("சேமித்து வைப்போம் தினம் தினமே!", 20.0, 24.0),
    ]),
    ("rhyme_tamil_habits", "habits", "ta", "நல்ல பழக்கப் பாடல்", "நல்ல பழக்கப் பாடல்", "habits_song", "march", [
        ("காலையில் எழுந்து பல் துலக்குவோம்,", 0.0, 4.0),
        ("சுத்தமாய் குளித்துப் பள்ளி செல்வோம்!", 4.0, 8.0),
        ("பெரியோரை மதித்து நன்றி கூறுவோம்,", 8.0, 12.0),
        ("பாடங்கள் தினமும் நன்கு படிப்போம்!", 12.0, 16.0),
        ("உண்மை பேசி அன்பாய் வாழ்ந்திடுவோம்,", 16.0, 20.0),
        ("நல்ல குழந்தைகளாய் உயர்ந்திடுவோம்!", 20.0, 24.0),
    ]),
    ("rhyme_tamil_parrot", "animals", "ta", "பச்சைக் கிளிப் பாடல்", "பச்சைக் கிளிப் பாடல்", "bird_song", "pentatonic", [
        ("பச்சைக் கிளியே பறந்து வா,", 0.0, 3.8),
        ("பழங்கள் கொத்திக் கொண்டு வா!", 3.8, 7.6),
        ("மாம்பழக் கிளையில் அமர்ந்து பார்,", 7.6, 11.4),
        ("இனிமையான குரலில் பாடிப் பார்!", 11.4, 15.2),
        ("சிறகு விரித்து வானில் ஆடி வா,", 15.2, 19.0),
        ("எங்கள் நண்பனாய் அருகில் வா!", 19.0, 23.0),
    ]),
]


_EXTRA_QUIZ_BY_CODE: dict[str, list[tuple[str, str, list[str], list[str], int, str]]] = {
    "story_kind_dinosaur": [
        ("What colour was Dino's backpack?", "டைனோவின் பையின் நிறம் என்ன?", ["Purple", "Black", "Grey"], ["ஊதா", "கருப்பு", "சாம்பல்"], 0, "Dino carried his purple backpack filled with berries."),
        ("Where did Dino and the rabbit share stories later?", "டைனோவும் முயலும் எங்கே கதைகளைப் பகிர்ந்தனர்?", ["Under the mango tree", "Inside a dark cave", "On a boat"], ["மாமரத்தடியில்", "இருண்ட குகையில்", "படகில்"], 0, "They sat happily together under the mango tree."),
    ],
    "story_helpful_ant": [
        ("Where was the thirsty dove sitting at the start?", "தாகத்துடன் இருந்த புறா முதலில் எங்கே அமர்ந்திருந்தது?", ["On a mossy branch", "Inside a red barn", "On a snowy peak"], ["பாசி படர்ந்த கிளையில்", "கொட்டகையில்", "பனி மலையில்"], 0, "The dove sat on a mossy branch beside the brook."),
        ("How did the ant help the dove later that week?", "பின்னர் எறும்பு புறாவிற்கு எப்படி உதவியது?", ["Warned the dove about a net trap", "Brought a basket of corn", "Built a stone wall"], ["வேடனின் வலையைப் பற்றி எச்சரித்தது", "சோளம் கொண்டு வந்தது", "கல் சுவர் கட்டியது"], 0, "The ant spotted a net trap and warned the dove in time."),
    ],
    "story_honest_woodcutter": [
        ("Which two shiny axes did the river fairy show first?", "நீர்த்தேவதை முதலில் காட்டிய இரு கோடரிகள் எவை?", ["Gold and silver axes", "Copper and plastic axes", "Glass and wooden axes"], ["தங்க மற்றும் வெள்ளி கோடரிகள்", "செம்பு கோடரிகள்", "மரக் கோடரிகள்"], 0, "The fairy held out a shining gold axe and a gleaming silver axe."),
        ("What gift did the fairy give the woodcutter for telling the truth?", "உண்மை பேசியதற்காகத் தேவதை என்ன பரிசு வழங்கியது?", ["All three axes", "A bicycle", "Two blankets"], ["மூன்று கோடரிகளையும்", "ஒரு மிதிவண்டி", "இரண்டு போர்வைகள்"], 0, "Pleased by his honesty, the fairy gifted him all three axes."),
    ],
    "story_clever_fox": [
        ("What fruit did the Red Fox spot on the trellis?", "செந்நரி கொடியில் பார்த்த பழம் எது?", ["Sweet purple grapes", "Green coconuts", "Sour lemons"], ["இனிப்புத் திராட்சைகள்", "இளநீர்", "எலுமிச்சை"], 0, "Red Fox spotted sweet purple grapes hanging high."),
        ("How did the fox finally reach the grapes?", "நரி இறுதியில் பழங்களை எப்படி எட்டியது?", ["Stacked two wide stones and climbed", "Cut down the garden wall", "Waited for winter snow"], ["இரண்டு அகன்ற கற்களை அடுக்கி ஏறியது", "சுவரை இடித்தது", "பனிக்காகக் காத்திருந்தது"], 0, "Fox calmly stacked sturdy flat stones to climb up safely."),
    ],
    "story_brave_lion": [
        ("Which two young animals got startled by the thunderstorm?", "புயலால் பயந்துபோன இரண்டு குட்டி விலங்குகள் எவை?", ["Little Zebra and Baby Elephant", "Parrot and Turtle", "Frog and Duck"], ["குட்டி வரிக்குதிரையும் யானைக் குட்டியும்", "கிளியும் ஆமையும்", "தவளையும் வாத்தும்"], 0, "Little Zebra and Baby Elephant were startled near the cliff."),
        ("Where did Leo guide the young animals for safety?", "சிங்கம் குட்டிகளைப் பாதுகாப்பிற்காக எங்கே அழைத்துச் சென்றது?", ["Into a dry cave", "Up a palm tree", "Across the deep river"], ["பாதுகாப்பான வறண்ட குகைக்குள்", "பனை மரத்தின் மேல்", "ஆற்றின் மறுகரைக்கு"], 0, "Leo calmly led them into a dry cave and told funny riddles."),
    ],
    "story_slow_steady_turtle": [
        ("What was the finish point of their friendly race?", "நட்புப் போட்டியின் வெற்றிக் கோடு எங்கே இருந்தது?", ["The sunlit Clover Flag", "Top of Mango Hill", "Inside Bamboo Bridge"], ["வெயில் படும் குளோவர் கொடி", "மாமலை உச்சி", "மூங்கில் பாலம்"], 0, "Patient Turtle invited Hare to race down to the Clover Flag."),
        ("Why did Fast Hare lose the race?", "வேகமான முயல் ஏன் போட்டியில் தோற்றது?", ["He stopped halfway for a long nap", "He took the wrong bridge", "He hurt his ear"], ["பாதி வழியில் நின்று நீண்ட நேரம் தூங்கியதால்", "தவறான பாதையில் சென்றதால்", "காது வலித்ததால்"], 0, "Hare napped under a bush while Turtle kept marching steadily."),
    ],
    "story_magic_tree": [
        ("Which polite magic words opened the shimmering oak tree?", "மந்திர மரத்தின் கதவைத் திறந்த மரியாதையான சொல் எது?", ["Please open, kind tree!", "Open right now!", "Move away wood!"], ["தயவுசெய்து திறக்கவும்!", "இப்போதே திற!", "விலகிப் போ!"], 0, "When Dino spoke kindly with 'Please', the glowing door opened."),
        ("What did Dino always say before stepping home?", "வீட்டிற்குச் செல்லும் முன் டைனோ எப்போதும் என்ன சொல்லுவான்?", ["Thank you!", "Hocus Pocus!", "See never!"], ["நன்றி!", "ஹோகஸ் போகஸ்!", "பிறகு பார்ப்போம்!"], 0, "Dino remembered to say 'Thank you!' gratefully every time."),
    ],
    "story_waterfall_map": [
        ("Where did Maya and Dino find the hand-drawn map?", "மாயாவும் டைனோவும் வரைபடத்தை எங்கே கண்டுபிடித்தனர்?", ["Inside an old library book", "Inside a cereal box", "On a park bench"], ["ஒரு பழைய நூலகப் புத்தகத்தில்", "உணவுப் பெட்டியில்", "பூங்கா இருக்கையில்"], 0, "They found the waterfall map tucked inside an old library book."),
        ("How many stepping stones did they count across Crystal Brook?", "பளிங்கு நீரோடையில் அவர்கள் எத்தனை கற்களைத் தாண்டினர்?", ["Twelve stones", "Two stones", "Fifty stones"], ["பன்னிரண்டு கற்கள்", "இரண்டு கற்கள்", "ஐம்பது கற்கள்"], 0, "They carefully counted twelve mossy stepping stones across the brook."),
    ],
    "story_cloud_kite": [
        ("What shape was Ravi and Leo's handmade kite?", "ரவியும் லியோவும் செய்த காற்றாடியின் வடிவம் என்ன?", ["Star-shaped", "Round wheel", "Long triangle"], ["நட்சத்திர வடிவம்", "வட்ட வடிவம்", "நீண்ட முக்கோணம்"], 0, "They built a bright star-shaped kite using bamboo and recycled paper."),
        ("What drink did they celebrate with on the veranda?", "வெற்றிக்குப் பிறகு அவர்கள் வராண்டாவில் என்ன அருந்தினர்?", ["Cool lemon juice", "Hot coffee", "Salty soup"], ["குளிர்ந்த எலுமிச்சை சாறு", "சூடான காபி", "உப்பு சூப்"], 0, "After landing the kite safely, they celebrated with cool lemon juice."),
    ],
    "story_friends_forever": [
        ("What special talent did Pintu Tortoise have?", "பிண்டு ஆமையிடம் இருந்த தனித் திறமை என்ன?", ["Painting colourful pebbles", "Playing the flute", "Jumping over clouds"], ["கூழாங்கற்களில் வண்ணம் தீட்டுவது", "புல்லாங்குழல் வாசிப்பது", "மேகத்தில் குதிப்பது"], 0, "Pintu Tortoise painted bright colourful patterns on creek pebbles."),
        ("How did Sparrow and Tortoise perform together at the Talent Show?", "திறமைப் போட்டியில் குருவியும் ஆமையும் இணைந்து என்ன செய்தன?", ["Sparrow sang on Tortoise's shoulder while showing painted stones", "They raced across water", "They hid behind curtains"], ["குருவி ஆமையின் தோளில் அமர்ந்து பாட, வண்ணக் கற்களைக் காட்டின", "நீரில் நீந்தின", "திரைப்பின் ஒளிந்தன"], 0, "Their music and art team earned loud applause from everyone!"),
    ],
    "story_lost_crayon_box": [
        ("How many crayons were in Kabir's shared crayon box?", "கபீர் பகிர்ந்த பெட்டியில் எத்தனை வண்ணக் கோல்கள் இருந்தன?", ["24 crayons", "4 crayons", "100 crayons"], ["24 வண்ணக் கோல்கள்", "4 வண்ணக் கோல்கள்", "100 வண்ணக் கோல்கள்"], 0, "Kabir slid his 24-crayon box between their desks to share."),
        ("What did Ananya and Kabir draw together?", "அனன்யாவும் கபீரும் சேர்ந்து என்ன ஓவியம் வரைந்தனர்?", ["A joint jungle mural with parrots and flowers", "An empty black grid", "Only numbers"], ["பறவைகளும் பூக்களும் கொண்ட காட்டு ஓவியம்", "கருப்புக் கோடுகள்", "எண்கள் மட்டும்"], 0, "Their shared jungle mural hung proudly on the classroom wall."),
    ],
    "story_new_student_welcome": [
        ("Which class did Meera join on Monday morning?", "மீரா திங்கள் காலை எந்த வகுப்பில் சேர்ந்தாள்?", ["Class 3", "Class 9", "Class 12"], ["மூன்றாம் வகுப்பு", "ஒன்பதாம் வகுப்பு", "பன்னிரண்டாம் வகுப்பு"], 0, "Meera arrived nervously as a new student in Class 3."),
        ("Which activity did Leo and Arjun invite Meera to join?", "லியோவும் அர்ஜுனும் மீராவை எதில் சேர அழைத்தனர்?", ["Their word-puzzle team", "A climbing contest", "Cleaning chairs alone"], ["சொல் புதிர் அணியில்", "மரம் ஏறும் போட்டியில்", "தனியாக இருக்க"], 0, "They showed her around and invited her into their word-puzzle team."),
    ],
    "story_sleepy_moon": [
        ("What lit up Coconut Grove like tiny lanterns at twilight?", "மாலைப் பொழுதில் தோட்டத்தை விளக்குபோல் ஒளிரச் செய்தது எது?", ["Golden fireflies", "Street buses", "Flashlights"], ["தங்க மின்மினிப் பூச்சிகள்", "பேருந்துகள்", "கைவிளக்குகள்"], 0, "Golden fireflies softly lit the twilight meadow."),
        ("What healthy habit did Baby Dino do before climbing under his star quilt?", "படுக்கைக்குச் செல்லும் முன் குட்டி டைனோ செய்த நல்ல பழக்கம் எது?", ["Tucked toys away and brushed his teeth cleanly", "Ate candy in bed", "Watched loud cartoons"], ["பொம்மைகளை அடுக்கி பல் துலக்கினான்", "இனிப்பு சாப்பிட்டான்", "சத்தமாக விளையாடினான்"], 0, "Dino neatly packed away toys and brushed his teeth before sleeping."),
    ],
    "story_star_lantern": [
        ("How many happy moments did Lina count every evening?", "லீனா தினமும் மாலையில் எத்தனை மகிழ்ச்சியான நிகழ்வுகளை எண்ணுவாள்?", ["Three happy moments", "Zero moments", "Twenty moments"], ["மூன்று மகிழ்ச்சியான நிகழ்வுகள்", "எதுவுமில்லை", "இருபது நிகழ்வுகள்"], 0, "Little owl Lina practiced gratitude by counting three bright moments."),
        ("Who did Lina share sweet berries with in her memory?", "லீனா யாருடன் பழங்களைப் பகிர்ந்ததை நன்றியுடன் நினைத்தாள்?", ["Robin", "Shark", "Wolf"], ["ராபின்", "சுறா", "ஓநாய்"], 0, "She felt thankful for warm sunshine, sharing berries with Robin, and learning words."),
    ],
    "story_dream_train": [
        ("Who rode inside the pillow carriages of the silver cloud train?", "வெள்ளி மேகப் புகைவண்டியின் பெட்டிகளில் இருந்தவை எவை?", ["Teddy bears, storybooks, and paper moons", "Heavy boulders", "Broken umbrellas"], ["டெடி கரடிகள், புத்தகங்கள், காகித நிலாக்கள்", "பெரிய கற்கள்", "பழைய குடைகள்"], 0, "Each soft carriage carried friendly teddy bears, books, and paper moons."),
        ("At which station did Dino wave his star wand?", "டைனோ எந்த நிலையத்தில் நட்சத்திரக் கோலை அசைத்தான்?", ["Lavender Station", "Dusty Depot", "Noisy Crossing"], ["லாவெண்டர் நிலையம்", "புழுதி நிலையம்", "சத்தமான பாலம்"], 0, "At Lavender Station, Dino wished Aarav sweet dreams."),
    ],
    "story_clean_hands": [
        ("Why did Mom stop Dino before eating mangoes?", "மாம்பழம் சாப்பிடும் முன் அம்மா ஏன் டைனோவைத் தடுத்தார்?", ["Muddy hands carry invisible germs", "Mangoes were frozen solid", "Lunch was next week"], ["அழுக்கு கைகளில் கண்களுக்குத் தெரியாத கிருமிகள் இருக்கும்", "மாம்பழம் கல் போல் இருந்தது", "நேரமில்லை"], 0, "Invisible germs on dirty hands can make tummies sick."),
        ("How long did Dino hum the Happy Tune while washing with soap?", "சோப்பு போட்டுக் கை கழுவும்போது டைனோ எவ்வளவு நேரம் பாடினான்?", ["Twenty seconds", "One second", "One hour"], ["இருபது வினாடிகள்", "ஒரு வினாடி", "ஒரு மணி நேரம்"], 0, "Scrubbing palms, fingers, and nails for 20 seconds washes germs away!"),
    ],
    "story_save_water": [
        ("Where did Meenu spot the leaking puddle of water?", "நீர் வீணாகும் குட்டையை மீனு எங்கே பார்த்தாள்?", ["Beneath the jasmine bush", "Inside the library", "On the school bus"], ["மல்லிகைச் செடியருகே", "நூலகத்தில்", "பள்ளிக்கூடப் பேருந்தில்"], 0, "She noticed a puddle dripping under the jasmine bush."),
        ("Who benefited from the spare water inside Meenu's watering can?", "மீனுவின் வாளியில் இருந்த நீரால் பயன் பெற்றவை எவை?", ["Thirsty garden sparrows", "Wild tigers", "City trains"], ["தாகத்துடன் இருந்த குருவிகள்", "புலிகள்", "ரயில்கள்"], 0, "She poured a small tray for thirsty sparrows so nothing went to waste."),
    ],
    "story_tidy_desk": [
        ("What clever five-minute evening habit did Dino teach Sam?", "சாமிற்கு டைனோ கற்றுக் கொடுத்த ஐந்து நிமிட மாலைப் பழக்கம் என்ன?", ["Put-Away Time after homework", "Hiding books under the rug", "Sleeping with shoes on"], ["பாடம் முடித்ததும் பொருட்களை அடுக்கும் நேரம்", "பாய்க்குக் கீழ் மறைப்பது", "காலணியுடன் தூங்குவது"], 0, "Five minutes of Put-Away Time kept Sam's desk and bag neat."),
        ("How did Sam feel the very next Monday morning?", "மறுநாள் காலை சாம் பள்ளிக்குச் செல்லும்போது எப்படி உணர்ந்தான்?", ["Calm with zero hurry and a big smile", "Tired and grumpy", "Lost in the hall"], ["அவசரமின்றி அமைதியுடனும் சிரிப்புடனும்", "கோபத்துடன்", "தொலைந்து போய்"], 0, "Being organized let Sam walk calmly to the school bus smiling."),
    ],
    "story_water_cycle": [
        ("What turned Pip the ocean droplet into invisible water vapor?", "கடலில் இருந்த நீர்த்துளியை நீராவியாக உயர்த்தியது எது?", ["Warm sunlight", "Frozen snow", "Deep shadows"], ["சூரிய வெப்பம்", "பனி", "நிழல்"], 0, "Warm sunlight heats ocean water into rising water vapor."),
        ("What carried raindrops like Pip back home to the sea?", "மழைத் துளிகளை மீண்டும் கடலுக்கு அழைத்துச் சென்றது எது?", ["Flowing rivers", "Glass jars", "Dry sand"], ["ஓடும் ஆறுகள்", "கண்ணாடி ஜாடிகள்", "உலர்ந்த மணல்"], 0, "Rivers return rainwater back to the ocean, completing the water cycle."),
    ],
    "story_tiny_seed": [
        ("Which part of the plant came out first to drink water from soil?", "மண்ணிலிருந்து நீரை உறிஞ்ச முதலில் வெளியே வந்த பகுதி எது?", ["Little white roots", "Red petals", "Dry acorns"], ["சிறிய வெண்மை வேர்கள்", "சிவப்பு இதழ்கள்", "காய்ந்த விதைகள்"], 0, "First, little white roots grow downward to drink water and hold fast."),
        ("What four things helped the tiny seed grow into a tall shady tree?", "சிறிய விதை மரமாக வளர உதவிய நான்கு விஷயங்கள் எவை?", ["Soil, water, clean air, and sunlight", "Sand, paint, glue, and paper", "Ice, wind, smoke, and plastic"], ["மண், நீர், காற்று மற்றும் சூரிய ஒளி", "மணல், பசை, காகிதம்", "பனி, புகை, நெகிழி"], 0, "Plants need soil, water, clean air, and golden sunlight to grow."),
    ],
    "story_solar_friends": [
        ("Which planet in the story wears bright icy hoops around it?", "கதையில் பனி வளையங்களை அணிந்த கோள் எது?", ["Saturn", "Mercury", "Mars"], ["சனி (Saturn)", "புதன்", "செவ்வாய்"], 0, "Saturn is famous for its bright rings of ice and rock particles."),
        ("Why did Dino wave proudly at Earth?", "நம் பூமியைப் பார்த்து டைனோ ஏன் பெருமையுடன் கையசைத்தான்?", ["It is the home full of trees, air, water, and life", "It is made of solid diamond", "It sits outside the solar system"], ["மரங்கள், காற்று, நீர் மற்றும் உயிர்கள் நிறைந்த வீடு என்பதால்", "வைரத்தால் ஆனதால்", "வெகு தொலைவில் உள்ளதால்"], 0, "Earth is our special blue-green planet supporting life with water and air."),
    ],
}


def seed_stories_and_rhymes(db: Session) -> None:
    existing_story_rows = {
        r.code: r for r in db.execute(select(FunStory)).scalars().all()
    }
    for idx, st in enumerate(STORIES_CATALOG, start=1):
        full_quiz = list(st["quiz"]) + list(_EXTRA_QUIZ_BY_CODE.get(st["code"], []))
        if st["code"] in existing_story_rows:
            story = existing_story_rows[st["code"]]
            existing_q_orders = {
                int(q.question_order)
                for q in db.execute(
                    select(FunStoryQuizQuestion).where(FunStoryQuizQuestion.story_id == story.id)
                ).scalars().all()
            }
            for qnum, (q_en, q_ta, opts_en, opts_ta, ans_idx, exp_en) in enumerate(full_quiz, start=1):
                if qnum in existing_q_orders:
                    continue
                db.add(
                    FunStoryQuizQuestion(
                        story_id=story.id,
                        question_order=qnum,
                        question_en=q_en,
                        question_ta=q_ta,
                        options_en_json=opts_en,
                        options_ta_json=opts_ta,
                        correct_index=ans_idx,
                        explanation_en=exp_en,
                        explanation_ta=exp_en,
                    )
                )
            continue
        story = FunStory(
            code=st["code"],
            category=st["category"],
            title_en=st["title_en"],
            title_ta=st["title_ta"],
            cover_key=st["cover_key"],
            moral_en=st["moral_en"],
            moral_ta=st["moral_ta"],
            language_mode="both",
            class_min=1,
            class_max=12,
            sort_order=idx,
            is_published=True,
        )
        db.add(story)
        db.flush()
        for pnum, (en_txt, ta_txt, ill_key) in enumerate(st["pages"], start=1):
            db.add(
                FunStoryPage(
                    story_id=story.id,
                    page_number=pnum,
                    text_en=en_txt,
                    text_ta=ta_txt,
                    illustration_key=ill_key,
                )
            )
        for qnum, (q_en, q_ta, opts_en, opts_ta, ans_idx, exp_en) in enumerate(full_quiz, start=1):
            db.add(
                FunStoryQuizQuestion(
                    story_id=story.id,
                    question_order=qnum,
                    question_en=q_en,
                    question_ta=q_ta,
                    options_en_json=opts_en,
                    options_ta_json=opts_ta,
                    correct_index=ans_idx,
                    explanation_en=exp_en,
                    explanation_ta=exp_en,
                )
            )
        existing_story_rows[st["code"]] = story

    existing_rhymes = {r[0] for r in db.execute(select(FunRhyme.code)).all()}
    for idx, (code, cat, lang, title, ta_title, ill_key, melody_pat, timed_lines) in enumerate(
        RHYMES_CATALOG, start=1
    ):
        if code in existing_rhymes:
            continue
        last_end = max((line[2] for line in timed_lines), default=24.0)
        _, actual_dur = ensure_rhyme_melody_wav(code, melody_pat, min_duration_sec=last_end + 1.0)
        lyrics_json = [
            {"line_index": li, "text": txt, "start_sec": st_s, "end_sec": en_s}
            for li, (txt, st_s, en_s) in enumerate(timed_lines)
        ]
        db.add(
            FunRhyme(
                code=code,
                category=cat,
                language=lang,
                title=title,
                tamil_title=ta_title,
                illustration_key=ill_key,
                audio_url=f"/student/fun-zone/media/melody/{code}.wav",
                has_vocal_track=False,
                duration_seconds=actual_dur,
                lyrics_timed_json=lyrics_json,
                class_min=1,
                class_max=12,
                sort_order=idx,
                is_published=True,
            )
        )
        existing_rhymes.add(code)

    db.flush()
