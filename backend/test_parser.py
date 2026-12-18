import unittest

from backend.parser import parse_document

TEXTBOOK_EN = [
    (1, """CONTENTS
1. Gravitation ........ 1
2. Periodic Classification of Elements ........ 15
3. Chemical Reactions and Equations ........ 30
4. Effects of Electric Current ........ 45"""),
    (2, """1. Gravitation
We have learnt about gravity in the previous standard.
1. Gravity pulls objects towards the earth.
What happens when you throw a ball upwards?"""),
    (3, """The value of g is 9.8 m/s2.
2.5 m/s is a speed.
Exercises
1. Study the entries in the following table and rewrite them.
2. Answer the following questions.
a. What is the difference between mass and weight of an object?
b. Will the direction of force change?
c. Explain why the value of g is zero at the centre of the earth.
3. Explain the following
a. Kepler's laws in detail.
4. Solve the following examples.
a. An object takes 5 s to reach the ground from a height of 5 m on a planet. What is the value of g on the planet? (Ans: 0.4 m/s2)
5. Fill in the blanks.
a. The SI unit of force is ______.
b. The value of G is ______ ."""),
    (4, """14
2. Periodic Classification of Elements
Mendeleev arranged elements by atomic mass.
Exercise
1. Choose the correct alternative.
(1) Which element has the smallest atom?
(a) Na (b) Mg (c) Cl (d) Si
(2) Which of the following is a metalloid?
(a) Na (b) Mg (c) Si (d) Cl"""),
]

TEXTBOOK_MR = [
    (1, """१. गुरुत्वाकर्षण
आपण मागील इयत्तेत गुरुत्वाकर्षणाबद्दल शिकलो.
स्वाध्याय
१. खालील प्रश्नांची उत्तरे लिहा.
अ. वस्तुमान व वजन यांतील फरक काय आहे?
आ. गुरुत्वाकर्षणाचा सार्वत्रिक सिद्धांत स्पष्ट करा.
२. रिकाम्या जागी योग्य शब्द लिहा.
अ. बलाचे SI एकक ______ आहे."""),
    (2, """२. मूलद्रव्यांचे आवर्ती वर्गीकरण
मेंडेलीव्हने मूलद्रव्यांची मांडणी केली.
स्वाध्याय
१. कारणे द्या.
अ. आवर्तात डावीकडून उजवीकडे जाताना अणूची त्रिज्या कमी होते."""),
]

GUIDE_EN = [
    (1, """Chapter 1 Gravitation
Textbook Questions
1. Answer the following questions.
(a) What is the difference between mass and weight?
Ans. Mass is the amount of matter.
1. Mass is constant.
2. Weight changes with place.
(b) Why is g zero at the centre of the earth?
Answer: Because the forces cancel.
Additional Questions
1. Define free fall.
Ans. When an object falls only under gravity.
2. State Newton's universal law of gravitation. (2 marks)
Ans: Every object attracts every other object."""),
    (2, """Model Question Paper 1
Time: 2 Hours Total Marks: 40
General Instructions:
1. All questions are compulsory.
2. Use of calculator is not allowed.
Q.1 (A) Choose the correct alternative. [5]
(1) The SI unit of G is
(a) N (b) Nm2/kg2 (c) kg (d) m
(2) Which is a metalloid?
(a) Na (b) Si (c) Cl (d) Mg
(B) Answer the following. [3]
(1) What is free fall?
(2) What is escape velocity?
(3) State Kepler's first law.
Q.2 Give scientific reasons (any two) [4]
(1) Ice floats on water.
(2) The sky appears blue.
Q.3 Describe Kepler's laws in detail. [5]"""),
]

PAPER_MR = [
    (1, """नमुना प्रश्नपत्रिका
वेळ : ३ तास एकूण गुण : ८०
सूचना :
१. सर्व प्रश्न सोडवणे आवश्यक आहे.
प्र. १ योग्य पर्याय निवडा. [५]
(१) बलाचे एकक कोणते?
(२) गुरुत्वीय त्वरणाचे मूल्य किती?
प्र. २ सविस्तर उत्तरे लिहा. [८]
(१) केप्लरचे नियम स्पष्ट करा.
(२) न्यूटनचा सिद्धांत सिद्ध करा."""),
]


def texts(result, **filters):
    return [
        q["text"]
        for q in result["questions"]
        if all(q[key] == value for key, value in filters.items())
    ]


class TextbookTests(unittest.TestCase):
    def test_english_textbook_lessons_and_exercise_questions(self):
        result = parse_document(TEXTBOOK_EN, "textbook", "en")
        lessons = {q["lesson_title"] for q in result["questions"]}
        self.assertEqual(lessons, {"Gravitation", "Periodic Classification of Elements"})

        gravitation = texts(result, lesson_number="1")
        self.assertIn("What is the difference between mass and weight of an object?", gravitation)
        self.assertIn("Will the direction of force change?", gravitation)
        self.assertIn("Explain the following: Kepler's laws in detail.", gravitation)
        self.assertIn("Fill in the blanks: The SI unit of force is ______.", gravitation)
        self.assertIn("Study the entries in the following table and rewrite them.", gravitation)
        # Narrative text before "Exercises" is not a question.
        self.assertFalse(any("Gravity pulls" in t or "previous standard" in t for t in gravitation))
        self.assertFalse(any(t.startswith("5 m/s") for t in gravitation))
        # Answers printed in brackets stay with their question.
        example = next(t for t in gravitation if t.startswith("An object takes 5 s"))
        self.assertTrue(example.endswith("What is the value of g on the planet?"))

        mcqs = [q for q in result["questions"] if q["lesson_number"] == "2"]
        self.assertEqual(len(mcqs), 2)
        self.assertEqual({q["question_type"] for q in mcqs}, {"mcq"})
        self.assertIn("(a) Na (b) Mg (c) Cl (d) Si", mcqs[0]["text"])

        by_text = {q["text"]: q for q in result["questions"]}
        self.assertEqual(by_text["Fill in the blanks: The SI unit of force is ______."]["difficulty"], "easy")
        self.assertEqual(by_text["Explain the following: Kepler's laws in detail."]["difficulty"], "hard")
        self.assertEqual(by_text["Will the direction of force change?"]["difficulty"], "medium")
        self.assertEqual(result["model_papers"], [])

    def test_exercise_headings_labels_and_end_marks(self):
        pages = [
            (1, "Contents\n1. Field Visit ........ 1\n2. Location and Extent ........ 4\n3. Climate ........ 9\n4. Drainage ........ 15"),
            (3, "1. Field Visit\nA field visit is a way of learning.\nExercise\nAnswer in short :\n"
                "(1) Make a report on your field visit.\n(2) Outline the importance of field-visit.\n* * *\n8"),
            (4, "Preface :\nFriends! Since 6th standard we have been studying Geography.\n2. Location and Extent\n"
                "India and Brazil are large countries.\nExercise\n"
                # "Q 1." with a space, and a misprinted "?" inside the instruction
                "Q 1. Are the sentences right or wrong. ? Rewrite\nthe wrong ones\n"
                "(a) Brazil is mainly located in the Southern\nHemisphere.\n(b) Tropic of Capricorn passes through India.\n"
                "Q 2. Select the correct option\n(a) India's southernmost point is known as :\n(1) Lakshadweep (2) Indira Point\n"
                "(b) Which country is larger?\n(1) India (2) Brazil\n"
                # a capital letter in the sequence is still the next part
                "(C) Both the countries have ........... type of\ngovernment.\n(1) Military (2) Republic\n"
                "* * *\nQ 3. What is the capital of Brazil?\n13"),
        ]
        result = parse_document(pages, "textbook", "en")
        self.assertEqual(texts(result, lesson_number="1"), [
            "Answer in short: Make a report on your field visit.",
            "Answer in short: Outline the importance of field-visit.",  # the preface on the next page is not part of it
        ])
        lesson2 = texts(result, lesson_number="2")
        self.assertEqual(len(lesson2), 6, lesson2)
        self.assertTrue(lesson2[0].endswith("Brazil is mainly located in the Southern Hemisphere."))
        self.assertTrue(lesson2[4].startswith("Select the correct option: Both the countries have"))
        # "* * *" in the middle of a page (the other column's end) does not end the exercise.
        self.assertEqual(lesson2[5], "What is the capital of Brazil?")

    def test_marathi_textbook(self):
        result = parse_document(TEXTBOOK_MR, "textbook", "mr")
        self.assertEqual(
            texts(result, lesson_number="1"),
            [
                "वस्तुमान व वजन यांतील फरक काय आहे?",
                "खालील प्रश्नांची उत्तरे लिहा: गुरुत्वाकर्षणाचा सार्वत्रिक सिद्धांत स्पष्ट करा.",
                "रिकाम्या जागी योग्य शब्द लिहा: बलाचे SI एकक ______ आहे.",
            ],
        )
        lesson2 = [q for q in result["questions"] if q["lesson_number"] == "2"]
        self.assertEqual(lesson2[0]["lesson_title"], "मूलद्रव्यांचे आवर्ती वर्गीकरण")
        self.assertTrue(lesson2[0]["text"].startswith("कारणे द्या: "))


class GuideTests(unittest.TestCase):
    def test_guide_origins_answers_and_model_paper(self):
        result = parse_document(GUIDE_EN, "guide", "en")
        self.assertEqual(
            texts(result, origin="textbook"),
            ["What is the difference between mass and weight?", "Why is g zero at the centre of the earth?"],
        )
        self.assertEqual(
            texts(result, origin="guide"),
            ["Define free fall.", "State Newton's universal law of gravitation."],
        )
        stated = next(q for q in result["questions"] if q["text"].startswith("State Newton"))
        self.assertEqual((stated["marks"], stated["difficulty"]), (2, "medium"))
        # Answer text and numbered answer points are not questions.
        self.assertFalse(any("Mass is" in t or "Weight changes" in t for t in texts(result)))

        paper_questions = [q for q in result["questions"] if q["origin"] == "model_paper"]
        self.assertEqual(len(paper_questions), 8)
        self.assertEqual({q["lesson_title"] for q in paper_questions}, {"Model Question Paper 1"})

        (paper,) = result["model_papers"]
        self.assertEqual((paper["duration_minutes"], paper["total_marks"]), (120, 40))
        self.assertEqual(paper["general_instructions"], ["All questions are compulsory.", "Use of calculator is not allowed."])
        sections = [(s["question_type"], s["question_count"], s["marks_per_question"]) for s in paper["sections"]]
        self.assertEqual(
            sections,
            [("mcq", 2, 0), ("short_answer", 3, 1), ("short_answer", 2, 2), ("long_answer", 1, 5)],
        )


    def test_guide_sections_notes_and_misread_question_numbers(self):
        english = [
            (1, """Chapter 1 Gravitation
IMPORTANT POINTS
1.1 Free fall :
(1) What is free fall?
(2) An object falling only under gravity is in free fall.
QUESTIONS AND ANSWERS
Q. E¥ Give scientific reasons : (2 marks each)
(1) The moon does not fall on the earth.
(2) Ice floats on water.
Practice Set 1.1
(1) Find the weight of a 5 kg mass.
2 MARKS QUESTIONS
(1) State Kepler's second law."""),
        ]
        result = parse_document(english, "guide", "en")
        # Study notes are left out, also a point that asks a question.
        self.assertFalse(any("free fall" in t for t in texts(result)))
        # A boxed number misread by OCR ("Q. E¥") still heads its parts.
        self.assertEqual(
            texts(result, origin="guide"),
            [
                "Give scientific reasons : (2 marks each): The moon does not fall on the earth.",
                "Give scientific reasons : (2 marks each): Ice floats on water.",
                "State Kepler's second law.",
            ],
        )
        # After a reprinted textbook exercise, a marks heading begins the guide's own questions again.
        self.assertEqual(texts(result, origin="textbook"), ["Find the weight of a 5 kg mass."])

        marathi = [
            (1, """प्रकरण १ गुरुत्वाकर्षण
महत्त्वाचे मुद्दे
(1) मुक्त पतन म्हणजे काय?
सरावसंच १.१
(1) 5 kg वस्तुमानाचे वजन काढा.
१ गुणाचे लघूत्तरी प्रश्न
(1) केप्लरचा दुसरा नियम लिहा."""),
        ]
        result = parse_document(marathi, "guide", "mr")
        self.assertEqual(texts(result, origin="textbook"), ["5 kg वस्तुमानाचे वजन काढा."])
        self.assertEqual(texts(result, origin="guide"), ["केप्लरचा दुसरा नियम लिहा."])


BALBHARATI_MATHS = [
    (1, """INDEX
Chapters Pages
1. Linear Equations in Two Variables.................... 1 to 29
2. Quadratic Equations ....................................... 30 to 54
3. Arithmetic Progression ................................... 55 to 80
4. Financial Planning .......................................... 81 to 112
· Answers ....................................................... 169 to 176"""),
    (2, """1 Linear Equations in Two Variables
Let’s study.
Ex. (1) Solve the following simultaneous equations.
(1) 5x - 3y = 8; 3x + y = 2
Practice Set 1.1
Solve the following simultaneous equations.
(1) 3a + 5b = 26; a + 5b = 22 (2) x + 7y = 10; 3x - 2y = 7
Let’s learn.
Ex. (2) Solve : 3x + 2y = 29; 5x - y = 18
Practice Set 1.2
(1) Two numbers differ by 3. The sum of twice the smaller number and thrice
the greater number is 19. Find the numbers.
(2) The sum of father’s age and twice the age of his son is 70. Find their present ages."""),
    (3, """Problem Set - 1
1. Choose correct alternative for each of the following questions
(1) To draw graph of 4x + 5y = 19, Find y when x = 1.
(A) 4 (B) 3 (C) 2 (D) -3
2. Solve the following word problems.
(1) A two digit number and the number with digits interchanged add up to
143. In the given number the digit in unit’s place is 3 more than the digit in the ten’s place.
ê
3. Find m if (m - 12)x² + 2(m - 12) x + 2 = 0 has real and equal roots."""),
    (4, """Answers
1. Linear Equations In Two Variables
Practice Set 1.1
2. (1) (2, 4) (2) (3, 1)"""),
]


class BalbharatiTests(unittest.TestCase):
    def test_practice_and_problem_sets(self):
        questions = parse_document(BALBHARATI_MATHS, "textbook", "en")["questions"]
        texts = [q["text"] for q in questions]
        self.assertEqual(
            texts,
            [
                "Solve the following simultaneous equations: 3a + 5b = 26; a + 5b = 22",
                "Solve the following simultaneous equations: x + 7y = 10; 3x - 2y = 7",
                "Two numbers differ by 3. The sum of twice the smaller number and thrice the greater number is 19. "
                "Find the numbers.",
                "The sum of father’s age and twice the age of his son is 70. Find their present ages.",
                "Choose correct alternative for each of the following questions: To draw graph of 4x + 5y = 19, "
                "Find y when x = 1.\n(A) 4 (B) 3 (C) 2 (D) -3",
                "Solve the following word problems: A two digit number and the number with digits interchanged add "
                "up to 143. In the given number the digit in unit’s place is 3 more than the digit in the ten’s place.",
                "Find m if (m - 12)x² + 2(m - 12) x + 2 = 0 has real and equal roots.",
            ],
        )
        self.assertTrue(all(q["lesson_number"] == "1" for q in questions))
        self.assertEqual(questions[0]["lesson_title"], "Linear Equations in Two Variables")
        self.assertEqual([q["difficulty"] for q in questions][-2:], ["medium", "hard"])  # starred: hard
        self.assertEqual(questions[-3]["difficulty"], "easy")


class QuestionPaperTests(unittest.TestCase):
    def test_uploaded_paper_preserves_unseen_passage_and_poem_as_reading_material(self):
        passage = (
            "The students visited a stream near their school each week. They recorded the litter, "
            "spoke with nearby residents and found that a blocked drain carried waste into the water. "
            "Together, the students and residents cleared the drain, planted grasses along the bank "
            "and made a regular cleaning schedule. By the end of the term, the stream flowed more "
            "freely. Their work showed that careful observation and teamwork can improve a shared place."
        )
        poem = (
            "At dawn the patient fields awake, the silver river turns and shines. "
            "The sparrows stitch the sky with song above the orchard vines. "
            "A seedling lifts its folded hands; the wind moves softly through the grain. "
            "The day reminds us care and hope can bring the earth to life again."
        )
        result = parse_document(
            [
                (
                    1,
                    f"""Q.1 (A) Read the following passage and complete the activities.
A1. Answer the following question.
{passage}
A2. Suggest a suitable title.
Q.2 (A) Read the following poem and answer the activities.
{poem}
A1. State the central idea of the poem.
""",
                )
            ],
            "question_paper",
            "en",
        )

        materials = result["model_papers"][0]["reading_materials"]
        self.assertEqual([item["kind"] for item in materials], ["passage", "poem"])
        self.assertIn("blocked drain", materials[0]["text"])
        self.assertIn("patient fields", materials[1]["text"])
        self.assertNotIn("Answer the following question", materials[0]["text"])
        self.assertFalse(any("Read the following passage" in q["text"] for q in result["questions"]))

    def test_marathi_reading_material_is_extracted_without_activity_prompt(self):
        passage = (
            "गावातील विद्यार्थ्यांनी नदीची स्वच्छता करण्यासाठी एकत्र काम केले. त्यांनी नदीकाठचा कचरा "
            "गोळा केला, झाडे लावली आणि गावकऱ्यांना स्वच्छतेचे महत्त्व समजावून सांगितले. त्यांच्या "
            "प्रयत्नांमुळे नदीचे पाणी स्वच्छ झाले आणि परिसरातील लोकांना स्वच्छतेची सवय लागली."
        )
        result = parse_document(
            [
                (
                    1,
                    f"""प्र. १ (अ) खालील गद्यांश वाचून कृती करा.
{passage}
१) गद्यांशाचा मुख्य विचार लिहा.
२) विद्यार्थ्यांनी केलेली कोणतीही दोन कामे लिहा.
""",
                )
            ],
            "question_paper",
            "mr",
        )

        materials = result["model_papers"][0]["reading_materials"]
        self.assertEqual([item["kind"] for item in materials], ["passage"])
        self.assertIn("विद्यार्थ्यांनी नदीची स्वच्छता", materials[0]["text"])
        self.assertNotIn("कृती करा", materials[0]["text"])
        self.assertNotIn("मुख्य विचार", materials[0]["text"])

    def test_paper_header_fields_are_not_added_to_general_instructions(self):
        pages = [
            (
                1,
                """Special Practice Exam
History and Political Science
Std. : 10th
Seat No. : __________
Date : __________
Time : 2 Hours
Total Marks : 40
Notes :
1) All the activities/questions are compulsory.
Std. : 10th
Seat No. : __________
Date : __________
10Q119-1A
Q.1 (A) Choose the correct option.
(1) Who was the founder?
""",
            )
        ]
        result = parse_document(pages, "question_paper", "en")

        (paper,) = result["model_papers"]
        self.assertEqual(paper["duration_minutes"], 120)
        self.assertEqual(paper["total_marks"], 40)
        self.assertEqual(
            paper["general_instructions"],
            ["All the activities/questions are compulsory."],
        )

    def test_marathi_question_paper(self):
        result = parse_document(PAPER_MR, "question_paper", "mr")
        (paper,) = result["model_papers"]
        self.assertEqual(paper["title"], "नमुना प्रश्नपत्रिका")
        self.assertEqual((paper["duration_minutes"], paper["total_marks"]), (180, 80))
        self.assertEqual(paper["general_instructions"], ["सर्व प्रश्न सोडवणे आवश्यक आहे."])
        self.assertEqual(
            [(s["question_type"], s["question_count"], s["marks_per_question"]) for s in paper["sections"]],
            [("mcq", 2, 0), ("long_answer", 2, 4)],
        )
        self.assertEqual(len(result["questions"]), 4)
        self.assertTrue(all(q["origin"] == "model_paper" for q in result["questions"]))
        hard = [q for q in result["questions"] if q["difficulty"] == "hard"]
        self.assertEqual(len(hard), 2)


if __name__ == "__main__":
    unittest.main()


class MapGraphTests(unittest.TestCase):
    PAGES = [
        (1, "Contents\n1. Population ........ 1\n2. Urbanisation ........ 5\n3. Economy ........ 9\n4. Tourism ........ 12"),
        (5, "2. Urbanisation\n"
            "Can you tell ?\n"
            "Read the graph in fig 7.5 below and answer\n"
            "the following questions:\n"
            "What was the percentage of urbanisation\n"
            "in 1961?\n"
            "In which decade was urbanisation the\n"
            "highest?\n"
            "Geographical explanation\n"
            "It is clear from the above graph that the growth has been slow.\n"
            "Try this.\n"
            "Show the following animals in outline\n"
            "map of India with the help of signs and symbols.\n"
            "Bengal Tiger Lion\n"
            "Gangetic Dolphin\n"
            "Do you know ?\n"
            "Exercise\n"
            "Q 1. Answer in brief:\n"
            "(a) Draw a line graph of the urban population of Brazil.\n"
            "(b) Why is urbanisation slow in India?\n"),
    ]

    def test_activities_and_exercise_questions(self):
        questions = parse_document(self.PAGES, "textbook", "en")["questions"]
        by_type = {}
        for question in questions:
            by_type.setdefault(question["question_type"], []).append(question)
        graphs = by_type.get("graph", [])
        maps = by_type.get("map", [])
        read_graph = next(q for q in graphs if q["text"].startswith("Read the graph"))
        self.assertTrue(read_graph["needs_figure"])
        self.assertIn("fig 7.5", read_graph["text"])
        self.assertIn("(2) In which decade was urbanisation the highest?", read_graph["text"])
        draw = next(q for q in graphs if "Draw a line graph" in q["text"])
        self.assertFalse(draw["needs_figure"])
        outline = maps[0]
        self.assertFalse(outline["needs_figure"])
        self.assertIn("Bengal Tiger Lion, Gangetic Dolphin", outline["text"])
        self.assertTrue(all(q["lesson_number"] == "2" for q in questions))
