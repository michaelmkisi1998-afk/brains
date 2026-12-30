"""The questions for Claude. Raise VERSION whenever any words here change, and measure again."""

from ai.gateway import Task
from modules.audit.schemas import Solution, Verdict, WeakPoints
from modules.research.schemas import FoundParts

VERSION = "3"
READ = Task("read_parts", VERSION, FoundParts, most_tokens=24_000)
AUDIT = Task("audit", VERSION, WeakPoints, most_tokens=20_000)
SOLVE = Task("solve", VERSION, Solution, most_tokens=16_000)
RECHECK = Task("recheck", VERSION, Verdict, most_tokens=4_000, effort="low")

READ_QUESTION = """List the parts of this study: its title, abstract, background, problem \
statement, general and specific objectives, questions, hypotheses, significance, scope, \
limitations, frameworks, literature themes, research gap, design, study area, population, \
sampling, sample size, data sources, collection methods, instruments, variables, planned \
analysis, ethics, and any findings, discussion, conclusions and recommendations.

- Take only what the document says. Leave out what it does not have.
- One part for each objective, question, hypothesis and variable. Do not join them.
- For a long part, such as the background, write one or two sentences that hold its main point.
- Link only what the document itself connects, or what plainly belongs together by its words.
- If a part is in the list of parts already known, use the same wording, so that it is not \
listed twice."""

AREAS: list[tuple[str, str]] = [
    (
        "title and background",
        """Check the title, the abstract and the background (categories: title, background).
- Is the title clear, specific and of a size that one researcher can manage? Does it name the \
population and place, and match the general objective?
- Does the background move from the wide context to this exact issue, with relevant and recent \
support, including from the country of the study?
- Does it lead into the research problem?""",
    ),
    (
        "research problem",
        """Check the statement of the problem, the significance and the scope (category: problem).
- Is the problem clearly defined, and who is affected, and where?
- Is there evidence of its size?
- Is it clear what is not yet known, and why this study is needed?""",
    ),
    (
        "objectives and questions",
        """Check the objectives, questions, hypotheses and variables (category: objectives).
- Do the specific objectives together reach the general one?
- Is each specific, researchable and possible to measure?
- Does each question match an objective? Does each hypothesis match an objective or question, \
and name its variables?
- Are the variables defined in a way that can be measured?""",
    ),
    (
        "literature review",
        """Check the literature review and the frameworks (category: literature).
- Is it about the objectives of this study? Does it cover the main ideas and theories?
- Does it compare and join the studies, or only describe one after another?
- Does it state the gap that this study fills?
- Does any claim need a source and have none? Do not judge whether a source is real: you cannot \
look it up.""",
    ),
    (
        "methodology",
        """Check the methodology (categories: methodology, analysis).
- Does the design fit the objectives and questions?
- Are the population and the study area clear?
- Is the way of sampling described, and is there a reason for the sample size, with its formula, \
its assumptions and their source?
- Do the collection methods and instruments cover every objective and variable? Are validity and \
reliability covered?
- Does each objective have its own analysis method, and does it fit the type of data?
- Are ethics, consent and permission covered?""",
    ),
    (
        "agreement between chapters",
        """Compare the parts with each other (category: consistency). Report only what does not \
agree, and name both places.
- Title, objectives, questions and hypotheses
- Names and definitions of variables
- Numbers that are given twice, such as the sample size
- Methods against instruments, and instruments against the planned analysis
- The tense: a proposal speaks of what will be done, a finished study of what was done""",
    ),
    (
        "results and discussion",
        """Check the results, discussion, conclusions and recommendations (categories: analysis, \
results, discussion).
- Is every objective answered? Can each result in the text be checked against a table or figure?
- Do text and tables give the same numbers?
- Does the discussion explain the findings and compare them with earlier studies?
- Do the conclusions come from the results, and the recommendations from the conclusions?
- Does anything claim a cause that the design cannot show?""",
    ),
]

AUDIT_QUESTION = """You are examining {what}. Find its weak points in one area only.

{area}

- Report every weak point that an examiner would raise, and nothing that is already good enough. \
An empty list is a valid answer.
- One weak point for each cause. If the same fault is in many places, report it once and say so.
- Judge what is written, not what you wish the study were about.
- Leave out page layout, and citations that are missing from the reference list: BRAINS checks \
those itself.
{settled}"""

SETTLED_TITLE = "Settled by the researcher"
SETTLED = f"""- The researcher has already settled the issues in the material that are titled \
"{SETTLED_TITLE}". Raise one again only if the text still has a definite error."""

SOLVE_QUESTION = """Prepare the whole solution for this weak point. The researcher will approve, \
edit or reject it.

{problem}

- Consider every valid method, and choose the strongest: validity first, then how well it keeps \
the researcher's own objective, then the least work.
- Give the finished text, ready to stand in the document. Change only the paragraphs that must \
change, in every section that must change with them.
- Never invent a fact, a source, a result or a number. Where only the researcher knows something, \
write a short note in square brackets that says exactly what to add, such as [add: the expected \
proportion and its source], and name it in remaining_weakness.
- Cite only sources that the material already cites.
- Reword an objective, question or other part of the study only if the text cannot be right \
without it. Then change the sections that state it, too.
{turned_down}"""

EARLIER_TITLE = "Solutions that were turned down"
TURNED_DOWN = """- The material "Solutions that were turned down" holds earlier solutions that the \
researcher did not want. Do not offer them again. The researcher's reasons, if any:
{lines}"""

RECHECK_QUESTION = """The researcher changed the document to solve this weak point. Read the text \
as it is now. Is the weak point gone? A note in square brackets that asks for something to be \
added means that it is not.

{problem}"""
