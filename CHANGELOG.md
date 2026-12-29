# Changelog

## 0.16.7

- Fix: the forecast survives a Home Assistant restart during a GeoSphere outage. The last fetched forecast and ensemble runs were held in memory only, so a restart while the API was failing left the weather entity and all sensors unavailable until it answered again. They are now also stored on disk and served after a restart under the same rule as before: while the run is under 12 h old. If the API hangs instead of failing at once, the entities appear a few minutes after startup, once the requests have timed out

## 0.16.6

- Change: the integration is now called **Austria Weather (GeoSphere)** instead of GeoSphere Austria Next, in HACS and in Home Assistant, so it is easier to find and to tell apart from the core GeoSphere Austria integrations. The domain `geosphere_next`, entities, entity IDs and settings stay the same

## 0.16.5

- Fix: a slow or failing GeoSphere API no longer holds up Home Assistant's startup for minutes. While Home Assistant starts, the first data fetches get 30 s in total; past that, the entry is set up again once Home Assistant is running, with the full timeout and retries. Its entities appear a little later in that case. Fixes [#66](https://github.com/slettmayer/ha-geosphere-next/issues/66)
- Change: a request that is retried after a timeout, connection error or 5xx now logs one line at DEBUG level, so a slow API can be told apart from a flaky one

## 0.16.4

- Change: the forecast fetches the AROME model run and the ensemble at the same time instead of one after the other, so a stalled request delays a forecast update by about 3 minutes at most rather than 6

## 0.16.3

- Fix: the forecast sensors no longer go unavailable when a single forecast update fails. A failed AROME fetch now keeps serving the last fetched model run, re-filtered to the hours still ahead, while that run is under 12 h old, and logs a warning instead of an error. Past 12 h the update fails as before: an error is logged and the forecast sensors go unavailable. `model_run` keeps showing the held run's stamp
- Change: requests to the GeoSphere API time out after 60 s instead of 30 s. The 1 km forecast datasets often take more than 10 s to answer, so a slow spike went past the old timeout on all three attempts. A request that keeps failing can now block an update for about 3 minutes instead of 1.5, still well inside the poll intervals
- Change: current conditions fetch the nowcast and the INCA analysis at the same time instead of one after the other, so a stalled request delays an update by about 3 minutes at most rather than 6

## 0.16.2

- Fix: the hourly forecast survives a GeoSphere outage. A single failed forecast update made `weather.get_forecasts` return an empty forecast, because Home Assistant by default treats a forecast as expired one update interval after the last successful fetch. The last fetched forecast is now served for up to 6 h after the last successful update, filtered to the hours still ahead, and is withdrawn after that. The forecast-derived sensors still go unavailable while updates fail

## 0.16.1

- Chore: internal simplification after a code review. Nothing changes for users except that each forecast request asks GeoSphere for one parameter less: `sf` (snowfall) was requested but never shown anywhere
- Chore: the forecast no longer tries to skip requests until a model run could have been replaced. GeoSphere was measured publishing runs more than 3 h after their stamp, so that check skipped no request there; at worst this costs two requests per update while a run is fresh
- Chore: removed unreachable branches, dead code, an unused test fixture and the stale `uv.lock`; comments no longer carry change history. Added a test for the rate-limit path of the forecast
- Change: the options dialog's note that the forecast model only updates every 3 hours now sits under the forecast interval instead of the current-conditions interval

## 0.16.0

- Change: the weather condition follows GeoSphere's own weather symbol (`sy`), mapped through the [code table GeoSphere published](https://github.com/Geosphere-Austria/dataset-api-docs/issues/30#issuecomment-2042539848), instead of this integration's cloud, gust, fog and CAPE thresholds. Every forecast hour reads the symbol: clear → `sunny` / `clear-night` (night judged at the middle of each forecast hour), cloudy → `partlycloudy` / `cloudy`, fog → `fog`, rain → `rainy` / `pouring`, sleet → `snowy-rainy`, snow → `snowy`, any thunderstorm → `lightning-rainy`. A missing or unknown code reads `unknown`, and an unknown code logs one warning
- Remove: `windy` and `windy-variant` no longer occur — the symbol has no wind classes. Gust values are unchanged on the forecast and the sensors. Dry `lightning` no longer occurs either
- Change: the current condition lets observations decide what is falling and takes the rest from the symbol for the current hour. Observed precipitation keeps its observed kind; observed rain reads `pouring` from 5 mm/h (was 4 mm/h), where GeoSphere's heavy-rain symbols start, so now and the forecast agree. It becomes `lightning-rainy` when the symbol is a thunderstorm (observed snow at or below 1 °C stays `snowy`). Observed dry under a rain, snow or thunder symbol reads `cloudy` — but only the nowcast can say "dry": with the nowcast unavailable, the hourly INCA analysis still counts when it shows rain, while a dry analysis leaves the symbol standing. With no observation at all (outside Austria) the symbol applies unchanged, so those locations can now show rain. Fog comes only from GeoSphere's fog symbols — none appeared in the sampled `nwp-v2` data, so `fog` may not appear at all
- Change: the thunderstorm outlook rests on real model and ensemble data. An hour is a thunderstorm hour when its symbol is a thunderstorm **or** when the C-LAEF ensemble's 90th percentiles reach 1000 J/kg CAPE and 0.1 mm of precipitation in it. The ensemble counts only while its run is at most 12 h old, checked whenever the entities refresh; without one the outlook rests on the symbol alone. `thunderstorm_expected_next_hour` turns on for any such hour in its window and `next_thunderstorm` names the first one, so the two always agree. Both carry a new `source` attribute saying which fired (`symbol`, `ensemble` or `both`), and it is their only attribute: `next_thunderstorm` drops its `cape` attribute (the `cape` and `cape_max_12h` sensors still report CAPE). The binary sensor reads `unknown` only when the forecast has no hour in its window; an hour with a missing or unknown symbol counts as no storm unless the ensemble says otherwise. Entity ids are unchanged. GeoSphere flags thunderstorms at far lower CAPE than the old 1000 J/kg rule, so expect the outlook to turn on more often in convective weather
- Fix: the current condition no longer shows rain from INCA's hourly analysis while the nowcast reports no precipitation (`pt` 255) without a rate beside it; the analysis stands in only when the nowcast reports nothing
- Fix: the `snow_limit` sensor follows the clock — it reads the forecast hour covering now instead of the hour that was under way at the last forecast update
- Change: the precipitation probability is unchanged but now labelled for what it is — an estimate this integration derives from the C-LAEF ensemble percentiles, not a probability GeoSphere publishes
- Change: the `weather_symbol` diagnostic sensor reports the code of the forecast hour covering now, the one the condition is mapped from, and follows the clock between forecast updates. Forecast rows read the symbol stamped at the end of their hour, which is where its precipitation classes agree with the row's precipitation (measured across the whole forecast grid)
- Chore: `scripts/explore_api.py` checks the symbol's precipitation classes against `tp` and records the ensemble's `cape_p90`; the docs record the evidence for assuming the published `sy` table holds for `nwp-v2`

## 0.15.0

- Fix: the forecast works again. GeoSphere stopped publishing `nwp-v1-1h-2500m` (its last run is 2026-10-30T21:00Z, and the endpoint now answers with all-null data), so the condition, cloud cover, CAPE, snow limit, next thunderstorm, gust maxima and the whole hourly forecast read `unknown` or empty. The integration now reads `nwp-v2-1h-1km`, the 1 km deterministic control run of GeoSphere's C-LAEF AlpeAdria ensemble, and the precipitation probability reads `ensemble-v2-1h-1km`. Older dataset versions shut down on 2026-11-04. Fixes [#53](https://github.com/slettmayer/ha-geosphere-next/issues/53)
- Change: forecast values follow the new dataset's semantics, each measured against the live API: precipitation and snow are per-hour amounts (`tp`, `sf`) rather than differenced run totals; the gust is the dataset's own peak (`10fg`) rather than the magnitude of a gust vector; cloud cover is published in percent; and the ensemble percentiles are `tp_p10`/`tp_p50`/`tp_p90`. Precipitation, snow, gust and the percentiles still describe the hour beginning at each forecast row
- Change: the ensemble reruns every 3 h instead of 12 h, so it is re-fetched on the same cadence as the forecast. A failing ensemble endpoint keeps its last run for up to 12 h (was 24 h) before the probability is dropped
- Change: thunder is decided on CAPE alone (≥ 1000 J/kg). The new dataset publishes no convective inhibition, so a capped airmass with high CAPE can now show `lightning` / `lightning-rainy` where it previously stayed `cloudy` / `rainy`, and the current condition no longer needs a downpour to override a modelled lid
- Remove: the `cin` sensor ("Convective inhibition", entity id `sensor.<name>_convective_inhibition`, disabled by default). The dataset no longer provides it; delete the leftover entity from Settings → Entities if you had enabled it
- Remove: the unused per-hour min/max temperature from the internal forecast model (the weather entity never published it)
- Change: the setup and options texts no longer name AROME; the forecast domain is latitude 43.0–51.5°, longitude 5.03–22.57°
- Chore: test fixtures re-recorded from the v2 datasets; `scripts/explore_api.py` now classifies every forecast parameter as instantaneous or interval-ending from a request at the run's own t0

## 0.14.1

- Fix: a thunderstorm whose nowcast code says snow (`pt` 5) above 1 °C shows `lightning-rainy` again. 0.14.0 put snow ahead of thunder at any temperature, so a convective graupel shower at +4 °C lost the thunderstorm it showed in 0.13. Snow (`pt` 5, or a code naming no kind) now outranks thunder only at or below 1 °C, as in 0.13, and above that, or with no temperature from any source, a storm wins over every kind. A cold storm whose code says rain and snow (`pt` 7) or freezing rain (`pt` 3) keeps showing `lightning-rainy`, as in 0.14.0 (0.13 called any precipitation at or below 1 °C snow; the code says these are not). Found in review of the port to geosphere-mcp-server
- Chore: `derive_current_condition` branches on the decoded precipitation kind instead of restating which codes name one, so the code table is the single definition

## 0.14.0

- Add: a `precipitation_kind` sensor ("Precipitation type", device class `enum`) reporting what is falling now: `rain`, `freezing_rain`, `snow`, `rain_and_snow` or `no_precipitation`. It decodes the nowcast `pt` code through the table GeoSphere confirmed with the data producer in [dataset-api-docs#71](https://github.com/Geosphere-Austria/dataset-api-docs/issues/71#issuecomment-6125846140). The API's `/metadata` still has no code list for `pt`. A code outside the table reports `unknown` and logs one warning per code. So does 255 when the measured rate says it is precipitating, so the sensor never says `no_precipitation` beside a rainy condition or an on `precipitating`. The raw `precipitation_type` diagnostic sensor stays, with its entity ID unchanged
- Change: the current condition takes rain vs snow from the `pt` code instead of temperature. pt 5 → `snowy`, pt 7 (rain and snow) and pt 3 (freezing rain, which HA has no condition for) → `snowy-rainy` unless a thunderstorm is detected, which still shows `lightning-rainy`, and pt 1 is rain at any temperature. Temperature can't tell wet snow above freezing from rain, and the code can. The 1 °C rule still applies when the code names no kind: absent, 255 beside an observed rate, or outside the table. The hourly forecast is unchanged. Closes [#31](https://github.com/slettmayer/ha-geosphere-next/issues/31)
- Chore: 255 is GeoSphere's "no precipitation", not GRIB2's "Missing", so the `False` that `is_precipitating` returns for a bare 255 is an observed "dry" and stays. Its warning comment is removed. Resolves [#36](https://github.com/slettmayer/ha-geosphere-next/issues/36)

## 0.13.1

- Bump dependency (Dependabot)

## 0.13.0

- Add: `GeoSphereApiClient` retries transient faults — 5xx responses and connection errors, timeouts included — up to three attempts, waiting ~1 s then ~2 s with a ±50 % jitter band. The retry deliberately lives in the client rather than the coordinators, so a fault that clears on a later attempt is never *observed* upstream: nothing logs it, nothing falls back, and no entity is blanked for a request that was about to succeed. Only the last attempt's failure propagates. Measured against five days of one installation's log: 11 HTTP 502s, every one of them on `nowcast-v1-15min-1km`, plus ~35 connection failures across the nowcast and INCA. Each of those cost a whole poll interval — 15 min by default — of `unknown` on `precipitating` and `precipitation_type`, the two entities the nowcast is the sole source for, because both deliberately refuse INCA's hourly `RR` as a stand-in for an instantaneous observation (0.11.0). The 15-min window was therefore the visible cost of a fault that clears on the next request
- Change: a 429 and every 4xx are still answered once and reported as-is. Retrying a 429 spends what is left of a budget the API has just said is gone, and a rejected request is rejected identically three times; a 200 in an unexpected shape is a contract change rather than a blip. The retryable set is expressed as a `GeoSphereTransientError` branch of the exception hierarchy instead of a tuple at the call site, so adding a failure mode means deciding where it belongs. `GeoSphereServerError` is new and carries `status`; both remain `GeoSphereApiError` subclasses, so every existing `except` keeps working and the coordinator's log lines are unchanged
- Fix: a `ContentTypeError` is no longer reported as a connection failure, nor retried. It is an `aiohttp.ClientResponseError` and therefore an `aiohttp.ClientError`, so the blanket transport handler swept it up — logging "Error connecting to the GeoSphere API" for a 200 that arrived intact carrying HTML, which sends the reader after a network fault that never happened, and (once retries existed) spending the whole budget on an answer that will not change. The handler now splits response-level from transport-level: a fault mid-body (`ClientPayloadError`, `ServerDisconnectedError`) is not a `ClientResponseError` and stays retryable
- Fix: a 200 whose body is not JSON at all — a captive portal, a proxy error page, a maintenance page — raises `GeoSphereApiError` instead of escaping the hierarchy. The decode raises a `ValueError`, which is not an `aiohttp.ClientError` and was caught by nothing, so it travelled past every `except GeoSphereApiError` in the coordinators and surfaced as Home Assistant's generic "Unexpected error fetching ... data" traceback; in the config flow it escaped as an unknown exception rather than becoming `cannot_connect`. The 400 branch had guarded this case since it was written, which left the success path the odd one out rather than deliberately unguarded
- Fix: connection failures now name the exception class. `aiohttp.ClientConnectionError` and `ClientOSError` stringify to `""`, so the most frequent failure line in the log was also the least diagnosable — roughly 35 occurrences of `Error connecting to the GeoSphere API: ` with nothing after the colon. The message now falls back to the type name when `str(err)` is empty, and carries both when it is not

## 0.12.2

- Bump dependency (Dependabot)

## 0.12.1

- Fix: a future-dated INCA `RR` stamp no longer counts as the freshest reading there is. The freshness bound added in 0.11.0 compared only the upper end — `age <= INCA_RR_MAX_AGE_SECONDS` — and a negative age satisfies that, so an `RR` stamped ahead of `now` would pass the gate and feed `derive_current_condition` as an instantaneous rate, deriving `pouring` from an hour that has not happened yet. Not reachable through the integration's own fetch path: `_async_get_inca` requests `end=now`, and a cached slice only ages further as `now` advances. It is a hole in the gate rather than an observed failure — but `_merge` is one refactor away from being handed a `now` it did not request against, and `observation_time` in the same method already clamps every rung to `now` on exactly this principle, which left the `RR` gate the odd one out rather than deliberately lenient. The bound is now `0 <= age <= INCA_RR_MAX_AGE_SECONDS`. Found by a code review of the sibling geosphere-mcp-server, which had inherited the same comparison

## 0.12.0

- Fix: `precipitation_1h` no longer reports a fraction of an hour as a full one. With INCA's hourly `RR` absent the coordinator summed the last four 15-min nowcast `rr` buckets — but the endpoint serves a single model run, clamped to that run's own t0 and published ~25-35 min after the analysis it is stamped for, so the buckets at/before now were never four. Measured 2026-09-11 against the live API at all three of the author's locations: an unbounded request returns **exactly one** bucket at/before now (11 buckets, ten of them forecasts), and even an anchored request reaches only the current run's start — 2 buckets at 11:42Z, 3 at 05:33Z. Every nowcast-fallback accumulation this integration ever published was therefore a 15-45 minute total labelled as an hour, under-reporting by up to 4× on exactly the degraded path it existed for. The field now reports `unknown` when INCA has none, as `precipitating` already does
- Change: the nowcast request carries a `start` of `NOWCAST_LOOKBACK` (45 min) before the 15-min floor of `now`. This repairs `RATE_LOOKBACK`, which takes the peak `rr` across the last 30 min specifically so a bucket that rounds to 0.0 in the gap between cells of an active storm cannot starve the `pouring` branch and the downpour override. With one bucket in the series that peak had nothing to widen and silently reduced to the matched bucket it exists to replace — the protection has never engaged in production. It engages in the test suite, which is why this went unnoticed: the recorded fixture was captured mid-bucket and happens to carry two stamps at/before the frozen clock
- Chore: reconstructing a genuine hourly total is possible — the t0 bucket of four consecutive runs via the undocumented `forecast_offset=0..3`, each run's t0 being its analysis — and was rejected at four requests per location per update against an endpoint returning six connection failures and three HTTP 503s in a single observed day. Recorded in [#35](https://github.com/slettmayer/ha-geosphere-next/issues/35) should the trade ever look different

## 0.11.1

- Chore: the four air-quality sensors declare their unit as `UnitOfDensity.MICROGRAMS_PER_CUBIC_METER` instead of `CONCENTRATION_MICROGRAMS_PER_CUBIC_METER`, which Home Assistant removes in Core 2027.8. The deprecated name is already an alias for that enum member, so both resolve to the same `μg/m³` string: no entity changes unit, no statistics are rewritten, and nothing about the sensors' behaviour moves. What stops is the warning Home Assistant logged on every restart, naming this integration and asking its author to fix it

## 0.11.0

- Add: a `precipitating` binary sensor (device class `moisture`, so it reads Wet/Dry) reporting whether precipitation is falling right now. The current-conditions model has carried an `is_precipitating` field since the nowcast was wired in, but nothing read it — it reached Home Assistant only as a key in the diagnostics dump. It is now an entity, on the current coordinator, and reports `unknown` rather than a confident `off` when there are no current conditions
- Change: "precipitating" now has a single definition, `condition.is_precipitating`, shared by the new sensor and by `derive_current_condition`. The two had drifted: the condition derivation counted the nowcast `pt` code **or** an instantaneous rate of at least `PRECIP_MIN_MM`, while the model field counted only `pt`
- Change: `is_precipitating` is tri-state, reporting `unknown` rather than `off` whenever nothing observed precipitation. Both sources are the 15-min nowcast, so both fall silent together — outside the Austrian grid (`CONF_HAS_NOWCAST` false, which skips INCA too since they share that grid) and on a failed nowcast fetch. Reporting `off` there is a confident "dry" nobody measured, next to a `precipitation_1h` already reporting `unknown`. The absence is now carried as `None` instead of being defaulted to 0.0 mm/h on the way through the coordinator
- Fix: a stale INCA `RR` no longer holds the derived condition on `rainy`. With the nowcast down, `RR` feeds the condition directly, and because `inca_latest` returns the newest value at any age and the cached slice is served on indefinitely while refreshes fail, rain that had stopped hours earlier kept the weather entity `rainy` under a 0 %-cloud sky — visibly contradicting the new `precipitating` sensor on the same device. `RR` now counts toward the condition only while it is younger than `INCA_RR_MAX_AGE_SECONDS` (2 h); past that the derivation falls through to cloud cover. The bound marks a slice that has stopped updating, not ordinary lag: INCA publishes ~30 min after the hour it analyses and serves the previous slice until the next appears, so the freshest `RR` in existence is routinely up to ~90 min old, and a tighter bound would reject the best data the source has for part of every cycle — flapping the condition once an hour through steady rain. `precipitation_1h` still reports the accumulation, which is a real measurement of a past hour
- Change: INCA's hourly `RR` is not accepted as evidence that it is precipitating *now*, only as the `precipitation_1h` measurement it is. It is an accumulation over the hour it is stamped for, while `inca_latest` returns the newest non-`None` value at any age and the coordinator serves a cached INCA slice for up to 55 minutes — indefinitely while refreshes keep failing. Read as an instantaneous rate it reported rain that had already stopped: 2.4 mm falling in the hour to 15:00 still read "wet" at 16:50, which on a `moisture` entity is what gets wired to closing an awning. The condition derivation, which must produce a string either way, still falls back to it
- Chore: documented that GeoSphere publishes no code table for the raw `pt` precipitation-type code. Only 255 (no precipitation) is known, so the integration reads it as a yes/no signal and splits rain from snow by temperature rather than decoding it. Tracked in [#31](https://github.com/slettmayer/ha-geosphere-next/issues/31), which carries the GRIB2 4.201 hypothesis and how to confirm it against real snowfall

## 0.10.4

- Bump dependency (Dependabot)

## 0.10.3

- Fix: the minimum Home Assistant version in `hacs.json` is now `2025.12.0`, which is what the code has actually required since 0.9.x. The declared floor was still `2025.7.0`, so HACS would install onto instances the integration cannot run on. `config_flow.py` subclasses `OptionsFlowWithReload`, added in 2025.8.0 — below that the config flow fails to import and the integration cannot be set up at all. The coordinator passes `retry_after` to `UpdateFailed`, a keyword added in 2025.12.0 — below that a GeoSphere rate limit raises `TypeError` instead of backing off, taking the weather entity and every sensor unavailable on what should be a self-healing retry
- Chore: the README install step leads with installing from HACS directly, keeping the custom-repository route as the fallback

## 0.10.2

- Bump dependency (Dependabot)

## 0.10.1

- Bump dependency (Dependabot)

## 0.10.0

- Change: AROME and the C-LAEF ensemble are no longer re-fetched while the run already held cannot have been superseded. AROME reruns every 3 hours and C-LAEF every 12, against a coordinator that ticks every 30 minutes by default, so most requests were returning byte-for-byte what was already in memory — the ensemble worst of all, at roughly 24 requests per useful one. The coordinator still wakes on the configured interval and re-derives everything that depends on the clock; it just skips the network call. Same freshness policy the INCA slice has always used, keyed on the run stamp rather than on the fetch time
- Change: scheduling the fetches against the model run times was considered and rejected. GeoSphere computes a run well after the hour it is stamped for and the lag is neither published nor constant — measured 2026-08-17 05:02 UTC, the newest AROME run was 00:00 UTC and the newest ensemble run was the *previous day's* 12:00 UTC — so a cron on 00/03/06 would fetch before the data exists. Waiting for the run stamp to change needs no estimate of the lag, self-corrects if GeoSphere shifts it, and leaves the interval option meaningful
- Change: a failing ensemble *re*-fetch now keeps the previous run instead of blanking the precipitation probability across the whole forecast. The percentiles are matched to AROME by timestamp, so a superseded run still has a value for every hour it covers; hours it has run past report no probability, as before. A first fetch that fails still yields none, there being nothing to fall back to. The fallback is bounded at two cadences: a superseded run is an older and worse forecast rather than the same answer, and nothing on display says which run a probability came from, so an endpoint that never recovers drops the probability instead of quietly serving a days-old run
- Fix: the German translations cover the storm-outlook entities again. `de.json` was missing all four outlook sensors and the whole binary-sensor section, so German users saw English fallback names for exactly the entities 0.9.0 added, sitting next to fully translated current-condition sensors. Note that German is one of the languages Home Assistant derives entity ids from, so a *new* install on a German instance now gets `sensor.geosphere_next_maximale_windboen_1_h` and the like; existing installs keep the ids already in their entity registry
- Add: a **Model run** sensor showing which AROME run the forecast comes from. The value was already parsed and stored but surfaced nowhere, so there was no way to tell a forecast waiting on GeoSphere's publication lag from a stuck integration. Diagnostic category, enabled by default, for the same reason as **Observation time**

## 0.9.3

- Bump dependency (Dependabot)

## 0.9.2

- Fix: the forecast now really does start at the hour already under way. Processing skipped the first step of the series and the API trims the forecast to the current hour, so that step *was* the in-progress hour — dropped ever since the behaviour was introduced. One hour of history is now requested, anchored to the top of the hour rather than to `now`: the API honours a `start` that lands exactly on a stamp but rounds a mid-hour one up to the next, so anchoring to `now` at 15:30 comes back at 16:00 with the in-progress hour already gone
- Fix: as a consequence, current cloud cover, CAPE and CIN — and the condition derived from them — are read from the hour actually in progress. `outlook.hour_at` could never match, so the current coordinator always fell back to the *next* forecast hour; at 14:30 it reported the 15:00 hour's sky. This is what the 0.9.0 entry "current cloud cover, CAPE and CIN now follow the clock" was meant to deliver
- Fix: the storm-outlook entities' 1-hour horizon covers the in-progress hour again, as the README describes. Their windows were silently one stamp short, so a thunderstorm forecast for the current hour could not be reported at all
- Fix: **behaviour change.** Every hourly row's precipitation, snow, wind gust and min/max temperature now describes the hour the row is stamped for, instead of the hour before it. AROME publishes those five as interval values covering the step that *ends* at the stamp — the metadata says so outright ("in the last forecast intervall"), and `rr_acc`/`snow_acc` are run-accumulations, so a delta spans the interval ending at its stamp — while `t2m`, `rh2m`, wind, cloud, CAPE and CIN are instantaneous at it. The two were being read at the same index, so a row could show rain that had already stopped and the previous hour's gust peak. Interval parameters now come from the following step. The last forecast hour is dropped in exchange, having no successor to read them from
- Fix: the current wind gust no longer reports the previous hour's peak. Same cause: the current-conditions merge takes its AROME gust from the in-progress hour's row, whose gust covered the hour before it. This only ever affected installations outside the nowcast grid, where there is no `fx` to prefer
- Fix: a `start` or `end` with a non-UTC offset is now converted to UTC before being sent to the API, which reads naive stamps as UTC. Nothing passes one today, so no behaviour changes; the conversion stops a future caller silently requesting a window shifted by its offset
- Add: an **Observation time** sensor showing which hour the current conditions actually describe. INCA publishes ~30 min after the hour it analyses and the previous slice is served until the next appears, so a reading can be ~90 min old while every other entity presents it as "now" — on a fast morning ramp that reads as the current temperature contradicting the forecast rather than trailing it. The value was already computed and stored; it had simply never been surfaced anywhere, not even in diagnostics. Diagnostic category, but enabled by default, since an entity nobody enables answers nobody's question
- Change: **behaviour change.** The convective-inhibition veto added in 0.9.0 is overridden when *observed* rain reaches downpour intensity (≥ 4 mm/h). The current condition takes its rain from INCA and the nowcast — measurements — while CAPE and CIN come from AROME's forecast for that hour; inhibition answers "can convection get started?", which a downpour has already settled. A modelled lid could therefore report a thunderstorm visibly in progress as plain `rainy`. Lighter rain does *not* override it: any observed precipitation counts as "precipitating", down to drizzle, and high CAPE under a strong lid with light frontal rain is a routine pattern rather than a storm — so below 4 mm/h the full gate still applies, as it does throughout the hourly forecast
- Fix: **behaviour change.** Precipitation probability moved with the amount. The C-LAEF percentiles are interval values just like `rr_acc` — GeoSphere documents them as "in the last forecast period" — but only the AROME fields were shifted, leaving every row's probability a stamp behind its own rain. A row could show 0 mm at 95 %, or rain at 0 %, with the probability describing an hour that had already passed
- Fix: `observed_at` now reports the stamp of whichever source supplied the *temperature*, at every rung, instead of mixing in whichever source happened to be present. Three ways it went wrong: an analysis with no `RR` reported the observation time as `now` while an hour-old temperature was on display; an analysis with `RR` but no `T2M` did the reverse, dating a current nowcast temperature to an hour-old slice; and outside the nowcast grid it claimed `now` for values from the forecast hour in progress, so at 14:59 the sensor read 14:59 for values describing 14:00. The one sensor meant to expose staleness was hiding it in one direction and inventing it in the other
- Fix: with the nowcast supplying the temperature, the Observation time sensor reports that 15-minute bucket's own stamp rather than `now` — a value no source ever states. It also can no longer report a time in the future: the AROME rung is clamped to the present
- Fix: a 15-minute nowcast bucket that rounds to 0.0 no longer reports 0 mm/h in the middle of a storm. The current precipitation rate took the matched bucket alone, so in the lull between cells — `pt` still reporting precipitation — the rate read 0 mm/h, starving both the `pouring` branch and the downpour override below and showing a storm in progress as plain `rainy`. Once `pt` says it is precipitating, the peak across the last 30 minutes of buckets is now used. INCA's hourly `RR` is deliberately not used for this: it is a total over the whole past hour, so reading it as an instantaneous rate would keep a shower that ended 40 minutes ago driving the condition
- Change: the ensemble probability is now keyed to the *preceding* stamp of the C-LAEF series instead of a hardcoded one-hour step. No behaviour changes on the current hourly grid — the two are identical there — but ensembles commonly coarsen along their horizon, and if C-LAEF ever did, the fixed step would have missed every forecast row past the break and blanked the probability across the whole forecast with nothing logged
- Docs: the documented staleness bound was "~75 min"; the publish cadence actually permits ~90 (measured: a 07:00Z analysis still being served at 08:32Z). README and `docs/domain/CURRENT-CONDITIONS.md` corrected, and the FAQ entry now explains the current-vs-forecast disagreement this causes. Preferring the 15-min nowcast when INCA is stale was considered and rejected — it was measured against TAWES stations to lag diurnal ramps by up to ±2 °C, which is worse in exactly this case

## 0.9.1

- Add: releases now carry a `geosphere_next.zip` asset and HACS installs from it (`zip_release`) instead of fetching every file individually through the GitHub API. Faster to install, and it makes installs countable — GitHub reports a download count per release asset, which is the only usage signal this project has. Nothing about the integration's behaviour changes and there is nothing to reconfigure
- Note: releases before 0.9.1 have no archive, and their tagged `hacs.json` has no `zip_release`, so HACS falls back to the file-by-file download for them — downgrading keeps working

## 0.9.0

- Add: storm-outlook entities — max wind gust for the next hour and the next 12 hours, next expected thunderstorm (timestamp), thunderstorm expected within the next hour (binary), and max CAPE for the next 12 hours (diagnostic, disabled by default). Horizons round up to whole hourly steps, so a "1 hour" window covers the in-progress hour plus the next one (an event up to ~2 h out), and `next_thunderstorm` can sit up to 59 min in the past while a storm is already under way — see the README
- Add: convective inhibition (`cin`) is now fetched from AROME and exposed as a diagnostic sensor (disabled by default)
- Change: **behaviour change.** Thunder derivation now requires weak convective inhibition (`cin > -50` J/kg) in addition to CAPE ≥ 1000 J/kg. High CAPE under a strong cap no longer produces `lightning` / `lightning-rainy`. A missing `cin` is treated as uncapped, matching previous behaviour
- Change: wind speed and wind gust sensors are now natively km/h. Displayed values are unchanged on metric systems; history is continuous
- Fix: the storm outlook no longer misses thundersnow or hours with missing cloud data — an hour also counts as a thunderstorm when the CAPE/CIN predicate holds and precipitation is forecast for it; dry high-CAPE afternoons still do not
- Fix: outlook windows are re-evaluated at every full hour, so a "next hour" value can no longer describe an hour that has already elapsed when the forecast interval is long
- Fix: `thunderstorm_expected_1h` reports `unknown` instead of `off` when the forecast window holds no usable hour, so a data gap is no longer indistinguishable from "no storm"
- Fix: the gust and CAPE outlook sensors no longer carry a `state_class`, keeping predicted values out of Home Assistant's long-term statistics
- Fix: the weather entity's hourly forecast no longer keeps already-elapsed hours between refreshes; the list is re-filtered to the current hour onward on every read and re-pushed to forecast subscribers at each hour boundary
- Fix: current cloud cover, CAPE and CIN — and the current condition derived from them — now follow the clock instead of the forecast fetch. They were read from the forecast hour that was in progress when the forecast was last fetched, so at the maximum 180-minute forecast interval they could be ~3 h old; they now update with every current-conditions refresh (15 min by default)

## 0.8.3

- Bump dependency (Dependabot)

## 0.8.2

- Bump dependency (Dependabot)

## 0.8.1

- Bump dependency (Dependabot)

## 0.8.0

- Add: hourly precipitation probability in the weather forecast, derived from GeoSphere's C-LAEF ensemble precipitation percentiles (`ensemble-v1-1h-2500m`). The API exposes only p10/p50/p90 — no member fractions — so the probability is a stepped, ensemble-backed estimate (0 / 30 / 70 / 95 %); see the README FAQ. Adds ~2 API requests/hour; an ensemble fetch failure degrades to no probability instead of breaking the forecast

## 0.7.0

- Add: optional air-quality sensors (off by default, enable via Configure) — NO₂, O₃, PM10, PM2.5 concentrations and the daily European Air Quality Index from GeoSphere's WRF-Chem forecast (`chem-v2-1h-3km` / `chem_aqi-v1-1d-3km`, 3 km grid)
- Add: each pollutant sensor exposes its +73 h hourly forecast as a `forecast` attribute (excluded from the recorder); the AQI sensor carries `today` / `tomorrow` / `in_2_days` attributes

## 0.6.0

- Fix: current temperature, humidity, dew point, and wind now prefer the INCA hourly analysis over the 15-min nowcast — the nowcast temperature extrapolates from an analysis ~2 h behind and lagged real stations by up to ±2 °C on diurnal ramps (too cold while warming, too warm while cooling)
- Fix: the INCA cache now refreshes based on the age of the newest analysis instead of the last fetch time, cutting worst-case staleness from ~2 h to ~75 min

## 0.5.0

- Add: GeoSphere Austria brand images shipped inside the integration (`brand/` directory, the Brands Proxy API mechanism for custom integrations since HA 2026.3) — the integration now shows its icon and logo in the HA UI
- Chore: enable the HACS brands check (satisfied by the local `brand/` assets) — last blocker before the HACS default-store submission

## 0.4.0

- Chore: migrate the test harness to Python 3.14 + pytest-homeassistant-custom-component 0.13.346 (HA 2026.7.2)
- Chore: replace aioresponses (incompatible with aiohttp 3.14) with Home Assistant's own `aioclient_mock` test mocker — no runtime changes

## 0.3.0

- Remove: the daily forecast. AROME's +60 h horizon yields at most 2–3 aggregable days, and the Home Assistant frontend only renders forecasts with more than 2 entries — the daily view would intermittently spin forever (evenings). The weather entity is hourly-only now; see the README FAQ

## 0.2.0

- Add: hourly forecast dew point, derived from AROME temperature + humidity via the Magnus formula
- Fix: the daily forecast no longer shows a misleading partial "today" built only from evening hours — days now need at least 3 daytime hours (06:00–17:59 local) to be included
- Docs: FAQ on the deterministic AROME model (no precipitation probability) and the daily-forecast horizon

## 0.1.2

- Fix: the hourly forecast now includes the current, in-progress hour instead of starting at the next full hour, matching OpenWeatherMap and the Open-Meteo AROME view

## 0.1.1

- Bump dependency (Dependabot)

## 0.1.0

- Initial release: weather entity with AROME hourly forecast (+60 h) and derived daily forecast (~2–3 days) for arbitrary coordinates
- Current-condition sensors from INCA nowcast/analysis: temperature, apparent temperature, dew point, humidity, MSL pressure, wind speed / gusts / direction, cloud coverage, precipitation (last hour), condition, global radiation, snow limit
- Diagnostic sensors (disabled by default): CAPE, raw precipitation-type code, raw GeoSphere weather-symbol code
- Condition derived from physical parameters (cloud cover, precipitation, CAPE, wind gusts, solar elevation)
- UI config flow with map location picker; multiple locations supported
- Options for current-conditions and forecast update intervals
- Degraded AROME-only mode for locations outside Austria but inside the AROME domain
