# Final Tests: Answer Key

Each answer ends with the chapter that covers it. Code-reading answers show the output of a real run.

## Test 1

1. **d.** Training fits the model; inference applies it. (Ch. 1)

2. **c.** Shapes align from the right; size-1 axes stretch. (Ch. 2)

3. **b.** Basic slicing gives a view; fancy and boolean indexing copy. (Ch. 2)

4. **d.** Copy-on-write: the derived object behaves as a copy. (Ch. 3)

5. **d.** A left join keeps all left rows. (Ch. 3)

6. **a.** The median depends on order, not size. (Ch. 4)

7. **a.** Missingness that depends on the data biases what remains. (Ch. 4)

8. **c.** The gradient points uphill. (Ch. 5)

9. **b.** 1.96 times sqrt(0.9 * 0.1 / 100) is 0.059. (Ch. 5)

10. **a.** Reproducibility. (Ch. 1)

11. The program prints:

    ```text
    [3 5 7]
    (2, 2)
    3
    ```

    `axis=0` collapses the rows. (Ch. 2)

12. The program prints:

    ```text
    [ 1 20  3  4]
    ```

    The slice is a view, the list index is a copy. (Ch. 2)

13. The program prints:

    ```text
    {'a': 7, 'b': 5}
    (3, 3)
    ['team', 'pts']
    ```

    `assign` returns a new frame and leaves `df` alone. (Ch. 3)

14. The program prints:

    ```text
    1 2.0
    1.3333333333333333
    ```

    pandas skips missing values unless you fill them. (Ch. 4)

15. The mean and standard deviation are of the whole array. Use `x.mean(axis=0)` and `x.std(axis=0)`. (Ch. 2)

16. Chained assignment writes to a temporary copy, so `df` is unchanged in pandas 3. pandas raises a `ChainedAssignmentError` warning. Use `df.loc[df.price < 0, 'price'] = 0`. (Ch. 3)

17. The loop runs in compiled code over one contiguous block of a single type, without creating a Python object per element. (Ch. 2)

18. Labels and boolean conditions; `iloc` takes integer positions. (Ch. 3)

19. Any three: size and dtypes, missing values, duplicates, ranges and outliers, category spellings, target balance. (Ch. 4)

20. It changes smoothly with the predicted probability, so it has a useful gradient; accuracy is a step function. (Ch. 5)

21. Read only the needed columns with compact dtypes; convert once to Parquet; aggregate in chunks, with Polars' lazy engine, or in a database. The point is to avoid loading what you do not need. (Ch. 3)

22. Find out why first. Treat impossible values as missing, keep a rule in code that validates them, consider a flag column for missingness, and fit any imputation on training data only. (Ch. 4)

## Test 2

1. **c.** `fit` sets the learned attributes. (Ch. 6)

2. **d.** Data used for choices no longer measures honestly. (Ch. 6)

3. **d.** A model that ignores the inputs, to beat. (Ch. 6)

4. **b.** Test statistics reach training. (Ch. 6)

5. **a.** It routes columns to transformers. (Ch. 6)

6. **d.** It is a pickle. (Ch. 6)

7. **d.** L1 (lasso) produces sparse models. (Ch. 7)

8. **a.** It works on distances. (Ch. 7)

9. **b.** It can memorise the training rows. (Ch. 7)

10. **c.** Random forests average independent trees. (Ch. 7)

11. The program prints:

    ```text
    [5.]
    [[3.]]
    ```

    The statistics come from `fit`, not from the new row. (Ch. 6)

12. The program prints:

    ```text
    ['no']
    0.5
    ```

    It always predicts the majority class. (Ch. 6)

13. The program prints:

    ```text
    ['blue' 'red']
    [[0. 0.]]
    ```

    An unknown category becomes all zeros. (Ch. 6)

14. The program prints:

    ```text
    1 [0 1]
    ```

    One split at 2.5 separates the classes, and trees do not extrapolate beyond their leaves. (Ch. 7)

15. The features were chosen using all the labels, including those of the validation folds. Put `SelectKBest` in a pipeline and cross-validate the pipeline. (Ch. 6)

16. A second encoder is fitted on the test data, so the columns need not match. Fit once on training data with `handle_unknown='ignore'` and only `transform` the test data. (Ch. 6)

17. Information that will not be available at prediction time reaching training, so the score is too good. (Ch. 6)

18. In cross-validation every step is refitted on the training folds only. (Ch. 6)

19. It averages many trees, each on a bootstrap sample with random features at each split. (Ch. 7)

20. Built-in importances are computed on training data and favour features with many values. (Ch. 7)

21. Predicting 'never fraud' scores the same. Report precision and recall or average precision, compare with a baseline, and choose a threshold from the cost of each error. (Ch. 6, 8)

22. A baseline, then regularised logistic or linear regression in a pipeline, then gradient boosting. Small tables favour simple models and careful validation over deep learning. (Ch. 7)

## Test 3

1. **b.** The share of predicted positives that are right is precision. (Ch. 8)

2. **a.** More items are flagged. (Ch. 8)

3. **b.** Once for validation, four times for training. (Ch. 8)

4. **d.** A patient must not be on both sides. (Ch. 8)

5. **b.** Anything else looks into the future. (Ch. 9)

6. **a.** Common words carry little information. (Ch. 9)

7. **c.** `n_clusters`. (Ch. 10)

8. **c.** It is unsupervised. (Ch. 10)

9. **a.** Loading is slow. (Ch. 10)

10. **d.** The world moves away from the training data. (Ch. 10)

11. The program prints:

    ```text
    0.5
    0.33
    ```

    One true positive, one false positive, two misses. (Ch. 8)

12. The program prints:

    ```text
    [0 1] [2 3]
    [0 1 2 3] [4 5]
    ```

    Training data always precedes the test data. (Ch. 9)

13. The program prints:

    ```text
    ['cat' 'sat' 'the']
    [[1 1 0]
     [2 0 1]]
    ```

    Single letters are dropped by the default tokenizer. (Ch. 9)

14. The program prints:

    ```text
    True False
    [0.5, 10.5]
    ```

    Label numbers are arbitrary, so compare membership. (Ch. 10)

15. It tunes on the test set, so nothing is left to measure with. Search on the training data and score the chosen model once on the test data. (Ch. 8)

16. A centred window includes the future. Use a trailing window of past values only, `df.sales.shift(1).rolling(3).mean()`. (Ch. 9)

17. ROC AUC can look high while most flagged items are false; average precision focuses on the positive class. (Ch. 8)

18. Whether more data is likely to help: a gap between training and validation suggests yes; two low scores suggest a better model or features. (Ch. 8)

19. Distances would be dominated by the feature with the largest numbers. (Ch. 10)

20. Model version, time, inputs as allowed by privacy rules, output and latency. (Ch. 10)

21. Estimate the cost of an offer and the value of a saved customer, compute expected profit across thresholds on validation data, and check calibration. Confirm with an experiment. (Ch. 8)

22. Compare input distributions with training (drift), check the data pipeline for changed units or new categories, confirm the deployed model version, label recent cases and measure. (Ch. 10)

## Test 4

1. **d.** The optimiser's `step` updates weights. (Ch. 11)

2. **b.** `backward` adds to existing gradients. (Ch. 11)

3. **c.** It does not stop gradient tracking. (Ch. 11)

4. **c.** It applies log-softmax itself. (Ch. 11)

5. **a.** The model memorises. (Ch. 12)

6. **b.** Steps overshoot and overflow. (Ch. 12)

7. **d.** Many operations run in 16 bits. (Ch. 12)

8. **a.** That is why it needs few parameters. (Ch. 13)

9. **b.** Evaluation must be stable. (Ch. 13)

10. **b.** Transfer learning. (Ch. 13)

11. **a.** The program prints:

    ```text
    12.0
    ```

    Two backward passes add 6 and 6. (Ch. 11)

12. **d.** The program prints:

    ```text
    torch.Size([3, 8, 4])
    torch.Size([8, 12])
    ```

    `flatten(1)` keeps the batch axis. (Ch. 11)

13. **c.** The program prints:

    ```text
    67
    ```

    10*5+5 plus 5*2+2. (Ch. 11)

14. **b.** The program prints:

    ```text
    torch.Size([1, 8, 16, 16])
    ```

    Stride 2 halves the size. (Ch. 13)

15. Gradients are never cleared, so each step uses the sum of all previous ones. Call `optimiser.zero_grad()` in the loop. (Ch. 11)

16. The model is left in training mode and builds gradient graphs. Call `model.eval()` and use `torch.inference_mode()`. The count is also never divided by the number of examples, so it is not an accuracy. (Ch. 11)

17. Batching, shuffling and parallel loading. (Ch. 12)

18. Stops when the validation score stops improving and keeps the best checkpoint. (Ch. 12)

19. If the loss cannot reach near zero on a few examples, there is a bug in the model, loss or optimiser. (Ch. 12)

20. The weights expect that input distribution; otherwise accuracy drops without any error. (Ch. 13)

21. Smaller batch, mixed precision, gradient accumulation, smaller inputs or model, gradient checkpointing; and check you do not keep the loss tensor across steps. (Ch. 12)

22. Test images differ from real ones (lighting, framing, background). Collect real photos, label them, make them part of evaluation and training, and augment accordingly. (Ch. 13)

## Test 5

1. **a.** It mixes information by learned weights. (Ch. 14)

2. **b.** Direction, not size. (Ch. 14)

3. **a.** Otherwise the ids mean other things. (Ch. 15)

4. **d.** The base weights are frozen. (Ch. 15)

5. **a.** Pickle files can execute code. (Ch. 15)

6. **c.** Send the history each time. (Ch. 16)

7. **b.** The others are rejected. (Ch. 16)

8. **c.** Do not treat it as complete. (Ch. 16)

9. **a.** All `tool_result` blocks in one message. (Ch. 17)

10. **c.** Shape, not truth. (Ch. 17)

11. **b.** The program prints:

    ```text
    0.707
    ```

    cos 45 degrees. (Ch. 14)

12. **a.** The program prints:

    ```text
    ['kind', 'score']
    ['bug', 'idea']
    ```

    Fields without defaults are required. (Ch. 17)

13. **d.** The program prints:

    ```text
    area ['width']
    3
    ```

    Parameters with defaults are optional. (Ch. 17)

14. **c.** The program prints:

    ```text
    0.06
    0.20
    ```

    Output costs five times as much. (Ch. 16)

15. It ignores `stop_reason`, assumes the first block is text (it may be thinking), allows very few tokens and parses JSON from free text. Use `messages.parse` with a model and check `stop_reason`. (Ch. 16, 17)

16. The assistant turn is never appended, each result goes in its own message, errors crash the loop and `stop_reason` is not checked. (Ch. 17)

17. Attention works over the tokens in the window, which has a maximum size. (Ch. 14)

18. A narrow, stable task with many labelled examples, strict cost, latency or privacy needs, and evals showing it is good enough. (Ch. 15)

19. Any change in the prefix, or expiry, or a prefix too short to cache. (Ch. 16)

20. The model chooses it and can be influenced by text it has read. (Ch. 17)

21. Label a sample, compare a small local model (fine-tuned) with a small API model on an eval. For the backlog use a batch or local inference; estimate cost from token counts first. (Ch. 15, 16)

22. Narrow read tools scoped to the signed-in customer; a refund tool with limits enforced in code and human approval above them; errors returned as results; every call logged. (Ch. 17, 19)

## Test 6

1. **c.** Embeddings handle paraphrases. (Ch. 18)

2. **c.** It is accurate and slow. (Ch. 18)

3. **b.** The model cannot use what it never sees. (Ch. 18)

4. **d.** In an agent the model chooses. (Ch. 19)

5. **a.** The others run on your machine. (Ch. 19)

6. **a.** The Model Context Protocol is an open standard: a server offers tools, and any client that speaks it can use them. (Ch. 19)

7. **d.** Assume the model can be fooled. (Ch. 19)

8. **c.** Fast and free. (Ch. 20)

9. **d.** The intervals overlap widely. (Ch. 20)

10. **b.** The status is already sent. (Ch. 20)

11. **c.** The program prints:

    ```text
    ['c', 'a', 'b', 'd']
    ```

    `c` is in both lists. `a` ranks above `b` and `d`, which tie and keep their first order. (Ch. 18)

12. **b.** The program prints:

    ```text
    0.33
    0.67
    ```

    Hits: one at k=1, two at k=2. (Ch. 18)

13. **c.** The program prints:

    ```text
    run deny ask
    ```

    Read-only tools run. Any other tool is refused once untrusted text has been read, and needs a person's approval otherwise. (Ch. 19)

14. **d.** The program prints:

    ```text
    0.11
    0.06
    ```

    The dearer model is cheaper per task. (Ch. 20)

15. Chunks are cut mid-sentence without headings or sources, and retrieved text is placed in the system prompt as instructions, an open door for injection. Split on structure, keep sources, and present results as data. A system prompt that changes with every question also defeats prompt caching. (Ch. 18, 19)

16. The prompts are run on different cases, and five is far too few. Run both on the same set and compare case by case. A tie is also reported as "worse". (Ch. 20)

17. When the whole collection fits, is stable and is asked about often enough to keep the cache warm. (Ch. 18)

18. Compaction summarises old history; context editing clears old tool results or thinking. (Ch. 19)

19. Label examples yourself and compare, looking at false passes and false fails separately. (Ch. 20)

20. It can contain injected or wrong content; escape it and never execute it. (Ch. 20)

21. Look at the retrieved chunks first: missing, stale or wrong means fix indexing or search. If they were right, fix the prompt or model choice. Add the case to the eval. (Ch. 18, 20)

22. Remove one leg of the dangerous trio: restrict the data it sees, require approval to send, allow only known recipients; log calls and test with hostile messages. (Ch. 19)
