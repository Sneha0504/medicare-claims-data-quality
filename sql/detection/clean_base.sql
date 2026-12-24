-- Clean base for the detection test: rows from one raw claims table that already
-- pass the targeted checks (segment 1, in-window dates with thru on or after from,
-- non-negative payment, a beneficiary that exists), with content duplicates removed
-- so the base is also clean for the logical_duplicates check. One row per claim id
-- here, so count(*) over the content key is the number of distinct claim ids that
-- share that content; keep only the ones that are alone. The sample, table and
-- admission clause are filled in by scripts/build_planted.py.
select * exclude (content_group_size)
from (
    select *, count(*) over (
        partition by
            upper(trim(DESYNPUF_ID)),
            try_strptime(CLM_FROM_DT, '%Y%m%d')::date,
            try_strptime(CLM_THRU_DT, '%Y%m%d')::date,
            PRVDR_NUM,
            try_cast(CLM_PMT_AMT as decimal(12, 2))
    ) as content_group_size
    from (
        select *
        from real_db.{table}
        where src_sample = '{sample}'
          and try_cast(SEGMENT as integer) = 1
          and try_cast(CLM_PMT_AMT as decimal(12, 2)) >= 0
          and try_strptime(CLM_FROM_DT, '%Y%m%d') is not null
          and try_strptime(CLM_THRU_DT, '%Y%m%d') is not null
          and try_strptime(CLM_THRU_DT, '%Y%m%d')::date
              >= try_strptime(CLM_FROM_DT, '%Y%m%d')::date
          and extract(year from try_strptime(CLM_FROM_DT, '%Y%m%d')::date) in (2008, 2009, 2010)
          and extract(year from try_strptime(CLM_THRU_DT, '%Y%m%d')::date) in (2008, 2009, 2010)
          {admission_clause}
          and upper(trim(DESYNPUF_ID)) in (
              select upper(trim(DESYNPUF_ID)) from real_db.raw_beneficiary
          )
    ) f
)
where content_group_size = 1
