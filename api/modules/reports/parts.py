"""The parts of Chapters One to Three that BRAINS can draft, and what a good one holds.

The guidance follows the PRD, 7.1 to 7.3. Raise VERSION whenever any words here change."""

from dataclasses import dataclass

VERSION = "2"


@dataclass(frozen=True)
class Part:
    name: str
    guidance: str
    needs: tuple[str, ...] = ()
    """Kinds of the study's parts that must be there first, because nobody may invent them."""
    sources: bool = False
    """It has to stand on literature."""


PARTS: dict[str, Part] = {
    "background": Part(
        "Background of the study",
        "Move from the world, through Africa and East Africa, to Tanzania and the study area. Say "
        "what is known, how large the matter is, and lead into the problem in the last paragraph.",
        ("title",),
        sources=True,
    ),
    "problem_statement": Part(
        "Statement of the problem",
        "Say what should be, what is, who suffers from the difference and where. Give the "
        "evidence of its size, what has been tried, what is still not known, and why that "
        "matters now. Three or four paragraphs.",
        ("title",),
        sources=True,
    ),
    "significance": Part(
        "Significance of the study",
        "Say who can use the results and for what: the people concerned, those who serve them, "
        "those who make policy, and later research. Promise no more than this design can give.",
        ("objective",),
    ),
    "scope": Part(
        "Scope of the study",
        "Say what the study covers and what it leaves out: topic, place, people and time.",
        ("objective",),
    ),
    "limitations": Part(
        "Limitations",
        "Name the real limits that follow from this design, sampling and way of measuring, and "
        "what is done about each one.",
        ("design",),
    ),
    "definitions": Part(
        "Definitions of key terms",
        "Define only terms that this study uses in a special way, one short paragraph for each, "
        "starting with the term and a full stop.",
        ("objective",),
    ),
    "theoretical_review": Part(
        "Theoretical review",
        "Explain the theory that the study stands on, who made it, what it says, how it has been "
        "used in this field, where it is weak, and how it fits these objectives.",
        ("theoretical_framework",),
        sources=True,
    ),
    "empirical_review": Part(
        "Literature on one objective",
        "Review what studies found on this one objective. Go from the whole world, to Africa and "
        "East Africa, to Tanzania. Compare the studies and join them: where they agree, where "
        "they differ and why, and how strong each method was. Do not describe one after "
        "another. Then say what is known, what is not known, and end with the gap that this "
        "objective fills.",
        ("objective",),
        sources=True,
    ),
    "conceptual_framework": Part(
        "Conceptual framework",
        "Explain how the independent variables are thought to act on the dependent one, and "
        "what may stand between them. Use only the variables in the material.",
        ("variable",),
    ),
    "research_gap": Part(
        "Research gap",
        "Say in one or two paragraphs what the reviewed studies leave open, in place, people, "
        "method or time, and how this study answers it.",
        ("objective",),
        sources=True,
    ),
    "design": Part(
        "Research approach and design",
        "Name the approach and the design, and say why they answer these objectives better than "
        "the usual other choice.",
        ("design",),
    ),
    "study_area": Part(
        "Study area",
        "Describe the place and say why the study is done there. Give a figure only if a source "
        "in the material has it.",
        ("study_area",),
    ),
    "population": Part(
        "Study population",
        "Say who the study is about, who can be reached, who may take part and who may not.",
        ("population",),
    ),
    "sample_size": Part(
        "Sample size",
        "Give the formula in words, each input with its reason and its source, the working and "
        "the final number, exactly as in the calculation in the material.",
        ("sample size calculation",),
    ),
    "sampling": Part(
        "Sampling technique",
        "Say step by step how people are chosen, so that another person could do it again.",
        ("sampling",),
    ),
    "data_collection": Part(
        "Data collection methods and instruments",
        "Say what is collected, with which instrument, by whom, how it is tried out first, and "
        "which objective each part serves.",
        ("collection_method",),
    ),
    "validity": Part(
        "Validity and reliability",
        "Say how this study makes sure that its instruments measure what they should, and give "
        "the same answer again.",
        ("collection_method",),
    ),
    "analysis": Part(
        "Data processing and analysis plan",
        "Say how the data are checked and cleaned. Then, for each objective, name the variables, "
        "the method, why it fits, what it assumes and the backup, exactly as in the locked "
        "analysis plan in the material. Add the significance level and what is done about "
        "missing answers.",
        ("locked analysis plan",),
    ),
    "ethics": Part(
        "Ethical considerations",
        "Say who gives permission, how consent is asked and written down, how privacy is kept, "
        "what harm could come and how it is prevented. Do not say that a permission was given.",
        ("design",),
    ),
}

QUESTION = """Draft this part of the researcher's {kind}: {name}

{guidance}
{more}
How to write it:
- British academic English, like a careful human researcher: plain words, sentences of different \
length, and no stock phrases, empty openings or padding.
- {tense}
- Keep to this study: its place, people and terms. Match the style of the researcher's own \
sections in the material.
- Claim no more than the evidence carries.

What to stand on:
- Everything that is not common knowledge needs a source from the material, or is a decision of \
this study that the material states.
- Put a source in by its ID: [[ref:ID]] before the full stop, [[ref:ID;ref:ID]] for several, or \
[[name:ID]] where the author is a part of the sentence. Each becomes a whole citation, so put the \
same source only once in a sentence. Never write an author, a year or a number \
in brackets by yourself.
- Use a source only for what its text in the material says. Most are only abstracts, so do not \
guess what else they hold.
- Write a number only if it stands in the material, in the same sentence as its source.
- Do not quote more than a short phrase, letter for letter.
- What you need and the material does not have goes into `missing`, not into the text.

Give the paragraphs in order, without a heading."""
FUTURE = "This is a proposal, so what the study will do stands in the future tense."
PAST = "The study is done, so what it did stands in the past tense."
