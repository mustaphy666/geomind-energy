# How the trust check was tested

`prep.py` assembles the 118 FORCE 2020 wells, `fit.py` sets the well-grouped folds, `train2.py` trains them with relative gamma ray, and `export2.py`
scores the traffic lights for every set of missing logs and writes `backend/app/models/trust_model.npz`.
`dutch.py` runs the checker on 11 Dutch wells
(https://www.tecgraf.puc-rio.br/welllogs), with the rock-name matching rules listed in the script.
`features.py` comes from the `force` repository. Paths at the top of each script are local and need editing.
Thresholds were chosen on the same held-out wells used to report the percentages, so expect slightly lower results on new data.
