# AI use and corrections

Codex helped design and implement the services, dashboard, tests, documents and recording. Local Qwen 3 4B generated the plan, research, comparison and final text in the recorded first task. The later failure demonstrations used rules. The video labels the accelerated inference section.

| What went wrong | How it was caught | What changed |
|---|---|---|
| The original simulator excluded an entire owner. | The score review identified that removing the filter let a high-trust fixture win. | The simulator now checks comparison competence. The finals network accepts qualified agents from any configured owner, including Ray from Shadow. |
| Passing an empty participant list made all reviews fail. | The original test showed only rejected ratings. A legitimate teammate could never earn credit. | Added a positive control and verified shared work. Quill’s live review credited Scout 0.64. Five independently signed aliases gave Quill zero credit. |
| Attack losses disappeared between simulations. | The persisted scores still showed the starting values after attacks. | Added a separate simulator history and persistent live escrow. The original fault switch also charged an honest bidder. A dedicated service now supplies its own false quote. Mirage lost 10 and the replacement completed the task. |
| Qwen copied the words “specific instruction” into its plan and skipped analysis for a comparison. | The first four-stage model check printed the raw goal and steps. | Removed the placeholder, required analysis on the default comparison and checked the new plan before dispatch. |
| Qwen rendered a budget of 80000 as “800:00”. | Inspecting the first researcher output revealed unsupported numbers. | Tightened the numeric prompt, added a regression for the malformed value and checked obvious product-price mismatches. The subsequent live run gave Vector Pro at INR 78900. General semantic verification remains incomplete. |

[Earlier development notes](AI-HISTORY.md) cover the previous simulator and its model experiments. These observations concern a small development set.
