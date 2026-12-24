and try_strptime(CLM_ADMSN_DT, '%Y%m%d') is not null
          and try_strptime(NCH_BENE_DSCHRG_DT, '%Y%m%d') is not null
          and try_strptime(NCH_BENE_DSCHRG_DT, '%Y%m%d')::date
              >= try_strptime(CLM_ADMSN_DT, '%Y%m%d')::date
