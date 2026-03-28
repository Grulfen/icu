This project will save intensive care data into a csv file to facilitate making graphs.

The data to save is different reports and data per month for different hospitals.

The different reports and their report names used in the api are:
- 30 days mortality
  - report name: `mort_mortalitet-30`
  - interesting fields:
    - % 30 dagar
    - Antal avlidna
- Time in ICU
  - report name: `prod_vardtid-sum`
  - interesting fields:
    - Tot antal vtf (n)
    - Summa (vårddygn)
    - Medel (vd)
    - SD (vd)
    - Median (vd)
    - p25
    - p75
    - Max (vd)
- Time in invasive ventilation
  - report-name: `atgA05-4`
  - interesting fields:
    - Antal vårdtillfällen
    - Antal vtf. med åtg.
    - Total duration åtg.
- Average duration of invasive ventilation
  - report-name: `atgA05-5`
  - fields:
    - Avdelning
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
    - Täckningsgrad
  - interesting fields:
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
- Time in non-invasive ventilation
  - report-name: `atgA07-4`
  - fields:
    - Avdelning
    - Antal vårdtillfällen
    - Antal vtf. med åtg.
    - Total duration åtg.
    - Täckningsgrad
  - interesting fields:
    - Antal vårdtillfällen
    - Antal vtf. med åtg.
    - Total duration åtg.
- Average duration of non-invasive ventilation
  - report-name: `atgA07-5`
  - fields:
    - Avdelning
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
    - Täckningsgrad
  - interesting fields:
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
- Time in CRRT
  - report-name: `atgD012-4`
  - fields:
    - Avdelning
    - Antal vårdtillfällen
    - Antal vtf. av åtg.
    - Total duration åtg.
    - Täckningsgrad
  - interesting fields:
    - Antal vårdtillfällen
    - Antal vtf. med åtg.
    - Total duration åtg.
- Average duration of CRRT
  - report-name: `atgD012-5`
  - fields:
    - Avdelning
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
    - Täckningsgrad
  - interesting fields:
    - Antal vårdtillfällen
    - Antal förekomster av åtg.
    - Medelduration åtg.
- Readmittance within 72 hours
  - report name: `kompl_aterin-index`
  - interesting fields:
    - Andel Åter-in i %
    - Antal Åter-in
    - Antal indexvtf


To fetch the data curl can be used.
The following call to the intensive care register fetches data for 30 days mortality:
```
curl 'https://portal.icuregswe.org/utdata/api/reports/generateHighChart' \
                                       -X POST \
                                       -H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:147.0) Gecko/20100101 Firefox/147.0' \
                                       --data-raw 'language=sv&startdat=2025-01-01&stopdat=2025-12-31&currentYear=true&reportName=mort_mortalitet-30&apiBaseUrl=/utdata&tableUrl=/api/reports/generateExcel'
```

This results in json to create a graph.
The interesting data is in .DetailedTable.Columns for headings and .DetailedTable.Rows for data. By default the data is grouped per hospital.


## Environment
This project is written in python and uses uv for managing the environment.

## Linting
`uv run ruff check .` for linting
`uv run ty check .` for type checking
`uvx black .` for formatting
