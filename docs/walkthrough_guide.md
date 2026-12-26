# Night Owl • 20-minute demonstration

| Minutes | Demonstration |
|---|---|
| 0–2 | Ask whether delivery after midnight pays for itself. Open the CFO memo and distinguish growth from contribution. |
| 2–5 | Show the audit CSV. Trace 340,249 rows through the separate refund stream, deduplication, tests and cancellations. Explain why a late UTC order may fall on the next IST date. |
| 5–8 | Open Q02, Q06 and Q12 in sql/business_questions. Show the city ranking, fixed cost cross join and assignment denominator. |
| 8–11 | Show the unit economics table. Compare ₹48.71 variable contribution with about ₹70.23 store cost per night order. Review SBEN01 and SHYD00. |
| 11–14 | Explain the two assignment arms. Contrast the positive frequency interval with the negative economic interval. Compare weeks 9 and 16. |
| 14–17 | Select weeks 9–16 and all groups. Filter to Hyderabad then reset. Deselect the night band to demonstrate the cost rule. Select one arm and explain shared costs. |
| 17–19 | Compare rolling-validation and final-test errors. Note that Weeks 17–20 are now historical because no later actuals were supplied. Ask “Are night orders profitable?” |
| 19–20 | Show the currency regression test, the limits of an eight-week observation and the decision to freeze expansion. |

## Interview practice

This guide previously included an extended question list. The curated set of exactly 40 implementation-grounded questions and answers is in [interview_questions.md](interview_questions.md).

1. **What decision does this support?** Whether to retain midnight delivery and on what terms.
2. **What is the order grain?** One cleaned delivery per order ID. Refund events have a separate grain.
3. **What joins to orders?** Customer, rider and store identifiers, customer assignment and local-hour costs.
4. **Why check join cardinality?** Duplicate dimension keys can multiply revenue.
5. **How many source rows?** The orders file contains 340,249 rows including refunds.
6. **Why separate refunds first?** A legitimate negative event should survive order deduplication.
7. **How many duplicates?** 3,579 order rows and 123 refund rows.
8. **How are refunds linked?** Remove the refund ID’s trailing -R and match the original delivery.
9. **Why normalize cities?** Spelling variants would split a market across rows.
10. **How are test orders handled?** Exclude flagged orders after deduplication.
11. **What happens to cancellations?** They do not generate delivered revenue.
12. **How do timestamps differ?** Z indicates UTC. Unmarked times use IST.
13. **Is 04:00 a night order?** No. It starts the day window.
14. **What is the launch boundary?** Midnight IST on 28 September 2026.
15. **Why DuckDB?** It runs analytical SQL directly over local columnar data.
16. **What is net GMV?** Delivered GMV less linked refund value.
17. **What does AOV measure?** Gross delivered GMV divided by deliveries.
18. **What counts as on time?** Actual minutes at or below the promise.
19. **How is revenue calculated?** Multiply discounted GMV by 22% and add delivery fees.
20. **What is variable contribution?** Revenue less hourly rider charges and ₹7 packaging.
21. **How is fixed cost calculated?** 16 enabled stores times 56 nights times ₹2,300.
22. **Why charge idle nights?** Keeping a store open incurs the cost even without orders.
23. **Why aggregate costs separately?** Joining a full night charge to each order would count it repeatedly.
24. **Which city needs attention first?** Hyderabad lost ₹52.14 per night delivery.
25. **What is the repeat denominator?** The 8,968 customers with at least one night order.
26. **Does repeat prove incremental growth?** No. Existing buyers may shift shopping hours.
27. **What was randomized?** The free delivery offer at customer level.
28. **Why include zero buyers?** Excluding them selects on behaviour affected by treatment.
29. **How is relative lift calculated?** Divide treatment orders per user by control orders per user, subtract one and express as a percentage.
30. **Was assignment balanced?** Counts were close to equal. Small prior activity differences remain.
31. **Why bootstrap customers?** Orders from the same user can be correlated.
32. **What does the frequency interval show?** The estimated increase is 0.0673 to 0.1246 orders per assigned user at 95% confidence.
33. **Did conversion improve reliably?** The difference interval includes zero.
34. **Was the promotion profitable?** Variable contribution fell ₹12.48 per assigned user.
35. **What suggests novelty?** Weekly lift fell from 36.57% to about zero. The cause is uncertain.
36. **How was forecasting validated?** Three rolling seven-day folds over the first 42 days select the method; the final 14 days are evaluated separately.
37. **Which model was selected?** The 7-Day Moving Average had the lowest rolling-validation RMSE; it recorded 2.38% weekly WAPE on the separate final test.
38. **Why avoid using that projection for current planning?** Its Weeks 17–20 horizon ended on 20 December 2026, and only eight post-launch weeks are available.
39. **What happens with one experiment arm selected?** The dashboard omits shared store costs from that slice.
40. **Is chat an LLM?** It routes supported questions to predefined analytical logic.
41. **How was AI checked?** Compare generated answers with independent calculations and test currency rendering.
42. **How do you protect customer data?** Keep raw and row-level outputs outside the public repository and review aggregate exports.
43. **How is the app deployed?** Use app/main.py with dependencies and authorized data in a private source repository.
44. **When should coverage expand?** After sustained positive contribution with stable delivery times and refunds.
