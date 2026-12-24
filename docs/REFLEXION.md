# Model comparison (3,411 clean listings, 24 December 2026)

Selection uses 5-fold cross-validation on the training set; the test set is only reported.

| Run | CV MAE (log) | Test R² | Test MAE (log) |
|---|---|---|---|
| Ridge baseline | 0.206 | 0.776 | 0.195 |
| Ridge tuned | 0.206 | 0.776 | 0.195 |
| Gradient boosting | 0.212 | 0.765 | 0.205 |
| Random forest | 0.221 | 0.765 | 0.206 |

Ridge wins: an MAE of 0.195 on the log price is about 22 % error on the price.
The first run selected gradient boosting on a percentage error in dinars, which disagreed
with the metric used to compare champions. One metric (log MAE) is now used everywhere.
