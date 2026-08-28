# Balance report — `greedy-current`

| | |
|---|---|
| players | greedy vs greedy |
| bag | 7/3 |
| games | 10000 (3 unfinished) |
| median turns | 12.0 |
| Aedyn reshuffles | 0.53 per game |
| first player | 50.3% of 9997 decided |
| card set | `14b720236706ef8e` |
| git | `721f28bbfdb7` (dirty) |
| training steps | n/a |
| recorded | 2026-08-27T23:42:31+00:00 |

> Phase 4's greedy sweep re-run on the current card set, so a trained agent has a valid comparison. The Phase 4 import is legacy and cannot be diffed.

**Two rules, because they are different rules (Q62).** A Harvester and a Starter Bag are
chosen before the game, so they carry skill and must **converge** toward 50%. The Aedyn is
shared and random, so it carries variance and is read against a **band** — spread is fine,
a card that wins ninety per cent of the games it is bought in is not.

## The Harvester matrix

Seat 0's win rate. Rows are seat 0, columns seat 1. `~` marks a cell too thin to read.

| seat 0 \ seat 1 | bronn | butch | dalora | dan | doralu | eery | ember | frost | marco | nobb_apprentice | ricon | tharo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **bronn** | **56%** | 70% | 69% | 66% | 16% | 61% | 50% | 30% | 7% | 31% | 79% | 50% |
| **butch** | 21% | **47%** | 10% | 20% | 29% | 54% | 43% | 21% | 6% | 24% | 40% | 13% |
| **dalora** | 30% | 90% | **47%** | 47% | 19% | 80% | 46% | 33% | 7% | 7% | 79% | 17% |
| **dan** | 33% | 86% | 41% | **49%** | 17% | 77% | 19% | 44% | 7% | 13% | 79% | 40% |
| **doralu** | 87% | 77% | 83% | 99% | **54%** | 70% | 74% | 86% | 13% | 66% | 100% | 61% |
| **eery** | 30% | 53% | 26% | 27% | 20% | **41%** | 43% | 55% | 19% | 26% | 54% | 16% |
| **ember** | 46% | 55% | 54% | 84% | 20% | 57% | **52%** | 43% | 6% | 13% | 75% | 43% |
| **frost** | 59% | 88% | 74% | 67% | 13% | 70% | 51% | **71%** | 3% | 22% | 96% | 13% |
| **marco** | 84% | 96% | 97% | 90% | 94% | 81% | 94% | 96% | **4%** | 61% | 100% | 97% |
| **nobb_apprentice** | 74% | 86% | 88% | 96% | 23% | 81% | 87% | 81% | 32% | **46%** | 100% | 71% |
| **ricon** | 17% | 59% | 28% | 29% | 1% | 50% | 22% | 25% | 0% | 3% | **49%** | 4% |
| **tharo** | 59% | 93% | 84% | 74% | 43% | 75% | 58% | 100% | 9% | 32% | 100% | **4%** |

### The diagonal is not first-player advantage

The bold diagonal is a mirror — the same Harvester on both sides — so the only
asymmetry is who moves first. It is worth reading on its own, because the aggregate
first-player figure above averages very large effects in both directions.

| mirror | seat 0 wins | mean turns |
|---|---|---|
| marco | 4.3% (3/69) | 7.3 |
| tharo | 4.3% (3/69) | 5.1 |
| eery | 41.2% (28/68) | 54.8 |
| nobb_apprentice | 46.4% (32/69) | 10.4 |
| butch | 47.1% (33/70) | 35.7 |
| dalora | 47.1% (33/70) | 16.7 |
| dan | 48.6% (34/70) | 10.7 |
| ricon | 49.3% (34/69) | 19.4 |
| ember | 52.2% (36/69) | 39.4 |
| doralu | 54.3% (38/70) | 46.5 |
| bronn | 55.7% (39/70) | 17.6 |
| frost | 71.0% (49/69) | 7.2 |

## Each Harvester, across both seats

The number to balance on: a Harvester measured only as player 0 has first-player
advantage baked into it.

| Harvester | win rate | 95% interval | games |
|---|---|---|---|
| marco | 86.8% | 85-88% | 1661 |
| nobb_apprentice | 71.7% | 69-74% | 1661 |
| doralu | 71.7% | 69-74% | 1673 |
| tharo | 62.6% | 60-65% | 1661 |
| bronn | 49.4% | 47-52% | 1673 |
| frost | 47.6% | 45-50% | 1661 |
| ember | 46.3% | 44-49% | 1661 |
| dalora | 41.8% | 39-44% | 1674 |
| dan | 40.0% | 38-42% | 1674 |
| eery | 33.8% | 32-36% | 1661 |
| butch | 26.2% | 24-28% | 1674 |
| ricon | 22.4% | 20-24% | 1660 |

**Spread: 64.3 points** (22.4% to 86.8%).

## The Aedyn, card by card

**Read `vs peers`, not `win / bought`.** Win rate given bought tracks *cost* almost
exactly, because a player who can afford an expensive card late was already winning —
the purchase is a symptom of the lead rather than its cause. `vs peers` recentres each
card on the median for its own printed cost.

Median `win / bought` per cost in this run: **1** → 50%, **2** → 50%, **3** → 51%, **4** → 52%, **5** → 55%, **6** → 59%, **7** → 60%, **8** → 63%

| card | cost | faction | seen | buys | per match | cross | opened | contested | median turn | win / bought | vs peers | games | 95% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `crimson_nightstalker` | 4 | forest | 7878 | 9401 | 1.19 | 10% | 171 | 1513 | 10 | 57.1% | **55.3%** | 4083 | 56-59% |
| `razorback_boar` | 3 | mountain | 7835 | 11900 | 1.52 | 19% | 745 | 2029 | 9 | 55.7% | **55.2%** | 4744 | 54-57% |
| `thunderstorm_behemoth` | 8 | valley | 4933 | 280 | 0.06 | 14% | 0 | 0 | 48 | 66.5% | **53.7%** | 278 | 61-72% |
| `buffo` | 2 | mountain | 7686 | 13538 | 1.76 | 28% | 2473 | 2509 | 8 | 53.7% | **53.4%** | 4823 | 52-55% |
| `royal_sovereign` | 4 | mountain | 6739 | 6202 | 0.92 | 12% | 82 | 806 | 10 | 54.6% | **52.8%** | 3697 | 53-56% |
| `fire_berries` | 3 | mountain | 6784 | 7945 | 1.17 | 19% | 517 | 1063 | 8 | 53.2% | **52.7%** | 4642 | 52-55% |
| `granite_magora` | 7 | mountain | 4931 | 540 | 0.11 | 5% | 0 | 0 | 38 | 61.6% | **51.9%** | 537 | 57-66% |
| `temporal_shifter` | 3 | forest | 7763 | 11783 | 1.52 | 18% | 676 | 2054 | 9 | 52.3% | **51.8%** | 4608 | 51-54% |
| `thunderhoove` | 5 | mountain | 6737 | 4077 | 0.61 | 7% | 10 | 479 | 13 | 56.2% | **51.6%** | 2573 | 54-58% |
| `enigma_berries` | 6 | forest | 6712 | 2087 | 0.31 | 3% | 0 | 210 | 26 | 60.5% | **51.5%** | 1314 | 58-63% |
| `vortex_bloom` | 1 | water | 7747 | 14371 | 1.86 | 31% | 944 | 2616 | 7 | 51.5% | **51.5%** | 5031 | 50-53% |
| `mountain_imp` | 1 | mountain | 7763 | 14417 | 1.86 | 32% | 2081 | 2709 | 7 | 51.2% | **51.2%** | 4958 | 50-53% |
| `venomplum` | 3 | forest | 6627 | 7806 | 1.18 | 18% | 432 | 1047 | 9 | 51.7% | **51.2%** | 4507 | 50-53% |
| `valorheart_berries` | 7 | valley | 4894 | 541 | 0.11 | 3% | 1 | 0 | 38 | 60.5% | **50.7%** | 539 | 56-65% |
| `crowngourd` | 4 | mountain | 4884 | 3122 | 0.64 | 12% | 58 | 0 | 10 | 52.4% | **50.6%** | 3119 | 51-54% |
| `inferno_phoenix` | 6 | valley | 6688 | 2014 | 0.30 | 4% | 2 | 212 | 26 | 59.3% | **50.3%** | 1232 | 56-62% |
| `coral_koi_dragon` | 8 | water | 4891 | 281 | 0.06 | 14% | 0 | 0 | 47 | 63.1% | **50.2%** | 279 | 57-69% |
| `timid_megalodon` | 5 | water | 6720 | 4019 | 0.60 | 9% | 12 | 464 | 14 | 54.8% | **50.1%** | 2524 | 53-57% |
| `warperry` | 2 | forest | 7589 | 13562 | 1.79 | 27% | 1011 | 2489 | 7 | 50.4% | **50.1%** | 4768 | 49-52% |
| `coralwhipper` | 2 | water | 6624 | 8979 | 1.36 | 28% | 1581 | 1298 | 8 | 50.2% | **49.9%** | 4942 | 49-52% |
| `trunkswinging_prowler` | 5 | valley | 6738 | 3970 | 0.59 | 8% | 6 | 473 | 14 | 54.5% | **49.9%** | 2481 | 53-56% |
| `apex_ibex` | 8 | mountain | 4932 | 284 | 0.06 | 12% | 0 | 0 | 46 | 62.6% | **49.8%** | 281 | 57-68% |
| `turtle_lion` | 6 | water | 6692 | 2001 | 0.30 | 7% | 2 | 241 | 27 | 58.7% | **49.7%** | 1193 | 56-61% |
| `verdant_scalehunter` | 2 | valley | 7688 | 13575 | 1.77 | 27% | 1396 | 2541 | 8 | 49.8% | **49.4%** | 4785 | 48-51% |
| `zenzon` | 5 | forest | 6782 | 3953 | 0.58 | 6% | 3 | 437 | 13 | 54.0% | **49.4%** | 2544 | 52-56% |
| `adamant_pear` | 4 | valley | 4822 | 3070 | 0.64 | 11% | 57 | 0 | 10 | 51.2% | **49.4%** | 3067 | 49-53% |
| `abyssal_tempora` | 7 | water | 4880 | 588 | 0.12 | 9% | 1 | 0 | 38 | 59.0% | **49.3%** | 586 | 55-63% |
| `aquagem` | 4 | water | 7789 | 9385 | 1.20 | 13% | 175 | 1583 | 10 | 51.0% | **49.2%** | 3924 | 49-53% |
| `dreadcoil_leviathan` | 3 | water | 7735 | 11726 | 1.52 | 21% | 898 | 2117 | 9 | 49.4% | **48.8%** | 4478 | 48-51% |
| `elemental_nectapple` | 3 | valley | 6700 | 7846 | 1.17 | 19% | 579 | 1079 | 8 | 49.3% | **48.8%** | 4511 | 48-51% |
| `feastweaver` | 1 | forest | 7646 | 14307 | 1.87 | 32% | 2565 | 2641 | 7 | 48.8% | **48.8%** | 4915 | 47-50% |
| `chronowraith` | 4 | valley | 6689 | 6238 | 0.93 | 12% | 113 | 804 | 10 | 50.6% | **48.8%** | 3721 | 49-52% |
| `ice_golem` | 6 | mountain | 6753 | 2020 | 0.30 | 4% | 0 | 227 | 27 | 57.7% | **48.7%** | 1251 | 55-60% |
| `rayguard_beetle` | 7 | forest | 4873 | 535 | 0.11 | 3% | 0 | 0 | 38 | 58.3% | **48.6%** | 533 | 54-62% |
| `blinding_lumoth` | 3 | water | 7705 | 11715 | 1.52 | 21% | 925 | 2105 | 9 | 49.0% | **48.5%** | 4487 | 48-50% |
| `bulwark_shieldfruit` | 3 | valley | 7675 | 11790 | 1.54 | 18% | 881 | 2100 | 8 | 48.9% | **48.4%** | 4511 | 47-50% |
| `beetle_matriarch` | 8 | forest | 4860 | 273 | 0.06 | 11% | 0 | 0 | 47 | 61.3% | **48.4%** | 271 | 55-67% |
| `root_bat` | 1 | valley | 7580 | 14173 | 1.87 | 32% | 1589 | 2701 | 7 | 47.3% | **47.2%** | 4786 | 46-49% |

### Cards whose interval clears the band

None — no card in the pool is outside the band at this sample size.

### By group

A whole faction or cost drifting is a systematic problem rather than a card to nudge.

**By faction**

| faction | win / bought | 95% | games |
|---|---|---|---|
| forest | 52.7% | 52-53% | 27543 |
| mountain | 54.1% | 54-55% | 30625 |
| valley | 50.6% | 50-51% | 29911 |
| water | 51.3% | 51-52% | 27444 |

**By cost**

| cost | win / bought | 95% | games |
|---|---|---|---|
| 1 | 49.7% | 49-50% | 19690 |
| 2 | 51.0% | 50-52% | 19318 |
| 3 | 51.2% | 51-52% | 36488 |
| 4 | 52.9% | 52-54% | 21611 |
| 5 | 54.9% | 54-56% | 10122 |
| 6 | 59.1% | 58-60% | 4990 |
| 7 | 59.9% | 58-62% | 2195 |
| 8 | 63.4% | 61-66% | 1109 |

**By type**

| type | win / bought | 95% | games |
|---|---|---|---|
| creature | 52.5% | 52-53% | 72460 |
| fruit | 51.7% | 51-52% | 43063 |

---

## How to read a rate here

Every rate carries its 95% interval, and it is there to be used. A rate over 400 games is
worth about **five points either way**, so two numbers differing by four points may not
differ at all. This project has already built four causal explanations on differences its
samples could not carry; two of them turned out to be nothing.

Regenerate with `python engine/tools/balance_report.py --run <id> --md`.
