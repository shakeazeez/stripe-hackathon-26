# First S$100 gross-revenue report

Status: planning model, not recorded sales. All amounts are Singapore dollars. “S$100” is a first-revenue target, not a cap.

## Executive answer

The theoretically fastest path is **20 S$5 subscriptions**, because the target is reached as soon as 20 legitimate subscription payments succeed and no lessons need to be delivered first. It also requires the most separate purchase decisions.

For the current fictional tutor rates and a four-lesson cadence, the smallest subscription requirement is **8 subscriptions plus four completed, paid S$60 lessons**:

`8 × S$5 + 4 × (S$60 × 25%) = S$40 + S$60 = S$100`

The fewest-purchaser path is one placement. At the product-plan benchmark of S$100 per weekly lesson, four completed paid lessons produce exactly S$100 commission. That rate is a planning benchmark and is not one of the current seeded tutor rates.

No path is proven fastest in the market. There is no recorded conversion, lesson-frequency or willingness-to-pay data, so this report ranks arithmetic and operational timing rather than forecasting sales.

## Implemented revenue rules

- Parent Plus and Tutor Plus each cost S$5 per month (`500` cents).
- Placement commission is 25% of each actually completed and paid lesson during the frozen first 28 days.
- Commission is zero at or after the end of that half-open 28-day window.
- Refunds reverse the corresponding gross and commission ledger allocations.
- The public demo uses simulated payments and has collected S$0. Real revenue requires an approved live payment configuration.

Formula:

`gross platform revenue = subscriptions × S$5 + eligible paid lesson value × 25%`

The calculations below exclude payment-processing fees, refunds, taxes, support, hosting and acquisition costs. They are gross revenue, not profit.

## Ranked routes to the target

| Rank | Route | Exact arithmetic | Earliest timing assumption | Main trade-off |
|---:|---|---:|---|---|
| 1 | Subscription-first | 20 × S$5 = **S$100** | Immediately after 20 successful payments | Fastest theoretically, but needs 20 purchase decisions |
| 2 | Current-seed balanced route | 8 × S$5 + 4 × S$15 = **S$100** | Fourth S$60 lesson; day 21 if lessons occur on days 0/7/14/21 | Eight subscriptions plus real lesson delivery |
| 3 | Product-plan balanced route | 10 × S$5 + 4 × S$12.50 = **S$100** | Fourth S$50 lesson | S$50 is a planning example, not a current seed |
| 4 | Placement-only benchmark | 4 × S$25 = **S$100** | Fourth S$100 lesson | Only one placement, but depends on four genuine paid lessons |

“Immediately” means after provider-confirmed payments, not merely after checkout redirects. Lessons cannot be pre-completed or fabricated to accelerate revenue.

## Exact four-lesson combinations using the demo tutors

The current implementation charges one frozen agreed rate per lesson in the demo ledger.

| Fictional tutor | Lesson rate | Platform commission per eligible lesson | Four-lesson commission | Subscriptions still needed | Total |
|---|---:|---:|---:|---:|---:|
| Jun Liang | S$40 | S$10.00 | S$40 | 12 | **S$100** |
| Aisha R. | S$45 | S$11.25 | S$45 | 11 | **S$100** |
| Nadia P. | S$60 | S$15.00 | S$60 | 8 | **S$100** |

The Nadia-like route wins this table only because its lesson value is highest. Tutor suitability and parent budget must remain eligibility constraints; matching must not be distorted to maximize commission.

## Placement-only lesson counts at seeded rates

| Fictional tutor | Minimum eligible completed lessons | Commission reached | Exact target? |
|---|---:|---:|---|
| Nadia P. at S$60 | 7 | S$105.00 | No; exceeds by S$5 |
| Aisha R. at S$45 | 9 | S$101.25 | No; exceeds by S$1.25 |
| Jun Liang at S$40 | 10 | S$100.00 | Yes |

This is the fewest-revenue-events comparison, not necessarily the shortest calendar-time comparison. The lessons must be genuinely delivered, completed by both parties and paid within the commission window.

## Recommended launch experiment

Use two parallel, measurable tracks:

1. Offer the S$5 subscription to an even split of parent and tutor interview participants. The pure subscription milestone is 20 confirmed subscribers.
2. Recruit one real placement at a mutually acceptable market rate while targeting eight confirmed subscriptions. A S$60 placement with four weekly paid lessons reaches the modelled S$100 target exactly.

Record separately:

- qualified parent conversations;
- qualified tutor conversations;
- subscription checkout starts and confirmed payments;
- requested, accepted and active placements;
- completed paid lesson value;
- refunds and payment fees;
- elapsed days to each event.

After the first ten parent and tutor interviews, replace the scenario assumptions with observed conversion and lesson-frequency data. Do not claim traction from demo activations or simulated payment events.

## Verification

The arithmetic is locked by `backend/tests/test_first_100.py`. It imports the implemented S$5 price and commission function rather than duplicating different business logic. Existing billing tests additionally verify server-owned pricing, idempotent lesson checkout and refund reversals.
