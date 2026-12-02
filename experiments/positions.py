"""Fixed set of >= 20 test positions (spec 3.5 pruning experiment).
Generate them reproducibly (e.g. seeded random/greedy play for N plies) and save them
with GameState.to_dict so every run uses exactly the same positions."""
