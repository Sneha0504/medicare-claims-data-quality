-- The Sample 1 beneficiary rows copied into a target database. The sample is
-- filled in by scripts/build_planted.py.
select * from real_db.raw_beneficiary where src_sample = '{sample}'
