# Answers to Chapter Review Questions

## Chapter 1: The ML Mental Model and an AI Workstation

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

## Chapter 2: NumPy in Depth

1. Shape `(2, 5, 3)`, `ndim` 3, `size` 30.
2. It is one typed contiguous block rather than separate objects; it cannot be ragged or grow with `push`.
3. `float64`, because one dtype must hold both values.
4. `[4]`: 260 wraps around in eight bits.
5. `[ 1 -1]`: the conversion cuts towards zero.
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

## Chapter 3: pandas in Depth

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

## Chapter 4: Exploring and Cleaning Data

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

## Chapter 5: Just Enough Math

1. 5, the square root of 9 + 16.
2. 4 + 10 + 18 = 32.
3. A larger value of that feature lowers the output.
4. 0: neither points at all in the other's direction.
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

## Chapter 6: The scikit-learn Workflow

1. `fit` learns from data, `transform` returns changed features, `predict` returns answers.
2. It was learned by `fit`.
3. It raises `NotFittedError`.
4. Two-dimensional, `(samples, 1)`.
5. Training fits parameters, validation chooses models and settings, test gives the final estimate.
6. The winner was chosen partly for its luck on those rows.
7. 60%.
8. By group when several rows belong to one entity; by time when predicting the future.
9. The most common class (or according to its `strategy`), ignoring the features.
10. Linear models, k-NN, SVMs and networks care; trees do not.
11. Appends columns marking which values were missing.
12. New categories appear in production and would otherwise raise an error.
13. When the categories have no order and the model is linear, a neural network, or works on distances, such as k-nearest neighbours. Trees usually cope with plain numbers.
14. It drops them, unless `remainder="passthrough"`.
15. It applies the statistics learned in training, such as the training median.
16. Features were selected using all the labels, including those later used for testing.
17. A feature recorded after the outcome; duplicates on both sides (also ids that encode the label).
18. No better than predicting the mean. Yes, it can be negative.
19. It is in the units of the target.
20. Loading it can execute arbitrary code.
21. The library versions and how it was trained.
22. It refuses to build types you have not marked as trusted.
23. It refits the scaler on test data; use `transform`.
24. Keeps class proportions equal in each part.
25. The names of the output columns, prefixed with the transformer names.
26. Leakage, or a bug.

## Chapter 7: Supervised Learning Models

1. Classification predicts a category, regression a number.
2. The change in the prediction per unit of that feature, with the others fixed.
3. By adding transformed features such as squares.
4. It maps any number to between 0 and 1; at 0 it gives 0.5.
5. A straight line (a hyperplane).
6. L1 can set weights to exactly zero; L2 only shrinks them.
7. Strong regularisation.
8. It memorises the training data; it always predicts the overall majority.
9. In many dimensions all points are far apart, so "nearest" means little.
10. Curved boundaries.
11. They only compare one feature with a threshold.
12. It keeps splitting until it isolates individual rows, noise included.
13. Random resamples of rows and random subsets of features at each split.
14. No; they only cost more time.
15. Boosting builds trees in sequence to fix errors; bagging trains them independently and averages.
16. A smaller step needs more steps to reach the same fit.
17. Stopping when the score on held-back data no longer improves.
18. Each split learns a direction for missing values.
19. So that coefficients are in comparable units.
20. They are computed on training data and favour features with many distinct values.
21. Shuffle one column of held-out data and measure the drop in score.
22. No. It averages training targets.
23. A linear model or a small tree.
24. It describes what the model relies on, not what causes the outcome.

## Chapter 8: Evaluating and Tuning Models

1. If positives are rare, always saying "no" is highly accurate and useless.
2. The false negative.
3. Precision: the share of flagged cases that are right. Recall: the share of real positives found.
4. Precision 0.8, recall 0.4.
5. So that it is low when either one is low.
6. Macro weighs each class equally; weighted weighs by class size.
7. Recall rises (or stays); precision usually falls.
8. Validation data, or by cross-validation on training data.
9. Above 2/102, about 0.02. Flag when the expected cost of a miss, `100 * p`, is larger than that of a false alarm, `2 * (1 - p)`.
10. Ranking no better than chance.
11. It looks only at the quality of the flagged set, not at the many easy negatives.
12. The share of positives.
13. It makes errors on the rare class cost more; it distorts the probabilities.
14. Among cases given probability p, about a fraction p are positive.
15. The mean squared error of the predicted probabilities.
16. Squaring gives the large error extra weight.
17. Train k times, each time testing on the fold left out, and summarise the scores.
18. Overfitting.
19. It always trains on earlier data and tests on later data.
20. It separates the step name from the parameter name.
21. It tries more distinct values of the parameters that matter.
22. It is the maximum of many noisy estimates.
23. Better features or a more flexible model.
24. So that the choice is not bent to favour a result.

## Chapter 9: Features, Text and Time

1. The boundary becomes simple in the new feature.
2. For example hour, weekday, month, weekend flag, days since another date.
3. So that 23:00 and 00:00 are close.
4. Treat each range with its own weight.
5. A product of features.
6. Thousands of columns, mostly zero, with few rows each.
7. Replacing a category with the average target of its rows.
8. A row's own target enters its feature; cross-fitting encodes each training row from other rows.
9. Only store the settings.
10. `self`, so that calls can be chained and the pipeline can use it.
11. Word order (and meaning).
12. Each document uses only a few words of the vocabulary.
13. Gives rare words more weight than common ones.
14. They reveal the author and site, which is not what should be learned.
15. Pairs of adjacent words.
16. They are separate columns with no connection.
17. It lets the model train on the future.
18. The value one season earlier: for daily data with a weekly pattern, the same weekday last week.
19. So that the window contains only past values.
20. They cannot predict beyond the range seen, so they lag behind.
21. Features may only use data at least 30 days old, or predictions are fed back.
22. A feature computed differently in training and in production.
23. Inside the pipeline.
24. Ignores words that occur in fewer than two documents.

## Chapter 10: Unsupervised Learning and Serving Models

1. Assign points to the nearest centre; move centres to the mean of their points.
2. One random start can end in a poor solution.
3. It uses distance, which the largest unit would dominate.
4. It always falls as `k` grows.
5. Tight clusters that are well separated.
6. Noise: not part of any cluster.
7. DBSCAN, because it follows dense regions; k-means makes round groups.
8. The direction of greatest variance.
9. Keeps enough components for 95% of the variance.
10. A low-variance direction can carry the signal.
11. The method preserves neighbourhoods, not global distances.
12. It is isolated by few random splits.
13. Where the threshold falls, not the ranking.
14. So it happens once per process.
15. It runs in a thread pool and does not block the event loop.
16. One batched prediction is much cheaper than many single ones.
17. Silently ignoring unknown or misspelled fields.
18. To trace which model produced a result.
19. Each worker holds its own copy.
20. Data drift is a change in inputs; concept drift in the input-target relationship.
21. Labels arrive late, and input changes are an early warning.
22. With many samples, tiny differences become detectable.
23. Evaluate on fixed and recent data, compare with the current model, keep a rollback.
24. A model that blocks transactions never learns whether they were fraud.

## Chapter 11: PyTorch Fundamentals

1. `float32`.
2. Turns a one-element tensor into a Python number.
3. `view` never copies and fails if it would need to; `reshape` copies when necessary.
4. The memory of the NumPy array.
5. Operands must be on the same device.
6. Starting work on the GPU has a fixed cost that dominates small operations.
7. GPU work is asynchronous; `.item()` waits for it to finish.
8. Record the operations on the tensor to compute gradients.
9. 7: the derivative is `2*x + 3`.
10. The new gradient is added to the old.
11. When predicting, with no need for gradients.
12. Adding the tensor itself would keep every graph alive.
13. So that the update is not recorded in the graph.
14. Updates the parameters from their gradients.
15. `__call__` also runs hooks and related machinery.
16. Their parameters are not registered, so they are not trained, moved or saved.
17. Otherwise stacked linear layers equal one linear layer.
18. Raw logits of shape `(N, classes)` and integer class labels.
19. Layers such as dropout and batch norm switch to inference behaviour.
20. It is portable and does not pickle your classes.
21. Arbitrary code execution from a crafted file.
22. 4 × 8 weights + 8 biases = 40.
23. Each call waits for the GPU and copies a value back.
24. The difference broadcasts to `(100, 100)`, and the loss is wrong.

## Chapter 12: Training Neural Networks Well

1. `__len__` and `__getitem__`.
2. 3 (4, 4 and 2). With `drop_last=True` there are 2.
3. Each worker imports the script; without the guard it would start workers again.
4. Restarting the workers at every epoch.
5. Averages past gradients, damping oscillation and speeding progress.
6. It applies weight decay separately from the adaptive gradient step.
7. Large steps help early and overshoot later.
8. Optimizer first, then scheduler.
9. It zeroes random activations in training and does nothing in evaluation.
10. So the expected sum stays the same.
11. The number of epochs without improvement to wait before stopping.
12. `state_dict` holds references to the live weights, which keep changing.
13. Its range matches `float32`, so no gradient scaling is needed.
14. Limits the total norm of the gradient.
15. Model, optimizer (and scheduler) state and the epoch.
16. `ln(4)`, about 1.39.
17. That the model and loop can learn at all.
18. A learning rate too high; a log of zero (also bad input data).
19. A slow first call and recompilation when shapes change.
20. The test score would no longer be an honest estimate.
21. When gradient boosting does as well with less effort, which is most tables.
22. Copying batches from CPU to GPU.

## Chapter 13: Computer Vision

1. `(16, 3, 64, 64)`.
2. The sum of the pixels under the kernel multiplied by the kernel weights.
3. The same small filter is used at every position.
4. 32×32.
5. 16×16.
6. The largest value in each window.
7. 16 × 3 × 3 × 3 + 16 = 448.
8. Early layers edges and colours; late layers parts and objects.
9. Evaluation must measure the real, unchanged inputs.
10. Mirroring a digit, for example.
11. Feature extraction trains only a new head; fine-tuning also updates the pretrained layers.
12. A large one would destroy the learned features.
13. The weights expect inputs distributed as in training.
14. They keep updating, even though the weights are frozen.
15. As a sequence of patches.
16. To see which classes are confused and whether labels or data are wrong.
17. Nearly identical frames in both training and test.
18. Repeat the channel three times.
19. Boxes with class labels.

## Chapter 14: Sequences, Embeddings and Transformers

1. The vocabulary would be huge and could not handle new words.
2. Merging the most frequent adjacent pair into a new token.
3. A learned vector for each token id.
4. Attention by itself ignores order.
5. The query asks, the key is matched against it, and the value is what gets passed on.
6. To keep the scores, and so the softmax, from becoming extreme.
7. A position seeing later positions.
8. Several attentions in parallel that can capture different relations.
9. Attention and a position-wise feed-forward network.
10. Adding a layer's input to its output.
11. About `ln(100)`, 4.6.
12. Flattens the probabilities, giving more varied output.
13. Pretraining learns to continue text; post-training teaches it to follow instructions.
14. The most tokens the model can consider at once.
15. Its knowledge was fixed at training.
16. They compare meaning rather than shared words.
17. So that the dot product is cosine similarity.
18. Re-embed all documents.
19. An RNN goes step by step; a transformer processes all positions together.
20. With the square of the length.

## Chapter 15: Hugging Face

1. The licence, then what the model was trained on and for.
2. So the model cannot change without your knowing.
3. The format holds only data and cannot run code.
4. Runs Python code from the model repository on your machine.
5. Tokenizer, model and post-processing.
6. Which positions are real and which are padding.
7. Pick the right class for a model name.
8. Load it with `AutoModel`.
9. A dictionary of lists, one list per column.
10. When the data is too large to download whole.
11. It did not exist in the pretrained model.
12. Padding work on short batches.
13. Smaller batches, shorter inputs, mixed precision, gradient accumulation or checkpointing.
14. Only small added matrices (and the new head).
15. It is a folder, not one file. It holds the adapter weights, those of the new head, and their configuration, but not the base model.
16. The rank of the added matrices.
17. Very high volume of a simple task, or data that must not leave.
18. A prompt, measured on an eval set.
19. Wrong ids and nonsense output, without an error.
20. A dedicated server such as vLLM or llama.cpp.

## Chapter 16: The Claude API

1. From the environment: `ANTHROPIC_API_KEY`, another token variable, or the profile saved by `ant auth login`.
2. `model`, `messages` and `max_tokens`.
3. A list of typed content blocks.
4. The first block may be thinking or a tool call, and the list can be empty on a refusal.
5. The server keeps no conversation; every request carries the whole history.
6. It may hold thinking blocks and other blocks that must come back unchanged.
7. What stays true for the whole conversation: role, rules, format, background.
8. `client.models.list()`.
9. The complete `Message`, as `create` would return it.
10. So the connection is not idle and timing out, and the user sees output early.
11. `output_config={"effort": ...}`.
12. Yes, as output; they count against `max_tokens`.
13. `budget_tokens`, and `temperature`, `top_p` or `top_k`. Prefill is also rejected.
14. The reply was cut off at your limit.
15. 200, so you must look at `stop_reason`.
16. It retries a declined request on another model within the same call.
17. Connection errors, timeouts (408), conflicts (409), rate limits (429) and server errors (500 and above); twice.
18. The timed-out request is retried, each attempt with its own timeout.
19. `client.messages.count_tokens`.
20. Output costs five times as much per token as input.
21. Tools, then system, then messages.
22. The prefix differs on every request, so nothing matches.
23. For work that can wait; half price.
24. They can arrive in any order.
25. No. The tokens are billed on each use unless cached.
26. That the quoted text is from your document. Not that it supports the claim well.

## Chapter 17: Structured Output and Tool Use

1. `parsed_output`: the reply validated into your Pydantic class.
2. No, only that they have the right shape and types.
3. So the model can say the value is missing instead of inventing one.
4. Structured outputs.
5. Name, description and input JSON Schema.
6. Your program.
7. That the input matches the schema; it requires `required` and `additionalProperties: False`.
8. Forced `tool_choice` is rejected; say in the prompt when to use the tool.
9. `tool_use`.
10. `tool_use_id`.
11. One user message.
12. A `tool_result` with `is_error: True` and a readable message.
13. A confused model could loop and bill without end.
14. The model chooses it, so it could point outside what you meant to expose.
15. From the docstring and the type hints.
16. To approve calls, log them your way or control each turn.
17. On Anthropic's servers.
18. As a result block with an error code inside a successful response.
19. Append the reply and send the request again.
20. So the model reads it as data, not as instructions.
21. The model can apply the reason to cases the rule did not name.
22. Every answer copies it.
23. Adaptive thinking and effort already do it.
24. One change at a time, in the repository, measured on an eval.
25. Read or change anything the database user can reach.

## Chapter 18: Retrieval-Augmented Generation

1. The model does not know your private or recent documents.
2. When they fit in the context cheaply enough, especially if cached.
3. Indexing ahead of time, and answering per question.
4. Too large: one vector covers many topics and you pay for noise. Too small: context is lost.
5. So the chunk still says what it is about.
6. So a fact on a boundary is not cut in half.
7. A local model such as one from sentence-transformers.
8. It equals the cosine similarity.
9. Exact strings: codes, names, rare terms.
10. Term rarity, diminishing value of repeats, and document length.
11. Their scales differ.
12. Only the rank of each document in each list.
13. It reads the query and passage together and scores the pair.
14. It is much slower.
15. The share of questions whose right chunk is in the top `k`.
16. To know whether a bad answer is a search failure or a generation failure.
17. Cosine distance.
18. Compute every vector again.
19. It is approximate and can miss a true neighbour.
20. In the same database query as the search.
21. A sentence placing the chunk in its document.
22. The source, title and quoted text.
23. Nearest neighbours always exist, relevant or not.
24. By containing instructions that the model might follow.
25. When questions need rephrasing or several searches.

## Chapter 19: Agents

1. In a workflow your code picks the steps; in an agent the model does.
2. The path is not knowable in advance, the value justifies the cost, the model is capable, and errors can be caught.
3. The loop around the model, including context management.
4. Managed Agents, unless you use a self-hosted environment.
5. The code always runs; a prompt can be ignored or overridden.
6. It is Claude Code's harness with built-in tools; the Tool Runner loops only over your functions.
7. `max_turns` and `max_budget_usd`.
8. An agent, an environment and a session.
9. The agent and the environment.
10. Offering tools to any AI application through one standard.
11. The type hints and docstring.
12. A result with the error flag set.
13. Those of the user who started it.
14. Tool results.
15. Editing clears old tool results; compaction summarises the history.
16. The summary block is in it and the next request needs it.
17. Secrets, such as passwords and API keys.
18. Text reaching the model that tries to make it act against the user.
19. Private data, untrusted content and a way to send data out.
20. It should be denied.
21. Each step resends the growing history.
22. No. It tells the model how much it may spend; only `max_tokens` and limits in your own code are enforced.
23. To test the control flow without a model.

## Chapter 20: Evals and Production

1. Cases, graders and a score.
2. From real questions, reported failures and edge cases.
3. So a prompt cannot be tuned to all of them.
4. A code check or exact match.
5. It said "can't" and the check looked for "cannot".
6. It is more reliable and easier to verify than a single score.
7. It can agree often by passing everything and catch no bad answers.
8. Nobody is waiting, and it costs half.
9. As a failure.
10. About 14 percentage points either way.
11. Which cases changed from fail to pass and back.
12. The cost of the call plus the expected cost of its failures.
13. To keep the key secret and control use.
14. The 200 status has already been sent.
15. It can only send GET requests.
16. It is cancelled and the stream to the API closes.
17. Input length, `max_tokens`, requests per user and spend per day.
18. The size of a burst.
19. Request ID, model, prompt version, tokens, cost, latency, stop reason.
20. It misses names and unusual formats.
21. Run it, for example with `eval`, in SQL or a shell.
22. From interesting failures in production.
