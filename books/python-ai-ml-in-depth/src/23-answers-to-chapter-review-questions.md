# Answers to Chapter Review Questions

## Chapter 1

1. By hand you write the rules. With machine learning you supply labelled messages and an algorithm finds the numbers in a model that reproduce the labels.
2. The features are size and location; the label is the price.
3. A parameter is found by training. A hyperparameter is chosen before training.
4. Training changes the parameters. A request handler runs inference.
5. The model has seen those answers and can score well by remembering them.
6. Overfitting: it has learned noise in the training data and generalises poorly.
7. Underfitting. The model may be too simple, or the features may not carry the answer (or the data or labels are broken).
8. A classical model for tables, usually gradient boosting, after a simple baseline.
9. An LLM API (or ordinary code and regular expressions if the date formats are few and known).
10. Anything with exact, known rules, such as computing tax from a published table.
11. A named set of dependencies in `[dependency-groups]`. A plain `uv sync` installs the `dev` group besides the main dependencies.
12. uv using that index for packages that did not ask for it.
13. No. A driver runs programs built for its own CUDA version or an older one.
14. The CPU wheel was installed because the index settings for `torch` did not take effect.
15. Every tensor and model can then use `device`, and the same program runs with or without a GPU.
16. Every value defined by every cell that ran, in run order, including deleted or edited cells.
17. They load the autoreload extension and reload changed modules before running code.
18. Outputs make diffs noisy and can put data into the repository.
19. They produce the same sequence.
20. GPU operations may add floating-point numbers in a different order, and floating-point addition depends on order.
21. It fails with an error instead of updating the lock file.
22. `version` takes the distribution name, `scikit-learn`; `sklearn` is the import name.
23. `X` is `(569, 30)` and `y` is `(569,)`.
24. `stratify=y` keeps class proportions equal in both parts; `random_state=0` makes the shuffle repeatable.
25. Always the most common label. It shows the score that requires no learning, which a real model must beat.
26. It subtracts the mean and divides by the standard deviation, learned from the training data only.
27. `X_test[0]` is one-dimensional and `predict` expects a table. Pass `X_test[:1]` or `X_test[0].reshape(1, -1)`.
28. Information that would not be available in real use reaching training. Scaling all the data before splitting is an example.
29. It counts a missed malignant tumour the same as a false alarm.
30. Many model files are pickles, and loading a pickle can run arbitrary code.

## Chapter 2

1. Shape `(2, 5, 3)`, `ndim` 3, `size` 30.
2. It is one typed contiguous block rather than separate objects; it cannot be ragged or grow with `push`.
3. `float64`, because one dtype must hold both values.
4. `[4]`: 260 wraps around in eight bits.
5. `[1, -1]`, cut towards zero.
6. `nan` is not equal to anything, so the result is all `False`. Use `np.isnan`.
7. `arange` takes a step and excludes the stop; `linspace` takes a count and includes both ends.
8. `(32, 8)` and, for the transpose, `(8, 32)`.
9. NumPy computes that length from the size.
10. `concatenate` joins along an existing axis; `stack` adds a new one.
11. Each call copies everything. Collect in a list and join once.
12. Align from the right; each pair of lengths must be equal or one of them 1 (missing axes count as 1).
13. `(8, 7, 6)`.
14. No: the trailing lengths 4 and 3 differ. Use `a + v[:, None]`.
15. The mean of each column (feature).
16. `a[1:3]`.
17. `a[0]` is 9. Use `a[:2].copy()`.
18. `and` needs a single truth value, which an array does not have. Use `(a > 0) & (a < 5)`.
19. The elements at `(0, 1)` and `(1, 0)`.
20. `(3,)` and `(3, 1)`.
21. `names[np.argsort(-score, stable=True)]`.
22. It keeps positive values and puts 0 elsewhere. Both arguments are evaluated for every element.
23. The matrix product of a and b.
24. A generator is explicit, testable and not disturbed by other code using the global state.
25. `*` is element by element; `@` is matrix multiplication.
26. `(100,)`.
27. `solve` is faster and more accurate; floating-point results differ in the last digits.
28. The dot product of two vectors divided by their lengths; 1 for the same direction.
29. It broadcasts to an `(n, n)` table of all differences.
30. It unpickles objects, which can execute code.

## Chapter 3

1. A Series is one labelled column; a DataFrame is a table of Series sharing an index.
2. Values are matched by label, and labels present on only one side give `NaN`.
3. `df.count` is a DataFrame method, not the column.
4. `float64`. Use the nullable `Int64` dtype.
5. `str`.
6. When a column has few distinct values repeated many times.
7. `df[(df["units"] > 10) & (df["city"] == "Sofia")]`.
8. A `loc` slice includes the end label; an `iloc` slice excludes the end position.
9. Nothing: it returns a new DataFrame.
10. The function receives the table as it is at that step, including columns added earlier.
11. A derived object never changes its source. `df` is unchanged.
12. It writes into a temporary selection. Use `df.loc[df["a"] > 1, "b"] = 5`.
13. It calls a Python function per row instead of working on whole columns.
14. It keeps its original value.
15. `size` counts rows; `count` counts non-missing values.
16. When you need one value per original row, for example each row minus its group mean.
17. `pivot_table` turns long data into a wide summary; `melt` turns wide data into long.
18. `inner` (default), `left`, `right`, `outer`, `cross`.
19. The key is duplicated on the other side. Use `validate` and compare row counts.
20. The total for each month, labelled by its first day.
21. `NaN`: there is no previous value, and the window is not full for the first two rows.
22. `tz_localize` says which zone a naive time is in; `tz_convert` changes the zone of an aware one.
23. It keeps dtypes and is columnar and compressed, so selected columns load fast.
24. To let the database handle values safely and avoid SQL injection.
25. Read it in chunks with `chunksize` and add up the totals.
26. The library sees the whole query and can skip columns and rows that are not needed.
27. It drops them unless `dropna=False`.
28. So that day and month cannot be silently swapped.

## Chapter 4

1. A value known only after the outcome cannot be used to predict it.
2. Information leaking from the answer, such as a `cancellation_reason` column in churn data.
3. Each column becomes a line, so wide tables are readable.
4. Skew or extreme values.
5. The number of missing values in each column.
6. From -1 to 1. It does not tell you about causes or curved relationships.
7. A trend that reverses when groups are combined: bill depth against mass is positive within each species and negative overall.
8. A Figure is the whole image; an Axes is one plot in it.
9. To draw to files without needing a window.
10. A histogram; a scatter plot.
11. It colours (and splits) by a categorical column.
12. A bar axis not starting at zero, overplotted points, a mean that hides the spread.
13. At random, for an observable reason, or because of the value itself; the last is the worst.
14. The fact that it was missing may predict the outcome.
15. Otherwise statistics from the test rows leak into training.
16. It turns unparsable values into missing ones. Count them and look at the originals.
17. A code such as 999 standing for "unknown". It distorts statistics and models.
18. The first compares whole rows; the second only the `id` column.
19. The model is tested on rows it has memorised.
20. Flag values below `Q1 - 1.5*IQR` or above `Q3 + 1.5*IQR`.
21. Find out whether it is an error.
22. `log1p` works at zero.
23. It is repeatable, testable and leaves the raw data alone.
24. Cleaning repairs known problems; validation stops on anything that breaks the stated rules.
25. Pydantic for records one at a time; column checks for large tables.
26. So the whole process can be repeated and reviewed.

## Chapter 5

1. 5.
2. 4 + 10 + 18 = 32.
3. A larger value of that feature lowers the output.
4. 0.
5. `(32, 4)`.
6. The slope: how fast the output changes with the input there.
7. The vector of partial derivatives, pointing in the direction of steepest increase.
8. `parameter = parameter - learning_rate * gradient`.
9. Steps overshoot further each time and the loss diverges.
10. The data contain noise, which no model can predict.
11. Predict, measure the loss, compute gradients, update.
12. A batch is the samples of one step; an epoch is one pass over all the data.
13. One learning rate then suits all the parameters.
14. Among cases given probability p, about a fraction p turn out positive.
15. Above 1/51, about 2%.
16. They condition on different things; the second also depends on how common sickness is.
17. Healthy people vastly outnumber sick ones, so a small false-positive rate gives many alarms.
18. It divides by `n - 1`; pandas does this by default.
19. `sqrt(0.9 * 0.1 / 900)` = 0.01.
20. Four times as much.
21. Resample the test results with replacement many times and compute the metric each time. The spread of those values gives an interval.
22. The mean; the median.
23. 0; it grows without limit.
24. It changes only when a prediction crosses the threshold, so its gradient gives no direction.
25. Positive numbers that add to 1. Adding 5 to every logit changes nothing.
