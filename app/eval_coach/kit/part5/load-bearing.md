# Load-bearing instructions

A **direction** is one instruction to the AI inside a prompt. "Keep it under 150 words" is a direction. The rough notes you hand over are task input, and "It is Friday afternoon" is a background fact. Neither is a direction. One direction that serves two rules is still one direction.

A direction is **load-bearing** when taking it out would lose something a rule checks. Two different questions help you decide, and you ask them one at a time:

1. **Which rule does this serve?** Write the rule's id (C1, C2 and so on) next to the direction. If you cannot name one, the direction has no rule.
2. **What would be lost without it?** Answer in one sentence. Then test the answer: cut the direction, collect five fresh answers and score them with the same rules.

A link to a rule is a reason to look closer. It is not proof that the direction is needed, because two directions can serve the same rule, and then the second may lose nothing.

A direction with no rule is not always filler. It may be a real requirement that no rule checks yet. That is a **coverage gap**. Mark it, keep it visible and do not invent a rule link for it. A direction you know is filler is removed by your cut.

## Where the numbers come from

The rubric for the prompt says that at least 90% of the instructions in a prompt should be load-bearing, each serving at least one criterion. The 90% is the rubric's number. Mapping each direction to a rule, and cutting one direction to see what the score does, is the way this course teaches it.

The app does the arithmetic exactly and never rounds up: 9 of 10 directions meets 90% and 8 of 9 does not. The 90% is a threshold. It is not permission to keep filler, and it is not a reason to cut a direction that a rule needs.

## What the score does not prove

A score on five answers is evidence about your rules and nothing more. It says nothing about qualities no rule checks, such as how an update reads to the person who gets it. A cut that leaves the score unchanged shows that the cut lost nothing your rules can see. Read one answer against what you first needed, and write down what the score does not tell you.

## What the app does not check

The rubric also says an evaluation should work on mid-tier models or lower. The app does not check that. It runs your own AI and reports the rules you wrote. It does not judge your reasoning, and it does not decide whether your work is accepted.
