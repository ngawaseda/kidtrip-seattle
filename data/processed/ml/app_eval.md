# App evaluation

## A1 formulas vs NWS charts

```
{
 "heat": [
  {
   "T": 90,
   "RH": 70,
   "nws": 105,
   "ours": 105.9,
   "abs_err": 0.9
  },
  {
   "T": 90,
   "RH": 50,
   "nws": 95,
   "ours": 94.6,
   "abs_err": 0.4
  },
  {
   "T": 95,
   "RH": 50,
   "nws": 105,
   "ours": 105.2,
   "abs_err": 0.2
  },
  {
   "T": 100,
   "RH": 40,
   "nws": 109,
   "ours": 109.3,
   "abs_err": 0.3
  },
  {
   "T": 85,
   "RH": 60,
   "nws": 90,
   "ours": 89.3,
   "abs_err": 0.7
  }
 ],
 "chill": [
  {
   "T": 30,
   "wind": 15,
   "nws": 19,
   "ours": 19.0,
   "abs_err": 0.0
  },
  {
   "T": 20,
   "wind": 10,
   "nws": 9,
   "ours": 8.9,
   "abs_err": 0.1
  },
  {
   "T": 40,
   "wind": 10,
   "nws": 34,
   "ours": 33.6,
   "abs_err": 0.4
  },
  {
   "T": 10,
   "wind": 20,
   "nws": -9,
   "ours": -8.9,
   "abs_err": 0.1
  },
  {
   "T": 0,
   "wind": 15,
   "nws": -19,
   "ours": -19.4,
   "abs_err": 0.4
  }
 ],
 "max_abs_err_heat": 0.9000000000000057,
 "max_abs_err_chill": 0.3999999999999986
}
```

## A2 rule scenarios

| scenario | expected | got | ok |
|---|---|---|---|
| clear mild | False | False | True |
| rain likely | True | True | True |
| light-rain chance 37% (below 50%) | False | False | True |
| hot humid (HI>=90) | True | True | True |
| hot dry (HI<90) | False | False | True |
| bitter wind chill | True | True | True |
| cold but calm | False | False | True |

## A2b 7-day strip (day/night periods merged per date)

| date | expected indoor | got | max rain chance | ok |
|---|---|---|---|---|
| 2026-12-04 | True | True | 60 | True |
| 2026-12-05 | False | False | 30 | True |
| 2026-12-06 | True | True | 70 | True |

## A3 ranking

```
{
 "n_pois": 4648,
 "indoor_share_all": 0.732,
 "indoor_share_top10_default": 0.4,
 "indoor_share_top10_unsafe_weather": 1.0
}
```

## A4 API

```
{
 "seattle": {
  "first_ms": 94.8,
  "warm_median_ms": 75.0,
  "payload_mb": 1.64,
  "n": 4648
 },
 "wa": {
  "first_ms": 633.9,
  "warm_median_ms": 538.9,
  "payload_mb": 10.82,
  "n": 32106
 }
}
```
