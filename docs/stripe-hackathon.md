# Stripe Connect test mode for the hackathon

Lesson payments use Stripe Checkout test mode and Connect destination charges. Subscriptions remain the S$5 demo simulation. The server calculates the lesson price and the existing commission policy; it sends the commission as `application_fee_amount` and routes the remainder to the tutor's connected account. Stripe processing fees are charged to the platform. No live keys or payouts should be used for this demo.

## Configure after Stripe access is available

1. In Stripe Dashboard, switch to **Test mode** and enable Connect. Create one test connected account for the demo tutor. Use its `acct_...` ID; no account onboarding screen is included in this hackathon scope.
2. Apply the new database migration with `cd backend && python -m alembic upgrade head`.
3. After the deployment seed has created the fictional tutors, set the connected account for the tutor used in the demo (Aisha R.) in the Supabase SQL Editor:

   ```sql
   update tutor_profiles
   set stripe_account_id = 'acct_REPLACE_WITH_TEST_CONNECTED_ACCOUNT'
   where public_alias = 'Aisha R.';
   ```

   Confirm one row was updated. The connected account ID is private server configuration and is not part of the public tutor response.
4. In the backend Vercel project, set the values from `vercel-api.env.example`. Set `LESSON_PAYMENT_PROVIDER=stripe`, `STRIPE_SECRET_KEY` to the `sk_test_...` key, and `STRIPE_WEBHOOK_SECRET` to the test webhook signing secret. Keep `PAYMENT_PROVIDER=demo` so subscriptions stay simulated. Set success/cancel URLs to the deployed web URL.
5. Register a Stripe test webhook pointing to `https://YOUR_API_DOMAIN/api/v1/billing/webhook`. Subscribe to `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.expired`, and `charge.refunded`. Store that endpoint's `whsec_...` in `STRIPE_WEBHOOK_SECRET` and redeploy the backend.
6. Run a demo as the parent, accept as the fictional tutor, complete the lesson, and choose **Pay lesson · test mode**. Use a Stripe test card such as `4242 4242 4242 4242`, any future expiry, and any CVC. The browser returns from Checkout, while the signed webhook is what records payment and marks the lesson paid.

Do not put Stripe secrets in frontend/Vercel web variables, source control, or a committed `.env` file. The checked-in Vercel template contains placeholders only. The Stripe flow is not end-to-end verified until the team has test Dashboard access, runs a test checkout, and confirms both the connected-account transfer and application fee in Stripe test data.
