# Outlier audit — live for-sale dataset

Active batch: **#32** · 14,517 rows analysed.

## Outlier buckets

| # | Bucket | Count | % of total |
|---|---|---:|---:|
| | 1. estimate > 3x asking | 156 | 1.1% |
| | 2. estimate < 0.3x asking | 257 | 1.8% |
| | 3. subdivision uplift > 5x asking | 14 | 0.1% |
| | 4. non-Latin (Chinese) property types | 14,503 | 99.9% |
| | 5. non-Auckland district | 189 | 1.3% |
| | 6. underpriced flag on low-confidence estimate | 0 | 0.0% |
| | 7. subdividable on Rural zone | 100 | 0.7% |
| | 8. featureless rows (no beds/baths/floor) | 1,157 | 8.0% |
| | 9. asking < $50k (probable junk) | 1 | 0.0% |

## Bucket overlap (top combinations)

Most rows fall into multiple buckets. Examples:

- Chinese type AND estimate >3× asking: **155**
- Rural zone AND subdivision uplift >5×: **0**
- Non-Auckland district AND estimate >3× asking: **9**

## Top 10 most overpriced estimates

| ID | Address | Suburb | Type | Asking | Estimate | Ratio | Confidence | Comps |
|---|---|---|---|---:|---:|---:|---|---:|
| 236084 | 1155 Mataraua Road | Otaua | 乡村住宅建地 | $339,000 | $15,000,000 | 44.2× | low | 1 |
| 236178 | 1155 Mataraua Road | Otaua | 乡村住宅建地 | $339,000 | $15,000,000 | 44.2× | low | 1 |
| 248938 | Lot 2/1781 State Highway 16 RD2 | Waimauku | 乡村住宅建地 | $550,000 | $13,547,000 | 24.6× | insufficient | 0 |
| 247609 | 46 Felton Mathew Avenue | Saint Johns | 排房 | $75,000 | $1,815,000 | 24.2× | insufficient | 5 |
| 249046 | 49 Shine Road | South Head | 乡村住宅建地 | $635,000 | $14,000,000 | 22.0× | insufficient | 0 |
| 248024 | Lot 21 Morgan Rise | Kaukapakapa | 乡村住宅建地 | $699,000 | $15,000,000 | 21.5× | insufficient | 0 |
| 237704 | Lot 5/197 Wishart Road | Helensville | 乡村住宅建地 | $730,000 | $15,000,000 | 20.5× | insufficient | 0 |
| 243190 | 2856 South Head Road South Head | Helensville | 乡村住宅建地 | $750,000 | $15,000,000 | 20.0× | insufficient | 0 |
| 235272 | 122A Creamery Road | Waiuku | 乡村住宅建地 | $770,000 | $15,000,000 | 19.5× | insufficient | 0 |
| 237705 | Lot 3/197 Wishart Road | Helensville | 乡村住宅建地 | $780,000 | $15,000,000 | 19.2× | insufficient | 0 |

## Top 10 most absurd subdivision uplifts

| ID | Address | Suburb | Zone | Land m² | Min lot | Addl lots | Asking | Subdiv value | Uplift × |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 247609 | 46 Felton Mathew Avenue | Saint Johns | Residential - Mixed Housing Su | 1,156 | 300 | 2 | $75,000 | $2,393,000 | 31.9× |
| 240116 | 14, 16, 20 Raabia Close | Parakai | Residential - Single House Zon | 12,092 | 600 | 19 | $365,000 | $9,069,000 | 24.8× |
| 240087 | 39H Cape Horn Road | Mount Roskill | Residential - Single House Zon | 20,390 | 600 | 19 | $850,000 | $12,070,000 | 14.2× |
| 243353 | 1 Pleasant Road | Glen Eden | Residential - Terrace Housing  | 21,109 | 1,200 | 16 | $1,400,000 | $16,300,471 | 11.6× |
| 240522 | 1/34a Parr Road South | Point Chevalier | Residential - Mixed Housing Ur | 131,019 | 300 | 19 | $639,000 | $7,122,000 | 11.1× |
| 246426 | 8, 14, 17, 27 Kirian Lane | Waiuku | Residential - Mixed Housing Su | 10,800 | 300 | 19 | $790,000 | $6,490,000 | 8.2× |
| 246427 | 17 Kirian Lane | Waiuku | Residential - Mixed Housing Su | 11,300 | 300 | 19 | $790,000 | $6,490,000 | 8.2× |
| 246430 | 8 Kirian Lane | Waiuku | Residential - Mixed Housing Su | 8,834 | 300 | 19 | $790,000 | $6,490,000 | 8.2× |
| 244117 | 2/55 Ballarat Street | Ellerslie | Residential - Mixed Housing Su | 12,604 | 300 | 19 | $995,000 | $6,952,000 | 7.0× |
| 244552 | 5 Verran Road | Birkenhead | Residential - Mixed Housing Su | 6,847 | 300 | 19 | $1,130,000 | $6,092,488 | 5.4× |

## Confidence tier distribution

| Tier | Count | % |
|---|---:|---:|
| high | 7,896 | 54.4% |
| medium | 3,011 | 20.7% |
| insufficient | 1,924 | 13.3% |
| low | 1,686 | 11.6% |

## Property types in the 'estimate > 3x asking' bucket

(Reveals which type labels are causing the most damage)

| Type label | Count |
|---|---:|
| `独立屋` | 48 |
| `公寓` | 43 |
| `乡村住宅建地` | 30 |
| `建地` | 15 |
| `排房` | 9 |
| `城市屋` | 8 |
| `乡村别墅` | 2 |
| `Carpark` | 1 |
