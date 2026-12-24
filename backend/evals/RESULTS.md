# Evaluation results

Synthetic corpus, 44 questions. Passage size and thresholds were chosen on this same set, so expect lower
numbers on your own manuals: add your questions to `questions.json` and files to `corpus/`.

## Search (measured with the bundled embedding model)

```
questions                                        44
passages in the index                            26
minimum evidence score                           0.4
right passage ranked first                       30/32 (94%)
right passage in the first 3                     32/32 (100%)
right passage in the 6 shown to the model        32/32 (100%)
answerable, wrongly refused by search            1/32 (3%)
unanswerable, refused by search alone            6/12 (50%)
```

## Answers, citations and refusals by a language model

NOT VERIFIED: no language model could be run where this was built. Measure it with:

```bash
docker compose exec backend python -m evals.run --with-model   # containers
cd backend && python -m evals.run --with-model                 # local
```

# Anomaly detection

Simulated recordings with clear faults (3 or more spreads). Real sensors will be harder.
Run `python -m evals.anomaly` to repeat it.

```
tuning seeds:
  faults                                 300
  recall                                 1.000
  precision                              0.987
  clean recordings                       100
  clean recordings with a false alarm    3
  recall by kind                         {'step': '75/75', 'drift': '75/75', 'burst': '75/75', 'drop': '75/75'}
held-out seeds:
  faults                                 300
  recall                                 1.000
  precision                              0.981
  clean recordings                       100
  clean recordings with a false alarm    1
  recall by kind                         {'step': '75/75', 'drift': '75/75', 'burst': '75/75', 'drop': '75/75'}
```
