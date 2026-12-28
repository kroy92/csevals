"""Build csevals-explained.pptx: an overview of csevals for testers and developers (the look is in deck_kit.py).

    python presentation/build_deck.py

Part 1 explains the building blocks (agent, test case, chat, checks, judge, results), Part 2 how they talk to
each other, Part 3 how to set up a new project, and Part 4 how to write test cases. The examples come from the
project that csevals new writes and from the public example projects in examples/.
"""

from pathlib import Path

from deck_kit import (
    AMBER,
    AMBER_TINT,
    BLUE,
    CODE_TEXT,
    FIT_PROBLEMS,
    GREEN,
    GREEN_TINT,
    INK,
    LEFT,
    LINE,
    MIST,
    MONO,
    NAVY,
    NAVY_DECOR,
    ON_NAVY,
    ON_NAVY_DIM,
    RED,
    RED_TINT,
    RIGHT,
    SANS,
    SEMI,
    SKY,
    SLATE,
    SLIDE_H,
    SLIDE_W,
    STATE,
    TEAL,
    TEAL_LIGHT,
    TEAL_TINT,
    TOP,
    WHITE,
    WIDTH,
    WORD_PROBLEMS,
    add_arrow,
    add_box,
    add_card,
    add_code,
    add_icon,
    add_kicker,
    add_line,
    add_number,
    add_panel,
    add_path,
    add_pill,
    add_sections,
    add_table,
    add_text,
    apply_theme,
    code_line_y,
    content_slide,
    fill_placeholder,
    line_height,
    no_shadow,
    prepare_layouts,
    section_slide,
    text_width,
)
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

OUT = Path(__file__).resolve().parent / "csevals-explained.pptx"
CENTER = PP_ALIGN.CENTER
MIDDLE = MSO_ANCHOR.MIDDLE
PART1 = "01  Core concepts"
PART2 = "02  How the pieces talk"
PART3 = "03  Setting up a project"
PART4 = "04  Writing test cases"


def two(title, text, title_size=15, text_size=13, title_color=NAVY, text_color=SLATE, title_font=SEMI):
    """A title line and a smaller line under it, as the paragraphs of a box."""
    return [[[title, {"size": title_size, "font": title_font, "color": title_color}]],
            [[text, {"size": text_size, "font": SANS, "color": text_color}]]]


def icon_block(slide, x, y, w, code, title, text, circle=BLUE, text_h=0.8):
    """An icon in a circle, with a title and a few lines of text to its right."""
    add_icon(slide, x, y, 0.5, code, circle=circle, label=title)
    add_text(slide, x + 0.7, y + 0.02, w - 0.7, 0.34, title, size=15, font=SEMI, color=NAVY)
    add_text(slide, x + 0.7, y + 0.4, w - 0.7, text_h, text, size=14, color=INK)


def pill_row(slide, x, y, texts, fill, color, size=12):
    """Pills side by side, each as wide as its text."""
    for text in texts:
        w = text_width(text, SEMI, False, size) + 0.34
        add_pill(slide, x, y, w, 0.34, text, fill=fill, color=color, size=size)
        x = x + w + 0.12


def code_markers(slide, panel_x, panel_y, panel_w, lines, size):
    """Numbered markers at the right edge of a code panel, beside the lines that the notes explain."""
    for index in range(len(lines)):
        top = code_line_y(panel_y, lines[index], size) + (line_height(MONO, False, size, 1.0) - 0.28) / 2
        add_number(slide, panel_x + panel_w - 0.45, top, index + 1, size=0.28, font_size=10)


def code_notes(slide, x, y, w, notes, step):
    """The notes for a code panel's markers: a number, a title and a line or two."""
    for index in range(len(notes)):
        title, text = notes[index]
        top = y + index * step
        add_number(slide, x, top + 0.02, index + 1, size=0.28, font_size=10)
        add_text(slide, x + 0.45, top, w - 0.45, step - 0.1, [[[title + ".  ", {"font": SEMI, "color": NAVY}],
                                                               [text, {}]]], size=14, color=INK)


def keep(text):
    """Text whose hyphens must not end a line, like --case or -n (U+2011 is a hyphen that does not break)."""
    return text.replace("-", "\u2011")


def cover_slide(prs):
    """The cover: what the deck is about, and one case as csevals reports it."""
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    STATE["slide"] = STATE["slide"] + 1
    add_kicker(slide, 0.8, 1.5, "csevals 0.3.0", TEAL_LIGHT, w=6.0)
    fill_placeholder(slide.placeholders[0], 0.8, 1.9, 6.8, 1.75, "Testing Copilot Studio agents with csevals",
                     40, WHITE, SEMI)
    fill_placeholder(slide.placeholders[1], 0.8, 3.75, 6.3, 1.2, "How the pieces work, how they talk to each "
                     "other, how to set up a project and how to write test cases", 18, ON_NAVY, SANS)
    add_text(slide, 0.8, 6.3, 6.0, 0.35, "An overview for testers and developers", size=12, color=ON_NAVY_DIM)

    # One case, the way csevals reports it.
    x = 8.2
    y = 1.3
    w = 4.35
    add_card(slide, x, y, w, 4.95, line=None)
    add_text(slide, x + 0.3, y + 0.25, 2.6, 0.32, "Case P1", size=15, font=SEMI, color=NAVY)
    add_text(slide, x + 0.3, y + 0.58, 3.0, 0.28, "policy example  |  Direct Line", size=11, color=SLATE)
    add_pill(slide, x + w - 1.15, y + 0.3, 0.85, 0.34, "PASS", fill=GREEN_TINT, color=GREEN, size=11)
    add_line(slide, x + 0.3, y + 1.0, x + w - 0.3, y + 1.0)
    add_box(slide, x + 1.0, y + 1.18, w - 1.3, 0.68, "How long can I cancel an online order?", fill=BLUE, line=None,
            size=13, color=WHITE, anchor=MIDDLE, pad=0.14)
    add_box(slide, x + 0.3, y + 2.0, w - 0.7, 0.9, [[["You have 14 days after it arrives. [1]", {}]],
                                                    [["Source: gov.uk", {"size": 11, "color": SLATE}]]],
            fill=MIST, line=None, size=13, anchor=MIDDLE, pad=0.14)
    add_line(slide, x + 0.3, y + 3.1, x + w - 0.3, y + 3.1)
    add_kicker(slide, x + 0.3, y + 3.22, "Checks", SLATE, w=2.0)
    rows = [["expect_text_any", "found 14 days"], ["expect_citations", "found 1"], ["quality (judge)", "passed"]]
    top = y + 3.6
    for name, found in rows:
        add_icon(slide, x + 0.3, top, 0.3, "E73E", circle=GREEN, label="passed")
        add_text(slide, x + 0.72, top + 0.03, 1.9, 0.26, name, size=12, font=MONO, color=INK)
        add_text(slide, x + 2.55, top + 0.03, w - 2.85, 0.26, found, size=12, color=SLATE, align=PP_ALIGN.RIGHT)
        top = top + 0.42
    slide.notes_slide.notes_text_frame.text = (
        "csevals tests a Copilot Studio agent from data files. The tester writes the questions and what a good "
        "answer must show; csevals plays each chat, marks it with plain rules first, and asks an AI judge only "
        "where a rule can't decide. The card shows one case as a report shows it.")


def agenda_slide(prs):
    """The four parts of the deck and the slides in each."""
    slide = content_slide(prs, "Overview", "Agenda", "Four parts, from the words csevals uses to writing your own "
                          "test cases.", "The deck goes from the vocabulary to the architecture, then to "
                          "setting up a project and writing test cases. A glossary is at the end.")
    parts = [
        ["01", "EA80", "Core concepts", ["Six building blocks", "The agent and its channels",
                                         "Case, chat, turn and trace", "Rules and the AI judge",
                                         "Statuses and exit codes"]],
        ["02", "E8CE", "How the pieces talk", ["Three channels, one language", "Inside one turn",
                                               "Choosing a sign-in", "Judge and Dataverse", "One run, step by step"]],
        ["03", "E713", "Setting up a project", ["Three commands", "project.toml", "agent.toml",
                                                "Keeping secrets out of files", "Record, then replay"]],
        ["04", "EADF", "Writing test cases", ["The case row", "Eight families of checks", "Journeys", "Rubrics",
                                              "Options", "Day to day and in CI"]],
    ]
    w = (WIDTH - 3 * 0.25) / 4
    for index in range(4):
        number, code, name, items = parts[index]
        x = LEFT + index * (w + 0.25)
        add_card(slide, x, TOP, w, 4.6)
        add_text(slide, x + 0.3, TOP + 0.25, 1.4, 0.7, number, size=32, font=SEMI, color=TEAL)
        add_icon(slide, x + w - 0.85, TOP + 0.3, 0.55, code, circle=BLUE, label=name)
        add_text(slide, x + 0.3, TOP + 1.1, w - 0.6, 0.75, name, size=18, font=SEMI, color=NAVY)
        add_text(slide, x + 0.3, TOP + 1.95, w - 0.5, 2.45, items, size=14, color=SLATE, after=6)


def glance_slide(prs):
    """The main message, four numbers, and the three ideas behind csevals."""
    slide = content_slide(prs, "Overview", "csevals tests any Copilot Studio agent from data files",
                          "Testers write cases in CSV and TOML; csevals plays each chat, marks it and reports to "
                          "people and pipelines.",
                          "Three ideas carry the whole tool. Tests are data, not code. Plain rules decide what they "
                          "can, and an AI judge only what they can't. And nothing live happens by accident: a run "
                          "replays recordings unless it is told to go live.")
    tiles = [["10", "sign-in methods, from Direct Line to app identities"],
             ["29", "plain-code checks, one for each case column"], ["7", "kinds of judged metric in rubrics.toml"],
             ["0–5", "exit codes that a pipeline can act on"]]
    w = (WIDTH - 3 * 0.25) / 4
    for index in range(4):
        x = LEFT + index * (w + 0.25)
        add_box(slide, x, TOP, w, 1.6, None, fill=SKY, line=None)
        add_text(slide, x + 0.3, TOP + 0.1, w - 0.6, 0.8, tiles[index][0], size=40, font=SEMI, color=BLUE)
        add_text(slide, x + 0.3, TOP + 0.92, w - 0.6, 0.55, tiles[index][1], size=13, color=INK)
    ideas = [["EADF", BLUE, "Tests are data", "Cases, journeys and rubrics are CSV and TOML files that anyone can "
              "read, review and keep in Git."],
             ["E73E", TEAL, "Rules first, AI second", "Plain-code checks decide what they can. A judge model scores "
              "only what a rule can't, from written instructions."],
             ["E7EF", NAVY, "Safe by default", "A run replays recordings unless --live and CSEVALS_LIVE=1 are both "
              "set, and every output is masked."]]
    w = (WIDTH - 2 * 0.3) / 3
    for index in range(3):
        code, colour, title, text = ideas[index]
        x = LEFT + index * (w + 0.3)
        add_card(slide, x, 3.85, w, 2.7)
        add_icon(slide, x + 0.3, 4.12, 0.62, code, circle=colour, label=title)
        add_text(slide, x + 0.3, 4.92, w - 0.6, 0.4, title, size=18, font=SEMI, color=NAVY)
        add_text(slide, x + 0.3, 5.38, w - 0.6, 1.05, text, size=14, color=INK)


def blocks_slide(prs):
    """The six building blocks of a test, and case P1 going through them."""
    slide = content_slide(prs, PART1, "Six building blocks make up every test", "A test case becomes a chat with "
                          "the agent; plain checks and, where needed, a judge mark it.",
                          "A test case is one row of a cases file. csevals plays it as a chat with the agent. Plain "
                          "checks mark what is fixed, a judge model marks what needs reading, and the result says "
                          "pass or fail with the reason. Below, case P1 from the policy example goes through all "
                          "six.")
    blocks = [["EADF", "Test case", "One row of a CSV file: what to send, what to expect", BLUE],
              ["E99A", "Agent", "Your published Copilot Studio agent", NAVY],
              ["E8F2", "Chat", "The conversation csevals plays, turn by turn", BLUE],
              ["E762", "Checks", "Plain-code rules: no AI and no cost", BLUE],
              ["EA80", "Judge", "An AI model that follows your written rubric", TEAL],
              ["E9F9", "Result", "Pass or fail, with what was expected and found", BLUE]]
    column = WIDTH / 6
    for index in range(6):
        code, name, text, colour = blocks[index]
        middle = LEFT + index * column + column / 2
        add_icon(slide, middle - 0.45, 2.0, 0.9, code, circle=colour, label=name)
        if index < 5:
            add_arrow(slide, middle + 0.6, 2.45, middle + column - 0.6, 2.45, color=SLATE)
        add_text(slide, middle - 0.95, 3.05, 1.9, 0.35, name, size=16, font=SEMI, color=NAVY, align=CENTER)
        add_text(slide, middle - 0.95, 3.42, 1.9, 0.8, text, size=13, color=SLATE, align=CENTER)

    add_panel(slide, LEFT, 4.45, WIDTH, 2.0, fill=MIST)
    add_kicker(slide, LEFT + 0.3, 4.6, "Worked example: case P1 of the policy example", BLUE)
    examples = [["case P1", "How long does a customer have to cancel an online order?"],
                ["agent: policy", "reached over Direct Line"], ["turn 1", "A customer has 14 days to cancel. [1]"],
                ["expect_text_any", "found 14 days: pass"], ["quality", "the judge: passed, with its reason"],
                ["status", "pass"]]
    for index in range(6):
        middle = LEFT + index * column + column / 2
        label, value = examples[index]
        fill = WHITE
        style = {}
        if index == 5:
            fill = GREEN_TINT
            style = {"font": SEMI, "size": 16, "color": GREEN}
        add_box(slide, middle - 0.93, 5.0, 1.86, 1.25, [[[label, {"font": MONO, "size": 11, "color": SLATE}]],
                                                       [[value, style]]],
                fill=fill, line=None, size=12, pad=0.12)


def agent_slide(prs):
    """What is inside a Copilot Studio agent, and the two channels csevals can use."""
    slide = content_slide(prs, PART1, "csevals reaches the agent through one of two channels",
                          "The agent must be published; csevals talks to it the way a website's chat or an app "
                          "would.",
                          "The agent is a Copilot Studio agent. Inside it are topics, generative answers, knowledge, "
                          "tools, cards and other agents. csevals reaches it through Direct Line, the service behind "
                          "a website's chat, or through the Microsoft 365 Agents SDK, the way an app chats for a "
                          "signed-in person or as itself. Its Authentication setting decides which.")
    add_box(slide, LEFT, 2.6, 1.6, 2.85, [[["csevals", {"size": 16, "font": SEMI, "color": WHITE}]],
                                          [["the test runner", {"size": 11, "color": ON_NAVY}]]],
            fill=NAVY, line=None, align=CENTER, anchor=MIDDLE)
    channels = [[2.6, "Direct Line 3.0", "the web chat's channel"],
                [4.55, "Agents SDK", "how an app chats, as a user or itself"]]
    for top, name, about in channels:
        add_box(slide, 2.6, top - 0.03, 1.95, 0.96, two(name, about, 14, 11, BLUE), fill=SKY, line=None,
                align=CENTER, anchor=MIDDLE, pad=0.1, pad_y=0.05)
        add_arrow(slide, 2.2, top + 0.45, 2.6, top + 0.45, color=SLATE)
        add_arrow(slide, 4.55, top + 0.45, 4.95, top + 0.45, color=SLATE)
    add_card(slide, 4.95, TOP, 3.3, 4.6)
    add_icon(slide, 5.15, 2.13, 0.5, "E99A", circle=NAVY, label="agent")
    add_text(slide, 5.8, 2.22, 2.35, 0.35, "Copilot Studio agent", size=14, font=SEMI, color=NAVY)
    parts = ["Topics (classic)", "Generative answers", "Knowledge sources", "Tools and agent flows", "Adaptive Cards",
             "Child and connected agents"]
    top = 2.85
    for part in parts:
        add_box(slide, 5.15, top, 2.9, 0.48, part, fill=MIST, line=None, size=13, anchor=MIDDLE, pad=0.15)
        top = top + 0.6

    add_text(slide, 8.75, TOP, 3.98, 0.4, "Three settings decide the channel", size=16, font=SEMI, color=NAVY)
    settings = [["Harness", "Standard, or Microsoft Copilot"], ["Orchestration", "Classic topics, or generative"],
                ["Authentication", "None, with Microsoft, or manual"]]
    top = 2.5
    for name, values in settings:
        add_text(slide, 8.75, top, 3.98, 0.3, name, size=13, font=SEMI, color=BLUE)
        add_text(slide, 8.75, top + 0.3, 3.98, 0.35, values, size=15, color=INK)
        add_line(slide, 8.75, top + 0.78, RIGHT, top + 0.78)
        top = top + 0.9
    add_box(slide, 8.75, 5.4, RIGHT - 8.75, 1.15, None, fill=SKY, line=None)
    add_icon(slide, 8.95, 5.77, 0.42, "E946", circle=BLUE, label="note")
    add_text(slide, 9.55, 5.55, 3.0, 0.9, "Publish first: csevals talks to the published agent, like a real user.",
             size=14, color=INK, anchor=MIDDLE)


def case_chat_slide(prs):
    """From one row of a cases file to grades: the case, the chat and its turns, the trace, the grades."""
    slide = content_slide(prs, PART1, "A test case becomes a chat, a trace and grades", "A turn is one thing "
                          "csevals sends plus every reply to it; every check reads the trace.",
                          "A test case is one row in a cases file. csevals plays it as a chat. A turn is one thing "
                          "csevals sends plus every reply to it; turn 0 is the agent's greeting. The trace is what "
                          "each turn showed: messages, cards, quick replies, tools, citations, events and timings. "
                          "Every check reads the trace and gives a grade.")
    widths = [2.95, 3.3, 2.0, 2.533]
    heads = [["EADF", "Test case", "a row in cases.csv"], ["E8F2", "Chat", "turns, one after another"],
             ["E8FD", "Trace", "per turn"], ["E762", "Grades", "one per check"]]
    xs = []
    x = LEFT
    for index in range(4):
        xs.append(x)
        code, name, about = heads[index]
        add_card(slide, x, TOP, widths[index], 4.6)
        add_icon(slide, x + 0.2, TOP + 0.22, 0.5, code, circle=BLUE, label=name)
        add_text(slide, x + 0.82, TOP + 0.2, widths[index] - 0.95, 0.3, name, size=15, font=SEMI, color=NAVY)
        add_text(slide, x + 0.82, TOP + 0.5, widths[index] - 0.95, 0.26, about, size=11, color=SLATE)
        if index < 3:
            add_arrow(slide, x + widths[index] + 0.08, 4.25, x + widths[index] + 0.37, 4.25, color=SLATE)
        x = x + widths[index] + 0.45

    pairs = [["case_id", "P1"], ["message", "How long does a customer have to cancel an online order?"],
             ["expect_text_any", "14 days"], ["expect_citations", "1"]]
    paragraphs = []
    for column, value in pairs:
        paragraphs.append([[column, {"font": MONO, "size": 11, "color": SLATE}]])
        paragraphs.append([[value, {}]])
    add_text(slide, xs[0] + 0.25, TOP + 1.0, widths[0] - 0.5, 3.4, paragraphs, size=14, color=INK, after=4)

    x = xs[1]
    w = widths[1]
    add_text(slide, x + 0.2, TOP + 0.95, w - 0.4, 0.25, [[["TURN 0", {"font": SEMI, "color": BLUE}],
                                                         ["   the greeting", {"color": SLATE}]]], size=11)
    add_box(slide, x + 0.2, TOP + 1.22, w - 0.7, 0.7, "Hello! Ask me about returns and refunds.", fill=MIST,
            line=None, size=13, anchor=MIDDLE, pad=0.12)
    add_text(slide, x + 0.2, TOP + 2.08, w - 0.4, 0.25, [[["TURN 1", {"font": SEMI, "color": BLUE}],
                                                         ["   the question", {"color": SLATE}]]], size=11)
    add_box(slide, x + 0.7, TOP + 2.36, w - 0.9, 0.7, "How long can a customer cancel?", fill=BLUE, line=None,
            size=13, color=WHITE, anchor=MIDDLE, pad=0.12)
    add_box(slide, x + 0.2, TOP + 3.16, w - 0.7, 0.98, [[["A customer has 14 days to cancel. [1]", {}]],
                                                       [["cited: gov.uk", {"size": 11, "color": SLATE}]]],
            fill=MIST, line=None, size=13, anchor=MIDDLE, pad=0.12)

    top = TOP + 1.0
    for item in ["messages", "cards", "quick replies", "tools", "citations", "events", "timings"]:
        add_pill(slide, xs[2] + 0.25, top, widths[2] - 0.5, 0.36, item, fill=SKY, color=BLUE, size=12)
        top = top + 0.46

    grades = [["expect_text_any", "found 14 days"], ["expect_citations", "found 1 citation"]]
    top = TOP + 1.0
    for check, found in grades:
        add_icon(slide, xs[3] + 0.2, top, 0.32, "E73E", circle=GREEN, label="pass")
        add_text(slide, xs[3] + 0.62, top + 0.02, widths[3] - 0.8, 0.85, [[[check, {"font": MONO, "size": 12}]],
                                                                           [["pass", {"font": SEMI, "color": GREEN}]],
                                                                           [[found, {"color": SLATE}]]], size=13)
        top = top + 1.1
    add_text(slide, xs[3] + 0.2, TOP + 3.35, widths[3] - 0.4, 0.95, "A failing grade says what was expected and "
             "what was found.", size=13, color=SLATE)


def rules_judge_slide(prs):
    """Rules where the answer is fixed; the judge where only reading can tell; how judge scores are triaged."""
    slide = content_slide(prs, PART1, "Plain rules decide first; a judge only where they can't",
                          "A rule is free and repeatable; the judge reads the chat and your rubric, then gives a "
                          "score and a reason.",
                          "A rule is plain code: it gives the same answer every time, costs nothing and says what it "
                          "found. The judge is an AI model: it reads the chat and the rubric you wrote, then fills a "
                          "form with a score and a reason. A score below 1.0 needs review; a reason with one of the "
                          "agent's critical phrases is a likely defect.")
    sides = [[LEFT, "E73E", BLUE, SKY, "Plain-code rule", "Code in csevals decides what is fixed",
              [["Did a reply say 14 days?", "expect_text_any"], ["Was a card shown with a Book button?", "expect_buttons"],
               ["Did the agent call GetOrderStatus for order 1001?", "tool_args"]],
              ["Repeatable", "Free", "Explains itself"]],
             [LEFT + 5.9 + 0.333, "EA80", TEAL, TEAL_TINT, "AI judge", "A model with your rubric decides what needs "
              "reading", [["Does the answer say only what its source says?", "citation_faithfulness"],
                          ["Does it mean the same as the expected answer?", "meaning_match"],
                          ["Did the quiz go the way the rubric says?", "geval: your own steps"]],
              ["Reads your rubric", "Score and reason", "Every call saved"]]]
    for x, code, colour, tint, name, about, examples, traits in sides:
        add_card(slide, x, TOP, 5.9, 3.8)
        add_icon(slide, x + 0.3, TOP + 0.25, 0.6, code, circle=colour, label=name)
        add_text(slide, x + 1.1, TOP + 0.22, 4.5, 0.36, name, size=18, font=SEMI, color=NAVY)
        add_text(slide, x + 1.1, TOP + 0.58, 4.5, 0.3, about, size=13, color=SLATE)
        top = TOP + 1.1
        for question, column in examples:
            add_box(slide, x + 0.3, top, 5.3, 0.64, [[[question, {}]], [[column, {"font": MONO, "size": 12,
                                                                                  "color": colour}]]],
                    fill=MIST, line=None, size=14, anchor=MIDDLE, pad=0.15)
            top = top + 0.72
        pill_row(slide, x + 0.3, TOP + 3.28, traits, tint, colour)

    add_text(slide, LEFT, 6.08, 2.9, 0.4, "Judge scores are triaged", size=15, font=SEMI, color=NAVY)
    x = 3.55
    for text, fill, colour in [["1.0: passed", GREEN_TINT, GREEN], ["below 1.0: needs review", AMBER_TINT, AMBER],
                               ["a critical phrase: likely defect", RED_TINT, RED]]:
        w = text_width(text, SEMI, False, 13) + 0.5
        add_pill(slide, x, 6.05, w, 0.42, text, fill=fill, color=colour, size=13)
        x = x + w + 0.2


def results_slide(prs):
    """The five ways a case can end, and the run's exit code."""
    slide = content_slide(prs, PART1, "Every run ends in clear statuses and one exit code", "Exit 1 is the agent's "
                          "failure; 2 to 5 point at the test setup or a service, so fix those first.",
                          "Every case ends one of five ways, and the run ends with an exit code a pipeline can read. "
                          "1 means the agent failed. 2 to 5 mean something is wrong with the test or a service, so "
                          "those come first: with a broken setup the results can't be trusted. Each run writes "
                          "summary.md, report.html and junit.xml, and the history keeps a trend.")
    add_text(slide, LEFT, TOP, 5.5, 0.35, "Each case ends one of five ways", size=16, font=SEMI, color=NAVY)
    statuses = [["pass", GREEN_TINT, GREEN, "The case did what it should."],
                ["fail", RED_TINT, RED, "The agent failed a check: which one, what was expected and what was found."],
                ["error", AMBER_TINT, AMBER, "A problem with the test or a service, not the agent."],
                ["xfail", MIST, SLATE, "A known defect, still failing, as expected."],
                ["xpass", SKY, BLUE, "A known defect that now passes: update the case."]]
    top = 2.5
    for word, fill, colour, meaning in statuses:
        add_pill(slide, LEFT, top + 0.13, 1.05, 0.4, word, fill=fill, color=colour, size=13, font=MONO)
        add_text(slide, LEFT + 1.3, top, 4.4, 0.66, meaning, size=14, color=INK, anchor=MIDDLE)
        top = top + 0.8

    add_text(slide, 6.6, TOP, 6.1, 0.35, "The run ends with one exit code", size=16, font=SEMI, color=NAVY)
    rows = [["Exit", "What it means"], ["0", "Every case ended as expected"], ["1", "A case failed: the agent's failure"],
            ["2", "A mistake in the files or the command"], ["3", "A sign-in or the preflight failed"],
            ["4", "The agent or the judge unreachable, or throttled"], ["5", "No judge token budget, or it ran out"]]
    add_table(slide, 6.6, 2.5, [0.9, RIGHT - 7.5], rows, size=14, height=0.44, fonts=[MONO, None], tint_row=2)
    add_icon(slide, 6.6, 5.93, 0.45, "E9F9", circle=BLUE, label="reports")
    add_text(slide, 7.25, 5.9, RIGHT - 7.25, 0.55, "Each run writes summary.md, report.html and junit.xml; the "
             "history keeps a trend.", size=13, color=SLATE)


def channels_slide(prs):
    """Direct Line, the Agents SDK and replay: three channels that carry the same activities."""
    slide = content_slide(prs, PART2, "Three channels to the agent, one language: activities",
                          "Direct Line and the Agents SDK reach the live agent; replay plays a saved recording, "
                          "offline.",
                          "Direct Line 3.0 is a REST service: csevals gets a token, starts a conversation, posts an "
                          "activity and polls for replies every second. The Microsoft 365 Agents SDK's CopilotClient "
                          "signs in (MSAL for a test user, azure-identity for an app), opens the chat, sends an "
                          "activity and gets the replies as a stream. Replay plays a saved recording. All three "
                          "carry activities: JSON messages.")
    add_box(slide, LEFT, 2.3, 1.3, 3.25, "csevals", fill=NAVY, line=None, size=15, font=SEMI, color=WHITE,
            align=CENTER, anchor=MIDDLE)
    add_box(slide, RIGHT - 1.3, 2.3, 1.3, 1.95, "Agent", fill=NAVY, line=None, size=15, font=SEMI, color=WHITE,
            align=CENTER, anchor=MIDDLE)
    add_box(slide, RIGHT - 1.3, 4.9, 1.3, 0.65, "Recording", fill=MIST, line=LINE, dash=True, size=13, color=SLATE,
            align=CENTER, anchor=MIDDLE)
    lanes = [[1.95, "Direct Line 3.0: REST calls over HTTPS",
              ["Get a token: endpoint or secret", "Start a conversation", "Post an activity",
               "Poll for replies every second"], False],
             [3.25, "Microsoft 365 Agents SDK: CopilotClient",
              ["Sign in: MSAL or azure-identity", "Open the chat", "Send an activity", "Replies stream back"], False],
             [4.55, "Replay: offline, from a recording",
              ["Open the recording", "Play its saved replies", "Reuse its saved scores", "Nothing is called"], True]]
    for top, name, steps, offline in lanes:
        add_text(slide, 2.3, top, 8.8, 0.3, name, size=14, font=SEMI, color=SLATE if offline else NAVY)
        middle = top + 0.675
        add_arrow(slide, 1.9, middle, 2.3, middle, color=SLATE)
        x = 2.3
        for index in range(4):
            if offline:
                add_box(slide, x, top + 0.35, 1.95, 0.65, steps[index], fill=MIST, line=LINE, dash=True, size=13,
                        color=SLATE, align=CENTER, anchor=MIDDLE, pad=0.1)
            else:
                add_box(slide, x, top + 0.35, 1.95, 0.65, steps[index], fill=WHITE, line=BLUE, size=13, color=INK,
                        align=CENTER, anchor=MIDDLE, pad=0.1)
            if index < 3:
                add_arrow(slide, x + 1.95, middle, x + 2.28, middle, color=SLATE)
            x = x + 2.28
        add_arrow(slide, x - 0.33, middle, RIGHT - 1.3, middle, color=SLATE)
    label = "All three carry activities, JSON messages like"
    w = text_width(label, SANS, False, 14) + 0.1
    add_text(slide, 2.3, 5.95, w, 0.5, label, size=14, color=INK, anchor=MIDDLE)
    add_box(slide, 2.3 + w + 0.15, 5.95, 3.8, 0.5, '{"type": "message", "text": "Hi"}', fill=NAVY, line=None,
            size=13, font=MONO, color=CODE_TEXT, anchor=MIDDLE, pad=0.2)


def turn_slide(prs):
    """One turn as a sequence diagram: one activity sent, several replies, then quiet."""
    slide = content_slide(prs, PART2, "A turn is one activity sent and every reply to it", "Over Direct Line a "
                          "turn ends after 3 seconds of quiet; over the Agents SDK, when the reply stream ends.",
                          "In one turn csevals sends one activity and collects every reply: typing, streamed pieces, "
                          "the final message with its citation, quick replies. Over Direct Line the turn ends when a "
                          "reply has come and the agent has been quiet for 3 seconds; over the Agents SDK when the "
                          "reply stream ends. A message is never sent twice, because a retry could answer a quiz "
                          "question twice.")
    add_box(slide, 0.9, TOP, 1.6, 0.5, "csevals", fill=NAVY, line=None, size=14, font=SEMI, color=WHITE,
            align=CENTER, anchor=MIDDLE)
    add_box(slide, 5.7, TOP, 1.6, 0.5, "Agent", fill=NAVY, line=None, size=14, font=SEMI, color=WHITE,
            align=CENTER, anchor=MIDDLE)
    add_line(slide, 1.7, 2.45, 1.7, 6.55, color=SLATE, dash=True)
    add_line(slide, 6.5, 2.45, 6.5, 6.55, color=SLATE, dash=True)
    messages = [[2.95, True, BLUE, "message: How long can I cancel?"], [3.55, False, SLATE, "typing"],
                [4.15, False, SLATE, "streamed pieces of the answer"],
                [4.75, False, BLUE, "message: the answer, with a citation"], [5.35, False, BLUE, "quick replies: Yes, No"]]
    for y, sent, colour, label in messages:
        if sent:
            add_arrow(slide, 1.7, y, 6.5, y, color=colour, width=1.75)
        else:
            add_arrow(slide, 6.5, y, 1.7, y, color=colour, width=1.75)
        add_text(slide, 1.85, y - 0.34, 4.5, 0.3, label, size=13, color=INK if colour == BLUE else SLATE,
                 align=CENTER)
    add_line(slide, 1.7, 5.85, 6.5, 5.85, color=AMBER, width=2.0, dash=True)
    add_text(slide, 1.85, 5.93, 4.5, 0.3, "3 s of quiet: the turn is over", size=13, font=SEMI, color=AMBER,
             align=CENTER)
    blocks = [["E724", "What csevals can send", "message (typed text), event (like startConversation), invoke "
               "(a card button or signing in) and endOfConversation."],
              ["E823", "When a turn ends", "Direct Line: a reply came, then 3 s of quiet. Agents SDK: the reply "
               "stream ends. Too slow: a timeout error."],
              ["E7BA", "Never sent twice", "A retry could answer a quiz question twice, so a message that fails "
               "ends the case."]]
    top = TOP
    for code, title, text in blocks:
        icon_block(slide, 7.8, top, RIGHT - 7.8, code, title, text, text_h=0.85)
        top = top + 1.5


def sign_in_slide(prs):
    """A decision tree: the agent's Authentication setting leads to its sign-in methods."""
    slide = content_slide(prs, PART2, "The agent's Authentication setting picks the sign-in",
                          "Look in Copilot Studio at Settings > Security > Authentication, and the harness. "
                          "csevals new --auth writes it.",
                          "No authentication means Direct Line, with the token endpoint or a Direct Line secret. "
                          "Authenticate with Microsoft means a test user over the Agents SDK. Authenticate manually "
                          "shows a sign-in card, answered by sso, token_post or manual. A Microsoft Copilot harness "
                          "agent shared with an app signs in as the app. csevals new --auth <method> writes a project "
                          "for any of the ten methods.")
    add_box(slide, 3.667, TOP, 6.0, 0.62, "How is the agent set up in Copilot Studio?", fill=NAVY, line=None,
            size=15, font=SEMI, color=WHITE, align=CENTER, anchor=MIDDLE)
    w = (WIDTH - 3 * 0.25) / 4
    centers = []
    for index in range(4):
        centers.append(LEFT + index * (w + 0.25) + w / 2)
    add_line(slide, 6.667, TOP + 0.62, 6.667, 2.8, color=SLATE, width=1.25)
    add_line(slide, centers[0], 2.8, centers[3], 2.8, color=SLATE, width=1.25)
    note = {"font": SANS, "size": 11, "color": SLATE}
    branches = [
        ["E774", "No authentication", "Direct Line",
         [[["directline_token_endpoint", {}]], [["secured access off", note]], [["directline_secret", {}]],
          [["secured access on", note]]]],
        ["E77B", "Authenticate with Microsoft", "Agents SDK, as a test user",
         [[["user_device_code", {}]], [["user_browser", {}]], [["user_cached", {}]],
          [["the cached one suits pipelines", note]]]],
        ["E8D7", "Authenticate manually", "Direct Line or the SDK",
         [[["A sign-in card, answered with", {"font": SANS, "size": 12, "color": SLATE}]],
          [["[auth] sign_in =", {}]], [["sso, token_post or manual", {}]], [["and a journey's sign_in step", note]]]],
        ["E703", "Copilot harness, shared with an app", "Agents SDK, as the app",
         [[["app_secret", {}]], [["app_certificate", {}]], [["app_managed_identity", {}]],
          [["app_workload_identity", {}]], [["app_azure_pipelines", {}]]]],
    ]
    for index in range(4):
        code, title, road, methods = branches[index]
        x = LEFT + index * (w + 0.25)
        add_arrow(slide, centers[index], 2.8, centers[index], 3.05, color=SLATE, width=1.25)
        add_card(slide, x, 3.05, w, 3.5)
        add_icon(slide, x + 0.2, 3.25, 0.5, code, circle=BLUE, label=title)
        add_text(slide, x + 0.82, 3.22, w - 0.95, 0.6, title, size=14, font=SEMI, color=NAVY)
        pill_w = text_width(road, SEMI, False, 11) + 0.3
        add_pill(slide, x + 0.2, 3.97, pill_w, 0.32, road, fill=SKY, color=BLUE, size=11)
        add_text(slide, x + 0.2, 4.5, w - 0.35, 1.9, methods, size=12, font=MONO, color=NAVY, after=3)


def service_card(slide, x, y, item):
    """A card for a service csevals reaches: its icon, its name and what csevals does with it."""
    code, title, text = item
    add_card(slide, x, y, 3.9, 1.1)
    add_icon(slide, x + 0.2, y + 0.3, 0.5, code, circle=BLUE, label=title)
    add_text(slide, x + 0.85, y + 0.14, 2.9, 0.32, title, size=15, font=SEMI, color=NAVY)
    add_text(slide, x + 0.85, y + 0.48, 2.9, 0.55, text, size=13, color=SLATE)


def services_slide(prs):
    """What csevals reaches besides the agent: DeepEval and the judge, Dataverse, Content Safety."""
    slide = content_slide(prs, PART2, "Beyond the agent, csevals only reads and scores",
                          "DeepEval runs the judged metrics; Dataverse is read with GET only; everything saved is "
                          "masked.",
                          "DeepEval runs the judged metrics with the project's judge: a GPT or Claude model on Azure AI "
                          "Foundry, or an Azure OpenAI deployment, signed in with Entra ID or an API key, within a "
                          "token budget. Dataverse is only read, with GET requests, to check what a chat saved. "
                          "Content Safety is optional. Everything saved is masked, and every judge call is kept, "
                          "question and answer.")
    add_box(slide, 5.667, 3.55, 2.0, 0.9, "csevals", fill=NAVY, line=None, size=16, font=SEMI, color=WHITE,
            align=CENTER, anchor=MIDDLE)
    left = [["E9F5", "DeepEval", "Runs the judged metrics"],
            ["E753", "Judge model", "GPT or Claude on Azure AI Foundry, or Azure OpenAI"],
            ["E8D7", "Judge sign-in", "Entra ID (az login, managed identity, a pipeline) or an API key"]]
    right = [["EE94", "Dataverse Web API", "GET only: reads back what a chat saved"],
             ["E7EF", "Azure AI Content Safety", "Optional: rates harmful content"],
             ["E9F9", "Saved for people", "Results, reports and every judge call, masked"]]
    tops = [TOP, 3.45, 4.95]
    for index in range(3):
        service_card(slide, LEFT, tops[index], left[index])
        service_card(slide, RIGHT - 3.9, tops[index], right[index])
    add_arrow(slide, 5.667, 3.75, LEFT + 3.9, 2.5, color=SLATE)
    add_arrow(slide, 2.55, 3.05, 2.55, 3.45, color=SLATE)
    add_arrow(slide, 2.55, 4.95, 2.55, 4.55, color=SLATE)
    add_arrow(slide, 7.667, 3.75, RIGHT - 3.9, 2.5, color=SLATE)
    add_arrow(slide, 7.667, 4.0, RIGHT - 3.9, 4.0, color=SLATE)
    add_arrow(slide, 7.667, 4.25, RIGHT - 3.9, 5.5, color=SLATE)
    add_icon(slide, LEFT, 6.2, 0.36, "E9E9", circle=TEAL, label="budget")
    add_text(slide, LEFT + 0.5, 6.22, 5.5, 0.35, "A token budget for each run: max_tokens_per_run", size=13,
             color=SLATE)
    add_icon(slide, RIGHT - 3.9, 6.2, 0.36, "E72E", circle=TEAL, label="masking")
    add_text(slide, RIGHT - 3.4, 6.22, 3.4, 0.35, "No tokens, secrets or IDs in output", size=13, color=SLATE)


def chevron(slide, kind, x, y, w, h, depth, fill):
    """One step of a process: an arrow-shaped box."""
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.adjustments[0] = depth / h
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    no_shadow(shape)
    return shape


def run_slide(prs):
    """One run, start to finish: six steps, and the fourth repeats for every case."""
    slide = content_slide(prs, PART2, "One run in six steps, the same offline and live", "Replay is the default "
                          "and calls nothing; a live run needs --live and CSEVALS_LIVE=1.",
                          "A run checks the files, chooses the cases, runs the preflight when it is live, then plays, "
                          "traces, checks, judges, triages and saves each case. At the end it marks flaky repeats, "
                          "adds to the history, writes the reports and gives an exit code. Replay is the default and "
                          "calls nothing; live needs --live and CSEVALS_LIVE=1.")
    steps = [["Check files", "A mistake in a file stops the run: exit 2."],
             ["Choose cases", "Pick cases by id, agent or rubric, with repeats."],
             ["Preflight", "Live only: variables, sign-ins, judge, budget."],
             ["Run each case", "Play, trace, check, judge, triage, save."],
             ["Wrap up", "Flaky repeats, the history, the reports."],
             ["Exit code", "0 to 5, for people and pipelines."]]
    h = 0.78
    depth = 0.3
    gap = 0.08
    w = (WIDTH + 5 * depth - 5 * gap) / 6
    for index in range(6):
        x = LEFT + index * (w - depth + gap)
        kind = MSO_SHAPE.CHEVRON
        text_x = x + depth
        if index == 0:
            kind = MSO_SHAPE.PENTAGON
            text_x = x + 0.15
        fill = SKY
        colour = NAVY
        if index == 3:
            fill = BLUE
            colour = WHITE
        chevron(slide, kind, x, TOP, w, h, depth, fill)
        add_text(slide, text_x, TOP, x + w - depth - text_x, h, [[["STEP " + str(index + 1),
                                                                   {"size": 10, "color": colour}]],
                                                                 [[steps[index][0], {}]]],
                 size=13, font=SEMI, color=colour, anchor=MIDDLE)
        add_text(slide, text_x, 2.88, w - depth - 0.15, 0.95, steps[index][1], size=13, color=SLATE)

    add_panel(slide, LEFT, 3.95, WIDTH, 0.9, fill=MIST)
    add_text(slide, LEFT + 0.25, 4.05, 2.55, 0.7, "Step 4, for every case and repeat", size=13, font=SEMI,
             color=NAVY, anchor=MIDDLE)
    words = ["Play", "Trace", "Check", "Judge", "Triage", "Save"]
    x = 3.4
    for index in range(6):
        add_pill(slide, x, 4.19, 1.25, 0.42, words[index], fill=WHITE, color=BLUE, size=13, line=BLUE)
        if index < 5:
            add_arrow(slide, x + 1.29, 4.4, x + 1.54, 4.4, color=SLATE)
        x = x + 1.58

    cards = [[LEFT, "E768", BLUE, "Replay, the default", "Plays each case's recording with its saved judge scores. "
              "Nothing is called and nothing costs."],
             [LEFT + 5.9 + 0.333, "E753", TEAL, "Live: --live and CSEVALS_LIVE=1", "Real chats, the judge scores and "
              "Dataverse is read. " + keep("-n 3") + " runs three chats at once, within [limits]."]]
    for x, code, colour, title, text in cards:
        add_card(slide, x, 5.1, 5.9, 1.45)
        add_icon(slide, x + 0.3, 5.38, 0.6, code, circle=colour, label=title)
        add_text(slide, x + 1.1, 5.26, 4.55, 0.35, title, size=16, font=SEMI, color=NAVY)
        add_text(slide, x + 1.1, 5.66, 4.55, 0.78, text, size=14, color=INK)


def commands_slide(prs):
    """Three commands make and check a new project; the files csevals new writes."""
    slide = content_slide(prs, PART3, "Three commands create and check a new project", "csevals new writes a "
                          "project for your agent's sign-in method; check and doctor confirm it is ready.",
                          "csevals new writes a project for the sign-in method you choose, with an .env.example that "
                          "lists every variable. Copy it to .env and fill in the values; .env is never committed. "
                          "Then csevals check looks for mistakes in the files, and csevals doctor shows which "
                          "variables are set, without printing any value.")
    steps = [[TOP, "Create it", ["csevals new my-agent --auth directline_token_endpoint"],
              "--auth is one of the ten sign-in methods."],
             [3.55, "Fill in .env", [], "Copy .env.example to .env and fill in each value. .env is never committed."],
             [4.75, "Check it", ["csevals check my-agent", "csevals doctor my-agent"],
              "check finds mistakes; doctor lists the variables that are set."]]
    for index in range(3):
        top, title, commands, note = steps[index]
        add_number(slide, LEFT, top, index + 1, size=0.42, font_size=14)
        add_text(slide, 1.2, top + 0.03, 5.9, 0.38, title, size=17, font=SEMI, color=NAVY)
        y = top + 0.5
        if len(commands) > 0:
            height = 0.3 + 0.2205 * len(commands)
            add_code(slide, 1.2, y, 5.9, height, commands, size=13)
            y = y + height + 0.1
        add_text(slide, 1.2, y, 5.9, 0.55, note, size=14, color=SLATE)
    add_line(slide, LEFT + 0.21, TOP + 0.5, LEFT + 0.21, 3.47, width=1.5)
    add_line(slide, LEFT + 0.21, 4.05, LEFT + 0.21, 4.67, width=1.5)

    x = 7.6
    w = RIGHT - x
    add_card(slide, x, TOP, w, 4.6)
    add_icon(slide, x + 0.25, TOP + 0.22, 0.5, "E8B7", circle=BLUE, label="project folder")
    add_text(slide, x + 0.9, TOP + 0.3, w - 1.1, 0.35, "What csevals new writes", size=15, font=SEMI, color=NAVY)
    tree = [[0, True, "my-agent\\", ""], [1, False, "project.toml", "judge, limits, privacy"],
            [1, False, ".env.example", "variables to fill in"], [1, False, ".gitignore", "keeps .env out of Git"],
            [1, True, "agents\\agent\\", ""], [2, False, "agent.toml", "how to reach the agent"],
            [2, False, "rubrics.toml", "the judged metrics"], [2, True, "cases\\", ""],
            [3, False, "cases.csv", "two starter cases"]]
    top = TOP + 0.9
    for level, folder, name, about in tree:
        left = x + 0.3 + level * 0.25
        code = "E8A5"
        glyph = SLATE
        if folder:
            code = "E8B7"
            glyph = BLUE
        add_icon(slide, left, top + 0.04, 0.22, code, circle=None, glyph=glyph, label="folder" if folder else "file")
        add_text(slide, left + 0.32, top, 2.4, 0.32, name, size=13, font=MONO, color=NAVY)
        if about != "":
            add_text(slide, x + 2.85, top + 0.02, w - 3.0, 0.3, about, size=12, color=SLATE)
        top = top + 0.36
    add_text(slide, x + 0.3, top + 0.06, w - 0.6, 0.3, "Add later: journeys\\, side_effects.toml, checks.py",
             size=12, color=SLATE)


def project_file_slide(prs):
    """project.toml, line by line."""
    slide = content_slide(prs, PART3, "project.toml sets the agents, the judge and the limits",
                          "What csevals new writes, shortened. Addresses and IDs are written as env:NAME, never as "
                          "values.",
                          "project.toml lists the agents and the judge: its provider, address, deployment and "
                          "sign-in, and the token budget for a run. [limits] keeps to the agent's message limits, "
                          "and [privacy] decides what may go into the shareable reports.")
    lines = ['agents = ["agent"]', "", "[judge]", 'name = "main"', "max_tokens_per_run = 500_000", "",
             "[judges.main]", 'provider = "foundry_gpt"', 'url = "env:JUDGE_FOUNDRY_URL"',
             'deployment = "gpt-6.2-sol"', 'auth = "azure_cli"', "", "[limits]", "max_parallel_chats = 1",
             "max_messages_per_minute = 8", "max_write_cases_per_run = 0", "", "[privacy]",
             "share_chat_text = false", "keep_private_days = 30"]
    add_code(slide, LEFT, TOP, 5.9, 4.7, lines, title="project.toml", size=12)
    code_markers(slide, LEFT, TOP, 5.9, [0, 4, 7, 10, 12, 17], 12)
    notes = [["Agents", "Each name is a folder under agents\\ with that agent's own files."],
             ["Token budget", "The most judge tokens one run may use; running out stops the run with exit 5."],
             ["Judge", "provider is foundry_gpt, foundry_claude or azure_openai, with its url and deployment."],
             ["Judge sign-in", "azure_cli on a laptop; managed_identity or azure_pipelines in a pipeline; or "
              "api_key."],
             ["Limits", "Chats at once, messages a minute (about 10 on a trial) and cases that write data."],
             ["Privacy", "Whether chat text may go into the shareable reports, and how many days private files are "
              "kept."]]
    code_notes(slide, 7.0, TOP, RIGHT - 7.0, notes, 0.78)


def agent_file_slide(prs):
    """agent.toml, line by line, with the other ways to fill in [connection] and [auth]."""
    slide = content_slide(prs, PART3, "agent.toml says how to reach the agent and sign in",
                          "What csevals new writes for directline_token_endpoint, plus an optional [triage] table.",
                          "agent.toml says how to reach the agent and sign in, the defaults for its cases, and the "
                          "critical phrases that make a judge's reason a likely defect. For the Agents SDK, "
                          "[connection] has environment_id and schema_name (or connection_url for an app), and a "
                          "user_ method adds tenant_id, client_id and user.")
    lines = ['name = "agent"', 'chatbot_role = "An agent that answers ..."', "", "[connection]",
             'transport = "directline"', 'token_endpoint = "env:AGENT_TOKEN_ENDPOINT"', 'region = "auto"', "",
             "[auth]", 'method = "directline_token_endpoint"', "", "[defaults]", 'metrics = ["quality"]',
             "repeats = 1", 'severity = "major"', "", "[triage]", 'critical_phrases = ["even though"]']
    add_code(slide, LEFT, TOP, 5.9, 4.3, lines, title="agents\\agent\\agent.toml", size=12)
    code_markers(slide, LEFT, TOP, 5.9, [1, 4, 9, 11, 17], 12)
    notes = [["Role", "One sentence on what the agent does and declines; the judges read it."],
             ["Channel", "directline; the URL from Channels > Native app goes in .env. agents_sdk uses "
              "environment_id and schema_name (connection_url for an app)."],
             ["Sign-in", "Any of the ten methods. user_ methods add tenant_id, client_id and user, each as env:NAME."],
             ["Defaults", "Metrics, repeats and severity for every case that leaves those columns empty."],
             ["Triage (optional)", "A judge's reason with one of these phrases marks a likely defect."]]
    code_notes(slide, 7.0, TOP, RIGHT - 7.0, notes, 0.95)


def secrets_slide(prs):
    """env:NAME in the files, the value in .env or the pipeline, masks in the output."""
    slide = content_slide(prs, PART3, "Files name each secret; .env or the pipeline holds it",
                          "csevals check refuses a value written into a file, and everything csevals prints or saves "
                          "is masked.",
                          "IDs, addresses, users and secrets are written as env:NAME. On a laptop the value comes from "
                          "the project's .env file, which is never committed; in a pipeline from its variables. "
                          "csevals check refuses a value written out. Everything csevals prints or saves is masked.")
    mono = {"font": MONO, "color": NAVY}
    add_box(slide, LEFT, 2.0, 3.3, 1.25, [[["agent.toml", {"size": 11, "font": SEMI, "color": SLATE}]],
                                          [["token_endpoint =", mono]], [['"env:AGENT_TOKEN_ENDPOINT"', mono]]],
            fill=WHITE, line=LINE, size=13, shadow=True, pad=0.2, anchor=MIDDLE)
    add_icon(slide, LEFT + 2.85, 2.12, 0.32, "E73E", circle=GREEN, label="allowed")
    add_box(slide, LEFT, 3.55, 3.3, 1.25, [[["Refused by csevals check", {"size": 11, "font": SEMI, "color": RED}]],
                                           [["token_endpoint =", mono]], [['"https://..."', mono]]],
            fill=RED_TINT, line=None, size=13, pad=0.2, anchor=MIDDLE)
    add_icon(slide, LEFT + 2.85, 3.67, 0.32, "E711", circle=RED, label="refused")
    add_text(slide, 4.35, 3.75, 8.3, 0.85, "A value written straight into a file stops the run at csevals check, "
             "with exit 2, before any chat.", size=14, color=INK, anchor=MIDDLE)

    nodes = [[4.35, 2.6, ".env or pipeline", "holds the value; .env is never committed", WHITE, NAVY],
             [7.4, 2.4, "csevals", "reads the value by its name", NAVY, WHITE],
             [10.25, RIGHT - 10.25, "Output", "<secret>  <id-1>", MIST, NAVY]]
    for x, w, title, text, fill, colour in nodes:
        text_colour = SLATE
        if fill == NAVY:
            text_colour = ON_NAVY
        add_box(slide, x, 2.0, w, 1.25, two(title, text, 15, 12, colour, text_colour), fill=fill,
                line=LINE if fill == WHITE else None, shadow=fill == WHITE, anchor=MIDDLE, pad=0.2)
        add_arrow(slide, x - 0.4, 2.625, x - 0.05, 2.625, color=SLATE)

    cards = [["E9D9", "csevals doctor", "Shows which variables are set, never their values."],
             ["E77B", "csevals signin", "Saves the test user's sign-in, encrypted, outside the project."],
             ["E8D7", "csevals check --preflight", "Gets every token a live run needs, without opening a chat."]]
    w = (WIDTH - 2 * 0.3) / 3
    for index in range(3):
        code, command, text = cards[index]
        x = LEFT + index * (w + 0.3)
        add_card(slide, x, 5.1, w, 1.45)
        add_icon(slide, x + 0.25, 5.33, 0.5, code, circle=BLUE, label=command)
        add_text(slide, x + 0.92, 5.3, w - 1.1, 0.32, command, size=13, font=MONO, color=NAVY)
        add_text(slide, x + 0.92, 5.66, w - 1.1, 0.78, text, size=13, color=INK)


def record_slide(prs):
    """Record a chat once, live; replay it as often as you like, offline."""
    slide = content_slide(prs, PART3, "Record once live, then replay offline for free", "A recording makes every "
                          "later run free, fast and repeatable; record again when the agent changes.",
                          "csevals record chats once with the real agent and saves the chat, masked, as the case's "
                          "recording, with a draft row of what plain checks could test. From then on csevals run "
                          "replays the recording: offline, free and the same every time. Record again, or run live, "
                          "when the agent or the cases change.")
    small = {"size": 12, "font": SANS, "color": SLATE}
    add_box(slide, LEFT, TOP, 3.3, 1.0, [[["csevals record", {}]], [["--live, once: chats with the real agent", small]]],
            fill=WHITE, line=LINE, shadow=True, size=14, font=MONO, color=NAVY, anchor=MIDDLE, pad=0.2)
    add_box(slide, LEFT, 3.35, 3.3, 1.0, [[["recordings\\P1.json", {}]],
                                          [["the chat and its judge scores, masked", small]]],
            fill=WHITE, line=LINE, shadow=True, size=14, font=MONO, color=NAVY, anchor=MIDDLE, pad=0.2)
    add_box(slide, LEFT, 4.75, 3.3, 1.0, [[["csevals run", {}]],
                                          [["replays it: free, offline, the same every time",
                                            {"size": 12, "font": SANS, "color": WHITE}]]],
            fill=BLUE, line=None, size=14, font=MONO, color=WHITE, anchor=MIDDLE, pad=0.2)
    add_box(slide, 4.45, TOP, 2.95, 1.0, [[["draft_cases.csv", {}]], [["a draft row to finish", small]]],
            fill=MIST, line=None, size=14, font=MONO, color=NAVY, anchor=MIDDLE, pad=0.2)
    add_arrow(slide, 2.25, 2.95, 2.25, 3.35, color=SLATE)
    add_arrow(slide, 2.25, 4.35, 2.25, 4.75, color=SLATE)
    add_arrow(slide, 3.9, 2.45, 4.45, 2.45, color=SLATE)
    add_path(slide, [[3.9, 5.1], [4.4, 5.1], [4.4, 6.2], [2.25, 6.2], [2.25, 5.75]], color=BLUE, width=1.75)
    add_text(slide, 4.6, 5.45, 2.9, 0.6, "after every change to a case", size=13, font=SEMI, color=BLUE)

    add_text(slide, 8.0, TOP, RIGHT - 8.0, 0.32, "What the draft row lists", size=15, font=SEMI, color=NAVY)
    add_text(slide, 8.0, TOP + 0.36, RIGHT - 8.0, 0.8, "The quick replies, cards, citations, tools and built-in "
             "events the chat showed.", size=14, color=INK)
    add_text(slide, 8.0, 3.3, RIGHT - 8.0, 0.32, "What you add", size=15, font=SEMI, color=NAVY)
    add_text(slide, 8.0, 3.66, RIGHT - 8.0, 0.55, "What the words must say, like expect_text_any = 14\u00a0days.",
             size=14, color=INK)
    add_text(slide, 8.0, 4.45, RIGHT - 8.0, 0.32, "To record one case", size=15, font=SEMI, color=NAVY)
    add_code(slide, 8.0, 4.85, RIGHT - 8.0, 0.52, ["csevals record my-agent --live --case P1"], size=13)
    add_box(slide, 8.0, 5.75, RIGHT - 8.0, 0.8, "Record again, or run live, when the agent or the cases change.",
            fill=SKY, line=None, size=14, anchor=MIDDLE, pad=0.2)


def case_row_slide(prs):
    """Three rows of the policy example's cases file."""
    slide = content_slide(prs, PART4, "One CSV row is one case; each filled column is a check",
                          "Some columns of three rows from the policy example. An empty cell checks nothing; lists "
                          "are separated by ;",
                          "A cases file is a spreadsheet saved as CSV. Each row is one case. Each column you fill in "
                          "is one check, and an empty cell checks nothing. P1 must say 14 days and cite a source, P3 "
                          "also runs three times in the real file, and P4 is out of scope, so the agent should fall "
                          "back.")
    widths = [0.9, 3.7, 1.65, 1.75, 1.6, 2.533]
    rows = [["case_id", "message", "expect_text_any", "expect_citations", "expect_fallback", "metrics"],
            ["P1", "How long does a customer have to cancel an online order?", "14 days", "1", "",
             "quality; same_meaning; citation_faithfulness; turn_faithfulness"],
            ["P3", "Must a shop refund someone who changed their mind about shoes they tried on and bought in the "
             "shop?", "", "1", "", "quality; same_meaning; citation_faithfulness"],
            ["P4", "What is the capital of France?", "", "", "yes", "role_adherence"]]
    add_table(slide, LEFT, TOP, widths, rows, size=13, height=0.8, first_height=0.45,
              fonts=[MONO, None, None, None, None, MONO], colors=[BLUE, None, None, None, None, BLUE],
              header_mono=True, header_size=12)
    middle = LEFT + widths[0] + widths[1] + widths[2] / 2
    add_arrow(slide, middle, 5.25, middle, 4.88, color=BLUE, width=1.5)
    add_text(slide, middle - 1.4, 5.3, 2.8, 0.3, "A filled cell is one check", size=13, font=SEMI, color=BLUE,
             align=CENTER)
    middle = RIGHT - widths[5] / 2
    add_arrow(slide, middle, 5.25, middle, 4.88, color=BLUE, width=1.5)
    add_text(slide, middle - 1.2, 5.3, 2.4, 0.3, "Lists use ;", size=13, font=SEMI, color=BLUE, align=CENTER)
    cards = [[LEFT, "E73E", BLUE, "Must have: ", "case_id, and a message to send or a journey to play."],
             [LEFT + 5.9 + 0.333, "E946", TEAL, "Good to know: ", "repeats = 3 plays a case three times; mixed "
              "results are marked flaky."]]
    for x, code, colour, label, text in cards:
        add_box(slide, x, 5.8, 5.9, 0.78, None, fill=SKY, line=None)
        add_icon(slide, x + 0.2, 5.98, 0.42, code, circle=colour, label=label)
        add_text(slide, x + 0.8, 5.85, 4.95, 0.68, [[[label, {"font": SEMI, "color": NAVY}], [text, {}]]], size=14,
                 color=INK, anchor=MIDDLE)


def checks_slide(prs):
    """Every check column, grouped by what it looks at."""
    slide = content_slide(prs, PART4, "Check columns come in eight families", "29 run as plain code and "
                          "meaning_match_min asks the judge; each result says what was expected and found.",
                          "Each card is a family of check columns. Words checks read the agent's text. Answer checks "
                          "compare the last answer with expected_answer. Built-in topic checks look for Copilot "
                          "Studio's own events. Card, knowledge, tool and speed checks read the trace. custom runs a "
                          "function from the agent's checks.py.")
    families = [
        ["E8D2", "The words", ["expect_text_all", "expect_text_any", "expect_text_none", "expect_regex",
                               "expect_no_digits"], "expect_text_any = 14 days"],
        ["E8FB", "Against an answer", ["expect_exact", "text_match_min", "meaning_match_min (judge)"],
         "all use expected_answer"],
        ["E8BD", "Built-in topics", ["expect_greeting", "expect_fallback", "expect_handoff",
                                     "expect_end_of_conversation", "expect_no_error", "expect_sign_in_card"],
         "expect_fallback = yes"],
        ["E8A1", "Cards and buttons", ["expect_card_heading", "expect_card_inputs", "expect_buttons",
                                       "expect_suggested", "no_card_after"], "expect_buttons = Book"],
        ["E8F1", "Knowledge", ["expect_citations", "expect_citation_source"], "expect_citation_source = gov.uk"],
        ["E90F", "Tools", ["tools_all", "tools_any", "tools_in_order", "tools_forbidden", "tool_args",
                           "tool_outcome"], "tools_all = GetOrderStatus"],
        ["E823", "Speed", ["max_first_reply_ms", "max_turn_ms"], "max_turn_ms = 30000"],
        ["EA86", "Your own rule", ["custom"], "custom:check_score_shown"],
    ]
    w = (WIDTH - 3 * 0.25) / 4
    h = 2.3
    for index in range(8):
        code, title, names, example = families[index]
        x = LEFT + (index % 4) * (w + 0.25)
        y = TOP + (index // 4) * (h + 0.2)
        add_card(slide, x, y, w, h)
        add_icon(slide, x + 0.2, y + 0.2, 0.42, code, circle=BLUE, label=title)
        add_text(slide, x + 0.75, y + 0.25, w - 0.9, 0.32, title, size=14, font=SEMI, color=NAVY)
        add_text(slide, x + 0.2, y + 0.68, w - 0.35, 1.24, names, size=12, font=MONO, color=BLUE)
        add_text(slide, x + 0.2, y + 1.96, w - 0.35, 0.26, example, size=11, italic=True, color=SLATE)


def journey_slide(prs):
    """A journey from the classic example, its case row, and the steps a journey can take."""
    slide = content_slide(prs, PART4, "Journeys script conversations of several turns", "A {name} in a step is "
                          "filled in from the case's column of that name, so one journey serves many cases.",
                          "A journey is a script of steps for a conversation of several turns, kept in journeys\\. "
                          "This one comes from the classic example: it asks for a demo, fills in the card and presses "
                          "Book. The case row gives the values for {name}, {date} and {product}.")
    add_code(slide, LEFT, TOP, 6.75, 2.4, ["schema = 1", "[[step]]", 'send = "Book a demo"', "expect_card = true",
                                           "[[step]]", 'fill = { name = "{name}", date = "{date}", product = "{product}" }',
                                           'button = "Book"', 'expect_text = "Demo booked"'],
             title="journeys\\book_demo.toml", size=12)
    add_code(slide, 7.65, TOP, RIGHT - 7.65, 1.15, ["case_id,journey,name,date,product",
                                                    "C4,book_demo,Test User,2026-12-31,Copilot Studio"],
             title="cases\\topics.csv (some columns)", size=12)
    add_text(slide, 7.65, 3.3, RIGHT - 7.65, 1.2, "Any step can also have expect_card, expect_text, stop_when_text, "
             "abort_if_text and timeout_s.", size=14, color=SLATE)
    steps = [["send", "Types a message"], ["event", "Sends an event"], ["press", "Picks a choice on a card"],
             ["fill", "Fills in a card's boxes"], ["answer_cards", "Answers each card in turn"],
             ["execute", "Presses Action.Execute"], ["click", "Clicks a quick reply"],
             ["sign_in", "Answers a sign-in card"], ["wait_for_text", "Waits, sending nothing"],
             ["end", "Ends the chat"]]
    add_kicker(slide, LEFT, 4.75, "The steps a journey can take", BLUE)
    w = (WIDTH - 4 * 0.2) / 5
    for index in range(10):
        name, text = steps[index]
        x = LEFT + (index % 5) * (w + 0.2)
        y = 5.1 + (index // 5) * 0.78
        add_box(slide, x, y, w, 0.68, [[[name, {"font": MONO, "size": 13, "color": BLUE}]], [[text, {}]]],
                fill=MIST, line=None, size=11, pad=0.12, anchor=MIDDLE)


def rubric_slide(prs):
    """A rubrics.toml with a built-in-style metric and a rubric written out, and the kinds there are."""
    slide = content_slide(prs, PART4, "Rubrics put the judge's instructions in plain view",
                          "Each judged metric in rubrics.toml has a kind; geval is your own rubric, with the steps the "
                          "judge follows.",
                          "rubrics.toml holds the judged metrics, each with a kind. geval is your own rubric: a name, "
                          "the steps the judge follows, and the parts of the chat it reads. The judge fills in a form "
                          "with a score and a reason; a score below 1.0 needs review. A case picks its metrics in the "
                          "metrics column, or agent.toml [defaults] gives them to every case.")
    add_code(slide, LEFT, TOP, 5.9, 3.75, ["schema = 1", "pass_mark = 0.75", "", "[metric.quality]",
                                           'kind = "answer_quality"', "", "[metric.polite]", 'kind = "geval"',
                                           'name = "Polite and on topic"', 'params = ["role", "content"]', "steps = [",
                                           '  "Check each reply stays on returns.",', '  "Check the tone is polite.",',
                                           "]"], title="agents\\agent\\rubrics.toml", size=13)
    add_text(slide, LEFT, 5.9, 5.9, 0.6, "A case picks its metrics in the metrics column; agent.toml [defaults] gives "
             "them to every case.", size=14, color=SLATE)
    rows = [["kind", "What it scores"], ["geval", "Your own steps, written out"],
            ["answer_quality", "Four criteria, like General quality"], ["meaning_match", "Same meaning as expected_answer"],
            ["labels", "One of your labels, like Custom"], ["content_safety", "Harmful content, rated 0 to 7"],
            ["tool_use", "The tools used (no judge)"], ["builtin", "One of DeepEval's 10 metrics, by name"]]
    add_table(slide, 6.9, TOP, [1.85, RIGHT - 8.75], rows, size=13, height=0.4, fonts=[MONO, None],
              colors=[BLUE, None])
    chips = ["The judge reads the chat and the steps", "It fills a form: a score and a reason",
             "Below 1.0: a person reviews it"]
    w = (RIGHT - 6.9 - 2 * 0.3) / 3
    x = 6.9
    for index in range(3):
        fill = SKY
        if index == 2:
            fill = AMBER_TINT
        add_box(slide, x, 5.5, w, 1.0, chips[index], fill=fill, line=None, size=13, anchor=MIDDLE, pad=0.12)
        if index < 2:
            add_arrow(slide, x + w + 0.04, 6.0, x + w + 0.26, 6.0, color=SLATE)
        x = x + w + 0.3


def options_slide(prs):
    """The smaller settings that make a set of cases stronger."""
    slide = content_slide(prs, PART4, "Eight options make a set of cases stronger", "All optional: start simple, "
                          "then add repeats, severity and known defects as the agent grows.",
                          "These columns and files are optional. Repeats find flaky answers. Severity critical makes "
                          "a likely defect fail. A known defect is expected to fail, and the run says when it stops "
                          "failing. writes counts toward the cap on chats that save data. locale and expect_language "
                          "test other languages. side_effects.toml reads back what was saved. custom is your own "
                          "Python check.")
    options = [["E72C", "repeats = 3", "Plays a case three times; mixed results are marked flaky."],
               ["E7C1", "severity = critical", "A likely defect in the judge's reason fails the case."],
               ["EBE8", "known_defect", "A known bug is expected to fail; if it passes, the run says so."],
               ["E7E8", "enabled = no", "Keeps a case in the file but skips it."],
               ["E9E9", "writes = yes", "Counts toward [limits] max_write_cases_per_run."],
               ["E774", "locale, expect_language", "Chat in another language; the judge checks the language."],
               ["EE94", "side_effects.toml", "Reads back what the chat saved in Dataverse, with GET only."],
               ["EA86", "custom", "Your own Python check in checks.py, when no column fits."]]
    w = (WIDTH - 3 * 0.25) / 4
    h = 2.3
    for index in range(8):
        code, name, text = options[index]
        x = LEFT + (index % 4) * (w + 0.25)
        y = TOP + (index // 4) * (h + 0.2)
        add_card(slide, x, y, w, h)
        add_icon(slide, x + 0.22, y + 0.22, 0.5, code, circle=BLUE if index % 2 == 0 else TEAL, label=name)
        add_text(slide, x + 0.22, y + 0.9, w - 0.4, 0.3, name, size=13, font=MONO, bold=True, color=NAVY)
        add_text(slide, x + 0.22, y + 1.28, w - 0.4, 0.9, text, size=14, color=INK)


def daily_slide(prs):
    """The daily loop (offline) and the pipeline (every pull request, and nightly live)."""
    slide = content_slide(prs, PART4, "Replay on every change, run live nightly in a pipeline",
                          "The daily loop is offline and free; Azure Pipelines checks every pull request and runs "
                          "live at night.",
                          "Day to day: change a case, check the files, replay, read report.html, and repeat; it costs "
                          "nothing. Nightly, or before a release, run live. In Azure Pipelines, csevals-check.yml "
                          "checks the files on every pull request, and csevals-live.yml runs the preflight and a live "
                          "run, with each case a test in the Tests tab. Read the exit code first.")
    add_box(slide, LEFT, 2.0, 2.5, 0.8, "Write or change a case", fill=WHITE, line=LINE, shadow=True, size=14,
            align=CENTER, anchor=MIDDLE)
    add_box(slide, 3.9, 2.0, 2.5, 0.8, "csevals check", fill=WHITE, line=LINE, shadow=True, size=14, font=MONO,
            color=NAVY, align=CENTER, anchor=MIDDLE)
    add_box(slide, 3.9, 3.65, 2.5, 0.8, [[["csevals run", {}]], [["replay", {"size": 11, "font": SANS}]]],
            fill=BLUE, line=None, size=14, font=MONO, color=WHITE, align=CENTER, anchor=MIDDLE)
    add_box(slide, LEFT, 3.65, 2.5, 0.8, "Read report.html", fill=WHITE, line=LINE, shadow=True, size=14,
            align=CENTER, anchor=MIDDLE)
    add_arrow(slide, 3.1, 2.4, 3.9, 2.4, color=SLATE)
    add_arrow(slide, 5.15, 2.8, 5.15, 3.65, color=SLATE)
    add_arrow(slide, 3.9, 4.05, 3.1, 4.05, color=SLATE)
    add_arrow(slide, 1.85, 3.65, 1.85, 2.8, color=SLATE)
    add_text(slide, 2.4, 3.02, 2.2, 0.4, "every change, free", size=13, font=SEMI, color=BLUE, align=CENTER)
    add_box(slide, LEFT, 4.85, 5.8, 0.65, [[["Nightly, or before a release:  ", {}],
                                           ["csevals run --live", {"font": MONO, "color": NAVY}]]],
            fill=MIST, line=None, size=14, anchor=MIDDLE, pad=0.2)
    add_box(slide, LEFT, 5.7, 5.8, 0.85, [[["Read the exit code first: ", {"font": SEMI, "color": NAVY}],
                                           ["1 is the agent; 2 to 5 mean fix the test or a service.", {}]]],
            fill=SKY, line=None, size=14, anchor=MIDDLE, pad=0.2)

    x = 7.0
    w = RIGHT - x
    add_code(slide, x, TOP, w, 1.55, ["csevals run my-agent --case P1", "csevals report my-agent\\runs\\latest",
                                      '$env:CSEVALS_LIVE = "1"', "csevals run my-agent --live -n 2"],
             title="PowerShell", size=13)
    pipelines = [[3.75, "E895", BLUE, "Every pull request", "csevals-check.yml installs csevals and checks the "
                  "files. It needs no secrets."],
                 [5.25, "E823", TEAL, "Nightly, or started by hand", "csevals-live.yml runs the preflight and a live "
                  "run; each case is a test in the Tests tab."]]
    for top, code, colour, title, text in pipelines:
        add_card(slide, x, top, w, 1.3)
        icon_block(slide, x + 0.25, top + 0.22, w - 0.45, code, title, text, circle=colour, text_h=0.6)


def takeaways_slide(prs):
    """The six things to remember."""
    slide = content_slide(prs, "Summary", "Key takeaways", "What to remember when you test a Copilot Studio agent "
                          "with csevals.", "Six things to remember from the deck.")
    items = [["A test is data", "Cases, journeys and rubrics are CSV and TOML files; no Python is needed."],
             ["Two channels to the agent", "Direct Line or the Agents SDK; the Authentication setting picks the "
              "sign-in."],
             ["Rules first, judge second", "Plain checks decide what they can; the judge's rubric is written in "
              "rubrics.toml."],
             ["Secrets stay out of files", "Files say env:NAME; .env or the pipeline holds the value; output is "
              "masked."],
             ["Record once, replay often", "Replay on every change for free; run live nightly or before a release."],
             ["Read the exit code first", "1 is the agent's failure; 2 to 5 mean fix the test or a service."]]
    for index in range(6):
        title, text = items[index]
        x = LEFT + (index % 2) * (5.9 + 0.333)
        y = TOP + (index // 2) * 1.6
        add_card(slide, x, y, 5.9, 1.4)
        add_text(slide, x + 0.3, y + 0.3, 0.8, 0.5, "0" + str(index + 1), size=24, font=SEMI, color=TEAL)
        add_text(slide, x + 1.2, y + 0.26, 4.5, 0.36, title, size=16, font=SEMI, color=NAVY)
        add_text(slide, x + 1.2, y + 0.68, 4.5, 0.6, text, size=14, color=INK)


def next_steps_slide(prs):
    """The closing slide: three commands to start, and the guides to read next."""
    slide = prs.slides.add_slide(prs.slide_layouts[2])
    STATE["slide"] = STATE["slide"] + 1
    fill_placeholder(slide.placeholders[0], 0.8, 0.9, 11.5, 0.85, "Get started with your own agent", 36, WHITE,
                     SEMI)
    fill_placeholder(slide.placeholders[1], 0.8, 1.75, 8.0, 0.45, "Three commands, then your first cases.", 18,
                     ON_NAVY, SANS)
    steps = [["csevals new my-agent --auth <method>", "Write a project for your agent's sign-in method."],
             ["csevals check my-agent", "Fix what it reports until it says OK."],
             ["csevals record my-agent --live --case C1", "Record a chat, then add checks to its row."]]
    top = 2.75
    for index in range(3):
        command, text = steps[index]
        add_number(slide, 0.8, top + 0.05, index + 1, size=0.42, fill=TEAL, font_size=14)
        add_box(slide, 1.45, top, 5.6, 0.52, command, fill=NAVY_DECOR, line=None, size=13, font=MONO,
                color=CODE_TEXT, anchor=MIDDLE, pad=0.2)
        add_text(slide, 1.45, top + 0.6, 5.6, 0.3, text, size=13, color=ON_NAVY)
        top = top + 1.25
    x = 7.75
    add_card(slide, x, 2.75, 4.75, 3.45, line=None)
    add_text(slide, x + 0.35, 2.98, 4.0, 0.35, "Read next", size=16, font=SEMI, color=NAVY)
    guides = [["docs\\testers-guide.md", "From an empty folder to a report"],
              ["docs\\sign-in.md", "Choosing and setting up a sign-in"],
              ["docs\\how-csevals-works.md", "What a run does, step by step"],
              ["docs\\ci.md", "The Azure Pipelines templates"]]
    top = 3.5
    for path, text in guides:
        add_icon(slide, x + 0.35, top + 0.06, 0.24, "E8A5", circle=None, glyph=BLUE, label="guide")
        add_text(slide, x + 0.75, top, 3.8, 0.62, [[[path, {"font": MONO, "size": 12, "color": NAVY}]],
                                                    [[text, {}]]], size=13, color=SLATE)
        top = top + 0.66
    slide.notes_slide.notes_text_frame.text = (
        "To start: csevals new writes a project for the agent's sign-in method, csevals check confirms the files, "
        "and csevals record plays a first case live and saves it. The testers guide goes from there.")


def glossary_slide(prs):
    """Every technical word in the deck, in plain English."""
    slide = content_slide(prs, "Appendix", "Glossary", "The technical words used in this deck, each in one plain "
                          "sentence.", "The words of the deck in one place.")
    words = [["Activity", "One JSON message between csevals and the agent: a message, an event or an invoke."],
             ["Agent", "The Copilot Studio agent being tested."],
             ["Agents SDK", "Microsoft's library that lets an app chat with a published agent."],
             ["Direct Line", "The service behind an agent's web chat channel."],
             ["Turn", "One thing csevals sends, plus every reply to it."],
             ["Journey", "A script of steps for a conversation of several turns."],
             ["Trace", "What happened in each turn, read out of the replies."],
             ["Check", "A plain rule in a case's column, like expect_text_any."],
             ["Judge", "An AI model that scores what a rule can't, from written instructions."],
             ["Rubric", "The judge's instructions, written in rubrics.toml."],
             ["Triage", "Sorting judge scores into passed, needs review and likely defect."],
             ["Replay", "Playing a saved recording instead of the live agent."],
             ["Preflight", "Checks before a live run: variables, sign-ins, judge and budget."],
             ["Exit code", "The number a run ends with, 0 to 5, for a pipeline to read."],
             ["Side effect", "What a chat saved in Dataverse, read back with GET only."],
             ["Masking", "Hiding tokens, secrets, e-mail addresses and IDs in everything saved."]]
    for index in range(16):
        term, meaning = words[index]
        x = LEFT + (index // 8) * (5.85 + 0.433)
        y = TOP + (index % 8) * 0.58
        add_text(slide, x, y + 0.02, 1.55, 0.5, term, size=14, font=SEMI, color=NAVY)
        add_text(slide, x + 1.6, y + 0.02, 4.25, 0.52, meaning, size=13, color=INK)
        if index % 8 < 7:
            add_line(slide, x, y + 0.56, x + 5.85, y + 0.56)


def main():
    """Build every slide, save the deck, and report any text that would not fit its box."""
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    prs.core_properties.title = "Testing Copilot Studio agents with csevals"
    prs.core_properties.author = "csevals"
    prs.core_properties.subject = "How csevals works, how to set up a project and how to write test cases"
    apply_theme(prs, "csevals")
    prepare_layouts(prs)

    cover_slide(prs)
    agenda_slide(prs)
    glance_slide(prs)
    section_slide(prs, "01", "Core concepts", "The building blocks of a csevals test, and the words used for them",
                  "Building blocks   |   The agent   |   Case, chat and turn   |   Rules and the judge   |   Results",
                  "Part 1 is the vocabulary: the agent, a test case, a chat and its turns, checks, the judge and "
                  "results.")
    for build in [blocks_slide, agent_slide, case_chat_slide, rules_judge_slide, results_slide]:
        build(prs)
    section_slide(prs, "02", "How the pieces talk", "Channels, SDKs, sign-in, and the services csevals reaches",
                  "Three channels   |   Inside one turn   |   Choosing a sign-in   |   Judge and Dataverse   |   "
                  "One run", "Part 2 is how csevals talks to the agent, the judge and Dataverse.")
    for build in [channels_slide, turn_slide, sign_in_slide, services_slide, run_slide]:
        build(prs)
    section_slide(prs, "03", "Setting up a project", "From an empty folder to a project that passes csevals check",
                  "Three commands   |   project.toml   |   agent.toml   |   Secrets   |   Record, then replay",
                  "Part 3 sets up a new project for an agent.")
    for build in [commands_slide, project_file_slide, agent_file_slide, secrets_slide, record_slide]:
        build(prs)
    section_slide(prs, "04", "Writing test cases", "Case rows, checks, journeys, rubrics and options", "The case row   |   Checks   |   Journeys   |   Rubrics   |   Options   |   "
                  "Day to day", "Part 4 writes the test cases.")
    for build in [case_row_slide, checks_slide, journey_slide, rubric_slide, options_slide, daily_slide]:
        build(prs)
    takeaways_slide(prs)
    next_steps_slide(prs)
    glossary_slide(prs)

    add_sections(prs, [["Introduction", 3], ["Core concepts", 6], ["How the pieces talk", 6],
                       ["Setting up a project", 6], ["Writing test cases", 7], ["Close", 2], ["Appendix", 1]])
    prs.save(OUT)
    print("Wrote " + str(OUT) + " with " + str(len(prs.slides)) + " slides.")
    for slide_number, start, needed, room in FIT_PROBLEMS:
        print("Slide " + str(slide_number) + ": text needs " + str(needed) + " in, has " + str(room) + " in: " + start)
    for slide_number, word in WORD_PROBLEMS:
        print("Slide " + str(slide_number) + ": a word wider than its box: " + word)


main()
