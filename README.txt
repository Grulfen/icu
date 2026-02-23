# Data att kolla på

## Rapportnamn
- 30 dagars mortalitet: `mort_mortalitet-30`
- vårdtid på IVA: `prod_vardtid-sum`
- tid i invasiv ventilation: `atgA05-4` tror jag
- tid i noninvasiv ventilation
- tid i CRRT
- återinläggning inom 72 timmar

# Utförande

För att hämta ut data:
```bash
curl 'https://portal.icuregswe.org/utdata/api/reports/generateHighChart' \
                                       -X POST \
                                       -H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:147.0) Gecko/20100101 Firefox/147.0' \
                                       --data-raw 'language=sv&startdat=2025-02-23&stopdat=2026-02-23&currentYear=true&reportName=<rapport_namn>&apiBaseUrl=/utdata&tableUrl=/api/reports/generateExcel'
```

Det går också att gruppera med `grouping=M%C3%A5nad` för månad

Planen är att jämföra data för den senaste månaden för aktuell avdelning med data för samma månad ett år tidigare och data från senaste året
