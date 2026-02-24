This project will save intensive care data into a csv file to facilitate making graphs.

The data to save is different reports and data per month for different hospitals.

The different reports and their report names used in the api are:
- 30 dagars mortalitet
  - `mort_mortalitet-30`
- vårdtid på IVA
  - `prod_vardtid-sum`
- tid i invasiv ventilation, medel
  - `atgA05-5`
- tid i noninvasiv ventilation, medel
  - `atgA07-5`
- tid i CRRT
  - `atgD012-5`
- återinläggning inom 72 timmar
  - tbd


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
