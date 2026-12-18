"""Original reading material and questions for full-length language papers."""

from copy import deepcopy
from typing import Any, Dict, List, Optional

CONTENT_MARKS = 20

_ORIGINAL = {
    "en": {
        "passage": {
            "title": "Unseen Passage",
            "text": (
                "When a group of students began visiting the old stream near their town, "
                "they expected to find a quiet place for birdwatching. Instead, they found "
                "plastic wrappers caught among the reeds and water that moved more slowly "
                "than it had the year before. Their science teacher asked them to observe "
                "the stream for a month before suggesting solutions. The students recorded "
                "where litter collected and spoke with people who lived nearby. They learned "
                "that a blocked drain was carrying waste into the water. With the residents' "
                "help, they cleared the drain, placed labelled bins along the path and made "
                "a weekly cleaning schedule. They also planted native grasses beside the "
                "bank, where the roots could hold the soil. By the end of the term, the "
                "stream was flowing more freely. The students understood that careful "
                "observation and steady teamwork can improve a shared place."
            ),
            "questions": [
                ("What did the students find beside the stream?", 2, "They found litter caught among the reeds and slow-moving water."),
                ("How did the students identify the cause of the waste?", 2, "They observed the stream and spoke with nearby residents."),
                ("Name two steps the students took with the residents.", 2, "They cleared the drain, placed labelled bins and made a weekly cleaning schedule. Any two."),
                ("Why did they plant native grasses beside the bank?", 2, "The roots could hold the soil."),
                ("Suggest a suitable title for the passage.", 2, "Answers may vary; a suitable title is “A Stream Restored by Teamwork”."),
            ],
        },
        "poem": {
            "title": "Poem",
            "text": (
                "At dawn the patient fields awake,\n"
                "A silver river turns and shines;\n"
                "The sparrows stitch the sky with song,\n"
                "And sunlight climbs the orchard vines.\n"
                "A seedling lifts its folded hands,\n"
                "The wind moves softly through the grain;\n"
                "The day reminds us: care and hope\n"
                "Can bring a tired earth to life again."
            ),
            "questions": [
                ("Write two pairs of rhyming words from the poem.", 2, "shine / vines; grain / again."),
                ("Identify one example of personification in the poem.", 2, "“The patient fields awake” or “A seedling lifts its folded hands.”"),
                ("What does the poem suggest about care and hope?", 3, "They can help renew and improve the natural world."),
                ("Describe one image from the poem and explain its effect.", 3, "Answers may vary; for example, the silver river suggests a bright, peaceful morning."),
            ],
        },
    },
    "mr": {
        "passage": {
            "title": "अपठित गद्यांश",
            "text": (
                "आमच्या गावाजवळची जुनी विहीर अनेक वर्षे दुर्लक्षित होती. उन्हाळ्यात "
                "पाण्याची टंचाई जाणवू लागल्यावर ग्रामपंचायतीने विहिरीची स्वच्छता करण्याचे "
                "ठरवले. गावातील तरुणांनी प्रथम परिसरातील प्लास्टिक आणि पालापाचोळा गोळा "
                "केला. ज्येष्ठ नागरिकांनी विहिरीच्या पाण्याचा पूर्वी कसा उपयोग केला जात "
                "असे, याच्या आठवणी सांगितल्या. शाळेतील विद्यार्थ्यांनी पाणी जपून वापरण्याचे "
                "फलक तयार केले. पावसाळ्यापूर्वी विहिरीभोवती पावसाचे पाणी जमिनीत मुरेल अशी "
                "चर तयार केली. काही महिन्यांनी विहिरीतील पाण्याची पातळी वाढली. गावकऱ्यांना "
                "समजले की पाणी वाचवण्यासाठी मोठ्या योजनांबरोबरच सामूहिक प्रयत्न आणि "
                "नियमित काळजीही महत्त्वाची असते."
            ),
            "questions": [
                ("विहिरीची स्वच्छता करण्याचे ग्रामपंचायतीने का ठरवले?", 2, "उन्हाळ्यात पाण्याची टंचाई जाणवू लागली होती."),
                ("तरुणांनी विहिरीच्या परिसरात कोणती दोन कामे केली?", 2, "त्यांनी प्लास्टिक व पालापाचोळा गोळा केला. (कोणतीही दोन योग्य कामे.)"),
                ("पावसाचे पाणी जमिनीत मुरण्यासाठी काय केले?", 2, "विहिरीभोवती चर तयार केली."),
                ("विहिरीतील पाण्याची पातळी कशामुळे वाढली?", 2, "सामूहिक प्रयत्न, स्वच्छता आणि पावसाचे पाणी मुरवण्याच्या उपायांमुळे."),
                ("गद्यांशाला योग्य शीर्षक द्या.", 2, "उत्तरे वेगवेगळी असू शकतात; उदाहरणार्थ, “गावाची विहीर पुन्हा जिवंत झाली”."),
            ],
        },
        "poem": {
            "title": "कविता",
            "text": (
                "पहाट हसली डोंगर माथी,\n"
                "दव चमकले हिरव्या पाती;\n"
                "पाखरांनी गाणे गाया,\n"
                "सूर्यकिरणांनी वाट सजवाया.\n"
                "रोपट्याने मान वर केली,\n"
                "वाऱ्याने त्याला मिठी घातली;\n"
                "जपू निसर्ग, वाढवू छाया,\n"
                "उद्याच्या जगाला देऊ माया."
            ),
            "questions": [
                ("कवितेतील निसर्गाची दोन दृश्ये लिहा.", 2, "उत्तरे वेगवेगळी असू शकतात; उदाहरणार्थ, दवाने चमकलेली हिरवी पाने आणि पहाटेचा डोंगर."),
                ("कवितेत वाऱ्याबद्दल कोणती कल्पना व्यक्त केली आहे?", 2, "वाऱ्याने रोपट्याला मिठी घातली आहे, अशी कल्पना व्यक्त केली आहे."),
                ("कवितेचा मुख्य संदेश काय आहे?", 3, "निसर्गाचे जतन करून पुढील पिढ्यांसाठी हिरवाई वाढवावी."),
                ("कवितेला योग्य शीर्षक द्या.", 3, "उत्तरे वेगवेगळी असू शकतात; उदाहरणार्थ, “निसर्गाची माया”."),
            ],
        },
    },
}


def _section(kind: str, language: str, uploaded: Optional[Dict[str, str]]) -> Dict[str, Any]:
    original = deepcopy(_ORIGINAL[language][kind])
    supplied = (uploaded or {}).get(kind)
    if supplied and len(supplied.get("text", "").strip()) >= 80:
        original["title"] = supplied.get("title") or original["title"]
        original["text"] = supplied["text"].strip()
        original["source"] = "uploaded"
        if language == "mr" and kind == "passage":
            generic = [
                ("गद्यांशाचा मुख्य विचार लिहा.", 2, "गद्यांशाच्या मुख्य विचाराचा योग्य उल्लेख."),
                ("गद्यांशातील कोणतेही दोन तपशील लिहा.", 2, "गद्यांशातील कोणतेही दोन अचूक तपशील."),
                ("गद्यांशावरून कोणता निष्कर्ष काढता येतो?", 2, "गद्यांशातील माहितीवर आधारित योग्य निष्कर्ष."),
                ("गद्यांशातील एक विचार स्वतःच्या शब्दांत स्पष्ट करा.", 2, "गद्यांशातील मुद्द्याचे योग्य स्पष्टीकरण."),
                ("गद्यांशाला योग्य शीर्षक द्या.", 2, "गद्यांशाच्या आशयाशी सुसंगत शीर्षक."),
            ]
        elif language == "mr":
            generic = [
                ("कवितेचा मुख्य आशय लिहा.", 3, "कवितेच्या मुख्य आशयाचा योग्य उल्लेख."),
                ("कवितेतील एक प्रतिमा किंवा रूपक ओळखा.", 2, "कवितेतील योग्य प्रतिमा/रूपक."),
                ("कवितेतून कोणता भाव व्यक्त होतो? कारण द्या.", 2, "कवितेतील भावाला आधार देणारे कारण."),
                ("कवितेतील एका ओळीचा अर्थ स्वतःच्या शब्दांत लिहा.", 3, "ओळीचा आशय अचूकपणे सांगणारे स्पष्टीकरण."),
            ]
        elif kind == "passage":
            generic = [
                ("State the main idea of the passage.", 2, "Any accurate statement of the passage's central idea."),
                ("Mention two details from the passage.", 2, "Any two accurate details from the passage."),
                ("What can be inferred from the passage?", 2, "Any reasonable inference supported by the passage."),
                ("Explain one idea from the passage in your own words.", 2, "Any accurate explanation supported by the passage."),
                ("Suggest a suitable title for the passage.", 2, "Any relevant title that reflects the passage."),
            ]
        else:
            generic = [
                ("Describe the central idea of the poem.", 3, "Any accurate statement of the poem's central idea."),
                ("Identify one image or comparison in the poem.", 2, "Any relevant image or comparison from the poem."),
                ("What mood does the poem create? Give a reason.", 2, "Any suitable mood with a relevant detail from the poem."),
                ("Explain one line of the poem in your own words.", 3, "Any accurate paraphrase of a line from the poem."),
            ]
        original["questions"] = [
            (prompt, marks, answer)
            for prompt, marks, answer in generic
        ]
    else:
        original["source"] = "original"

    return {
        "title": (
            ("SECTION I: UNSEEN PASSAGE" if language == "en" else "विभाग I: अपठित गद्यांश")
            if kind == "passage"
            else ("SECTION II: POETRY" if language == "en" else "विभाग II: कविता")
        ),
        "instructions": (
            "Read the passage and answer the questions."
            if kind == "passage" and language == "en"
            else "Read the poem and answer the questions."
            if kind == "poem" and language == "en"
            else "गद्यांश वाचून प्रश्नांची उत्तरे लिहा."
            if kind == "passage"
            else "कविता वाचून प्रश्नांची उत्तरे लिहा."
        ),
        "stimulus": original["text"],
        "stimulus_title": original["title"],
        "stimulus_source": original["source"],
        "questions": [
            {
                "id": f"language-{language}-{kind}-{index}",
                "text": prompt,
                "marks": marks,
                "difficulty": "medium",
                "question_type": "short_answer",
                "lesson_title": original["title"],
                "answer": answer,
            }
            for index, (prompt, marks, answer) in enumerate(original["questions"], 1)
        ],
    }


def paper_sections(language: str, uploaded: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, Any]]:
    language = "mr" if language == "mr" else "en"
    materials = {item["kind"]: item for item in (uploaded or []) if item.get("kind") in ("passage", "poem")}
    return [
        _section("passage", language, materials),
        _section("poem", language, materials),
    ]
