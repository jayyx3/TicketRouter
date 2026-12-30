# Triage accuracy

Measured on 100 labelled tickets, using `gemini-3.5-flash-lite`.
100 labels were assigned by Claude (AI), and a person made or confirmed 0.
Brackets show the 95% confidence interval.

| | Category | Urgency | Team |
|---|---|---|---|
| Full agent | 97% (92% to 99%) | 96% (90% to 98%) | 94% (88% to 97%) |
| Same model, no search | 90% (83% to 94%) | 62% (52% to 71%) | 96% (90% to 98%) |
| Always the most common answer | 34% (25% to 44%) | 49% (39% to 59%) | 17% (11% to 26%) |
| The dataset's own labels | 97% (92% to 99%) | 100% (96% to 100%) | 100% (96% to 100%) |

The full agent's urgency is within one level 100% of the time. Its macro F1 is 0.98 for category and 0.91 for team.

## Does search help?

| | Only right with search | Only right without search | p-value |
|---|---:|---:|---:|
| Category | 10 | 3 | 0.09 |
| Urgency | 35 | 1 | below 0.01 |
| Team | 0 | 2 | 0.50 |

A p-value above 0.05 means the difference could easily be chance.

## Limits

- The labels are one reader's judgement. Another reader may disagree on some tickets.
- The tickets are synthetic. Real tickets will differ.
- Each ticket has four past tickets about the same situation, so search can find a close match and its labels. The full agent's row therefore shows recurring problems. For a new kind of problem, the row without search is a better guide.
- The AI that assigned labels also wrote the situations behind the tickets, so its labels are not independent. Labels from a person who has not seen the project would be a harder test.
