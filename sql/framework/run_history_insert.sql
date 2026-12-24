-- Insert one check row into the run-history table. The ten values are passed as
-- bound parameters by record_run.py, in the column order of run_history_schema.sql.
insert into run_history values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
