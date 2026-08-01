# Budget vs. Spend correction

The optimizer now treats **configured daily budget** as the decision variable and **expected daily spend** as an outcome.

- Response curves use configured budget on the x-axis.
- Each candidate budget is converted to expected spend using the campaign’s recent utilization rate.
- Revenue and marginal ROAS are calculated from expected spend.
- The fixed-envelope constraint preserves the sum of configured budgets.
- Approval cards and execution payloads now contain actual configured budgets.
- Optimizer summaries expose both budget and spend totals.
- Budget rounding is inward, so the maximum-change percentage cannot be exceeded.

After replacing the files, restart the application, click **Load Demo Data**, run the forecast, and run allocation again so old recommendations are cleared.
