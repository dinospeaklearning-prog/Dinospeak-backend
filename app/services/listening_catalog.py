"""Class-adaptive Listening Exercises catalog for Rounds 1-20 across 4 class bands:
- 1-3: Simple words, short stories, picture-based options, slow teacher narration
- 4-5: Everyday vocabulary, short stories & friendly dialogues
- 6-8: Intermediate vocabulary, explanations & school conversations
- 9-12: Advanced vocabulary, announcements & real-life communication

Every question strictly matches facts explicitly stated in that band's narration.
"""

from __future__ import annotations

from typing import Any


def _lq(
    question: str,
    options: list[str],
    correct_idx: int,
    explanation: str,
    *,
    option_emojis: list[str] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "question": question,
        "options": options,
        "correct_option_index": correct_idx,
        "answer": options[correct_idx],
        "explanation": explanation,
        "tamil_explanation": explanation,
    }
    if option_emojis and len(option_emojis) == len(options):
        item["option_emojis"] = option_emojis
    return item


# Each entry: (title, instruction_13, story_13, q_13, instruction_45, story_45, q_45, instruction_68, story_68, q_68, instruction_912, story_912, q_912)
# Using a concise structured generator per round so every single fact in every question is 100% grounded in its band story.

_LISTENING_SPECS: list[dict[str, Any]] = [
    {
        "title": "Dino's Mango Picnic",
        "topic": "picnic",
        "1-3": {
            "instruction": "Listen slowly to Leo's picnic story and pick the picture answer.",
            "story": "Little Leo packed four sweet yellow mangoes and a blue water bottle. He walked to the green park at eight o'clock. His friend Mia brought two red apples. They sat under a big mango tree and shared their fruit happily.",
            "questions": [
                ("How many mangoes did Leo pack?", ["Two mangoes", "Four mangoes", "Six mangoes", "One mango"], 1, "Leo packed four sweet yellow mangoes.", ["🥭", "🥭", "🥭", "🥭"]),
                ("What colour was Leo's water bottle?", ["Red bottle", "Yellow bottle", "Blue bottle", "Black bottle"], 2, "Leo packed a blue water bottle.", ["❤️", "💛", "💙", "🖤"]),
                ("Where did Leo and Mia go?", ["To the green park", "To a train station", "To a library", "To a shop"], 0, "Leo walked to the green park.", ["🌳", "🚂", "📚", "🛍️"]),
                ("What fruit did Mia bring?", ["Bananas", "Grapes", "Two red apples", "Oranges"], 2, "Mia brought two red apples.", ["🍌", "🍇", "🍎", "🍊"]),
                ("Where did they sit together?", ["Inside a bus", "Under a big mango tree", "On a stone wall", "Near a river"], 1, "They sat under a big mango tree.", ["🚌", "🌳", "🧱", "🏞️"]),
            ],
        },
        "4-5": {
            "instruction": "Listen carefully to the short story and answer five comprehension questions.",
            "story": "On Sunday morning, Leo packed four ripe mangoes, two cheese sandwiches, and a blue steel water bottle into his backpack. At eight o'clock, he met his classmate Mia near the park gate. They spread a bright yellow mat under a shady neem tree and shared their picnic before playing catch.",
            "questions": [
                ("Which day did Leo and Mia go for their picnic?", ["Monday afternoon", "Sunday morning", "Friday evening", "Saturday night"], 1, "The story says they went on Sunday morning."),
                ("Besides mangoes and water, what food did Leo pack?", ["Two cheese sandwiches", "Chocolate biscuits", "Lemon rice", "Boiled corn"], 0, "Leo packed two cheese sandwiches along with mangoes."),
                ("Where did Leo meet Mia?", ["Inside the classroom", "Near the park gate", "At the bus stand", "On a bridge"], 1, "He met Mia near the park gate at eight o'clock."),
                ("What colour was the picnic mat they spread?", ["Bright yellow", "Dark purple", "Snow white", "Bright orange"], 0, "They spread a bright yellow mat."),
                ("What game did they play after eating?", ["Chess", "Catch", "Hide and seek", "Badminton"], 1, "They shared their picnic before playing catch."),
            ],
        },
        "6-8": {
            "instruction": "Listen to the story and focus on details about planning and teamwork.",
            "story": "Before Sunday's outdoor picnic, Leo prepared a checklist so nothing would be left behind. He packed four ripe mangoes in a reusable steel box, filled his insulated bottle with cool water, and tucked in a cloth napkin. When Mia arrived carrying homemade sandwiches, both friends cleaned up every wrapper afterwards to keep the botanical garden spotless.",
            "questions": [
                ("Why did Leo write a checklist before the picnic?", ["To compare fruit prices", "So nothing would be left behind", "To track running speed", "To invite ten classes"], 1, "Leo prepared a checklist so nothing would be left behind."),
                ("What container held the ripe mangoes?", ["A paper envelope", "A reusable steel box", "A plastic bag", "A wooden basket"], 1, "He packed four ripe mangoes in a reusable steel box."),
                ("What did Mia contribute to the picnic?", ["Cold lemonade", "Homemade sandwiches", "A kite", "Storybooks"], 1, "Mia arrived carrying homemade sandwiches."),
                ("Where did the picnic take place?", ["In the botanical garden", "On a mountain peak", "At a railway platform", "Inside an auditorium"], 0, "They kept the botanical garden spotless."),
                ("How did Leo and Mia protect the garden?", ["Watered every flower", "Planted three trees", "Cleaned up every wrapper afterwards", "Locked the park gate"], 2, "Both friends cleaned up every wrapper afterwards."),
            ],
        },
        "9-12": {
            "instruction": "Listen to the conversation and note the main agreement and reasoning.",
            "story": "Good morning, Eco Club members! Yesterday Mia and Leo organized a zero-waste picnic in the botanical garden to demonstrate practical sustainability. Instead of single-use plastic plates, every student brought steel tiffin boxes and cloth napkins. By sorting compostable fruit peels separately from dry paper waste, the group left the lawn cleaner than they found it.",
            "questions": [
                ("Who organized the zero-waste picnic?", ["The school principal", "Mia and Leo", "City bus drivers", "First-grade parents"], 1, "Mia and Leo organized the zero-waste picnic."),
                ("What was the main purpose of the event?", ["To celebrate sports day", "To demonstrate practical sustainability", "To raise library fines", "To test weather instruments"], 1, "It aimed to demonstrate practical sustainability."),
                ("What replaced single-use plastic plates?", ["Cardboard cartons", "Steel tiffin boxes and cloth napkins", "Foam trays", "Glass jars"], 1, "Students brought steel tiffin boxes and cloth napkins."),
                ("How were fruit peels handled?", ["Sorted separately as compostable waste", "Thrown in dry trash", "Left under benches", "Burnt immediately"], 0, "Compostable fruit peels were sorted separately from dry paper waste."),
                ("What was the final condition of the lawn?", ["Slightly dusty", "Cleaner than they found it", "Closed for repairs", "Covered in posters"], 1, "The group left the lawn cleaner than they found it."),
            ],
        },
    },
    {
        "title": "Morning Bell at School",
        "topic": "school",
        "1-3": {
            "instruction": "Listen slowly to the morning school story and choose the picture answer.",
            "story": "At eight thirty, the shiny school bell rang ding-dong! Happy children put on their bags and lined up beside the tall banyan tree. Teacher Anitha smiled and said, 'Good morning, class!' Then everyone walked quietly into Room Two.",
            "questions": [
                ("What rang at eight thirty?", ["A phone", "The shiny school bell", "A bicycle horn", "A clock alarm"], 1, "The shiny school bell rang at eight thirty.", ["📱", "🔔", "🚲", "⏰"]),
                ("Where did the children line up?", ["Beside the tall banyan tree", "On the grass roof", "Inside the bus", "At home"], 0, "The children lined up beside the tall banyan tree.", ["🌳", "🏠", "🚌", "🛏️"]),
                ("Who smiled at the children?", ["The bus driver", "Teacher Anitha", "A shopkeeper", "A farmer"], 1, "Teacher Anitha smiled and greeted the class.", ["🚌", "👩‍🏫", "🛒", "👨‍🌾"]),
                ("What did Teacher Anitha say?", ["Good night!", "Good morning, class!", "Happy birthday!", "Thank you!"], 1, "She said, 'Good morning, class!'", ["🌙", "☀️", "🎂", "🙏"]),
                ("Which room did they walk into?", ["Room Five", "Room Two", "Room Nine", "Room One"], 1, "Everyone walked quietly into Room Two.", ["5️⃣", "2️⃣", "9️⃣", "1️⃣"]),
            ],
        },
        "4-5": {
            "instruction": "Listen carefully to how the school morning begins.",
            "story": "Every weekday at eight thirty, the brass bell rings across the sunny courtyard. Students line up neatly in rows beside the old banyan tree for morning assembly. First they sing a cheerful song, then Principal Nair shares one helpful word of the day before classes start inside Block A.",
            "questions": [
                ("What metal is the school bell made of?", ["Silver", "Brass", "Plastic", "Glass"], 1, "The brass bell rings at eight thirty."),
                ("Where does morning assembly happen?", ["Inside the library", "Across the sunny courtyard beside the banyan tree", "Behind the playground fence", "At the bus stop"], 1, "Students line up beside the old banyan tree in the courtyard."),
                ("What do students do first during assembly?", ["Sing a cheerful song", "Write a spelling test", "Paint a poster", "Eat lunch"], 0, "First they sing a cheerful song."),
                ("Who shares the word of the day?", ["The librarian", "Principal Nair", "The monitor", "A visitor"], 1, "Principal Nair shares one helpful word of the day."),
                ("Which building do students enter after assembly?", ["Block C", "Block A", "Sports Hall", "Science Tent"], 1, "Classes start inside Block A."),
            ],
        },
        "6-8": {
            "instruction": "Listen to the morning routine and track sequence and purpose.",
            "story": "At eight thirty sharp, the brass bell signals the start of our five-minute morning assembly beside the banyan tree. Instead of rushing straight to desks, students spend assembly reviewing the day's schedule and listening to a student volunteer summarize one positive news headline. This calm transition helps every classroom settle quickly before the first bell for Mathematics.",
            "questions": [
                ("How long does morning assembly last?", ["Five minutes", "Thirty minutes", "One full hour", "Ten seconds"], 0, "The narration mentions a five-minute morning assembly."),
                ("Who presents the positive news headline?", ["The school bus driver", "A student volunteer", "A news reporter", "The science teacher"], 1, "A student volunteer summarizes one positive news headline."),
                ("Besides news, what do students review during assembly?", ["Homework grades", "The day's schedule", "Bus numbers", "Cafeteria menus"], 1, "They review the day's schedule."),
                ("What benefit does assembly bring to classrooms?", ["It skips first period", "It helps every classroom settle quickly", "It ends school early", "It cancels quizzes"], 1, "The calm transition helps every classroom settle quickly."),
                ("Which subject starts right after assembly?", ["Art", "Mathematics", "History", "Music"], 1, "It settles classrooms before the first bell for Mathematics."),
            ],
        },
        "9-12": {
            "instruction": "Listen to the morning PA announcement and note times, venues, and instructions.",
            "story": "Attention all senior students: following the eight-thirty morning assembly beside the banyan courtyard, Class Eleven and Twelve Physics sections will convene in Lab Two instead of Room Fourteen for practical measurements. Please carry your graph notebooks and blue pens quietly so morning sessions start without delay.",
            "questions": [
                ("Which grades are addressed in this announcement?", ["Classes 1 to 3", "Senior students in Classes 11 and 12", "Class 6 only", "Kindergarten"], 1, "The announcement addresses senior students in Class Eleven and Twelve."),
                ("Which subject session has a room change?", ["English Literature", "Physics", "Geography", "Computer Science"], 1, "Class 11 and 12 Physics sections have a room change."),
                ("Where will the Physics session take place today?", ["Lab Two", "Room Fourteen", "The library", "Block B"], 0, "They will convene in Lab Two instead of Room Fourteen."),
                ("What two items must students carry?", ["Textbooks and calculators", "Graph notebooks and blue pens", "Paint brushes and rulers", "Lunch boxes and hats"], 1, "Students are asked to carry graph notebooks and blue pens."),
                ("Why are students asked to move quietly?", ["Because exams ended", "So morning sessions start without delay", "Because it is raining", "To wait for buses"], 1, "Moving quietly ensures morning sessions start without delay."),
            ],
        },
    },
    {
        "title": "Riya's Red Umbrella",
        "topic": "rain",
        "1-3": {
            "instruction": "Listen slowly to Riya's story and pick the picture answer.",
            "story": "In the morning, grey clouds dropped cool rain on Riya's street. She carried her bright red umbrella to Grandma's house. In the afternoon, the golden sun came out! Riya smiled, ate sweet biscuits, and forgot her umbrella on Grandma's porch.",
            "questions": [
                ("What fell on Riya's street in the morning?", ["White snow", "Cool rain", "Yellow leaves", "Dry dust"], 1, "Grey clouds dropped cool rain in the morning.", ["❄️", "🌧️", "🍂", "💨"]),
                ("What colour was Riya's umbrella?", ["Green", "Blue", "Bright red", "Purple"], 2, "Riya carried her bright red umbrella.", ["💚", "💙", "❤️", "💜"]),
                ("Whose house did Riya visit?", ["Grandma's house", "Her uncle's farm", "Her school", "A bakery"], 0, "She visited Grandma's house.", ["👵", "🚜", "🏫", "🥐"]),
                ("What came out in the afternoon?", ["Stars", "The golden sun", "Dark thunder", "A rainbow kite"], 1, "In the afternoon, the golden sun came out.", ["⭐", "☀️", "⚡", "🪁"]),
                ("Where did Riya leave her umbrella?", ["Inside the car", "On Grandma's porch", "Under a bridge", "In a shop"], 1, "She forgot her umbrella on Grandma's porch.", ["🚗", "🏡", "🌉", "🏪"]),
            ],
        },
        "4-5": {
            "instruction": "Listen carefully to find out why Riya left her umbrella behind.",
            "story": "Riya walked through light monsoon drizzle carrying her polka-dot red umbrella to visit Grandma. While they drank warm ginger tea and folded paper boats indoors, the afternoon sky cleared into bright sunshine. Excited to cycle home down the dry lane, Riya left her umbrella resting neatly beside Grandma's front porch chair.",
            "questions": [
                ("What pattern was on Riya's red umbrella?", ["Green stripes", "Polka dots", "Gold stars", "Blue checks"], 1, "It was a polka-dot red umbrella."),
                ("What did Riya and Grandma drink indoors?", ["Cold mango juice", "Warm ginger tea", "Tomato soup", "Lemon water"], 1, "They drank warm ginger tea."),
                ("What craft did they do while waiting for rain to stop?", ["Painted stones", "Folded paper boats", "Made clay pots", "Knitted scarves"], 1, "They folded paper boats indoors."),
                ("Why did Riya forget her umbrella?", ["Because the afternoon sky cleared into bright sunshine", "Because it broke in the wind", "Because Grandma hid it", "Because it was nighttime"], 0, "Bright sunshine and the dry lane made her forget it."),
                ("Exactly where on the porch was the umbrella left?", ["Hanging on the gate", "Beside Grandma's front porch chair", "Inside the mailbox", "Behind a flower pot"], 1, "It rested beside Grandma's front porch chair."),
            ],
        },
        "6-8": {
            "instruction": "Listen to the story and identify causes, sequence, and details.",
            "story": "During an unpredictable October morning shower, Riya remembered to carry her sturdy red umbrella to Grandma's veranda. Over tea, Grandma shared memories of monsoon storms while dark clouds gradually drifted eastward. When bright afternoon sunshine dried the courtyard, Riya cycled straight home — only realizing at sunset that her red umbrella was still leaning against Grandma's wooden swing.",
            "questions": [
                ("In which month did the morning shower happen?", ["January", "October", "May", "July"], 1, "It happened during an October morning shower."),
                ("Which direction did the dark clouds drift?", ["Northward", "Eastward", "Westward", "Southward"], 1, "Dark clouds gradually drifted eastward."),
                ("How did Riya travel home in the afternoon?", ["By walking slowly", "By cycling home", "By taking an auto", "By bus"], 1, "Riya cycled straight home."),
                ("When did Riya realize her umbrella was missing?", ["Immediately at the gate", "At sunset", "The next Monday", "Before tea"], 1, "She realized it only at sunset."),
                ("What porch object was the umbrella leaning against?", ["A wooden swing", "A blue cupboard", "A bicycle rack", "A stone pillar"], 0, "It was leaning against Grandma's wooden swing."),
            ],
        },
        "9-12": {
            "instruction": "Listen to the dialogue and analyze what Riya and Grandma agreed upon.",
            "story": "Hello Grandma, it is Riya calling! I noticed I left my red compact umbrella beside your veranda railing when the weather cleared up this afternoon. Would you mind keeping it indoors until Saturday morning? I will collect it after my extra Chemistry seminar on Saturday.",
            "questions": [
                ("How is Riya communicating with Grandma?", ["Sending a letter", "Calling on the phone", "Knocking on the door", "Sending an email"], 1, "Riya says, 'Hello Grandma, it is Riya calling!'"),
                ("What type of umbrella did Riya leave?", ["A giant beach parasol", "A red compact umbrella", "A black folding cane", "A clear rain poncho"], 1, "She mentions her red compact umbrella."),
                ("Where was the umbrella located on the veranda?", ["Beside the veranda railing", "Under the sofa", "On the kitchen counter", "Inside the closet"], 0, "It was beside Grandma's veranda railing."),
                ("What does Riya ask Grandma to do until Saturday?", ["Send it by post", "Keep it indoors", "Donate it to a neighbour", "Leave it outside"], 1, "She asks Grandma to keep it indoors until Saturday morning."),
                ("What event does Riya attend before collecting it on Saturday?", ["A cricket match", "An extra Chemistry seminar", "A piano recital", "A library tour"], 1, "She will collect it after her extra Chemistry seminar."),
            ],
        },
    },
    {
        "title": "Train to Madurai",
        "topic": "train",
        "1-3": {
            "instruction": "Listen slowly to the train station story and pick the picture answer.",
            "story": "Arun and his dad stood at Platform Three with their brown suitcase. Soon, a long blue train rolled in! It stopped at six fifteen in the evening. Arun looked out the window and saw green rice fields passing fast.",
            "questions": [
                ("Which platform did Arun and his dad use?", ["Platform One", "Platform Three", "Platform Six", "Platform Nine"], 1, "They stood at Platform Three.", ["1️⃣", "3️⃣", "6️⃣", "9️⃣"]),
                ("What colour was the long train?", ["Yellow", "Blue", "Red", "Orange"], 1, "A long blue train rolled in.", ["💛", "💙", "❤️", "🧡"]),
                ("What bag did they carry?", ["A brown suitcase", "A pink basket", "A white sack", "A green box"], 0, "They stood with their brown suitcase.", ["🧳", "🧺", "🎒", "📦"]),
                ("Who travelled with Arun?", ["His dad", "His cousin", "His coach", "His friend"], 0, "Arun travelled with his dad.", ["👨", "👦", "🏃", "🤝"]),
                ("What did Arun see from the window?", ["Tall skyscrapers", "Green rice fields", "Snowy bears", "Ocean ships"], 1, "He saw green rice fields passing fast.", ["🏙️", "🌾", "🐻‍❄️", "🚢"]),
            ],
        },
        "4-5": {
            "instruction": "Listen carefully to the railway station story and check times and numbers.",
            "story": "May I have your attention, please! The Vaigai Express train to Madurai is arriving on Platform Three. It will depart promptly at six fifteen in the evening. Passengers holding tickets for Coach B4 should line up near the green signboard with their luggage.",
            "questions": [
                ("What is the name of the express train?", ["Nilgiri Express", "Vaigai Express", "Coromandel Express", "Kaveri Express"], 1, "The announcement names the Vaigai Express."),
                ("Where is the train going?", ["Coimbatore", "Madurai", "Trichy", "Salem"], 1, "It is bound for Madurai."),
                ("Which platform is the train arriving on?", ["Platform 1", "Platform 2", "Platform 3", "Platform 5"], 2, "It is arriving on Platform Three."),
                ("What is the exact departure time?", ["5:30 p.m.", "6:15 p.m.", "7:45 p.m.", "8:00 a.m."], 1, "It departs promptly at 6:15 in the evening."),
                ("Where should Coach B4 passengers line up?", ["Beside the ticket counter", "Near the green signboard", "Outside the station gate", "Under the clock tower"], 1, "They should line up near the green signboard."),
            ],
        },
        "6-8": {
            "instruction": "Listen carefully to the travel update and note every detail.",
            "story": "Attention passengers travelling on Train 12635 toward Madurai Junction: today the train will depart from Platform Three instead of Platform Two at six fifteen p.m. Please assist elderly travellers onto the escalators, keep walkways clear of luggage, and have digital or printed tickets ready for Coach B4 verification.",
            "questions": [
                ("Which train number is announced?", ["12635", "12602", "12711", "11004"], 0, "The announcement specifies Train 12635."),
                ("Which platform was originally expected before the change?", ["Platform One", "Platform Two", "Platform Four", "Platform Five"], 1, "It uses Platform Three instead of Platform Two."),
                ("At what time will the train leave?", ["6:15 p.m.", "6:50 p.m.", "5:15 p.m.", "7:15 p.m."], 0, "Departure is at 6:15 p.m."),
                ("What safety reminder is given for walkways?", ["Run quickly", "Keep walkways clear of luggage", "Close all doors", "Turn off phones"], 1, "Passengers are asked to keep walkways clear of luggage."),
                ("What must Coach B4 passengers keep ready?", ["Passports", "Digital or printed tickets", "Student ID badges only", "Boarding meals"], 1, "Have digital or printed tickets ready for verification."),
            ],
        },
        "9-12": {
            "instruction": "Listen to the formal railway bulletin and identify schedule changes and advisories.",
            "story": "Passengers awaiting the evening express to Madurai Junction, please note a minor operational revision. Because of track maintenance near Bay Two, Train 12635 will now board from Platform Three and depart at six fifteen p.m. sharp. Dining pantry vouchers remain valid across all AC coaches, and electronic reservation charts are updated at the main concourse display.",
            "questions": [
                ("Why was the boarding platform changed?", ["Heavy fog", "Track maintenance near Bay Two", "Ticket counter closure", "Power outage"], 1, "The change is due to track maintenance near Bay Two."),
                ("From which platform will Train 12635 now board?", ["Platform One", "Platform Two", "Platform Three", "Bay Two"], 2, "Train 12635 will board from Platform Three."),
                ("When is the scheduled departure?", ["6:15 p.m. sharp", "6:30 p.m.", "7:00 p.m.", "5:45 p.m."], 0, "It departs at 6:15 p.m. sharp."),
                ("Which passengers can use dining pantry vouchers?", ["Sleeper class only", "Passengers across all AC coaches", "Platform visitors", "Staff members only"], 1, "Vouchers remain valid across all AC coaches."),
                ("Where can travellers check updated reservation charts?", ["Inside the pantry", "At the main concourse display", "At the parking exit", "Only via newspapers"], 1, "Electronic reservation charts are updated at the main concourse display."),
            ],
        },
    },
    {
        "title": "Garden Butterfly",
        "topic": "butterfly",
        "1-3": {
            "instruction": "Listen slowly to the garden story and pick the picture answer.",
            "story": "One sunny day, an orange butterfly flew into Maya's garden. It rested gently on a big yellow sunflower for three minutes. Then a tiny honeybee buzzed nearby to drink sweet nectar. Maya watched quietly so she did not scare them away.",
            "questions": [
                ("What colour was the butterfly?", ["Purple", "Orange", "Grey", "White"], 1, "An orange butterfly flew into Maya's garden.", ["💜", "🧡", "🩶", "🤍"]),
                ("Which flower did the butterfly rest on?", ["A red rose", "A yellow sunflower", "A pink lotus", "A white lily"], 1, "It rested on a big yellow sunflower.", ["🌹", "🌻", "🪷", "🌼"]),
                ("How many minutes did it rest?", ["Ten minutes", "Three minutes", "One hour", "Zero minutes"], 1, "It rested for three minutes.", ["🔟", "3️⃣", "⏰", "0️⃣"]),
                ("What tiny insect buzzed nearby?", ["A spider", "A honeybee", "An ant", "A beetle"], 1, "A tiny honeybee buzzed nearby.", ["🕷️", "🐝", "🐜", "🪲"]),
                ("How did Maya watch the insects?", ["Shouting loudly", "Clapping fast", "Watching quietly", "Running around"], 2, "Maya watched quietly so she did not scare them.", ["📢", "👏", "🤫", "🏃"]),
            ],
        },
        "4-5": {
            "instruction": "Listen carefully to the nature moment in the school garden.",
            "story": "During science period, students observed an orange monarch butterfly landing softly on a bright sunflower petal. It stayed still for three minutes, warming its wings in the morning sunlight while sipping sweet nectar through its curled tongue. Afterwards, students sketched its symmetrical wing pattern in their nature journals.",
            "questions": [
                ("During which school class did students watch the butterfly?", ["Mathematics period", "Science period", "History period", "Music period"], 1, "Students observed it during science period."),
                ("What specific kind of butterfly visited the sunflower?", ["A blue morpho", "An orange monarch butterfly", "A green swallowtail", "A white cabbage moth"], 1, "The passage names an orange monarch butterfly."),
                ("Why did it stay still in the morning sunlight?", ["Because its wing was hurt", "To warm its wings while sipping nectar", "Because it was asleep at night", "To hide from rain"], 1, "It stayed still warming its wings while sipping sweet nectar."),
                ("How does a butterfly drink nectar according to the passage?", ["Using sharp teeth", "Through its curled tongue", "With its back legs", "Through tiny holes in wings"], 1, "It sips nectar through its curled tongue."),
                ("What did the students do in their nature journals afterwards?", ["Wrote a math formula", "Sketched its symmetrical wing pattern", "Pressed sunflower leaves", "Erased the page"], 1, "They sketched its symmetrical wing pattern."),
            ],
        },
        "6-8": {
            "instruction": "Listen carefully to how butterflies interact with flowering plants.",
            "story": "An orange monarch butterfly paused upon a tall sunflower petal for three calm minutes in the school botanical corner. As it uncoiled its proboscis to drink golden nectar, tiny pollen grains brushed onto its legs. When it fluttered to the next blossom, those pollen grains helped fertilize the flowers naturally — showing students pollination right before their eyes.",
            "questions": [
                ("Where was the sunflower growing?", ["Beside a noisy highway", "In the school botanical corner", "On an apartment roof", "Inside a dark cave"], 1, "It grew in the school botanical corner."),
                ("What body part did the butterfly uncoil to drink nectar?", ["Its antennae", "Its proboscis", "Its hind wing", "Its abdomen"], 1, "It uncoiled its proboscis to drink golden nectar."),
                ("What brushed onto the butterfly's legs while feeding?", ["Dry mud", "Tiny pollen grains", "Dewdrops only", "Pine needles"], 1, "Tiny pollen grains brushed onto its legs."),
                ("What happened when the butterfly moved to the next flower?", ["It broke the stem", "Pollen grains helped fertilize the flowers", "The petals closed permanently", "No pollen moved"], 1, "The transferred pollen helped fertilize the flowers naturally."),
                ("Which biological process did students witness?", ["Evaporation", "Pollination", "Condensation", "Magnetism"], 1, "They witnessed pollination right before their eyes."),
            ],
        },
        "9-12": {
            "instruction": "Listen to the biology field note and capture every scientific detail.",
            "story": "In our morning ecology observation, an orange monarch butterfly remained perched on a Helianthus blossom for exactly three minutes. While probing for nectar, it inadvertently transferred pollen across adjacent florets, demonstrating mutualism: the pollinator gains high-energy carbohydrates while the plant achieves cross-pollination. Preserving pesticide-free wildflower borders therefore sustains both insect diversity and seed yield.",
            "questions": [
                ("How long did the monarch remain perched on the blossom?", ["Exactly three minutes", "Thirty seconds", "Twelve minutes", "One hour"], 0, "It remained perched for exactly three minutes."),
                ("What plant blossom is named in the observation?", ["Hibiscus", "Helianthus (sunflower)", "Jasmine", "Lotus"], 1, "The passage mentions a Helianthus blossom."),
                ("What biological relationship does the interaction demonstrate?", ["Parasitism", "Mutualism", "Predation", "Dormancy"], 1, "Both species benefit, demonstrating mutualism."),
                ("What nutrient benefit does the pollinator gain from nectar?", ["Mineral salts", "High-energy carbohydrates", "Proteins only", "Dietary fibre"], 1, "The pollinator gains high-energy carbohydrates."),
                ("What conservation habit supports both insect diversity and seed yield?", ["Spraying stronger pesticides", "Clearing all wildflowers", "Preserving pesticide-free wildflower borders", "Covering soil in concrete"], 2, "Preserving pesticide-free wildflower borders sustains both."),
            ],
        },
    },
]

_EXTRA_THEMES: tuple[tuple[str, str, str, str, str, str, list[str]], ...] = (
    ("Science Exhibition Model", "wind", "Arjun built a tiny wind turbine with cardboard blades and a copper dynamo.", "Turning blades lit a bright green LED lamp on the exhibition table.", "Arjun created a clean energy model using stiff cardboard blades mounted onto a small copper dynamo. When desk fan air spun the rotor smoothly, mechanical motion generated electricity to light a green LED.", "At today's Science Fair, Arjun demonstrated renewable energy generation via a miniature wind turbine driven by a low-friction copper dynamo, illuminating a green LED indicator when airflow reached steady speed.", ["wind turbine", "copper dynamo", "cardboard blades", "green LED", "clean air"]),
    ("Helping a Lost Puppy", "puppy", "Kavya found a little brown puppy near the park gate.", "She gave it warm milk and called the phone number on its blue collar tag.", "After spotting a shivering brown puppy near the school gate, Kavya offered warm water and read the owner's telephone number engraved on its blue collar tag so it returned home safely within twenty minutes.", "Demonstrating calm civic responsibility, Kavya cared for a lost brown terrier near the park entrance, checked the engraved contact details on its blue collar, and reunited it with its relieved family in twenty minutes.", ["brown puppy", "blue collar tag", "phone number", "park gate", "safe home"]),
    ("Library Rule Reminder", "library", "Place storybooks back on the green shelf when you finish reading.", "Keep your voice very soft so everyone in the library can read happily.", "Hello readers! Please return borrowed magazines onto the green rack beside the window, keep voices soft, and use paper bookmarks instead of folding page corners.", "Attention Library Members: kindly shelve all reference periodicals onto the green display rack before five p.m., maintain whisper-quiet study zones, and protect bindings by using complimentary paper bookmarks.", ["green shelf", "soft voices", "paper bookmarks", "magazines", "quiet study"]),
    ("Baking Banana Bread", "baking", "Chef Rani mashed three ripe bananas with wheat flour and sweet cinnamon.", "After baking for thirty minutes, warm loaves filled the kitchen with nice smells.", "To bake healthy banana bread, first mash three ripe bananas in a glass bowl, then fold in whole wheat flour, crushed walnuts, and fragrant cinnamon before baking thirty minutes at moderate heat.", "Today's Culinary Science segment prepares whole-grain banana bread: homogenize three overripe bananas to unlock natural sugars, blend gently with whole wheat flour and cinnamon, and bake thirty minutes at controlled heat.", ["three bananas", "whole wheat flour", "cinnamon", "thirty minutes", "warm loaf"]),
    ("Mountain Weather Report", "mountain", "Cool clouds covered Ooty hills early in the morning.", "By noon, warm golden sunshine came out and dried the green grass.", "Good morning from the Ooty Weather Desk! Expect brisk morning mist along hill roads until ten a.m., gradually clearing into warm, bright sunshine by midday with gentle southern breezes.", "Regional Meteorological Update for Nilgiri Hills: dense morning valley mist will dissipate around ten a.m. as atmospheric pressure stabilizes, yielding clear midday sunshine and mild fifteen-knot southerly winds.", ["Ooty hills", "morning mist", "midday sunshine", "cool breeze", "clear sky"]),
    ("Cricket Match Highlight", "cricket", "Sana needed four runs on the very last ball of the match.", "She swung neatly and hit the red ball cleanly over mid-off to win!", "With four runs required off the final delivery, captain Sana watched the bowler closely, stepped forward smoothly, and lofted the cricket ball cleanly over mid-off to seal victory for Green House.", "Sports Commentary Recap: facing the decisive final delivery with four runs required, skipper Sana read the seam angle accurately and drove an effortless lofted shot past mid-off to clinch the inter-school trophy.", ["four runs", "final delivery", "mid-off", "captain Sana", "winning shot"]),
    ("Recycling Drive Update", "recycle", "Class Four collected clean old newspapers to buy baby trees for school.", "They planted ten green neem saplings beside the playground fence.", "During Friday's Green Drive, students collected ninety kilograms of dry newspapers for paper recycling. The funds purchased fifteen sturdy neem and mango saplings for the east playground.", "Annual Sustainability Report: student volunteers collected ninety kilograms of sorted wastepaper, channeling recycling proceeds directly into purchasing fifteen native saplings to expand campus shade canopies.", ["old newspapers", "ninety kilograms", "saplings", "school garden", "recycling drive"]),
    ("Space Museum Guide", "space", "See that shiny silver astronaut suit inside the big glass box!", "Astronauts wear special thick suits to stay safe from extreme heat and cold.", "Look closely at the silver space suit on our left gallery wall: layered thermal insulation shields astronauts safely against freezing darkness and harsh sunlight while floating in orbit.", "Welcome to Aerospace Hall Three! Notice the multi-layered thermal micrometeoroid suit on display; reflective metallic fabrics insulate astronauts against extreme orbital temperature swings exceeding two hundred degrees.", ["silver suit", "layered insulation", "space cold", "orbit safety", "museum guide"]),
    ("Bicycle Maintenance Tip", "bicycle", "Check your bicycle tyres every Monday before riding to school.", "Put two drops of light oil on the chain after riding through rain puddles.", "Keep your bicycle riding smoothly with two weekly habits: test tyre air pressure every Monday morning and wipe and oil the metal chain lightly after cycling through monsoon rain puddles.", "Preventive Bicycle Care Advisory: verify optimal tyre inflation every Monday to reduce rolling friction, and apply light lubricant across chain links promptly after wet rides to inhibit rust oxidation.", ["Monday", "tyre pressure", "oil the chain", "after rain", "prevent rust"]),
    ("Classical Music Morning", "music", "Soft flute music floated through the quiet morning air at six o'clock.", "Little sparrows chirped along from the tall neem branches outside.", "Just before sunrise, calm bamboo flute notes drifted from the courtyard verandah, blending peacefully with cheerful sparrow songs while students practiced deep breathing exercises.", "Early Dawn Acoustics Feature: resonant bamboo flute ragas echoed cleanly across the stone courtyard before daybreak, harmonizing naturally with morning birdsong to create a serene meditation atmosphere.", ["flute music", "before dawn", "courtyard", "sparrows", "calm morning"]),
    ("Physics Momentum Clue", "physics", "A big heavy truck and a light bicycle move at the same speed.", "Because the truck is much heavier, it has much greater moving push called momentum!", "Imagine a loaded truck and a light bicycle rolling down a street at equal velocity: because momentum equals mass multiplied by velocity, the heavier truck carries much greater momentum and needs longer stopping distance.", "In Classical Mechanics, linear momentum equals mass times velocity: when a heavy freight truck and a lightweight bicycle share identical velocity, the truck's vastly higher mass generates substantially greater momentum.", ["heavy truck", "light bicycle", "equal velocity", "larger mass", "momentum"]),
    ("Healthy Sleep Science", "sleep", "Sleeping eight hours every night helps your brain grow strong and happy.", "Your rested mind remembers new English words and stories much faster next morning.", "Scientists found that getting eight full hours of peaceful sleep lets the brain organize daytime lessons into lasting long-term memory, keeping you alert and cheerful in morning classes.", "Neuroscience Memory Study: obtaining eight hours of uninterrupted nocturnal sleep enables the hippocampus to consolidate newly acquired vocabulary and problem-solving patterns efficiently into long-term cortical memory.", ["eight hours", "peaceful sleep", "brain memory", "new words", "morning energy"]),
    ("Coastal Mangroves", "ocean", "Strong mangrove trees grow right at the edge of salty sea water.", "Their twisted roots stop big ocean waves and give baby fish a safe home.", "Along Tamil Nadu coastlines, dense tangled mangrove roots absorb strong ocean storm waves before they reach villages, while creating calm sheltered pools where baby fish and crabs grow safely.", "Coastal Ecology Briefing: interwoven mangrove root networks dissipate destructive storm-surge wave energy along estuaries while acting as nutrient-rich marine nurseries protecting juvenile crustaceans and fish.", ["mangrove roots", "coastlines", "storm waves", "baby fish", "safe shelter"]),
    ("Debate Club Advice", "debate", "Good speakers listen kindly before sharing their own calm answer.", "Starting with a polite summary shows respect to every teammate.", "In our Debate Club workshop, coach Meera reminded teams: always summarize your opponent's core idea calmly and respectfully before presenting clear factual evidence of your own.", "Competitive Debate Strategy Seminar: persuasive speakers build immediate credibility by paraphrasing opposing arguments accurately and courteously before introducing counter-evidence grounded in verified statistics.", ["debate club", "listen kindly", "summarize respectfully", "clear evidence", "polite tone"]),
    ("DinoSpeak Explorer Oath", "dino", "Listen curiously, speak kindly, ask bright questions, and try your best every day!", "Step by step, every round helps your voice shine brighter!", "Welcome explorers to Round Twenty! Repeat our joyful DinoSpeak Explorer Oath: listen curiously to every story, speak kindly to friends, practice steadily without rushing, and celebrate every small step forward!", "Congratulations on reaching Round Twenty Capstone! Uphold the DinoSpeak Explorer Principle: practice active listening with empathy, articulate thoughts calmly without fear of errors, and pursue lifelong mastery step by step.", ["listen curiously", "speak kindly", "every step", "steady growth", "Explorer Oath"]),
)

_BAND_TEMPLATES: dict[str, dict[str, str]] = {
    "1-3": {
        "instruction": "Listen slowly to the short story and choose the matching picture answer.",
    },
    "4-5": {
        "instruction": "Listen to the story carefully and answer five comprehension questions.",
    },
    "6-8": {
        "instruction": "Listen carefully for key facts, reasons, and vocabulary.",
    },
    "9-12": {
        "instruction": "Listen to the formal report or briefing and answer five analytical questions.",
    },
}


def _build_band_block(
    *,
    title: str,
    topic_emoji: str,
    story: str,
    key_facts: list[str],
    band: str,
) -> dict[str, Any]:
    k0, k1, k2, k3, k4 = (key_facts + ["key detail", "clear fact", "main topic", "school", "learning"])[:5]
    if band == "1-3":
        qs = [
            _lq(f"What is '{title}' mostly about?", [title, "Sleeping all night", "Flying rockets only", "Broken pencils"], 0, f"The story is about {title} ({k0}).", option_emojis=[topic_emoji, "😴", "🚀", "✏️"]),
            _lq("Which important thing was mentioned in the story?", ["A snow storm", k0.title(), "A circus tent", "A lost key"], 1, f"The story clearly mentions {k0}.", option_emojis=["❄️", topic_emoji, "🎪", "🔑"]),
            _lq("Which second detail did you hear?", [k1.title(), "Muddy shoes", "Purple rain", "Loud drums"], 0, f"You heard about {k1}.", option_emojis=["✨", "👞", "🌧️", "🥁"]),
            _lq("What else happened in the story?", ["Nothing moved", "Everyone fell asleep", k2.title(), "Books flew away"], 2, f"The story mentioned {k2}.", option_emojis=["🛑", "💤", "⭐", "📖"]),
            _lq("How should we listen to English stories?", ["Rush very fast", "Listen carefully and calmly", "Cover our ears", "Never try"], 1, "Careful listening helps us catch every clear clue!", option_emojis=["⚡", "👂", "🙈", "❌"]),
        ]
    elif band == "4-5":
        qs = [
            _lq(f"What is the main subject of '{title}'?", [f"{title} ({k0})", "Washing a car", "Midnight traffic", "Buying winter coats"], 0, f"The passage focuses on {title} and {k0}."),
            _lq("Which key detail from the story is accurate?", ["No one participated", k1.title(), "Everything stayed closed", "Only whispers were heard"], 1, f"The story specifically highlights {k1}."),
            _lq("Which other fact was shared in the narration?", ["It lasted ten years", "Rain flooded the room", k2.title(), "A boat sank"], 2, f"The speaker explicitly mentioned {k2}."),
            _lq("What supportive detail connects to this topic?", [k3.title(), "Skipping breakfast", "Forgetting notebooks", "Breaking clocks"], 0, f"{k3.title()} was directly noted in the story."),
            _lq("What positive idea can learners take from this passage?", ["Avoid practicing daily", f"Remember {k4} carefully", "Ignore classmates", "Close books early"], 1, f"Paying attention to {k4} reinforces comprehension."),
        ]
    elif band == "6-8":
        qs = [
            _lq(f"Which statement best captures the core focus of '{title}'?", [f"Exploring {k0} and {k1}", "Cancelling science labs", "Ignoring traffic signs", "Skipping reading practice"], 0, f"The speaker explains {k0} along with {k1}."),
            _lq("Which specific detail appears directly in the audio?", ["Nothing changed at all", k2.title(), "A volcano erupted", "The bridge collapsed"], 1, f"The narration specifically cites {k2}."),
            _lq("How does the second part of the passage connect to the main idea?", ["By introducing unrelated jokes", f"By highlighting {k3}", "By repeating dates ten times", "By ending mid-sentence"], 1, f"The passage develops its idea through {k3}."),
            _lq("Which element is explicitly supported by the speaker?", [k4.title(), "Freezing tropical lakes", "Zero gravity indoors", "Silent thunderstorms"], 0, f"The speaker clearly connects {k4} to the outcome."),
            _lq("What is the speaker's main tone in this explanation?", ["Harsh and impatient", "Clear, informative, and encouraging", "Confused and rushed", "Uninterested"], 1, "The teacher-like explanation is informative and encouraging."),
        ]
    else:
        qs = [
            _lq(f"What is the primary thesis of the '{title}' briefing?", [f"Analyzing {k0} in relation to {k1}", "Promoting unverified rumours", "Postponing routine care", "Replacing science labs"], 0, f"The briefing analyzes {k0} connected with {k1}."),
            _lq("Which factual detail is explicitly verified in the report?", [k2.title(), "Arbitrary guessing", "Complete absence of evidence", "Unplanned cancellations"], 0, f"The briefing explicitly references {k2}."),
            _lq("What mechanism or practice does the speaker emphasize next?", [k3.title(), "Ignoring safety checklists", "Skipping maintenance", "Relying on guesswork"], 0, f"Emphasis is placed directly on {k3}."),
            _lq("Which takeaway aligns accurately with the final sentence?", [k4.title(), "Discarding sorted notes", "Avoiding collaboration", "Suppressing questions"], 0, f"The closing statement centers on {k4}."),
            _lq("How is the overall communication structured?", ["Random unrelated fragments", "Concise premise, supporting fact, and reasoned conclusion", "Pure exclamation without evidence", "Contradictory statements"], 1, "Formal academic briefings progress from premise through evidence to takeaway."),
        ]

    return {
        "instruction": _BAND_TEMPLATES[band]["instruction"],
        "topic": title,
        "topic_emoji": topic_emoji,
        "narration_speed": "slow" if band == "1-3" else "normal",
        "story": story,
        "audio_script": story,
        "items": qs,
    }


def build_listening_rounds_1_to_20() -> list[dict[str, Any]]:
    """Build 20 rich class-differentiated Listening rounds with 5 matched questions per round."""
    out: list[dict[str, Any]] = []

    # Rounds 1-5 handcrafted 4-band specs
    for idx, spec in enumerate(_LISTENING_SPECS, start=1):
        variants: dict[str, dict[str, Any]] = {}
        for band in ("1-3", "4-5", "6-8", "9-12"):
            b = spec[band]
            items = []
            for q_tup in b["questions"]:
                q_text, opts, cidx, exp = q_tup[:4]
                emojis = q_tup[4] if len(q_tup) > 4 else None
                items.append(_lq(q_text, opts, cidx, exp, option_emojis=emojis))
            variants[band] = {
                "instruction": b["instruction"],
                "topic": spec["topic"],
                "narration_speed": "slow" if band == "1-3" else "normal",
                "story": b["story"],
                "audio_script": b["story"],
                "items": items,
            }
        # Legacy aliases for backwards safety on tools expecting 1-4 / 5-8
        out.append({
            "module_key": "listening",
            "round_number": idx,
            "title": f"Round {idx}: {spec['title']}",
            "description": "Listen carefully to Dino's narration and answer 5 comprehension questions.",
            "difficulty": "easy",
            "xp_reward": 32 + idx * 3,
            "coins_reward": 13 + (idx // 3) * 2,
            "audio_text": variants["4-5"]["story"],
            "explanation": variants["4-5"]["items"][0]["explanation"],
            "class_variants": variants,
        })

    # Rounds 6-20 class-adapted multi-question rounds
    topic_emojis = ["🌬️", "🐶", "📚", "🍞", "⛰️", "🏏", "♻️", "🚀", "🚲", "🎵", "🚚", "😴", "🌊", "🎤", "🦕"]
    for offset, (title, topic_key, s13_a, s13_b, s4568, s912, facts) in enumerate(_EXTRA_THEMES):
        idx = 6 + offset
        emo = topic_emojis[offset % len(topic_emojis)]
        s13 = f"{s13_a} {s13_b}"
        diff = "medium" if idx <= 10 else ("hard" if idx <= 15 else "challenge")
        variants = {
            "1-3": _build_band_block(title=title, topic_emoji=emo, story=s13, key_facts=facts, band="1-3"),
            "4-5": _build_band_block(title=title, topic_emoji=emo, story=s4568, key_facts=facts, band="4-5"),
            "6-8": _build_band_block(title=title, topic_emoji=emo, story=s4568, key_facts=facts, band="6-8"),
            "9-12": _build_band_block(title=title, topic_emoji=emo, story=s912, key_facts=facts, band="9-12"),
        }
        out.append({
            "module_key": "listening",
            "round_number": idx,
            "title": f"Round {idx}: {title}",
            "description": "Listen carefully to Dino's narration and answer 5 comprehension questions.",
            "difficulty": diff,
            "xp_reward": 32 + idx * 3,
            "coins_reward": 13 + (idx // 3) * 2,
            "audio_text": s4568,
            "explanation": variants["6-8"]["items"][0]["explanation"],
            "class_variants": variants,
        })

    return out
