-- Keep only the beneficiary rows that the sampled fixture claims point at, so the
-- committed fixture stays small. Because the orphan plant swaps in an id that is
-- not here, broken_links still fires on the planted fixture.
select *
from real_db.raw_beneficiary
where src_sample = '{sample}'
  and upper(trim(DESYNPUF_ID)) in (
      select upper(trim(DESYNPUF_ID)) from fix_ip
      union
      select upper(trim(DESYNPUF_ID)) from fix_op
  )
