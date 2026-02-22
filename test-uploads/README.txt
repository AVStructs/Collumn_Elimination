Test uploads for VRP Optimizer proof of concept.

Use these CSVs on the Upload page (New problem). Set number of vehicles (K) and vehicle capacity (Q) so that total demand <= K * Q.

small_5_stops.csv      - 5 locations, total demand 5. Use K=2, Q=3.
medium_10_stops.csv    - 10 locations, total demand 17. Use K=2 Q=15 or K=3 Q=10.
medium_19_stops.csv   - 19 locations, total demand 33. Use K=3 Q=15 or K=4 Q=10.
addresses_only.csv    - 5 locations with addresses only (tests Nominatim). Total demand 6. Use K=2, Q=5.
sample_with_labels.csv - Same as small_5_stops with friendly labels. K=2, Q=3.
