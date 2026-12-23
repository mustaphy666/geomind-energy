# How the trust check was tested

`prep.py` assembles the 118 FORCE 2020 wells, `fit.py` trains well-grouped folds, and `export.py 40000`
scores the traffic lights with the app's own code and writes `backend/app/models/trust_model.npz`.
`features.py` comes from the `force` repository. Paths at the top of each script are local and need editing.
Thresholds were chosen on the same held-out wells used to report the percentages, so expect slightly lower results on new data.
